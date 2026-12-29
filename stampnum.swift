// PDF에 쪽 번호를 찍는다. stamp.py가 부른다.
//   stampnum 원본.pdf 나갈.pdf < 번호.txt     n째 줄이 n쪽의 번호다. 첫 쪽(표지)은 찍지 않는다. 쪽수를 찍어 준다
// 짝수 쪽은 왼쪽 위아래, 홀수 쪽은 오른쪽 위아래(펼쳤을 때 바깥쪽). readnum이 이 자리로 종이가 거꾸로 놓였는지 안다
import AppKit
import PDFKit

let size: CGFloat = 14, side: CGFloat = 18, edge: CGFloat = 8, mm: CGFloat = 72 / 25.4   // 글자 pt, 옆과 위아래 종이 끝에서 mm
func fail(_ s: String) -> Never { print(s); exit(2) }
let a = CommandLine.arguments
guard a.count == 3, let d = PDFDocument(url: URL(fileURLWithPath: a[1])) else { fail("PDF를 못 연다") }
guard !d.isLocked else { fail("암호로 잠긴 PDF라 멈춤. 암호를 풀어 새로 저장한 것으로 다시 한다") }
var numbers: [String] = []; while let l = readLine() { numbers.append(l) }
guard (2...99).contains(d.pageCount), d.pageCount <= numbers.count else { fail("2쪽에서 99쪽까지만 된다") }

func upright(_ p: PDFPage) -> CGSize { let b = p.bounds(for: .mediaBox).size; return p.rotation % 180 == 0 ? b : CGSize(width: b.height, height: b.width) }
for i in 0..<d.pageCount { let s = upright(d.page(at: i)!); guard abs(s.width - 210 * mm) < 2 * mm, abs(s.height - 297 * mm) < 2 * mm else { fail("A4 세로가 아닌 쪽이 있다: \(i + 1)쪽") } }

let font = NSFont(name: "Helvetica-Bold", size: size)!   // macOS에 들어 있는 글꼴
var none = CGRect.zero; let made = NSMutableData()   // 파일에 바로 그리면 디스크가 차서 쓰다 말아도 알 수 없다. 다 그린 뒤 한 번에 쓴다
guard let to = CGDataConsumer(data: made), let out = CGContext(consumer: to, mediaBox: &none, nil) else { fail("못 그린다") }
for i in 0..<d.pageCount {
  let p = d.page(at: i)!; var box = CGRect(origin: .zero, size: upright(p))
  out.beginPDFPage([kCGPDFContextMediaBox: Data(bytes: &box, count: MemoryLayout<CGRect>.size)] as CFDictionary)
  out.saveGState(); p.draw(with: .mediaBox, to: out); out.restoreGState()
  if i > 0 {
    let line = CTLineCreateWithAttributedString(NSAttributedString(string: numbers[i], attributes: [.font: font, .kern: size * 0.04, .foregroundColor: NSColor.black]))
    let w = CGFloat(CTLineGetTypographicBounds(line, nil, nil, nil)) - size * 0.04, x = (i + 1) % 2 == 0 ? side * mm : box.width - side * mm - w
    for y in [box.height - edge * mm, edge * mm] { out.textPosition = CGPoint(x: x, y: y - font.capHeight / 2); CTLineDraw(line, out) }
  }
  out.endPDFPage()
}
out.closePDF()
guard (try? made.write(to: URL(fileURLWithPath: a[2]), options: .atomic)) != nil else { fail("못 썼다") }
print(d.pageCount)
