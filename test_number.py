"""검사 숫자와, 글에서 번호를 찾는 규칙의 시험.  make test"""
import itertools
import os
import random
import subprocess
import tempfile
import unittest

from number import TABLE, check_digit, page_number

HERE = os.path.dirname(os.path.abspath(__file__))


def find(*lines, issued=()):   # readnum이 줄마다 찾은 번호(없으면 "-")
    r = subprocess.run([f"{HERE}/readnum", "text", *issued], input="\n".join(lines), capture_output=True, text=True, check=True)
    return r.stdout.splitlines()


class CheckDigit(unittest.TestCase):
    def test_한_자리_잘못과_이웃한_두_자리_바뀜은_모두_잡는다(self):
        rnd = random.Random(1)
        for _ in range(1000):
            s = f"{rnd.randrange(10**8):08d}"
            t = s + check_digit(s)
            self.assertEqual(check_digit(t), "0")
            wrong = [t[:i] + d + t[i + 1:] for i, d in itertools.product(range(9), "0123456789") if d != t[i]]
            wrong += [t[:i] + t[i + 1] + t[i] + t[i + 2:] for i in range(8) if t[i] != t[i + 1]]
            self.assertFalse([w for w in wrong if check_digit(w) == "0"])

    def test_표가_그_성질을_갖는다(self):   # 표본이 아니라 모든 경우
        for x in range(10):
            self.assertEqual(sorted(TABLE[x]), sorted("0123456789"))
            self.assertEqual(TABLE[x][x], "0")
            for a, b in itertools.combinations(range(10), 2):
                self.assertNotEqual(TABLE[int(TABLE[x][a])][b], TABLE[int(TABLE[x][b])][a])

    def test_모양이_다르면_만들지_않는다(self):
        self.assertRegex(page_number("482135", 7), r"^482135-07-\d$")
        for book, page in (("48213", 7), ("48213a", 7), ("４８２１３５", 7), ("482135", 0), ("482135", 100)):
            with self.assertRaises(ValueError):
                page_number(book, page)


class FindInText(unittest.TestCase):
    def test_파이썬과_스위프트의_검사가_같다(self):
        rnd = random.Random(3)
        good = [page_number(f"{rnd.randrange(10**6):06d}", rnd.randrange(1, 100)) for _ in range(500)]
        self.assertEqual(find(*good), good)
        self.assertEqual(find(*(t[:-1] + str((int(t[-1]) + 1) % 10) for t in good)), ["-"] * 500)

    def test_뒤집어도_숫자로_읽히는_번호를_잘못_찾지_않는다(self):   # 0 1 6 8 9
        turn = str.maketrans("01689", "01986")
        upside = [t[::-1].translate(turn) for b in ("689160", "981661", "106898", "866919") for p in range(1, 100) if set(t := page_number(b, p)) <= set("01689-")]
        self.assertGreater(len(upside), 10)
        self.assertEqual(find(*upside), ["-"] * len(upside))

    def test_모양이_조금이라도_다르면_버린다(self):
        t = page_number("482135", 7)
        self.assertEqual(find("3" + t, t + "2", t.replace("-", ""), t.replace("-", "", 1)), ["-"] * 4)

    def test_띄어_읽거나_긴_줄표로_읽어도_찾는다(self):
        t = page_number("482135", 7)
        self.assertEqual(find(t.replace("-", " - "), t.replace("-", "–"), "p " + t + " x"), [t] * 3)

    def test_목록에_없는_번호는_버린다(self):
        a, b = page_number("482135", 7), page_number("482136", 7)
        with tempfile.NamedTemporaryFile("w", suffix=".txt") as f:
            f.write(a)
            f.flush()
            self.assertEqual(find(a, b, issued=[f.name]), [a, "-"])


if __name__ == "__main__":
    unittest.main()
