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
func numbers(_ s: String) -> [(n: String, at: Range<String.Index>)] {   // 번호와, 읽은 줄에서 그 번호가 있는 자리
  let at = s.indices.filter { s[$0] != " " }, t = String(at.map { "–—−‐‑".contains(s[$0]) ? "-" : s[$0] })
  return shape.matches(in: t, range: NSRange(t.startIndex..., in: t)).compactMap { m in
    let q = Range(m.range, in: t)!, i = t.distance(from: t.startIndex, to: q.lowerBound), n = String(t[q])
    return n.compactMap(\.wholeNumberValue).reduce(0) { table[$0][$1] } == 0 ? (n, at[i]..<s.index(after: at[i + n.count - 1])) : nil }
}
func fail(_ s: String) -> Never { print(s); exit(2) }
let a = Array(CommandLine.arguments.dropFirst()), textMode = a.first == "text", listAt = textMode ? 1 : 2
guard textMode || a.count == 3 else { fail("쓰는 법: readnum 스캔.pdf 결과.json 번호목록.txt") }
var issued: Set<String>? = nil
if a.count > listAt { guard let t = try? String(contentsOfFile: a[listAt], encoding: .utf8) else { fail("번호 목록을 못 연다") }; issued = Set(t.split(whereSeparator: \.isWhitespace).map(String.init)) }
func known(_ s: String) -> [(n: String, at: Range<String.Index>)] { numbers(s).filter { issued?.contains($0.n) ?? true } }
if textMode { while let l = readLine() { print(known(l).first?.n ?? "-") }; exit(0) }
guard let d = PDFDocument(url: URL(fileURLWithPath: a[0])) else { fail("스캔을 못 연다") }
guard !d.isLocked else { fail("암호로 잠긴 PDF라 멈춤. 암호를 풀어 새로 저장한 것으로 다시 한다") }   // 잠긴 PDF도 열리기는 하고, 쪽이 모두 하얗게 보인다

let W = 2480   // A4 가로를 300dpi로
// 위아래에서 잘라 읽는 자리(왼쪽, 너비, 높이 mm). 글자 읽기는 한 그림의 방향을 하나로 정해 버려, 다른 글과 반대로 놓인 번호를 띠째로는 놓치는 일이 있다.
// 그래서 두 구석을 따로, 낮게도 잘라 읽는다. 높이 32mm는 12mm 밀리고 4도 기운 종이까지 읽으려는 것이다
let crops: [(x: Double, w: Double, h: Double)] = [(0, 210, 32), (0, 75, 32), (135, 75, 32), (0, 75, 16), (135, 75, 16)]
func image(_ p: PDFPage, flip: Bool) -> CGImage {
  let b = p.bounds(for: .mediaBox), t = p.rotation % 180 != 0, w = t ? b.height : b.width, h = t ? b.width : b.height
  let k = CGFloat(W) / w, H = Int((h * k).rounded())
  let c = CGContext(data: nil, width: W, height: H, bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue)!
  c.setFillColor(gray: 1, alpha: 1); c.fill(CGRect(x: 0, y: 0, width: W, height: H))
  if flip { c.translateBy(x: CGFloat(W), y: CGFloat(H)); c.rotate(by: .pi) }
  c.scaleBy(x: k, y: k); p.draw(with: .mediaBox, to: c); return c.makeImage()!
}
func ink(_ g: CGImage) -> Int {   // 100dpi로 줄여 센 어두운 점의 수. 뒷면 비침은 세지 않고, 흐리거나 옅은 글자는 센다
  let w = 827, h = 1169; var px = [UInt8](repeating: 255, count: w * h)
  px.withUnsafeMutableBytes { CGContext(data: $0.baseAddress, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w, space: CGColorSpaceCreateDeviceGray(), bitmapInfo: 0)!.draw(g, in: CGRect(x: 0, y: 0, width: w, height: h)) }
  let paper = Int(px.sorted()[w * h * 3 / 4]); return px.filter { Int($0) < paper * 85 / 100 }.count
}
struct Hit { let n: String, corner: Int, turned: Bool }   // corner: 0 위, 1 아래, -1 번호를 찍은 구석이 아님. turned: 종이가 거꾸로 놓였다
// 글자 읽기는 거꾸로 놓인 글도 읽고, 어느 쪽으로 놓였는지는 글자의 네 귀퉁이로 알려 준다. 글이 바로 서게 돌려 놓고 자리를 본다:
// 찍은 번호의 가운데는 옆에서 33mm(짝수 쪽은 왼쪽, 홀수 쪽은 오른쪽). 12mm 밀리고 4도 기울면 10mm쯤 움직이므로 25mm까지 봐준다.
// 뒷면에 비친 번호는 늘 반대쪽 구석이라 여기서 걸린다
func read(_ g: CGImage, flip: Bool) -> [Hit] { [true, false].flatMap { top in crops.flatMap { cut -> [Hit] in
  let mm = Double(W) / 210, h = cut.h / 297 * Double(g.height), r = VNRecognizeTextRequest()
  r.recognitionLevel = .accurate; r.usesLanguageCorrection = false; r.recognitionLanguages = ["en-US"]
  do { try VNImageRequestHandler(cgImage: g.cropping(to: CGRect(x: cut.x * mm, y: top ? 0 : Double(g.height) - h, width: cut.w * mm, height: h))!).perform([r]) }
  catch { fail("글자 읽기가 돌지 않는다: \(error.localizedDescription)") }   // 「없음」으로 넘기지 않는다
  return (r.results ?? []).flatMap { o -> [Hit] in
    guard let t = o.topCandidates(1).first else { return [] }
    return known(t.string).map { n, at in
      let q = (try? t.boundingBox(for: at)) ?? o, back = q.topRight.x < q.topLeft.x
      var x = cut.x + (q.topLeft.x + q.bottomRight.x) / 2 * cut.w, up = top
      if back { x = 210 - x; up = !up }
      let mine = Int(n.dropFirst(7).prefix(2))! % 2 == 0 ? 33.0 : 177.0
      return Hit(n: n, corner: abs(x - mine) > 25 ? -1 : up ? 0 : 1, turned: back != flip) } }
} } }
var rows: [[String: Any]] = []
for i in 0..<d.pageCount { autoreleasepool {
  // 두 방향을 모두 읽는다: 한 방향에서만 읽힌 번호가 다른 번호와 어긋날 수 있다. 번호가 하나뿐이고, 구석에 있고, 방향이 하나일 때만 found다
  let p = d.page(at: i)!, hits = [false, true].flatMap { read(image(p, flip: $0), flip: $0) }, good = hits.filter { $0.corner >= 0 }
  let all = Set(hits.map(\.n)).sorted(), turns = Set(good.map(\.turned))
  // 빈 뒷면은 어두운 점이 0개였고, 연필로 숫자 하나만 써도 60개가 넘었다(흉내). 티끌이 많은 빈 쪽은 사람에게 간다
  let blank = all.isEmpty && ink(image(p, flip: false)) < 20
  rows.append(["page": i + 1, "result": all.isEmpty ? "none" : all.count == 1 && turns.count == 1 ? "found" : "conflict", "numbers": all, "corners": Set(good.map(\.corner)).count, "turns": turns.count, "flipped": turns == [true], "blank": blank])
} }
do { try JSONSerialization.data(withJSONObject: rows, options: [.prettyPrinted, .sortedKeys]).write(to: URL(fileURLWithPath: a[1])) } catch { fail("결과를 못 쓴다") }
