"""가짜 책 두 권을 만들어 찍고, 스캔한 것처럼 망가뜨려 섞은 뒤 가른다.  make test"""
import contextlib
import io
import json
import os
import subprocess
import tempfile
import unittest

from number import page_number
from split import report, split
from stamp import stamp

HERE = os.path.dirname(os.path.abspath(__file__))


def run(*args):
    return subprocess.run([f"{HERE}/{args[0]}", *args[1:]], capture_output=True, text=True, check=True).stdout


def make_books(folder, books):
    """→ 찍은 책이 있는 폴더"""
    for book, pages in books.items():
        run("fakebook", "make", book, str(pages), f"{folder}/{book}_원본.pdf")
        stamp(f"{folder}/{book}_원본.pdf", book, f"{folder}/books")
    return f"{folder}/books"


def sheet(books, book, page, **how):
    """흉내 낼 종이 한 쪽. how는 mimic.swift의 값"""
    return dict(src=f"{books}/{book}.pdf", page=page, num=page_number(book, page) if page > 1 else "", seed=page, **how)


def mimic(file, sheets):
    with open(file + ".json", "w") as f:
        json.dump(sheets, f)
    run("mimic", file + ".json", file)
    return file


class Mixed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.books = b = make_books(cls.tmp, {"482135": 8, "517204": 6})
        # 스캔 차례: 1 표지, 2~4 첫 책(3은 거꾸로), 5 빈 뒷면, 6·7 둘째 책, 8 첫 책 3쪽이 또, 9 두 번호가 다 잘림, 10 둘째 책 5쪽
        cls.scan = mimic(f"{cls.tmp}/mixed.pdf", [
            sheet(b, "482135", 1), sheet(b, "482135", 2), sheet(b, "482135", 5, flip=True), sheet(b, "482135", 3), sheet(b, "482135", 4, blank=True),
            sheet(b, "517204", 6), sheet(b, "517204", 4), sheet(b, "482135", 3), sheet(b, "482135", 8, cut=[1, 1]), sheet(b, "517204", 5)])
        cls.out = f"{cls.tmp}/out"
        cls.result = split(cls.scan, cls.out, b)

    def state(self, result, book):
        return {p["page"]: (p["state"], p["scan"], p["rot"]) for p in result["books"][book]}

    def truth(self, name):   # 번호를 읽지 않고 가운데 네모 줄로 어느 쪽인지, 바로 섰는지 본다
        return json.loads(run("fakebook", "truth", f"{self.out}/{name}.pdf"))

    def test_쪽마다_찾음_빠짐_겹침을_적는다(self):
        missing = ("missing", None, 0)
        self.assertEqual(self.state(self.result, "482135"), {2: ("found", 2, 0), 3: ("repeat", None, 0), 4: missing, 5: ("found", 3, 180), 6: missing, 7: missing, 8: missing})
        self.assertEqual(self.state(self.result, "517204"), {2: missing, 3: missing, 4: ("found", 7, 0), 5: ("found", 10, 0), 6: ("found", 6, 0)})

    def test_책마다_쪽_차례대로_바로_세워_담는다(self):
        self.assertEqual(self.truth("482135"), ["482135-02", "482135-05"])
        self.assertEqual(self.truth("517204"), ["517204-04", "517204-05", "517204-06"])

    def test_짐작하지_않고_사람에게_넘긴다(self):
        self.assertEqual([(r["scan"], r["why"]) for r in self.result["review"]], [(1, "번호를 못 읽음"), (4, "같은 쪽이 두 번"), (8, "같은 쪽이 두 번"), (9, "번호를 못 읽음")])
        self.assertEqual(self.result["blank"], [5])
        self.assertEqual(self.truth("review"), [None, "482135-03", "482135-03", "482135-08"])

    def test_두_구석의_번호가_다르면_넘긴다(self):
        d = tempfile.mkdtemp()
        run("fakebook", "make", "482135", "2", f"{d}/a.pdf")
        two = "\n" + page_number("482135", 2) + "   " + page_number("517204", 4)   # 목록에 있는 두 번호가 한 쪽에 함께 보이게 찍는다
        subprocess.run([f"{HERE}/stampnum", f"{d}/a.pdf", f"{d}/b.pdf"], input=two, text=True, capture_output=True, check=True)
        result = split(mimic(f"{d}/s.pdf", [dict(src=f"{d}/b.pdf", page=2)]), f"{d}/out", self.books)
        self.assertEqual([(r["why"], r["numbers"]) for r in result["review"]], [("두 구석의 번호가 다름", [page_number("482135", 2), page_number("517204", 4)])])

    def test_사람이_정해_주면_그대로_넣는다(self):
        result = split(self.scan, f"{self.tmp}/out2", self.books, ["1=drop", "8=drop", "9=482135-08"])
        self.assertEqual(self.state(result, "482135")[3], ("found", 4, 0))
        self.assertEqual(self.state(result, "482135")[8], ("found", 9, 0))
        self.assertEqual((result["review"], result["dropped"]), ([], [1, 8]))

    def test_저절로_가른_쪽이나_찍은_적_없는_쪽으로는_정할_수_없다(self):
        for t in ("2=482135-08", "9=482135-44", "9=999999-02", "9=x"):
            with self.assertRaises(SystemExit):
                split(self.scan, f"{self.tmp}/out3", self.books, [t])
        self.assertFalse(os.path.exists(f"{self.tmp}/out3"))

    def test_있는_것을_덮지_않는다(self):
        with self.assertRaisesRegex(SystemExit, "덮지"):
            split(self.scan, self.out, self.books)
        with self.assertRaisesRegex(SystemExit, "이미 쓴 번호"):
            stamp(f"{self.tmp}/482135_원본.pdf", "482135", self.books)

    def test_한_구석만_읽힌_쪽은_받되_적어_둔다(self):
        b = self.books
        result = split(mimic(f"{self.tmp}/corner.pdf", [sheet(b, "482135", 2), sheet(b, "482135", 3, cut=[1, 0]), sheet(b, "482135", 4, cut=[0, 1])]), f"{self.tmp}/out4", b)
        self.assertEqual([p["scan"] for p in result["books"]["482135"][:3]], [1, 2, 3])
        self.assertEqual(result["one_corner"], [2, 3])

    def test_통째로_없는_책을_알린다(self):
        text = io.StringIO()
        with contextlib.redirect_stdout(text):
            report(split(mimic(f"{self.tmp}/one.pdf", [sheet(self.books, "482135", 2)]), f"{self.tmp}/out5", self.books), self.books)
        self.assertIn("한 쪽도 없는 책: 517204", text.getvalue())


if __name__ == "__main__":
    unittest.main()
