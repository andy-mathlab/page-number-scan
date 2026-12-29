// PDF의 쪽을 골라 새 PDF로 담는다. 글자는 읽지 않는다. split.py가 부른다.
//   splitnum 주문.json     {src, files: [{file, pages: [{n, rot}]}]}   n = 원본의 쪽, rot = 바로 세우려고 돌리는 각도
import PDFKit

struct Page: Decodable { let n: Int, rot: Int }
struct File: Decodable { let file: String, pages: [Page] }
struct Order: Decodable { let src: String, files: [File] }
func fail(_ s: String) -> Never { print(s); exit(2) }
guard CommandLine.arguments.count == 2, let j = try? Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1])), let order = try? JSONDecoder().decode(Order.self, from: j),
      let d = PDFDocument(url: URL(fileURLWithPath: order.src)) else { fail("주문이나 스캔을 못 연다") }
for f in order.files {
  let o = PDFDocument()
  for p in f.pages { let q = d.page(at: p.n - 1)!.copy() as! PDFPage; q.rotation += p.rot; o.insert(q, at: o.pageCount) }
  if !o.write(to: URL(fileURLWithPath: f.file)) { fail("못 썼다") }
}
