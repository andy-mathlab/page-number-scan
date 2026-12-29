// 번호를 찍은 PDF를 종이로 뽑아 스캔한 것처럼 망가뜨린다(시험용. 실제 스캔이 아니다).
//   mimic 주문.json 나갈.pdf [암호]     주문은 쪽의 목록이고 빠진 값은 아래 기본값이다. 암호를 주면 잠근 PDF가 된다
//   src·page 원본과 쪽, num 그 쪽의 번호(번호를 망가뜨릴 때), dpi, tilt 기울기(도), flip 거꾸로, dy 위아래로 밀림(mm), blur 흐림, dark·pale 어둡거나 옅음,
//   stain 얼룩, blank 빈 뒷면(앞면이 옅게 비침), [위, 아래] 번호마다 0/1: scribble 낙서, cut 바깥쪽이 잘림, half 숫자의 절반이 없음, erase 지움
//   through 빈 뒷면에 앞면이 비치는 세기, bare 원본을 그리지 않음, put 더 얹을 글 [{text, x, y, size, gray, turn}]
import PDFKit
import CoreImage
import AppKit
struct R: RandomNumberGenerator { var s: UInt64; mutating func next() -> UInt64 { s = s &* 6364136223846793005 &+ 1442695040888963407; var x = s; x ^= x >> 33; x = x &* 0xff51afd7ed558ccd; x ^= x >> 33; return x } }
struct Put: Decodable { let text: String, x: Double, y: Double; var size: Double? = nil, gray: Double? = nil, turn: Bool? = nil }
struct Job: Decodable { var src = "", page = 1, num = "", dpi = 200.0, tilt = 0.0, flip = false, blur = 0.0, dark = 0.0, pale = 0.0, dy = 0.0, scribble = [0, 0], cut = [0, 0], half = [0, 0], stain = false, blank = false, seed: UInt64 = 1, bare = false, through = 0.06, erase = [0, 0], put: [Put] = []
  enum K: String, CodingKey { case src, page, num, dpi, tilt, flip, blur, dark, pale, dy, scribble, cut, half, stain, blank, seed, bare, through, erase, put }
  init(from d: Decoder) throws { let c = try d.container(keyedBy: K.self)
    src = try c.decodeIfPresent(String.self, forKey: .src) ?? ""; page = try c.decodeIfPresent(Int.self, forKey: .page) ?? 1; num = try c.decodeIfPresent(String.self, forKey: .num) ?? ""
    dpi = try c.decodeIfPresent(Double.self, forKey: .dpi) ?? 200; tilt = try c.decodeIfPresent(Double.self, forKey: .tilt) ?? 0; flip = try c.decodeIfPresent(Bool.self, forKey: .flip) ?? false
    blur = try c.decodeIfPresent(Double.self, forKey: .blur) ?? 0; dark = try c.decodeIfPresent(Double.self, forKey: .dark) ?? 0; pale = try c.decodeIfPresent(Double.self, forKey: .pale) ?? 0; dy = try c.decodeIfPresent(Double.self, forKey: .dy) ?? 0
    scribble = try c.decodeIfPresent([Int].self, forKey: .scribble) ?? [0, 0]; cut = try c.decodeIfPresent([Int].self, forKey: .cut) ?? [0, 0]; half = try c.decodeIfPresent([Int].self, forKey: .half) ?? [0, 0]
    stain = try c.decodeIfPresent(Bool.self, forKey: .stain) ?? false; blank = try c.decodeIfPresent(Bool.self, forKey: .blank) ?? false; seed = try c.decodeIfPresent(UInt64.self, forKey: .seed) ?? 1
    bare = try c.decodeIfPresent(Bool.self, forKey: .bare) ?? false; through = try c.decodeIfPresent(Double.self, forKey: .through) ?? 0.06; erase = try c.decodeIfPresent([Int].self, forKey: .erase) ?? [0, 0]; put = try c.decodeIfPresent([Put].self, forKey: .put) ?? [] } }
let a = CommandLine.arguments, jobs = try! JSONDecoder().decode([Job].self, from: Data(contentsOf: URL(fileURLWithPath: a[1])))
var docs: [String: PDFDocument] = [:]; let A4 = CGRect(x: 0, y: 0, width: 595.276, height: 841.89), mm: CGFloat = 72 / 25.4
var box = A4; let lock = a.count > 3 ? [kCGPDFContextUserPassword: a[3], kCGPDFContextOwnerPassword: a[3]] as CFDictionary : nil, out = CGContext(URL(fileURLWithPath: a[2]) as CFURL, mediaBox: &box, lock)!, ci = CIContext()
for J in jobs { autoreleasepool {
  var g = R(s: J.seed &* 7919 &+ 13); let k = CGFloat(J.dpi / 72), w = Int(A4.width * k), h = Int(A4.height * k)
  let c = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpaceCreateDeviceGray(), bitmapInfo: 0)!
  c.setFillColor(gray: 1, alpha: 1); c.fill(CGRect(x: 0, y: 0, width: w, height: h)); c.scaleBy(x: k, y: k)
  c.saveGState(); c.translateBy(x: A4.midX, y: A4.midY + CGFloat(J.dy) * mm); c.rotate(by: CGFloat((J.tilt + (J.flip ? 180 : 0)) * .pi / 180)); c.translateBy(x: -A4.midX, y: -A4.midY)
  if docs[J.src] == nil { docs[J.src] = PDFDocument(url: URL(fileURLWithPath: J.src))! }
  let d = docs[J.src]!, p = d.page(at: J.page - 1)!
  if !J.bare { c.saveGState(); if J.blank { c.setAlpha(J.through); c.translateBy(x: A4.width, y: 0); c.scaleBy(x: -1, y: 1) }; p.draw(with: .mediaBox, to: c); c.restoreGState() }   // 빈 뒷면은 앞면이 뒤집혀 옅게 비친다
  if !J.num.isEmpty && !J.blank && !J.bare {
    let at = d.findString(J.num, withOptions: []).filter { $0.pages.first == p }.map { $0.bounds(for: p) }.sorted { $0.minY > $1.minY }
    guard at.count == 2 else { print("번호 자리를 못 찾음", J.num, at.count); exit(2) }
    if J.stain {   // 얼룩: 두 번호 위에 하나씩, 나머지는 아무 데나. 티끌 80개
      func blot(_ x: CGFloat, _ y: CGFloat, _ r: CGFloat, _ a: CGFloat) { c.setFillColor(gray: 0.15, alpha: a); c.fillEllipse(in: CGRect(x: x - r, y: y - r * 0.7, width: 2 * r, height: 1.4 * r)) }
      for b in at { blot(b.minX + b.width * .random(in: 0...1, using: &g), b.midY + .random(in: -8...8, using: &g), .random(in: 3...9, using: &g) * mm, .random(in: 0.2...0.7, using: &g)) }
      for _ in 0..<8 { blot(.random(in: 0...A4.width, using: &g), .random(in: 0...A4.height, using: &g), .random(in: 2...10, using: &g) * mm, .random(in: 0.2...0.8, using: &g)) }
      for k in 0..<80 { let near = at[k % 2], y = k < 30 ? near.midY + .random(in: -10...10, using: &g) : .random(in: 0...A4.height, using: &g), x = k < 30 ? near.minX + near.width * .random(in: 0...1, using: &g) : .random(in: 0...A4.width, using: &g); blot(x, y, .random(in: 0.1...0.5, using: &g) * mm, 1) }
    }
    for (i, b) in at.enumerated() {
      let mid = b.midY, H = b.height * 0.6
      if J.erase[i] == 1 { c.setFillColor(gray: 1, alpha: 1); c.fill(b.insetBy(dx: -6, dy: -4)) }
      if J.cut[i] == 1 { c.setFillColor(gray: 1, alpha: 1); let part = b.width * .random(in: 0.15...0.8, using: &g), left = b.midX < A4.midX   // 바깥쪽부터 잘려 나감
        c.fill(CGRect(x: left ? 0 : b.maxX - part, y: b.minY - 20, width: left ? b.minX + part : A4.width, height: b.height + 40)) }
      if J.half[i] == 1 { c.setFillColor(gray: 1, alpha: 1); let up = Bool.random(using: &g), y = mid + H * .random(in: -0.2...0.2, using: &g); c.fill(CGRect(x: b.minX - 5, y: up ? y : y - 30, width: b.width + 10, height: 30)) }   // 숫자의 위나 아래 절반이 없음
      if J.scribble[i] == 1 { c.setStrokeColor(gray: .random(in: 0.05...0.45, using: &g), alpha: 1); c.setLineWidth(.random(in: 0.4...0.8, using: &g) * mm); c.setLineCap(.round)
        func q(_ u: CGFloat) -> CGPoint { CGPoint(x: b.minX + b.width * u, y: mid + H * .random(in: -0.7...0.7, using: &g)) }
        switch Int.random(in: 0..<4, using: &g) {
        case 0: c.move(to: q(-0.1)); c.addLine(to: q(1.1)); c.strokePath()   // 한 줄
        case 1: c.move(to: q(0)); for u in 1...12 { c.addLine(to: q(CGFloat(u) / 12)) }; c.strokePath()   // 마구 칠함
        case 2: for _ in 0..<3 { let u = CGFloat.random(in: 0...1, using: &g); c.move(to: q(u)); c.addCurve(to: q(u + 0.1), control1: q(u - 0.1), control2: q(u + 0.2)) }; c.strokePath()   // 짧은 획 셋
        default:   // 손으로 쓴 숫자가 번호에 걸침
          NSGraphicsContext.saveGraphicsState(); NSGraphicsContext.current = NSGraphicsContext(cgContext: c, flipped: false)
          ("\(Int.random(in: 10...999, using: &g))" as NSString).draw(at: CGPoint(x: b.minX + b.width * .random(in: -0.15...0.95, using: &g), y: b.minY - .random(in: 0...6, using: &g)), withAttributes: [.font: NSFont(name: "Noteworthy-Bold", size: 17) ?? .systemFont(ofSize: 17), .foregroundColor: NSColor(white: 0.25, alpha: 1)])
          NSGraphicsContext.restoreGraphicsState()
        } } } }
  for t in J.put {   // 글을 더 얹는다. x·y는 글의 왼쪽 가운데(위에서 잰 mm), turn이면 그 자리에서 거꾸로
    let s = NSAttributedString(string: t.text, attributes: [.font: NSFont.boldSystemFont(ofSize: t.size ?? 14), .foregroundColor: NSColor(white: t.gray ?? 0, alpha: 1)]), z = s.size()
    NSGraphicsContext.saveGraphicsState(); NSGraphicsContext.current = NSGraphicsContext(cgContext: c, flipped: false); c.saveGState()
    c.translateBy(x: t.x * mm + z.width / 2, y: A4.height - t.y * mm); if t.turn ?? false { c.rotate(by: .pi) }
    s.draw(at: CGPoint(x: -z.width / 2, y: -z.height / 2)); c.restoreGState(); NSGraphicsContext.restoreGraphicsState()
  }
  c.restoreGState()
  var im = CIImage(cgImage: c.makeImage()!); let full = im.extent
  if J.blur > 0 { im = im.clampedToExtent().applyingGaussianBlur(sigma: J.blur * J.dpi / 200).cropped(to: full) }
  if J.pale > 0 || J.dark > 0 { let lo = CGFloat(J.pale), hi = CGFloat(1 - J.dark); im = im.applyingFilter("CIColorMatrix", parameters: ["inputRVector": CIVector(x: hi - lo * hi, y: 0, z: 0, w: 0), "inputGVector": CIVector(x: 0, y: hi - lo * hi, z: 0, w: 0), "inputBVector": CIVector(x: 0, y: 0, z: hi - lo * hi, w: 0), "inputBiasVector": CIVector(x: lo * hi, y: lo * hi, z: lo * hi, w: 0)]) }
  let gray = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w, space: CGColorSpaceCreateDeviceGray(), bitmapInfo: 0)!
  gray.draw(ci.createCGImage(im, from: full)!, in: full)
  let px = gray.data!.bindMemory(to: UInt8.self, capacity: w * h); for i in 0..<(w * h) { px[i] = UInt8(clamping: Int(px[i]) + Int.random(in: -9...6, using: &g)) }   // 스캐너 잡티
  let jpg = NSBitmapImageRep(cgImage: gray.makeImage()!).representation(using: .jpeg, properties: [.compressionFactor: 0.5])!
  let img = CGImage(jpegDataProviderSource: CGDataProvider(data: jpg as CFData)!, decode: nil, shouldInterpolate: false, intent: .defaultIntent)!
  out.beginPDFPage(nil); out.draw(img, in: A4); out.endPDFPage()
} }
out.closePDF()
