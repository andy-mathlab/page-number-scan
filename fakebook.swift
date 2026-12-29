// 시험용 가짜 책을 만들고, 가른 결과가 맞는지 번호를 읽지 않고 확인한다.
//   fakebook make 482135 12 나갈.pdf     1쪽은 표지, 2쪽부터 아무 글과 답 줄. 가운데에 책과 쪽을 뜻하는 네모 줄이 있다
//   fakebook truth 파일.pdf              쪽마다 네모 줄을 읽어 "482135-07"(없거나 거꾸로면 null). 기울지 않은 쪽에만 쓴다
import AppKit
import PDFKit

let a = CommandLine.arguments, mm: CGFloat = 72 / 25.4, A4 = CGRect(x: 0, y: 0, width: 595.276, height: 841.89)
let bits = 27, step: CGFloat = 5.4, first: CGFloat = 32, line: CGFloat = 120   // 네모 27개(책×100+쪽), 간격·왼쪽·위에서 mm. 가운데(148.5mm)가 아니라 거꾸로 놓으면 읽히지 않는다
func spot(_ i: Int) -> CGPoint { CGPoint(x: (first + CGFloat(i) * step) * mm, y: A4.height - line * mm) }
struct R: RandomNumberGenerator { var s: UInt64; mutating func next() -> UInt64 { s = s &* 6364136223846793005 &+ 1442695040888963407; var x = s; x ^= x >> 33; x = x &* 0xff51afd7ed558ccd; x ^= x >> 33; return x } }
func fail(_ s: String) -> Never { print(s); exit(2) }

if a.count == 5, a[1] == "make", let book = Int(a[2]), a[2].count == 6, let pages = Int(a[3]), (2...99).contains(pages) {
  var box = A4; guard let c = CGContext(URL(fileURLWithPath: a[4]) as CFURL, mediaBox: &box, nil) else { fail("못 쓴다") }
  NSGraphicsContext.current = NSGraphicsContext(cgContext: c, flipped: false)
  func text(_ s: String, _ x: CGFloat, _ y: CGFloat, _ size: CGFloat) { (s as NSString).draw(at: CGPoint(x: x * mm, y: A4.height - y * mm), withAttributes: [.font: NSFont(name: "Helvetica", size: size)!, .foregroundColor: NSColor.black]) }
  for page in 1...pages {
    c.beginPDFPage(nil); var g = R(s: UInt64(book * 100 + page))
    if page == 1 { text("SAMPLE BOOK", 30, 90, 40); text("Name ____________________", 30, 270, 14) }
    else {
      text("sample chapter", 18, 21, 9); text("Page \(page)", 18, 36, 22)
      for row in 0..<4 { for col in 0..<2 {   // 숫자가 많은 글: 번호와 헷갈리지 않는지 본다
        let x = 18 + CGFloat(col) * 92, y = [50, 82, 140, 200][row] as CGFloat
        text("\(row * 2 + col + 1)", x, y, 13); text((0..<4).map { _ in "\(Int.random(in: 10...999, using: &g))" }.joined(separator: [" + ", " - ", "-"].randomElement(using: &g)!), x + 9, y, 11)
        c.stroke(CGRect(x: (x + 9) * mm, y: A4.height - (y + 18) * mm, width: 55 * mm, height: 0.1))
      } }
      let v = book * 100 + page; c.setFillColor(gray: 0, alpha: 1)
      for i in 0..<bits where v >> i & 1 == 1 { let p = spot(i); c.fill(CGRect(x: p.x - 2.3 * mm, y: p.y - 2.3 * mm, width: 4.6 * mm, height: 4.6 * mm)) }
      text("total ____", 80, 285, 9)
    }
    c.endPDFPage()
  }
  c.closePDF()
} else if a.count == 3, a[1] == "truth", let d = PDFDocument(url: URL(fileURLWithPath: a[2])) {
  let found: [Any] = (0..<d.pageCount).map { i in
    let W = 595, H = 842, c = CGContext(data: nil, width: W, height: H, bitsPerComponent: 8, bytesPerRow: W, space: CGColorSpaceCreateDeviceGray(), bitmapInfo: 0)!
    c.setFillColor(gray: 1, alpha: 1); c.fill(CGRect(x: 0, y: 0, width: W, height: H)); d.page(at: i)!.draw(with: .mediaBox, to: c)
    let px = c.data!.bindMemory(to: UInt8.self, capacity: W * H)
    let v = (0..<bits).reduce(0) { v, i in let p = spot(i); return px[(H - 1 - Int(p.y)) * W + Int(p.x)] < 128 ? v | 1 << i : v }
    return v == 0 ? NSNull() : String(format: "%06d-%02d", v / 100, v % 100) as Any
  }
  print(String(data: try! JSONSerialization.data(withJSONObject: found), encoding: .utf8)!)
} else { fail("쓰는 법: fakebook make 482135 12 나갈.pdf | fakebook truth 파일.pdf") }
