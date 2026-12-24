"""Score the codes viewers sent back (rules: notes/HUMAN_CHECK.md).

    .venv/bin/python results/human_check/score_codes.py codes.txt

One code per line. Blank lines and lines starting with # are skipped. A viewer
who stopped early has no code; write "unfinished N" on a line to record it.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ABC = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
PROPS = ["permanence", "solidity", "support"]


def checksum(text):
    h = 7
    for ch in text:
        h = (h * 37 + ABC.index(ch)) % 1021
    return ABC[h // 32] + ABC[h % 32]


def decode(line):
    """Return (viewer, [20 bools: True = "could happen"]) or raise ValueError."""
    s = re.sub(r"\s", "", line).upper().replace("O", "0")
    s = s.replace("I", "1").replace("L", "1")
    m = re.fullmatch(rf"([1-5])-([{ABC}]{{4}})-([{ABC}]{{2}})", s)
    if not m:
        raise ValueError("not a complete code")
    viewer, body, check = m.groups()
    if checksum(viewer + body) != check:
        raise ValueError("checksum does not match (mistyped or cut off)")
    bits = "".join(f"{ABC.index(c):05b}" for c in body)
    return viewer, [b == "1" for b in bits]


def share(pairs):
    n, k = len(pairs), sum(pairs)
    return f"{k}/{n}" + (f" ({100 * k / n:.0f}%)" if n else "")


def report(sets, key):
    rows = [(key["clips"][name], said == key["clips"][name]["is_possible"])
            for viewer, picks in sets
            for name, said in zip(key["viewers"][viewer], picks)]
    print(f"Viewers with a finished set: {len(sets)}")
    print(f"Correct, all answers:        {share([ok for _, ok in rows])}")
    for p in PROPS:
        print(f"  {p:<26} {share([ok for c, ok in rows if c['property'] == p])}")
    print(f"  {'clips with a cut':<26} {share([ok for c, ok in rows if c['version'] == 'cut'])}")
    print(f"  {'clips without a cut':<26} {share([ok for c, ok in rows if c['version'] != 'cut'])}")


def main(path):
    key = json.loads((HERE / "key.json").read_text())
    sets, unfinished = [], []
    for i, line in enumerate(Path(path).read_text(encoding="utf-8-sig").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.fullmatch(r"unfinished\s+([1-5])", line, re.I)
        if m:
            unfinished.append(m.group(1))
            continue
        try:
            item = decode(line)
        except ValueError as e:
            print(f"INVALID line {i}: {line!r}: {e}. Not counted.")
            continue
        if item in sets:
            print(f"REPEAT line {i}: same code as an earlier line, counted once.")
            continue
        sets.append(item)

    for v in unfinished:
        print(f"UNFINISHED: viewer {v}. Left out of the shares.")
    numbers = [v for v, _ in sets]
    dup = sorted({v for v in numbers if numbers.count(v) > 1})
    for v in dup:
        print(f"DUPLICATE VIEWER NUMBER {v}: {numbers.count(v)} different codes. "
              "Ask who sent them before reporting.")
    missing = [v for v in "12345" if v not in numbers and v not in unfinished]
    if missing:
        print("No code for viewer number(s):", ", ".join(missing),
              "(not used, or unfinished)")
    print()
    if dup:
        print("== Every valid code, duplicated numbers included ==")
    report(sets, key)
    if dup:
        print("\n== Without the duplicated numbers ==")
        report([s for s in sets if s[0] not in dup], key)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
