// 스캔 PDF의 위아래 띠에서 쪽 번호를 읽는다. 맥에 들어 있는 글자 읽기만 쓰고 밖으로 보내지 않는다. split.py가 부른다.
//   readnum 스캔.pdf 결과.json 번호목록.txt     쪽마다 found / none / conflict
//   readnum text [번호목록.txt] < 글.txt        시험용: 줄마다 찾은 번호(없으면 -)
// 번호목록은 찍어 내보낸 번호 전부다. 검사 숫자만으로는 여러 자리가 함께 깨진 것을 다 잡지 못하므로, 목록에 없는 번호는 못 읽은 것으로 친다.
// 번호가 아닌 글자는 찍지도 저장하지도 않는다.
import PDFKit
import Vision

let table = ["0317598642", "7092154863", "4206871359", "1750983426", "6123045978", "3674209581", "5869720134", "8945362017", "9438617205", "2581436790"].map { $0.map { Int(String($0))! } }   // number.py와 같은 표
// 줄표 둘을 꼭 요구한다. 거꾸로 놓인 번호는 1-2-6 모양이라 여기서 걸린다
let shape = try! NSRegularExpression(pattern: "(?<![0-9-])([0-9]{6})-([0-9]{2})-([0-9])(?![0-9-])")
func numbers(_ s: String) -> [String] {
  let t = String(s.compactMap { c -> Character? in c == " " ? nil : "–—−‐‑".contains(c) ? "-" : c })
  return shape.matches(in: t, range: NSRange(t.startIndex..., in: t)).map { String(t[Range($0.range, in: t)!]) }
    .filter { $0.compactMap(\.wholeNumberValue).reduce(0) { table[$0][$1] } == 0 }
}
func fail(_ s: String) -> Never { print(s); exit(2) }
let a = Array(CommandLine.arguments.dropFirst()), textMode = a.first == "text", listAt = textMode ? 1 : 2
guard textMode || a.count == 3 else { fail("쓰는 법: readnum 스캔.pdf 결과.json 번호목록.txt") }
var issued: Set<String>? = nil
if a.count > listAt { guard let t = try? String(contentsOfFile: a[listAt], encoding: .utf8) else { fail("번호 목록을 못 연다") }; issued = Set(t.split(whereSeparator: \.isWhitespace).map(String.init)) }
func known(_ s: String) -> [String] { numbers(s).filter { issued?.contains($0) ?? true } }
if textMode { while let l = readLine() { print(known(l).first ?? "-") }; exit(0) }
guard let d = PDFDocument(url: URL(fileURLWithPath: a[0])) else { fail("스캔을 못 연다") }

let W = 2480, band = 0.108   // A4 가로를 300dpi로. 위아래 32mm만 읽는다
func image(_ p: PDFPage, flip: Bool) -> CGImage {
  let b = p.bounds(for: .mediaBox), t = p.rotation % 180 != 0, w = t ? b.height : b.width, h = t ? b.width : b.height
  let k = CGFloat(W) / w, H = Int((h * k).rounded())
  let c = CGContext(data: nil, width: W, height: H, bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue)!
  c.setFillColor(gray: 1, alpha: 1); c.fill(CGRect(x: 0, y: 0, width: W, height: H))
  if flip { c.translateBy(x: CGFloat(W), y: CGFloat(H)); c.rotate(by: .pi) }
  c.scaleBy(x: k, y: k); p.draw(with: .mediaBox, to: c); return c.makeImage()!
}
func ink(_ g: CGImage) -> Double {   // 어두운 점의 비율. 뒷면 비침은 세지 않고, 흐리거나 옅은 글자는 센다
  let w = 827, h = 1169; var px = [UInt8](repeating: 255, count: w * h)
  px.withUnsafeMutableBytes { CGContext(data: $0.baseAddress, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w, space: CGColorSpaceCreateDeviceGray(), bitmapInfo: 0)!.draw(g, in: CGRect(x: 0, y: 0, width: w, height: h)) }
  let paper = Int(px.sorted()[w * h * 3 / 4]); return Double(px.filter { Int($0) < paper * 85 / 100 }.count) / Double(w * h)
}
var wrongSide = 0   // 글자 읽기는 거꾸로 놓인 글도 읽어 버린다. 놓인 방향은 번호가 있는 쪽으로 안다: 짝수 쪽은 왼쪽, 홀수 쪽은 오른쪽
func read(_ g: CGImage, top: Bool) -> Set<String> {
  let h = Int(Double(g.height) * band), r = VNRecognizeTextRequest()
  r.recognitionLevel = .accurate; r.usesLanguageCorrection = false; r.recognitionLanguages = ["en-US"]
  do { try VNImageRequestHandler(cgImage: g.cropping(to: CGRect(x: 0, y: top ? 0 : g.height - h, width: W, height: h))!).perform([r]) }
  catch { fail("글자 읽기가 돌지 않는다: \(error.localizedDescription)") }   // 「없음」으로 넘기지 않는다
  return Set((r.results ?? []).flatMap { o -> [String] in
    let n = known(o.topCandidates(1).first?.string ?? "")
    for s in n where (Int(s.dropFirst(7).prefix(2))! % 2 == 0) != (o.boundingBox.midX < 0.5) { wrongSide += 1 }
    return n })
}
var rows: [[String: Any]] = []
for i in 0..<d.pageCount { autoreleasepool {
  let p = d.page(at: i)!; var top = Set<String>(), bottom = Set<String>(), flipped = false
  let blank = ink(image(p, flip: false)) < 0.002   // 빈 뒷면은 읽지 않는다. 비친 앞면의 번호를 이 쪽의 번호로 읽을 수 있다
  if !blank { for flip in [false, true] where top.union(bottom).isEmpty { wrongSide = 0; let g = image(p, flip: flip); top = read(g, top: true); bottom = read(g, top: false); flipped = flip != (wrongSide > 0) } }
  let all = top.union(bottom).sorted()
  rows.append(["page": i + 1, "result": all.isEmpty ? "none" : all.count == 1 ? "found" : "conflict", "numbers": all, "corners": (top.isEmpty ? 0 : 1) + (bottom.isEmpty ? 0 : 1), "flipped": !all.isEmpty && flipped, "blank": blank])
} }
do { try JSONSerialization.data(withJSONObject: rows, options: [.prettyPrinted, .sortedKeys]).write(to: URL(fileURLWithPath: a[1])) } catch { fail("결과를 못 쓴다") }
