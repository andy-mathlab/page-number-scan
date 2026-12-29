"""가짜 책 두 권을 만들어 찍고, 스캔한 것처럼 망가뜨려 섞은 뒤 가른다.  make test"""
import contextlib
import copy
import hashlib
import io
import json
import os
import resource
import shutil
import signal
import subprocess
import tempfile
import unittest

from number import page_number
from split import check_places, report, split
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


def put(text, x, y, **how):
    """종이에 더 얹을 글. 글의 왼쪽 가운데가 왼쪽에서 x, 위에서 y(mm)"""
    return dict(text=text, x=x, y=y, **how)


def mimic(file, sheets, *password):
    with open(file + ".json", "w") as f:
        json.dump(sheets, f)
    run("mimic", file + ".json", file, *password)
    return file


def full_disk():
    """디스크가 찬 것과 똑같이 20KB를 넘는 쓰기가 오류를 낸다. 1MB짜리 진짜 디스크에서도 같은 것을 보았다"""
    signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE, (20000, resource.getrlimit(resource.RLIMIT_FSIZE)[1]))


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

    def once(self, name, sheets, hand=(), books=None):
        """새로 흉내 낸 스캔 하나를 가른다"""
        return split(mimic(f"{self.tmp}/{name}.pdf", sheets), f"{self.tmp}/{name}", books or self.books, hand)

    def reasons(self, result):
        return [(r["scan"], r["why"]) for r in result["review"]]

    def test_위아래_번호나_방향이_다르면_넘긴다(self):
        mine, other = page_number("482135", 4), page_number("517204", 4)
        result = self.once("corners", [
            sheet(self.books, "482135", 4, erase=[0, 1], put=[put(other, 18, 289)]),
            sheet(self.books, "482135", 4, erase=[0, 1], put=[put(other, 160, 289, turn=True)]),
            sheet(self.books, "482135", 4, erase=[0, 1], put=[put(mine, 160, 289, turn=True)])])
        self.assertEqual(self.reasons(result), [(1, "두 번호가 다름"), (2, "두 번호가 다름"), (3, "위아래의 방향이 다름")])
        self.assertEqual((result["books"], result["review"][0]["numbers"]), ({}, [mine, other]))

    def test_구석이_아닌_곳의_번호는_받지_않는다(self):
        other = page_number("517204", 4)
        result = self.once("stray", [
            sheet(self.books, "482135", 4, erase=[1, 1], put=[put(other, 90, 22)]),
            sheet(self.books, "482135", 6, erase=[1, 1], put=[put(other, 160, 8)]),
            sheet(self.books, "482135", 5, put=[put(other, 90, 22)])])
        self.assertEqual(self.reasons(result), [(1, "번호가 제자리가 아님"), (2, "번호가 제자리가 아님"), (3, "두 번호가 다름")])
        self.assertEqual(result["books"], {})

    def test_딴_자리에_같은_번호가_또_있어도_쪽을_뒤집지_않는다(self):
        result = self.once("again", [sheet(self.books, "482135", 4, put=[put(page_number("482135", 4), 160, 8)])])
        self.assertEqual(self.state(result, "482135")[4], ("found", 1, 0))

    def test_내용이_거의_없는_쪽이_말없이_빠지지_않는다(self):
        pencil = dict(size=12, gray=.6)
        result = self.once("nearly_blank", [
            sheet(self.books, "482135", 3, bare=True, put=[put(page_number("482135", 3), 162, 8)]),
            sheet(self.books, "482135", 4, bare=True, put=[put("3", 40, 100, **pencil)]),
            sheet(self.books, "482135", 5, bare=True, put=[put("x = 3", 40, 100, **pencil)]),
            sheet(self.books, "482135", 6, blank=True)])
        self.assertEqual(self.state(result, "482135")[3], ("found", 1, 0))
        self.assertEqual((self.reasons(result), result["blank"]), ([(2, "번호를 못 읽음"), (3, "번호를 못 읽음")], [4]))

    def test_뒷면에_비친_번호를_이_쪽의_번호로_받지_않는다(self):
        result = self.once("through", [sheet(self.books, "482135", n, blank=True, through=t) for n, t in ((4, .15), (5, .3), (4, .6), (5, .6), (5, .9))])
        self.assertEqual(result["books"], {})

    def test_빈_쪽으로_본_것도_모아_두고_손으로_되돌린다(self):
        self.assertEqual(self.truth("blank"), [None])
        result = split(self.scan, f"{self.tmp}/out6", self.books, ["5=482135-04/180", "8=drop"])
        self.assertEqual((self.state(result, "482135")[4], result["blank"]), (("found", 5, 180), []))

    def test_모두_빈_쪽이거나_모두_사람이_볼_쪽이어도_끝난다(self):
        blank = self.once("all_blank", [sheet(self.books, "482135", n, blank=True) for n in (2, 3)])
        self.assertEqual((blank["books"], blank["review"], blank["blank"]), ({}, [], [1, 2]))
        self.assertEqual(sorted(os.listdir(f"{self.tmp}/all_blank")), ["blank.pdf", "result.json"])
        review = self.once("all_review", [sheet(self.books, "482135", n, cut=[1, 1]) for n in (2, 3)])
        self.assertEqual((review["books"], len(review["review"]), review["blank"]), ({}, 2, []))
        self.assertEqual(sorted(os.listdir(f"{self.tmp}/all_review")), ["result.json", "review.pdf"])

    def test_손으로_180을_적으면_바로_세워_담고_이미_있는_쪽이면_사람에게_넘긴다(self):
        b, lost = self.books, dict(cut=[1, 1])
        self.once("by_hand", [sheet(b, "482135", 4, flip=True, **lost), sheet(b, "482135", 5), sheet(b, "482135", 6, **lost)])
        result = split(f"{self.tmp}/by_hand.pdf", f"{self.tmp}/by_hand2", b, ["1=482135-04/180", "3=482135-05"])
        self.assertEqual(json.loads(run("fakebook", "truth", f"{self.tmp}/by_hand2/482135.pdf")), ["482135-04"])   # 거꾸로면 읽히지 않는다
        self.assertEqual(self.reasons(result), [(2, "같은 쪽이 두 번"), (3, "같은 쪽이 두 번")])

    def test_손으로_정한_것이_겹치면_멈춘다(self):
        for hand in (["9=482135-08", "09=drop"], ["1=482135-08", "9=482135-08"]):
            with self.assertRaisesRegex(SystemExit, "두 번"):
                split(self.scan, f"{self.tmp}/out7", self.books, hand)

    def test_번호_목록이_손상됐으면_멈춘다(self):
        damage = {
            "번호가 남의 목록에": lambda mine, other: (mine[:2] + mine[3:], other[:-1] + [mine[2], "end"]),
            "뒤가 잘림": lambda mine, other: (mine[:3], other),
            "차례가 바뀜": lambda mine, other: (mine[1::-1] + mine[2:], other),
            "비었음": lambda mine, other: ([], other),
            "검사 숫자가 틀림": lambda mine, other: ([mine[0][:-1] + str((int(mine[0][-1]) + 1) % 10)] + mine[1:], other)}
        for k, (name, change) in enumerate(damage.items()):
            books = shutil.copytree(self.books, f"{self.tmp}/damaged{k}")
            paths = [f"{books}/{b}.txt" for b in ("482135", "517204")]
            lists = []
            for path in paths:
                with open(path) as f:
                    lists.append(f.read().split())
            for path, L in zip(paths, change(*lists)):
                with open(path, "w") as f:
                    f.write("\n".join(L))
            with self.subTest(name), self.assertRaisesRegex(SystemExit, "482135.txt"):
                split(self.scan, f"{self.tmp}/out8", books)

    def test_모든_스캔_쪽이_꼭_한_곳에_있어야_한다(self):
        check_places(self.result, 10)
        for spoil in (lambda r: r["blank"].clear(), lambda r: r["dropped"].append(2)):
            result = copy.deepcopy(self.result)
            spoil(result)
            with self.assertRaisesRegex(SystemExit, "한 곳에"):
                check_places(result, 10)

    def test_읽은_스캔의_지문을_남긴다(self):
        with open(self.scan, "rb") as f:
            self.assertEqual(self.result["sha256"], hashlib.sha256(f.read()).hexdigest())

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

    def test_한_구석만_읽힌_쪽이_앞뒤와_책이_다르거나_겹치면_표시한다(self):
        b = self.books   # 3은 앞뒤가 모두 다른 책, 5는 앞이 같은 책, 6·7은 같은 쪽
        result = self.once("alone", [
            sheet(b, "482135", 2), sheet(b, "482135", 3), sheet(b, "517204", 4, cut=[1, 0]), sheet(b, "482135", 5),
            sheet(b, "482135", 6, cut=[0, 1]), sheet(b, "517204", 5), sheet(b, "517204", 5, cut=[1, 0])])
        self.assertEqual((result["one_corner"], result["check"]), ([3, 5, 7], [3]))
        self.assertEqual(self.reasons(result), [(6, "같은 쪽이 두 번"), (7, "같은 쪽이 두 번(한 구석만 읽힘)")])
        fixed = split(f"{self.tmp}/alone.pdf", f"{self.tmp}/alone2", b, ["3=482135-04", "7=drop"])   # 표시한 쪽은 손으로 바꿀 수 있다
        self.assertEqual((self.state(fixed, "482135")[4], self.state(fixed, "517204")[4][0]), (("found", 3, 0), "missing"))

    def test_경로에_같음표가_있어도_손_지정으로_보지_않는다(self):
        scan = shutil.copy(self.scan, f"{self.tmp}/a=b.pdf")
        subprocess.run(["python3", "-B", f"{HERE}/split.py", scan, f"{self.tmp}/c=d", self.books, "9=482135-08"], check=True, capture_output=True)
        self.assertTrue(os.path.exists(f"{self.tmp}/c=d/result.json"))

    def test_통째로_없는_책을_알린다(self):
        text = io.StringIO()
        with contextlib.redirect_stdout(text):
            report(split(mimic(f"{self.tmp}/one.pdf", [sheet(self.books, "482135", 2)]), f"{self.tmp}/out5", self.books), self.books)
        self.assertIn("한 쪽도 없는 책: 517204", text.getvalue())

    def test_첫_줄에_스캔이_모두_몇_쪽인지_말한다(self):
        text = io.StringIO()
        with contextlib.redirect_stdout(text):
            report(self.result, self.books)
        self.assertEqual(text.getvalue().split("\n")[0], "스캔 10쪽")

    def test_디스크가_차서_못_쓰면_멈추고_쓰다_만_PDF를_남기지_않는다(self):
        """PDFKit과 CGContext는 쓰다 말아도 성공이라고 한다. 그대로 두면 쪽이 하얗게 빈 책이 된다"""
        with open(f"{self.tmp}/full.json", "w") as f:
            json.dump(dict(src=self.scan, files=[dict(file=f"{self.tmp}/full_split.pdf", pages=[dict(n=2, rot=0)])]), f)
        numbers = "".join(page_number("482135", n) + "\n" for n in range(1, 100))
        for tool, args, out in (("splitnum", [f"{self.tmp}/full.json"], "full_split.pdf"), ("stampnum", [f"{self.tmp}/482135_원본.pdf", f"{self.tmp}/full_stamp.pdf"], "full_stamp.pdf")):
            with self.subTest(tool):
                r = subprocess.run([f"{HERE}/{tool}", *args], input=numbers, capture_output=True, text=True, preexec_fn=full_disk)
                self.assertEqual((r.returncode, r.stdout.strip()), (2, "못 썼다"))
                self.assertFalse(os.path.exists(f"{self.tmp}/{out}"))

    def test_암호로_잠긴_PDF는_까닭을_말하고_멈춘다(self):
        """잠긴 PDF도 열리기는 하고 쪽이 하얗게 보여, 모두 빈 쪽으로 끝났다"""
        locked = mimic(f"{self.tmp}/locked.pdf", [sheet(self.books, "482135", n) for n in (2, 3)], "1234")
        with self.assertRaisesRegex(SystemExit, "암호"):
            split(locked, f"{self.tmp}/locked", self.books)
        with self.assertRaisesRegex(SystemExit, "암호"):
            stamp(locked, "600000", f"{self.tmp}/locked_books")
        self.assertFalse(os.path.exists(f"{self.tmp}/locked") or os.path.exists(f"{self.tmp}/locked_books/600000.pdf"))


if __name__ == "__main__":
    unittest.main()
