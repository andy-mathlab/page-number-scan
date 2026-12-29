"""가짜 책 세 권을 조건마다 망가뜨려 섞고, 가른 결과를 센다(흉내이지 실제 스캔이 아니다). 30분쯤 걸린다.

  python3 conditions.py 빈폴더 [되풀이 수, 기본 2]

맞게     그 쪽이 제 책, 제 자리에 제 방향으로 들어감
사람에게  review로 넘김
뺌       빈 뒷면을 빈 쪽으로 봄
잘못     다른 자리에 들어감, 들어가면 안 되는 쪽이 책에 들어감, 내용이 있는 쪽이 빈 쪽으로 빠짐(「빠진 쪽」으로 알렸어도), 어디에도 없음

기울거나 밀리거나 옅거나 얼룩진 종이가 아니면, 갈라 담은 PDF를 번호가 아닌 다른 방법(쪽 가운데의 네모 줄)으로도 읽어 견준다."""
import json
import os
import random
import sys

from number import page_number
from split import split
from test_split import make_books, mimic, put, run, sheet

if len(sys.argv) < 2:
    sys.exit(__doc__)
OUT, TIMES = os.path.abspath(sys.argv[1]), int((sys.argv + ["2"])[2])
os.makedirs(OUT, exist_ok=True)
PAGES = {"482135": 12, "482153": 12, "517204": 16}   # 앞의 두 번호는 일부러 비슷하게
BOOKS = make_books(OUT, PAGES)
os.makedirs(f"{OUT}/strange")
STRANGE = make_books(f"{OUT}/strange", {"639072": 12})   # 번호 목록에 없는 책


def body():
    return [sheet(BOOKS, b, n) for b in PAGES for n in range(2, PAGES[b] + 1)]


def covers():
    return [sheet(BOOKS, b, 1) for b in PAGES]


def strange(last):
    return [sheet(STRANGE, "639072", n) for n in range(2, last + 1)]


def each(how):
    return lambda r: [s | how(r) for s in body()]


def each_with(how):
    return lambda r: [s | how(r, s) for s in body()]


def other(s):   # 목록에 있는 다른 책의 번호. 짝홀이 같아 찍히는 구석도 같다
    return page_number("482135" if "517204" in s["src"] else "517204", 6 + s["page"] % 2)


def side(s):
    return 162 if s["page"] % 2 else 18


def pencil(r, text):
    return put(text, r.uniform(30, 120), r.uniform(50, 240), size=r.uniform(10, 14), gray=r.uniform(.5, .8))


def two_numbers(r, s):
    k = r.randrange(2)
    return dict(ask=True, erase=[1 - k, k], put=[put(other(s), side(s), (8, 289)[k])])


def shuffled(r, sheets):
    r.shuffle(sheets)
    return sheets


def everything(r):
    sheets = r.sample(body(), 30) + covers() + strange(5) + [s | dict(blank=True) for s in r.sample(body(), 4)]
    return shuffled(r, [s | dict(flip=r.random() < .4, tilt=r.uniform(-4, 4), blur=r.uniform(0, 1.5), dark=r.uniform(0, .3), dpi=r.choice([150, 200]),
                                 stain=s["num"] != "" and r.random() < .3, scribble=[int(s["num"] != "" and r.random() < .15) for _ in range(2)]) for s in sheets])


CONDITIONS = {
    "그대로": lambda r: body(),
    "순서 섞임": lambda r: shuffled(r, body()),
    "거꾸로": each(lambda r: dict(flip=True)),
    "빠진 쪽": lambda r: r.sample(body(), len(body()) - 9),
    "같은 쪽 두 번": lambda r: shuffled(r, body() + r.sample(body(), 6)),
    "빈 뒷면": lambda r: shuffled(r, body() + [s | dict(blank=True) for s in r.sample(body(), 9)]),
    "번호 없는 표지": lambda r: shuffled(r, body() + covers()),
    "목록에 없는 책": lambda r: shuffled(r, body() + strange(12)),
    "기울기 4도까지": each(lambda r: dict(tilt=r.uniform(-4, 4))),
    "위아래로 4~12mm 밀리고 기움": each(lambda r: dict(dy=r.choice([-1, 1]) * r.uniform(4, 12), tilt=r.uniform(-4, 4))),
    "흐림": each(lambda r: dict(blur=r.uniform(1.2, 4))),
    "어두움": each(lambda r: dict(dark=r.uniform(.3, .6))),
    "옅음": each(lambda r: dict(pale=r.uniform(.3, .6))),
    "얼룩": each(lambda r: dict(stain=True)),
    "100dpi": each(lambda r: dict(dpi=100)),
    "75dpi": each(lambda r: dict(dpi=75)),
    "한 구석에 낙서": each(lambda r: dict(scribble=r.choice([[1, 0], [0, 1]]))),
    "두 구석에 낙서": each(lambda r: dict(scribble=[1, 1])),
    "두 구석이 잘림": each(lambda r: dict(cut=[1, 1])),
    "두 구석이 반쪽만 남음": each(lambda r: dict(half=[1, 1])),
    "여러 가지 함께": everything,
}
MORE = {   # ask=True: 어느 책에도 들어가면 안 되고 사람에게 가야 하는 쪽
    "번호만 있고 내용이 없음": each_with(lambda r, s: dict(bare=True, tilt=r.uniform(-4, 4), put=[put(s["num"], side(s), y) for y in (8, 289)])),
    "번호가 잘리고 연필로 조금만 씀": each_with(lambda r, s: dict(ask=True, bare=True, put=[pencil(r, r.choice(["3", "x = 3", "15 cm", "2/5"])) for _ in range(r.randint(1, 3))])),
    "비침이 심한 빈 뒷면": each_with(lambda r, s: dict(blank=True, through=r.uniform(.1, .5), flip=r.random() < .5)),
    "비치는 뒷면에 연필로 조금만 씀": each_with(lambda r, s: dict(ask=True, blank=True, through=r.uniform(.02, .3), put=[pencil(r, "x = 3")])),
    "번호가 지워지고 본문에 다른 책의 번호": each_with(lambda r, s: dict(ask=True, erase=[1, 1], flip=r.random() < .3, put=[put(other(s), r.uniform(75, 100), r.choice([r.uniform(6, 26), r.uniform(271, 291)]))])),
    "위와 아래의 번호가 다름": each_with(two_numbers),
    "위와 아래의 번호가 다르고 하나는 거꾸로": each_with(lambda r, s: dict(ask=True, erase=[0, 1], put=[put(other(s), 180 - side(s), 289, turn=True)])),
}


def count(sheets, result):
    placed = {p["scan"]: (b, p["page"], p["rot"]) for b, pages in result["books"].items() for p in pages if p["scan"]}
    review, missing = {r["scan"] for r in result["review"]}, {(b, p["page"]) for b, pages in result["books"].items() for p in pages if p["state"] == "missing"}
    right = asked = left_out = 0
    wrong, present = [], set()
    for i, s in enumerate(sheets, 1):
        me, blank = (os.path.basename(s["src"])[:-4], s["page"]), s.get("blank") and not s.get("put")
        if i in placed:
            present.add(me)
            if me[0] in PAGES and me[1] > 1 and not blank and not s.get("ask") and placed[i] == (*me, 180 if s.get("flip") else 0):
                right += 1
            else:
                wrong.append((i, me, placed[i]))
        elif i in review:
            present.add(me)
            asked += 1
        elif blank and i in result["blank"]:
            left_out += 1
        else:
            wrong.append((i, me, "빈 쪽으로 빠짐" if i in result["blank"] else "어디에도 없음"))
    wrong += [(b, n, "없는 쪽인데 알리지 않음") for b in result["books"] for n in range(2, PAGES[b] + 1) if (b, n) not in present | missing]
    return [len(sheets), right, asked, left_out, len(wrong)], wrong


def look(sheets, result, out):
    """담은 PDF의 쪽을 네모 줄로 읽어 견준다 → (견준 쪽 수, 다른 쪽)"""
    seen, wrong = 0, []
    for book, pages in result["books"].items():
        inside = [p for p in pages if p["scan"]]
        truth = json.loads(run("fakebook", "truth", f"{out}/{book}.pdf")) if inside else []
        if len(truth) != len(inside):
            wrong.append((book, "쪽 수가 다름"))
        for p, t in zip(inside, truth):
            if not any(sheets[p["scan"] - 1].get(k) for k in ("tilt", "dy", "pale", "stain", "bare")):
                seen += 1
                if t != f"{book}-{p['page']:02d}":
                    wrong.append((p["scan"], book, p["page"], "담은 쪽이 다름"))
    return seen, wrong


looked, single, marked, single_wrong, all_wrong = 0, 0, 0, 0, 0
print("| 조건 | 스캔 쪽 | 맞게 | 사람에게 | 뺌 | 잘못 |\n|---|---|---|---|---|---|")
for start, conditions in ((0, CONDITIONS), (len(CONDITIONS), MORE)):
    total = [0] * 5
    for k, (name, make) in enumerate(conditions.items(), start):
        row, bad = [0] * 5, []
        for t in range(TIMES):
            r, out = random.Random(k * 100 + t), f"{OUT}/out_{k:02d}_{t}"
            sheets = [s | dict(seed=k * 10000 + t * 1000 + i) for i, s in enumerate(make(r))]
            result = split(mimic(f"{OUT}/{k:02d}_{t}.pdf", sheets), out, BOOKS)
            numbers, wrong = count(sheets, result)
            seen, different = look(sheets, result, out)
            row, bad = [a + b for a, b in zip(row, numbers)], bad + wrong + different
            looked, single, marked = looked + seen, single + len(result["one_corner"]), marked + len(result["check"])
            single_wrong += sum(w[0] in result["one_corner"] for w in wrong)
        row[4] = len(bad)
        total = [a + b for a, b in zip(total, row)]
        print(f"| {name} |", " | ".join(map(str, row)), "|", flush=True)
        if bad:
            print("잘못:", bad, flush=True)
    all_wrong += total[4]
    print("| **모두** |", " | ".join(map(str, total)), "|")
print(f"담은 PDF를 네모 줄로도 견준 쪽 {looked}. 한 구석만 읽힌 쪽 {single}, 그 가운데 앞뒤와 책이 달라 표시한 쪽 {marked}, 잘못 들어간 쪽 {single_wrong}")
sys.exit(all_wrong > 0)
