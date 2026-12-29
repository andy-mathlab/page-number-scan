"""가짜 책 세 권을 조건마다 망가뜨려 섞고, 가른 결과를 센다(흉내이지 실제 스캔이 아니다). 몇 분 걸린다.

  python3 conditions.py 빈폴더 [되풀이 수, 기본 2]

맞게     그 쪽이 제 책, 제 자리에 제 방향으로 들어감
사람에게  「사람이 볼 쪽」이나 「빠진 쪽」으로 알림
뺌       빈 뒷면을 뺌
잘못     다른 자리에 들어감, 들어가면 안 되는 쪽이 책에 들어감, 아무 말 없이 사라짐"""
import os
import random
import sys

from split import split
from test_split import make_books, mimic, sheet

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


def count(sheets, result):
    placed = {p["scan"]: (b, p["page"], p["rot"]) for b, pages in result["books"].items() for p in pages if p["scan"]}
    review, missing = {r["scan"] for r in result["review"]}, {(b, p["page"]) for b, pages in result["books"].items() for p in pages if p["state"] == "missing"}
    right = asked = left_out = 0
    wrong, present = [], set()
    for i, s in enumerate(sheets, 1):
        book = os.path.basename(s["src"])[:-4]
        me, real = (book, s["page"]), book in PAGES and s["page"] > 1 and not s.get("blank")
        present.add(me)
        if i in placed:
            if real and placed[i] == (*me, 180 if s.get("flip") else 0):
                right += 1
            else:
                wrong.append((i, me, placed[i]))
        elif i in review or real and me in missing:
            asked += 1
        elif s.get("blank"):
            left_out += 1
        else:
            wrong.append((i, me, "말없이 사라짐"))
    wrong += [(b, n, "없는 쪽인데 알리지 않음") for b in result["books"] for n in range(2, PAGES[b] + 1) if (b, n) not in present | missing]
    return [len(sheets), right, asked, left_out, len(wrong)], wrong


total = [0] * 5
print("| 조건 | 스캔 쪽 | 맞게 | 사람에게 | 뺌 | 잘못 |\n|---|---|---|---|---|---|")
for k, (name, make) in enumerate(CONDITIONS.items()):
    row, bad = [0] * 5, []
    for t in range(TIMES):
        r = random.Random(k * 100 + t)
        sheets = [s | dict(seed=k * 10000 + t * 1000 + i) for i, s in enumerate(make(r))]
        numbers, wrong = count(sheets, split(mimic(f"{OUT}/{k:02d}_{t}.pdf", sheets), f"{OUT}/out_{k:02d}_{t}", BOOKS))
        row, bad = [a + b for a, b in zip(row, numbers)], bad + wrong
    total = [a + b for a, b in zip(total, row)]
    print(f"| {name} |", " | ".join(map(str, row)), "|", flush=True)
    if bad:
        print("잘못:", bad, flush=True)
print("| **모두** |", " | ".join(map(str, total)), "|")
sys.exit(total[4] > 0)
