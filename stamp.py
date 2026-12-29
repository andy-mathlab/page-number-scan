"""PDF의 첫 쪽(표지)을 뺀 모든 쪽에 쪽 번호를 찍고, 찍은 번호를 적어 둔다.

  python3 stamp.py 원본.pdf 482135 [books]

books/482135.pdf(찍은 책)와 books/482135.txt(찍은 번호)가 생긴다. split.py가 .txt를 읽으니 지우지 않는다.
한 부마다 다른 책 번호를 써야 스캔을 부별로 가를 수 있다."""
import os
import subprocess
import sys

from number import page_number

HERE = os.path.dirname(os.path.abspath(__file__))


def stamp(src, book, books="books"):
    page_number(book, 1)   # 번호의 모양을 먼저 본다
    pdf, txt = f"{books}/{book}.pdf", f"{books}/{book}.txt"
    if os.path.exists(pdf) or os.path.exists(txt):
        sys.exit(f"{book}은 이미 쓴 번호라 멈춤")
    os.makedirs(books, exist_ok=True)
    numbers = "".join(page_number(book, n) + "\n" for n in range(1, 100))
    r = subprocess.run([f"{HERE}/stampnum", src, pdf], input=numbers, capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stdout.strip() or r.stderr.strip())
    pages = int(r.stdout)
    with open(txt, "w") as f:
        f.writelines(page_number(book, n) + "\n" for n in range(2, pages + 1))
    return pdf


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    print(stamp(*sys.argv[1:]))
