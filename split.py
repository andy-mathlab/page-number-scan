"""여러 책이 섞인 스캔을 쪽마다 찍힌 번호로 가른다. 짐작하지 않는다: 못 읽은 쪽, 두 구석의 번호가 다른 쪽, 겹친 쪽은 사람이 정한다.

  python3 split.py 섞인.pdf 결과폴더 [books] [12=482135-08 14=482135-09/180 13=drop ...]

결과폴더에 <책 번호>.pdf(쪽 차례, 바로 세움), review.pdf(사람이 볼 쪽), result.json이 생긴다.
review.pdf를 보고 정한 것은 「스캔 쪽=책-쪽」으로 적어 새 결과폴더로 다시 돌린다. /180은 거꾸로 놓인 종이, drop은 버릴 쪽이다."""
import collections
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
WHY = {"none": "번호를 못 읽음", "conflict": "두 구석의 번호가 다름"}


def tool(name, *args):
    r = subprocess.run([f"{HERE}/{name}", *args], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"{name}: {r.stdout.strip() or r.stderr.strip()}")


def place(rows, hand):
    """→ ({책-쪽: [(스캔 쪽, 돌릴 각도)]}, [(스캔 쪽, 까닭)])"""
    found, review = collections.defaultdict(list), []
    for r in rows:
        n, rot = r["page"], 180 if r["flipped"] else 0
        if n in hand:
            if hand[n]:
                found[hand[n][0]].append((n, hand[n][1]))
        elif r["result"] == "found":
            found[r["numbers"][0][:9]].append((n, rot))
        elif not r["blank"]:
            review.append((n, WHY[r["result"]]))
    review += [(n, "같은 쪽이 두 번") for L in found.values() if len(L) > 1 for n, _ in L]
    return found, sorted(review)


def split(scan, out, books="books", hand=()):
    issued = {}
    for path in sorted(glob.glob(f"{glob.escape(books)}/*.txt")):
        with open(path) as f:
            issued[os.path.basename(path)[:-4]] = f.read().split()
    if not issued:
        sys.exit(f"번호를 찍은 책이 없다: {books}")
    if os.path.exists(out):
        sys.exit("결과 폴더가 이미 있어 멈춤. 덮지 않는다")
    with tempfile.TemporaryDirectory() as tmp:
        with open(f"{tmp}/issued.txt", "w") as f:
            f.write("\n".join(n for L in issued.values() for n in L))
        tool("readnum", scan, f"{tmp}/read.json", f"{tmp}/issued.txt")
        with open(f"{tmp}/read.json") as f:
            rows = json.load(f)

        known, fixed = {n[:9] for L in issued.values() for n in L}, {}
        for t in hand:
            m = re.fullmatch(r"([0-9]+)=(?:drop|([0-9]{6}-[0-9]{2})(/180)?)", t)
            if not m or m[2] and m[2] not in known:
                sys.exit(f"알 수 없는 말이거나 찍은 적 없는 쪽이라 멈춤: {t}")
            fixed[int(m[1])] = (m[2], 180 if m[3] else 0) if m[2] else None
        if extra := set(fixed) - {n for n, _ in place(rows, {})[1]}:
            sys.exit(f"사람이 볼 쪽이 아니라 멈춤: 스캔 {sorted(extra)}쪽")
        found, review = place(rows, fixed)

        result = dict(books={}, review=[dict(scan=n, why=w, numbers=rows[n - 1]["numbers"]) for n, w in review],
                      blank=[r["page"] for r in rows if r["blank"] and r["page"] not in fixed], dropped=[n for n in fixed if not fixed[n]],
                      one_corner=[r["page"] for r in rows if r["result"] == "found" and r["corners"] == 1])
        for book in sorted({k[:6] for k in found}):
            result["books"][book] = pages = []
            for number in issued[book]:
                L = found.get(number[:9], [])
                scan_page, rot = L[0] if len(L) == 1 else (None, 0)
                pages.append(dict(page=int(number[7:9]), state=("missing", "found")[len(L)] if len(L) < 2 else "repeat", scan=scan_page, rot=rot))
        os.makedirs(out)
        with open(f"{out}/result.json", "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=1)
        files = {book: [dict(n=p["scan"], rot=p["rot"]) for p in pages if p["scan"]] for book, pages in result["books"].items()}
        files["review"] = [dict(n=n, rot=0) for n, _ in review]
        with open(f"{tmp}/order.json", "w") as f:
            json.dump(dict(src=os.path.abspath(scan), files=[dict(file=f"{out}/{name}.pdf", pages=p) for name, p in files.items() if p]), f)
        tool("splitnum", f"{tmp}/order.json")
    return result


def report(result, books="books"):
    for book, pages in result["books"].items():
        names = lambda state: ", ".join(str(p["page"]) for p in pages if p["state"] == state)
        print(f"{book}: {sum(p['state'] == 'found' for p in pages)}/{len(pages)}쪽"
              + "".join(f", {t} {names(s)}쪽" for s, t in (("missing", "빠진 쪽"), ("repeat", "겹친 쪽")) if names(s)))
    absent = sorted({os.path.basename(f)[:-4] for f in glob.glob(f"{glob.escape(books)}/*.txt")} - set(result["books"]))
    if absent:
        print("한 쪽도 없는 책:", ", ".join(absent))
    print(f"빈 쪽 {len(result['blank'])}쪽은 뺐다. 한 구석만 읽힌 쪽 {len(result['one_corner'])}쪽. 사람이 볼 쪽 {len(result['review'])}쪽")
    for i, r in enumerate(result["review"], 1):
        print(f"  review.pdf {i}쪽 = 스캔 {r['scan']}쪽: {r['why']} {' / '.join(r['numbers'])}")


if __name__ == "__main__":
    args = sys.argv[1:]
    hand = [t for t in args if "=" in t]
    rest = [t for t in args if "=" not in t]
    if len(rest) not in (2, 3):
        sys.exit(__doc__)
    where = rest[2] if len(rest) == 3 else "books"
    report(split(rest[0], rest[1], where, hand), where)
