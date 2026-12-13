#!/usr/bin/env python3
"""Extract Civil Code limitation periods that are already numbers.

The kernel is two spans that are not converted into each other: a year and
a month. A line is read only when it names позовна давність. ``тривалістю у
N`` and ``позовна давність в/у N`` are that length, so the record is N.
``а щодо ... N`` later on the same line is a second length of the same kind.
Набувальна давність is a different institution. A month is not turned into
days, and a year is not turned into months.

Text after ``## ПРИКІНЦЕВІ ТА ПЕРЕХІДНІ ПОЛОЖЕННЯ`` is not attributed to the
last article.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CORPUS = ROOT.parent / "source-of-truth"
DEFAULT_SKELETON = ROOT.parent / "skeleton"

CORPUS_COMMIT = "736055ecb1cecf8a1a739a04ae59545ebcbd44fd"
SKELETON_COMMIT = "5e4ee771264b0e8c4acf450f485b7f266fd13a65"
SOURCE_SHA256 = "184b845653f32d17671e1b3c05a9bb6b317c15af107d60e65493cc0f3cc5e195"
NREG = "435-15"
EDITION_DATE = "2026-08-05"
EXPECTED_ARTICLES = 1329
FINAL_LINE = 19997
KERNEL_SPANS = {"year", "month"}

HEADING_RE = re.compile(r"^###### Стаття\s+(\d+(?:\s*-\s*\d+)*)\.?\s*(.*)$")
SECTION_RE = re.compile(r"^#{1,5}\s+\S")
PART_RE = re.compile(r"^(\d+)\\\.(?:\s|$)")
LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")

UNITS = {
    "одного": 1, "однієї": 1, "один": 1, "одна": 1, "одне": 1, "одну": 1,
    "двох": 2, "два": 2, "дві": 2,
    "трьох": 3, "три": 3,
    "чотирьох": 4, "чотири": 4,
    "п'яти": 5, "п'ять": 5,
    "шести": 6, "шість": 6,
    "семи": 7, "сім": 7,
    "восьми": 8, "вісім": 8,
    "дев'яти": 9, "дев'ять": 9,
}
TEENS = {
    "одинадцяти": 11, "одинадцять": 11,
    "дванадцяти": 12, "дванадцять": 12,
    "тринадцяти": 13, "тринадцять": 13,
    "чотирнадцяти": 14, "чотирнадцять": 14,
    "п'ятнадцяти": 15, "п'ятнадцять": 15,
    "шістнадцяти": 16, "шістнадцять": 16,
    "сімнадцяти": 17, "сімнадцять": 17,
    "вісімнадцяти": 18, "вісімнадцять": 18,
    "дев'ятнадцяти": 19, "дев'ятнадцять": 19,
}
TENS = {
    "десяти": 10, "десять": 10,
    "двадцяти": 20, "двадцять": 20,
    "тридцяти": 30, "тридцять": 30,
    "сорока": 40, "сорок": 40,
    "п'ятдесяти": 50, "п'ятидесяти": 50, "п'ятдесят": 50,
    "шістдесяти": 60, "шістдесят": 60,
    "сімдесяти": 70, "сімдесят": 70,
    "вісімдесяти": 80, "вісімдесят": 80,
    "дев'яноста": 90, "дев'яносто": 90,
}
HUNDREDS = {
    "ста": 100, "сто": 100,
    "двохсот": 200, "двісті": 200,
    "трьохсот": 300, "триста": 300,
    "чотирьохсот": 400, "чотириста": 400,
    "п'ятисот": 500, "п'ятсот": 500,
    "шестисот": 600, "шістсот": 600,
    "семисот": 700, "сімсот": 700,
    "восьмисот": 800, "вісімсот": 800,
    "дев'ятисот": 900, "дев'ятсот": 900,
}
THOUSANDS = {"тисячі", "тисяч", "тисяча", "тисячу"}
MILLIONS = {"мільйон", "мільйона", "мільйону", "мільйони", "мільйонів", "мільйоном"}
MONTH_WORDS = {"місяць", "місяці", "місяців", "місяця"}
YEAR_WORDS = {"рік", "роки", "років", "року"}
MAX_WORDS = 8


class ParseError(ValueError):
    pass


def parse_key(raw: str) -> tuple[int, ...]:
    parts = tuple(int(piece) for piece in re.split(r"\s*-\s*", raw) if piece)
    if not parts or len(parts) > 3 or any(part <= 0 for part in parts):
        raise ParseError(f"article key: {raw}")
    return parts


def code_of(key: tuple[int, ...]) -> int:
    a = key[0]
    b = key[1] if len(key) > 1 else 0
    c = key[2] if len(key) > 2 else 0
    if b >= 100 or c >= 100:
        raise ParseError(f"article key does not fit the code: {key}")
    return a * 10000 + b * 100 + c


def article_label(key: tuple[int, ...]) -> str:
    return "-".join(str(part) for part in key)


def soften(line: str) -> str:
    text = (
        line.replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u02bc", "'")
        .replace("`", "'")
    )
    text = LINK_RE.sub(r"\1", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = text.replace("\\", "")
    text = text.replace("%", "pct")
    text = text.lower()
    text = re.sub(r"[^0-9a-zа-яіїєґ',\s]", " ", text)
    text = re.sub(r"(?<!\d),|,(?!\d)", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def reduced(num: int, den: int) -> tuple[int, int]:
    if den <= 0 or num <= 0:
        return (0, 0)
    divisor = math.gcd(num, den)
    return (num // divisor, den // divisor)


def parse_small(tokens: list[str]) -> int | None:
    if not tokens:
        return 0
    total = 0
    if tokens[0] in HUNDREDS:
        total += HUNDREDS[tokens[0]]
        tokens = tokens[1:]
    if not tokens:
        return total
    if len(tokens) > 2:
        return None
    if len(tokens) == 1:
        word = tokens[0]
        for table in (TEENS, TENS, UNITS):
            if word in table:
                return total + table[word]
        return None
    if tokens[0] in TENS and tokens[1] in UNITS:
        return total + TENS[tokens[0]] + UNITS[tokens[1]]
    return None


def parse_integer(tokens: list[str]) -> int | None:
    millions = [index for index, token in enumerate(tokens) if token in MILLIONS]
    if len(millions) > 1:
        return None
    if len(millions) == 1:
        index = millions[0]
        head, tail = tokens[:index], tokens[index + 1 :]
        multiplier = parse_small(head) if head else 1
        if multiplier is None or multiplier <= 0:
            return None
        rest = parse_integer(tail) if tail else 0
        if rest is None:
            return None
        return multiplier * 1_000_000 + rest
    thousands = [index for index, token in enumerate(tokens) if token in THOUSANDS]
    if len(thousands) > 1:
        return None
    if len(thousands) == 1:
        index = thousands[0]
        head, tail = tokens[:index], tokens[index + 1 :]
        multiplier = parse_small(head) if head else 1
        if multiplier is None or multiplier <= 0:
            return None
        rest = parse_small(tail) if tail else 0
        if rest is None:
            return None
        return multiplier * 1000 + rest
    if not tokens:
        return None
    return parse_small(tokens)


def parse_number(tokens: list[str]) -> tuple[int, int] | None:
    if not tokens:
        return None
    if len(tokens) == 1 and re.fullmatch(r"\d+", tokens[0]):
        value = int(tokens[0])
        return (value, 1) if value > 0 else None
    if any(re.search(r"\d", token) for token in tokens):
        return None
    value = parse_integer(tokens)
    if value is None or value <= 0:
        return None
    return (value, 1)


def is_stop(token: str) -> bool:
    return token in MONTH_WORDS | YEAR_WORDS or token in {
        "до", "від", "на", "строк", "або", "і", "ніж", "як", "за", "чи", "але",
        "через", "протягом", "в", "у",
    }


def read_number(tokens: list[str], start: int) -> tuple[tuple[int, int], int, str] | None:
    best: tuple[tuple[int, int], int, str] | None = None
    limit = min(MAX_WORDS, len(tokens) - start)
    for length in range(1, limit + 1):
        chunk = tokens[start : start + length]
        if any(is_stop(token) for token in chunk):
            break
        frac = parse_number(chunk)
        if frac is not None:
            best = (frac, start + length, " ".join(chunk))
    return best


def span_of(token: str) -> str | None:
    if token in MONTH_WORDS:
        return "month"
    if token in YEAR_WORDS:
        return "year"
    return None


def read_span(tokens: list[str], index: int) -> tuple[str | None, int]:
    if index >= len(tokens):
        return None, index
    span = span_of(tokens[index])
    if span is not None:
        return span, index + 1
    if tokens[index].startswith(("місяц", "рокі", "років", "року")):
        raise ParseError(f"unknown time spelling: {tokens[index]}")
    return None, index


def read_ym(tokens: list[str], index: int) -> tuple[tuple[int, int], int, str, str] | None:
    found = read_number(tokens, index)
    if found is None:
        return None
    frac, end, phrase = found
    span, end = read_span(tokens, end)
    if span not in KERNEL_SPANS:
        return None
    return frac, end, phrase, span


def limitation_line(tokens: list[str]) -> bool:
    if any(token.startswith("набувальн") for token in tokens):
        return False
    named = any(token.startswith("позовн") for token in tokens)
    period = any(token.startswith("давн") for token in tokens)
    return named and period


def periods_in(tokens: list[str]) -> list[tuple[int, tuple[int, int], str, str]]:
    """Return (token index, fraction, phrase, span) for each written length."""
    if not limitation_line(tokens):
        return []
    found: list[tuple[int, tuple[int, int], str, str, int]] = []
    index = 0
    while index < len(tokens):
        if tokens[index : index + 2] in (["тривалістю", "у"], ["тривалістю", "в"]):
            amount = read_ym(tokens, index + 2)
            if amount is not None:
                frac, end, phrase, span = amount
                found.append((index, frac, phrase, span, end))
                index = end
                continue
        if tokens[index].startswith("давн") and index + 1 < len(tokens) and tokens[index + 1] in {"в", "у"}:
            amount = read_ym(tokens, index + 2)
            if amount is not None:
                frac, end, phrase, span = amount
                found.append((index, frac, phrase, span, end))
                index = end
                continue
        index += 1
    if not found:
        return []
    last_end = found[-1][4]
    rest = tokens[last_end:]
    if "щодо" in rest:
        start = rest.index("щодо") + 1
        window = rest[start : start + 8]
        for offset, _token in enumerate(window):
            if any(word in {"протягом", "через"} for word in window[:offset]):
                break
            amount = read_ym(window, offset)
            if amount is None:
                continue
            frac, end, phrase, span = amount
            found.append((last_end + start + offset, frac, phrase, span, last_end + start + end))
            break
    return [(pos, frac, phrase, span) for pos, frac, phrase, span, _end in found]


def base_record(article: dict, line_no: int, pos: int) -> dict:
    return {
        "article": article["article"],
        "key": list(article["key"]),
        "code": article["code"],
        "headingOrdinal": article["headingOrdinal"],
        "part": article["part"],
        "line": line_no,
        "role": "limitation",
        "excluded": article["excluded"],
        "pos": pos,
        "kind": "fixed",
    }


def parse_line(tokens: list[str], article: dict, line_no: int) -> list[dict]:
    records = []
    for pos, frac, phrase, span in periods_in(tokens):
        record = base_record(article, line_no, pos)
        record["span"] = span
        record["num"] = frac[0]
        record["den"] = frac[1]
        record["phrase"] = phrase
        records.append(record)
    return records


def walk(lines: list[str]) -> dict:
    records: list[dict] = []
    article: dict | None = None
    seen: dict[tuple[int, ...], int] = defaultdict(int)
    headings = 0
    struck = False
    for line_no, line in enumerate(lines, 1):
        opening = "/\\*" in line
        closing = "\\*/" in line
        if line.lstrip().startswith(">"):
            if closing:
                struck = False
            continue
        heading = HEADING_RE.match(line)
        if heading:
            key = parse_key(heading.group(1))
            headings += 1
            seen[key] += 1
            article = {
                "article": article_label(key),
                "key": key,
                "code": code_of(key),
                "headingOrdinal": seen[key],
                "part": None,
                "excluded": "виключено" in heading.group(2).lower(),
            }
            struck = (struck or opening) and not closing
            continue
        if SECTION_RE.match(line):
            article = None
            struck = (struck or opening) and not closing
            continue
        inside = struck or opening
        struck = (struck or opening) and not closing
        if inside or article is None:
            continue
        part = PART_RE.match(line)
        if part:
            article["part"] = int(part.group(1))
        soft = soften(line)
        if not soft:
            continue
        try:
            records.extend(parse_line(soft.split(), article, line_no))
        except ParseError as exc:
            raise ParseError(f"line {line_no} article {article['article']}: {exc}") from exc
    if headings != EXPECTED_ARTICLES:
        raise ParseError(f"heading count {headings} != {EXPECTED_ARTICLES}")
    grouped: dict[tuple[int, int], list[dict]] = defaultdict(list)
    for record in records:
        grouped[(record["code"], record["headingOrdinal"])].append(record)
    for group in grouped.values():
        group.sort(key=lambda item: (item["line"], item["pos"]))
        for index, record in enumerate(group, 1):
            record["index"] = index
    return {"limitations": records, "headings": headings}


def git_head(path: Path) -> str:
    result = subprocess.run(
        ["git", "-C", str(path), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def skeleton_groups(skeleton: Path) -> dict[int, list[dict]]:
    data = json.loads((skeleton / "data" / "skeleton.json").read_text(encoding="utf-8"))
    act = next(item for item in data["acts"] if item["slug"] == NREG)
    if act["lean"] != "civil":
        raise ParseError("skeleton lean name changed")
    if len(act["articles"]) != EXPECTED_ARTICLES:
        raise ParseError("skeleton article count changed")
    groups: dict[int, list[dict]] = defaultdict(list)
    for article in act["articles"]:
        groups[article["code"]].append(article)
    return groups


def check_against_skeleton(records: list[dict], groups: dict[int, list[dict]]) -> None:
    for record in records:
        group = groups.get(record["code"])
        if not group:
            raise ParseError(f"line {record['line']}: code {record['code']} is not a civil-code article")
        ordinal = record["headingOrdinal"]
        if ordinal < 1 or ordinal > len(group):
            raise ParseError(f"line {record['line']}: heading ordinal {ordinal} for {record['code']}")
        article = group[ordinal - 1]
        if article["key"] != record["key"] or article["excluded"] != record["excluded"]:
            raise ParseError(f"line {record['line']}: article {record['article']} does not match the skeleton")


def export_record(record: dict) -> dict:
    return {
        "article": record["article"],
        "key": record["key"],
        "code": record["code"],
        "headingOrdinal": record["headingOrdinal"],
        "part": record["part"],
        "index": record["index"],
        "line": record["line"],
        "kind": record["kind"],
        "role": record["role"],
        "excluded": record["excluded"],
        "span": record["span"],
        "num": record["num"],
        "den": record["den"],
        "phrase": record["phrase"],
    }


def by_line(records: list[dict], line_no: int) -> list[dict]:
    return [record for record in records if record["line"] == line_no]


def expect(records: list[dict], line_no: int, article: str, expected: list[tuple[str, int]]) -> None:
    found = by_line(records, line_no)
    if len(found) != len(expected):
        raise ParseError(
            f"line {line_no}: {[(item['article'], item['span'], item['num']) for item in found]}"
        )
    for record, (span, num) in zip(found, expected):
        if record["article"] != article or record["span"] != span or record["num"] != num or record["den"] != 1:
            raise ParseError(f"line {line_no}: {record['article']} {record['span']} {record['num']}/{record['den']}")


def check_corpus(data: dict) -> None:
    records = data["limitations"]
    expect(records, 4751, "257", [("year", 3)])
    expect(records, 4760, "258", [("year", 1)])
    expect(records, 4799, "258", [("year", 4)])
    if [record["part"] for record in by_line(records, 4760)] != [2]:
        raise ParseError("line 4760: part")
    if [record["part"] for record in by_line(records, 4799)] != [5]:
        raise ParseError("line 4799: part")
    expect(records, 6503, "362", [("year", 1)])
    expect(records, 11333, "681", [("year", 1)])
    expect(records, 12035, "728", [("year", 1)])
    expect(records, 12788, "786", [("year", 1)])
    expect(records, 13841, "863", [("year", 1), ("year", 3)])
    if [record["part"] for record in by_line(records, 13841)] != [1, 1]:
        raise ParseError("line 13841: part")
    expect(records, 14615, "925", [("year", 1)])
    expect(records, 17102, "1106", [("year", 1)])
    expect(records, 19829, "1293", [("year", 1)])
    if data["counts"] != {"year": 12, "month": 0}:
        raise ParseError(f"counts {data['counts']}")
    if any(record["line"] >= FINAL_LINE for record in records):
        raise ParseError("final provisions stayed under the last article")
    for line_no in (4919, 6185, 6188, 6494, 14612, 14621, 17090, 20036, 20039):
        if by_line(records, line_no):
            raise ParseError(f"line {line_no} should not be a limitation length")
    for record in records:
        if record["span"] not in KERNEL_SPANS or record["kind"] != "fixed":
            raise ParseError(f"line {record['line']}: {record['span']} {record['kind']}")
        if record["num"] <= 0 or record["den"] <= 0 or math.gcd(record["num"], record["den"]) != 1:
            raise ParseError(f"line {record['line']}: fraction {record['num']}/{record['den']}")


def self_test() -> None:
    samples = [
        ("загальна позовна давність встановлюється тривалістю у три роки", [("year", 3)]),
        ("позовна давність в один рік застосовується", [("year", 1)]),
        ("позовна давність у чотири роки застосовується", [("year", 4)]),
        (
            "застосовується позовна давність в один рік а щодо будівель і споруд три роки",
            [("year", 1), ("year", 3)],
        ),
        (
            "набувальною давністю на нерухоме майно через п'ятнадцять а на рухоме майно через п'ять років з часу спливу позовної давності",
            [],
        ),
        ("протягом одного місяця а щодо рухомого майна протягом десяти днів", []),
        ("якщо частина строку що залишилася є меншою ніж шість місяців вона подовжується до шести місяців", []),
    ]
    for phrase, expected in samples:
        found = [(span, frac[0]) for _pos, frac, _phrase, span in periods_in(phrase.split())]
        if found != expected:
            raise ParseError(f"{phrase}: {found}")
    if code_of((257,)) != 2570000 or code_of((681, 1)) != 6810100:
        raise ParseError("code_of")


def counts_of(records: list[dict]) -> dict[str, int]:
    return {span: sum(1 for record in records if record["span"] == span) for span in ("year", "month")}


def lean_term(record: dict) -> str:
    span = {"year": "year", "month": "month"}[record["span"]]
    return f"{{ num := {record['num']}, den := {record['den']}, span := Span.{span} }}"


def lean_bool(value: bool) -> str:
    return "true" if value else "false"


def lean_part(value: int | None) -> str:
    return "0" if value is None else str(value)


def emit_record(record: dict) -> str:
    fields = [
        f"code := {record['code']}",
        f"headingOrdinal := {record['headingOrdinal']}",
        f"part := {lean_part(record['part'])}",
        f"index := {record['index']}",
        f"line := {record['line']}",
        f"length := {lean_term(record)}",
        f"excluded := {lean_bool(record['excluded'])}",
    ]
    return "  { " + ", ".join(fields) + " },"


def emit_list(name: str, rows: list[str]) -> list[str]:
    if not rows:
        return [f"def {name} : List Limitation := []", ""]
    return [f"def {name} : List Limitation := [", *rows, "]", ""]


def emit_lean(data: dict) -> str:
    records = data["limitations"]
    counts = data["counts"]
    lines = [
        "import CivilLimitation.Basic",
        "",
        "set_option maxHeartbeats 0",
        "set_option maxRecDepth 20000",
        "",
        "namespace CivilLimitation.Generated",
        "",
        "open CivilLimitation",
        "",
        f"/- Corpus commit `{data['corpusCommit']}`. -/",
        "",
    ]
    lines += emit_list(
        "limitationYears",
        [emit_record(record) for record in records if record["span"] == "year"],
    )
    lines += emit_list(
        "limitationMonths",
        [emit_record(record) for record in records if record["span"] == "month"],
    )
    lines += [
        "theorem limitation_years_wf : limitationsOk limitationYears Span.year = true := by decide",
        "theorem limitation_months_wf : limitationsOk limitationMonths Span.month = true := by decide",
        "",
        f"theorem limitation_year_count : limitationYears.length = {counts['year']} := rfl",
        f"theorem limitation_month_count : limitationMonths.length = {counts['month']} := rfl",
        "",
        "end CivilLimitation.Generated",
        "",
    ]
    return "\n".join(lines)


def build(corpus: Path, skeleton: Path) -> dict:
    self_test()
    if git_head(corpus) != CORPUS_COMMIT:
        raise SystemExit("source-of-truth HEAD is not the pinned commit")
    if git_head(skeleton) != SKELETON_COMMIT:
        raise SystemExit("skeleton HEAD is not the pinned commit")
    act = corpus / "acts" / NREG
    source_hash = sha256(act / "source.htm")
    meta = json.loads((act / "meta.json").read_text(encoding="utf-8"))
    if source_hash != SOURCE_SHA256 or meta["sha256"] != SOURCE_SHA256:
        raise SystemExit("ЦК source.htm hash does not match the pin")
    if meta["nreg"] != NREG or meta["edition_date"] != EDITION_DATE:
        raise SystemExit("ЦК meta.json does not match the pin")
    text_path = act / "text.md"
    parsed = walk(text_path.read_text(encoding="utf-8").splitlines())
    records = [export_record(record) for record in parsed["limitations"]]
    check_against_skeleton(records, skeleton_groups(skeleton))
    data = {
        "corpusCommit": CORPUS_COMMIT,
        "skeletonCommit": SKELETON_COMMIT,
        "nreg": NREG,
        "editionDate": EDITION_DATE,
        "sourceSha256": SOURCE_SHA256,
        "textSha256": sha256(text_path),
        "articleCount": parsed["headings"],
        "limitations": records,
    }
    data["counts"] = counts_of(records)
    check_corpus(data)
    return data


def write_outputs(data: dict) -> None:
    data_path = ROOT / "data" / "limitations.json"
    lean_path = ROOT / "CivilLimitation" / "Generated.lean"
    data_path.parent.mkdir(parents=True, exist_ok=True)
    data_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lean_path.parent.mkdir(parents=True, exist_ok=True)
    lean_path.write_text(emit_lean(data), encoding="utf-8")


def main() -> None:
    corpus = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_CORPUS
    skeleton = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_SKELETON
    data = build(corpus, skeleton)
    write_outputs(data)
    print(f"year {data['counts']['year']}")
    print(f"month {data['counts']['month']}")
    for record in data["limitations"]:
        print(
            f"L{record['line']} art {record['article']} p{record['part']} "
            f"{record['span']} {record['num']}/{record['den']} {record['phrase']}"
        )


if __name__ == "__main__":
    main()
