"""Generic report parser: finds every number mention and its context."""
import re
from dataclasses import dataclass, field

ONES = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
        "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
        "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
        "nineteen": 19}
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
        "eighty": 80, "ninety": 90}
SCALES = {"thousand": 1e3, "lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "lacs": 1e5,
          "crore": 1e7, "crores": 1e7, "cr": 1e7, "million": 1e6, "mn": 1e6,
          "billion": 1e9, "bn": 1e9}

_NW = "(?:" + "|".join(sorted(list(ONES) + list(TENS), key=len, reverse=True)) + ")"
_WORDNUM = (rf"\b{_NW}\b(?:(?:[ -]+|\s+and\s+)(?:{_NW}|hundred|thousand|lakhs?|crores?|million|billion)\b)*")
_DIGITS = r"(?<![\w.])(?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d+)?(?![\w])"
MENTION_RE = re.compile(
    rf"(?P<cur>(?:₹|\bRs\b\.?|\bINR\b)\s*)?"
    rf"(?P<num>{_DIGITS}|{_WORDNUM})"
    rf"(?P<scale>\s*(?:thousand|lakhs?|lacs?|crores?|cr\b\.?|million|mn\b|billion|bn\b))?"
    rf"(?P<suf>\s*(?:%|per\s?cent\b|percent\b|rupees?\b))?",
    re.I)
YEAR_RANGE_RE = re.compile(r"\b(?:FY\s?)?(?:19|20)\d\d\s?[-–/]\s?\d\d(?!\d)")


def words_to_number(s: str) -> float:
    """'two hundred and thirty-four crore' -> 2.34e9 ; 'twenty-four thousand three hundred' -> 24300."""
    total, cur, last_scale = 0.0, 0.0, float("inf")
    for t in re.split(r"[\s-]+", s.lower()):
        if not t or t == "and":
            continue
        if t in ONES:
            cur += ONES[t]
        elif t in TENS:
            cur += TENS[t]
        elif t == "hundred":
            cur = (cur or 1) * 100
        elif t in SCALES:
            sc = SCALES[t]
            if sc > last_scale:
                total = (total + (cur or 1)) * sc
            else:
                total += (cur or 1) * sc
            last_scale, cur = sc, 0.0
    return total + cur


@dataclass
class Mention:
    value: float
    raw: str
    start: int
    end: int
    money: bool = False
    pct: bool = False
    word: bool = False
    year: bool = False
    scale: str = ""
    line: int = -1
    para: int = -1
    sent_id: int = -1
    sent: str = ""
    before: str = ""
    after: str = ""
    left: str = ""
    right: str = ""
    idx_in_sent: int = 0
    n_in_sent: int = 0
    in_table: bool = False
    row_label: str = ""
    col_header: str = ""
    table_header: str = ""
    row_cells: list = field(default_factory=list)
    cell: str = ""
    cell_idx: int = -1

###########################

@dataclass
class Sentence:
    sid: int
    text: str
    line: int
    para: int
    start: int
    in_table: bool
    mentions: list = field(default_factory=list)
    years: list = field(default_factory=list)


@dataclass
class Doc:
    text: str
    lines: list = field(default_factory=list)
    sentences: list = field(default_factory=list)
    mentions: list = field(default_factory=list)


_SENT_SPLIT = re.compile(r"(?<=[.!?])(?<!\bRs\.)(?<!\bNo\.)(?<!\bDr\.)(?<!\bMr\.)(?<!\bMs\.)\s+(?=[A-Z*\"'(\[|₹]|Q:|A:)")


INLINE_HEAD_RE = re.compile(r"^\s*(?:[-•]\s*)?(\*\*[^*]{1,80}\*\*|\*[^*]{1,60}\*)\s+(?=\S)")


def split_sentences(line: str):
    """Yield (offset, sentence) inside one prose line. Never splits after 'Rs.' or inside decimals."""
    hm = INLINE_HEAD_RE.match(line)
    if hm:
        yield 0, line[:hm.end(1)]
        rest_off = hm.end()
        for off, sent in split_sentences(line[rest_off:]):
            yield rest_off + off, sent
        return
    pos = 0
    for m in _SENT_SPLIT.finditer(line):
        yield pos, line[pos:m.start()]
        pos = m.end()
    yield pos, line[pos:]


def _cells(row: str):
    return [p.strip() for p in row.strip().strip("|").split("|")]


def parse(text: str) -> Doc:
    doc = Doc(text=text)
    doc.lines = text.split("\n")
    offset, para, header_cells, prev_blank = 0, 0, None, True
    for li, line in enumerate(doc.lines):
        if not line.strip():
            prev_blank, header_cells = True, None
            offset += len(line) + 1
            continue
        if prev_blank and li > 0:
            para += 1
        prev_blank = False
        is_row = line.lstrip().startswith("|")
        if not is_row:
            header_cells = None
            for so, s in split_sentences(line):
                _scan(doc, s, offset + so, li, para, table=None)
        else:
            cells = _cells(line)
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                offset += len(line) + 1
                continue
            if header_cells is None:
                header_cells = cells
                _scan(doc, line, offset, li, para, table=(cells, None))
            else:
                _scan(doc, line, offset, li, para, table=(cells, header_cells))
        offset += len(line) + 1
    return doc


def _scan(doc, s, base, li, para, table):
    sent = Sentence(sid=len(doc.sentences), text=s, line=li, para=para, start=base,
                    in_table=table is not None)
    doc.sentences.append(sent)
    years = [m.span() for m in YEAR_RANGE_RE.finditer(s)]
    found = []
    for m in MENTION_RE.finditer(s):
        a, _ = m.span("num")
        if any(ya <= a < yb for ya, yb in years):
            continue
        num = m.group("num")
        is_word = num[0].isalpha()
        val = words_to_number(num) if is_word else float(num.replace(",", ""))
        scale = (m.group("scale") or "").strip().lower().rstrip(".")
        if scale:
            val *= SCALES[scale]
        elif is_word:
            sw = [w for w in re.split(r"[\s-]+", num.lower()) if w in SCALES]
            scale = sw[-1] if sw else ""
        suf = (m.group("suf") or "").strip().lower()
        pct = suf == "%" or suf.startswith("per") or suf == "percent"
        money = bool(m.group("cur")) or suf.startswith("rupee")
        year = (not is_word and not money and not pct and not scale and "," not in num
                and "." not in num and 1900 <= val <= 2100)
        mm = Mention(value=val, raw=m.group(0).strip(), start=base + m.start(), end=base + m.end(),
                     money=money, pct=pct, word=is_word, year=year, scale=scale, line=li, para=para,
                     sent_id=sent.sid, sent=s, before=s[:m.start()], after=s[m.end():])
        mm._s, mm._e = m.start(), m.end()
        if table is not None:
            cells, header = table
            mm.in_table, mm.row_cells = True, cells
            bounds, pos = [], 0
            inner_start = s.find("|") + 1
            pos = inner_start
            for c in s.strip().strip("|").split("|"):
                bounds.append((pos, pos + len(c)))
                pos += len(c) + 1
            ci = next((k for k, (x, y) in enumerate(bounds) if x <= m.start() < y), -1)
            mm.cell_idx = ci
            mm.cell = cells[ci] if 0 <= ci < len(cells) else ""
            mm.row_label = cells[0] if cells else ""
            if header is not None:
                mm.table_header = " | ".join(header)
                if 0 <= ci < len(header):
                    mm.col_header = header[ci]
        found.append(mm)
    found = [mm for mm in found if not (mm.word and mm.value == 1 and not (mm.money or mm.pct or mm.scale)
                                        and table is None)]
    found = [mm for mm in found if not (mm.word and not (mm.money or mm.pct or mm.scale) and mm.value <= 12
                                        and re.match(r"^\s*(?:fiscal\s+|financial\s+|consecutive\s+|straight\s+|full\s+)?(?:years|months|quarters|seasons)\b",
                                                     s[mm._e:], re.I))]
    sent.years = [mm for mm in found if mm.year]
    found = [mm for mm in found if not mm.year]
    for k, mm in enumerate(found):
        prev_end = found[k - 1]._e if k > 0 else 0
        next_start = found[k + 1]._s if k + 1 < len(found) else len(s)
        mm.left, mm.right = s[prev_end:mm._s], s[mm._e:next_start]
        mm.idx_in_sent, mm.n_in_sent = k, len(found)
    sent.mentions = found
    doc.mentions.extend(found)


def show(doc, only_numbers=True):
    for m in doc.mentions:
        flags = "".join(f for f, on in [("$", m.money), ("%", m.pct), ("w", m.word), ("y", m.year), ("T", m.in_table)] if on)
        ctx = (f"[row:{m.row_label} | col:{m.col_header} | hdr:{m.table_header}]" if m.in_table
               else f"«{m.left[-70:]}» ‹{m.right[:45]}›")
        print(f"p{m.para:<2} s{m.sent_id:<3} {m.value:>16,.2f} {flags:5s} {m.raw[:28]!r:30s} {ctx}")


if __name__ == "__main__":
    import sys, pandas as pd
    df = pd.read_csv(sys.argv[1], dtype={"id": str})
    for i in sys.argv[2:]:
        print(f"===== {i}")
        show(parse(df.loc[df.id == i, "text"].iloc[0]))

