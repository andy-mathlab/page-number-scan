"""쪽 번호 482135-07-6 = 책 6자리, 쪽 2자리, 검사 숫자 1자리.
검사 숫자는 담(Damm) 방식이다. 한 자리를 잘못 읽은 것과 이웃한 두 자리가 바뀐 것을 모두 잡는다."""
import re

# H. Michael Damm이 2004년에 발표한 표. readnum.swift에도 같은 표가 있다
TABLE = ["0317598642", "7092154863", "4206871359", "1750983426", "6123045978",
         "3674209581", "5869720134", "8945362017", "9438617205", "2581436790"]


def check_digit(digits):
    x = 0
    for d in digits:
        x = int(TABLE[x][int(d)])
    return str(x)


def page_number(book, page):
    if not re.fullmatch(r"[0-9]{6}", book) or not 1 <= page <= 99:
        raise ValueError(f"책은 숫자 6자리, 쪽은 1~99: {book!r}, {page!r}")
    return f"{book}-{page:02d}-{check_digit(f'{book}{page:02d}')}"
