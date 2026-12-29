"""여러 책이 섞인 스캔을 쪽마다 찍힌 번호로 가른다. 짐작하지 않는다: 못 읽은 쪽, 번호나 자리가 어긋난 쪽, 겹친 쪽은 사람이 정한다.

  python3 split.py 섞인.pdf 결과폴더 [books] [12=482135-08 14=482135-09/180 13=drop ...]

결과폴더(없어야 한다)에 <책 번호>.pdf(쪽 차례, 바로 세움), review.pdf(사람이 볼 쪽), blank.pdf(빈 쪽으로 본 쪽), result.json이 생긴다.
담을 쪽이 없는 PDF는 만들지 않는다. review.pdf와 blank.pdf를 보고 정한 것은 「스캔 쪽=책-쪽」으로 적어 새 결과폴더로 다시 돌린다.
스캔 쪽은 원래 스캔 파일의 쪽이다(review.pdf의 쪽이 아니다). /180은 거꾸로 놓인 종이, drop은 버릴 쪽이다."""
import collections
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

from stamp import number_list

HERE = os.path.dirname(os.path.abspath(__file__))


def tool(name, *args):
    r = subprocess.run([f"{HERE}/{name}", *args], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"{name}: {r.stdout.strip() or r.stderr.strip()}")


def issued_numbers(books):
    """→ {책: 찍은 번호}. 목록이 찍을 때 그대로가 아니면 멈춘다. 목록이 틀리면 읽은 쪽이 갈 곳을 잃는다"""
    issued = {}
    for path in sorted(glob.glob(f"{glob.escape(books)}/*.txt")):
        book = os.path.basename(path)[:-4]
        with open(path) as f:
            lines = f.read().split()
        if not re.fullmatch("[0-9]{6}", book) or not 2 <= len(lines) <= 99 or lines != number_list(book, len(lines)):
            sys.exit(f"번호 목록이 찍을 때와 달라 멈춤: {path}")
        issued[book] = lines[:-1]
    return issued or sys.exit(f"번호를 찍은 책이 없다: {books}")


def why(row):
    if row["result"] == "none":
        return "번호를 못 읽음"
    if len(row["numbers"]) > 1:
        return "두 번호가 다름"
    return "위아래의 방향이 다름" if row["turns"] else "번호가 제자리가 아님"


def place(rows, hand):
    """→ ({책-쪽: [(스캔 쪽, 돌릴 각도)]}, [(스캔 쪽, 까닭)])"""
    found, review = collections.defaultdict(list), []
    for r in rows:
        n = r["page"]
        if n in hand:
            if hand[n]:
                found[hand[n][0]].append((n, hand[n][1]))
        elif r["result"] == "found":
            found[r["numbers"][0][:9]].append((n, 180 if r["flipped"] else 0))
        elif not r["blank"]:
            review.append((n, why(r)))
    single = one_corner(rows)
    review += [(n, "같은 쪽이 두 번" + ("(한 구석만 읽힘)" if n in single else "")) for L in found.values() if len(L) > 1 for n, _ in L]
    return found, sorted(review)


def one_corner(rows):
    return [r["page"] for r in rows if r["result"] == "found" and r["corners"] == 1]


def odd_ones(rows):
    """한 구석만 읽혔는데 바로 앞과 뒤로 읽힌 쪽이 모두 다른 책인 쪽. 다른 번호로 잘못 읽었을 수 있다"""
    read = [(r["page"], r["numbers"][0][:6]) for r in rows if r["result"] == "found"]
    near = [{b for _, b in read[max(0, i - 1):i] + read[i + 1:i + 2]} for i in range(len(read))]
    single = one_corner(rows)
    return [n for (n, book), books in zip(read, near) if n in single and books and book not in books]


def check_places(result, pages):
    """스캔의 모든 쪽이 책, review, blank, dropped 가운데 꼭 한 곳에 있어야 한다"""
    places = collections.Counter([p["scan"] for L in result["books"].values() for p in L if p["scan"]]
                                 + [r["scan"] for r in result["review"]] + result["blank"] + result["dropped"])
    if places != collections.Counter(range(1, pages + 1)):
        wrong = sorted(n for n in {*places, *range(1, pages + 1)} if places[n] != 1 or not 1 <= n <= pages)
        sys.exit(f"꼭 한 곳에 있지 않은 스캔 쪽이 있어 멈춤: {wrong}")


def read_hand(hand, known):
    """["12=482135-08/180", "13=drop"] → {12: ("482135-08", 180), 13: None}"""
    fixed = {}
    for t in hand:
        m = re.fullmatch(r"([0-9]+)=(?:drop|([0-9]{6}-[0-9]{2})(/180)?)", t)
        if not m or m[2] and m[2] not in known:
            sys.exit(f"알 수 없는 말이거나 찍은 적 없는 쪽이라 멈춤: {t}")
        if int(m[1]) in fixed or m[2] and m[2] in {v[0] for v in fixed.values() if v}:
            sys.exit(f"같은 스캔 쪽이나 같은 책의 쪽을 두 번 정해 멈춤: {t}")
        fixed[int(m[1])] = (m[2], 180 if m[3] else 0) if m[2] else None
    return fixed


def split(scan, out, books="books", hand=()):
    issued = issued_numbers(books)
    if os.path.exists(out):
        sys.exit("결과 폴더가 이미 있어 멈춤. 덮지 않는다")
    fixed = read_hand(hand, {n[:9] for L in issued.values() for n in L})
    with tempfile.TemporaryDirectory() as tmp:
        with open(scan, "rb") as f:
            data = f.read()
        with open(f"{tmp}/scan.pdf", "wb") as f:   # 읽기와 나누기가 같은 사본을 연다. 그 사이에 원본이 바뀌어도 다른 쪽이 섞이지 않는다
            f.write(data)
        with open(f"{tmp}/issued.txt", "w") as f:
            f.write("\n".join(n for L in issued.values() for n in L))
        tool("readnum", f"{tmp}/scan.pdf", f"{tmp}/read.json", f"{tmp}/issued.txt")
        with open(f"{tmp}/read.json") as f:
            rows = json.load(f)

        odd = odd_ones(rows)
        if extra := set(fixed) - {n for n, _ in place(rows, {})[1]} - {r["page"] for r in rows if r["blank"]} - set(odd):
            sys.exit(f"저절로 가른 쪽이거나 없는 쪽이라 멈춤: 스캔 {sorted(extra)}쪽")
        found, review = place(rows, fixed)

        result = dict(sha256=hashlib.sha256(data).hexdigest(), books={}, review=[dict(scan=n, why=w, numbers=rows[n - 1]["numbers"]) for n, w in review],
                      blank=[r["page"] for r in rows if r["blank"] and r["page"] not in fixed], dropped=[n for n in fixed if not fixed[n]],
                      one_corner=one_corner(rows), check=[n for n in odd if n not in fixed])
        for book in sorted({k[:6] for k in found}):
            result["books"][book] = pages = []
            for number in issued[book]:
                L = found.get(number[:9], [])
                scan_page, rot = L[0] if len(L) == 1 else (None, 0)
                pages.append(dict(page=int(number[7:9]), state=("missing", "found")[len(L)] if len(L) < 2 else "repeat", scan=scan_page, rot=rot))
        check_places(result, len(rows))

        files = {book: [dict(n=p["scan"], rot=p["rot"]) for p in pages if p["scan"]] for book, pages in result["books"].items()}
        files["review"] = [dict(n=n, rot=0) for n, _ in review]
        files["blank"] = [dict(n=n, rot=0) for n in result["blank"]]
        with open(f"{tmp}/order.json", "w") as f:
            json.dump(dict(src=f"{tmp}/scan.pdf", files=[dict(file=f"{out}/{name}.pdf", pages=p) for name, p in files.items() if p]), f)
        os.makedirs(out)
        tool("splitnum", f"{tmp}/order.json")
        with open(f"{out}/result.json", "w", encoding="utf-8") as f:   # 맨 끝에 쓴다. 이 파일이 있으면 다 된 폴더다
            json.dump(result, f, ensure_ascii=False, indent=1)
    return result


def report(result, books="books"):
    placed = sum(p["scan"] is not None for pages in result["books"].values() for p in pages)
    print(f"스캔 {placed + sum(len(result[k]) for k in ('review', 'blank', 'dropped'))}쪽")
    for book, pages in result["books"].items():
        names = lambda state: ", ".join(str(p["page"]) for p in pages if p["state"] == state)
        print(f"{book}: {sum(p['state'] == 'found' for p in pages)}/{len(pages)}쪽"
              + "".join(f", {t} {names(s)}쪽" for s, t in (("missing", "빠진 쪽"), ("repeat", "겹친 쪽")) if names(s)))
    absent = sorted({os.path.basename(f)[:-4] for f in glob.glob(f"{glob.escape(books)}/*.txt")} - set(result["books"]))
    if absent:
        print("한 쪽도 없는 책:", ", ".join(absent))
    listed = lambda L: ", ".join(map(str, L))
    if result["blank"]:
        print(f"빈 쪽으로 보고 뺀 쪽 {len(result['blank'])}쪽(스캔 {listed(result['blank'])}쪽). blank.pdf를 넘겨 보고, 내용이 있으면 손으로 정한다")
    if result["check"]:
        where = {p["scan"]: f"{book}-{p['page']:02d}" for book, pages in result["books"].items() for p in pages}
        print("한 구석만 읽혔는데 앞뒤 쪽과 책이 다르다. 맞는지 본다:", ", ".join(f"스캔 {n}쪽 → {where.get(n, '겹친 쪽')}" for n in result["check"]))
    print(f"한 구석만 읽힌 쪽 {len(result['one_corner'])}쪽. 사람이 볼 쪽 {len(result['review'])}쪽")
    for i, r in enumerate(result["review"], 1):
        print(f"  review.pdf {i}쪽 = 스캔 {r['scan']}쪽: {r['why']} {' / '.join(r['numbers'])}")


if __name__ == "__main__":
    args = sys.argv[1:]
    hand = [t for t in args if re.match("[0-9]+=", t)]
    rest = [t for t in args if t not in hand]
    if len(rest) not in (2, 3):
        sys.exit(__doc__)
    where = rest[2] if len(rest) == 3 else "books"
    report(split(rest[0], rest[1], where, hand), where)
