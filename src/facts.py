"""Shared fact-labelling helpers used by every domain extractor."""
import re

PERIOD_RE = re.compile(r"""
    \bFY\s?(?P<a1>(?:19|20)\d\d)\s?[-–/]\s?(?P<a2>\d\d)(?!\d)
  | \b(?P<b1>(?:19|20)\d\d)\s?[-–/]\s?(?P<b2>\d\d)(?!\d)
  | \bFY\s?(?P<c>(?:19|20)\d\d)\b
  | \bFY\s?(?P<d>\d\d)\b
  | (?<!₹)(?<!Rs\s)(?<!Rs\.\s)(?<!INR\s)(?<![\d.,])\b(?P<e>(?:19|20)\d\d)\b(?![.,]\d)(?!\s*(?:crore|cr\b|lakh|million|billion|thousand|%|per\b|rupees))
""", re.X)
PREV_RE = re.compile(
    r"\b(a\s+year\s+(?:earlier|before|ago)|(?:the\s+)?previous\s+(?:year|season|fiscal|financial\s+year)|"
    r"(?:the\s+)?year\s+before(?!\s+(?:FY|fiscal|financial|the\s+year|\d))|(?:the\s+)?preceding\s+(?:year|season)|prior[\s-]year|(?:the\s+)?prior\s+year|"
    r"last\s+(?:year|season)|(?:the\s+)?earlier\s+year|comparison\s+year|base(?:line)?\s+year|baseline|"
    r"(?:the\s+)?(?:year|season)\s+(?:immediately\s+|just\s+|directly\s+)?(?:preceding|prior)(?!\s+(?:to\s+)?(?:FY|fiscal|financial|the|\d))|"
    r"year\s+immediately\s+before|one\s+year\s+earlier|(?:a|one)\s+season\s+(?:earlier|before|ago)|"
    r"previous\s+harvest|last\s+harvest|(?:the\s+)?season\s+before)\b", re.I)
CUR_RE = re.compile(r"\b(this\s+year|current\s+year|latest\s+year|this\s+season|current\s+season|"
                    r"the\s+year\s+under\s+review|now)\b", re.I)
NON_REPORT_YEAR_RE = re.compile(r"\b(?:founded|established|registered|incorporated|set\s+up)\b[^.%;\d]{0,25}$|"
                                r"\b(?:launched|since|possession|completion|completed|started|began|built|opened|"
                                r"commissioned|planned|targeted|expected|due)\s+(?:operations\s+|trading\s+)?"
                                r"(?:in|by|for|during|from|around)?\s*(?:the\s+)?(?:year\s+)?$", re.I)


REL_LABEL_RE = re.compile(r"(?:the\s+|a\s+)?(?:year|fiscal(?:\s+year)?|financial\s+year|season)\s+"
                          r"(?P<dir>before|prior\s+to|preceding|ahead\s+of|after|following)\s+"
                          r"(?:the\s+)?(?:(?:fiscal\s+|financial\s+)?year\s+ended\s+(?:[A-Z][a-z]+\s+)?|fiscal\s+|financial\s+year\s+)?$|"
                          r"(?:the\s+|a\s+)?(?:year|fiscal(?:\s+year)?|financial\s+year|season)\s+"
                          r"(?P<dir2>before|prior\s+to|preceding|ahead\s+of|after|following)\s*$|"
                          r"(?:a\s+|one\s+)?year\s+(?P<dir3>earlier|later)\s+than\s+(?:the\s+)?(?:(?:fiscal\s+)?year\s+ended\s+(?:[A-Z][a-z]+\s+)?|fiscal\s+)?$|"
                          r"(?:(?:the\s+one\s+|the\s+year\s+)?(?:just|immediately|right|straight|directly)\s+|the\s+one\s+)(?P<dir4>before|after|preceding|following)\s+(?:the\s+)?(?:(?:fiscal\s+)?year\s+ended\s+(?:[A-Z][a-z]+\s+)?|fiscal\s+)?$|"
                          r"(?:the\s+)?(?:year|one)\s+that\s+(?P<dir5>followed|preceded|came\s+(?:right\s+|immediately\s+|just\s+|directly\s+)?after|came\s+(?:right\s+|immediately\s+|just\s+|directly\s+)?before|"
                          r"ended\s+(?:right\s+|immediately\s+|just\s+|directly\s+)?(?:ahead\s+of|before|prior\s+to)|began\s+(?:right\s+|immediately\s+|just\s+|directly\s+)?after)\s+(?:the\s+)?(?:(?:fiscal\s+)?year\s+ended\s+(?:[A-Z][a-z]+\s+)?|fiscal\s+)?$|"
                          r"(?:the\s+)?(?:following|next|subsequent|preceding|previous|prior)\s+(?:fiscal\s+|financial\s+)?year\s*[(,]\s*(?:i\.e\.\s*|the\s+year\s+)?(?P<dir6>after|before|following|preceding)\s+(?:the\s+)?(?:(?:fiscal\s+)?year\s+ended\s+(?:[A-Z][a-z]+\s+)?|fiscal\s+)?$|"
                          r"(?:the\s+)?(?:latest|most\s+recent|final|last|current|next|following|preceding|previous|prior|earlier|later)?\s*(?:fiscal\s+|financial\s+)?year,?\s+(?:which|that)\s+(?:immediately\s+|directly\s+)?"
                          r"(?P<dir7>follows|followed|comes\s+after|came\s+after|precedes|preceded|comes\s+before|came\s+before)\s+(?:the\s+)?(?:(?:fiscal\s+)?year\s+ended\s+(?:[A-Z][a-z]+\s+)?|fiscal\s+)?$", re.I)


LABEL_PREFIX_RE = re.compile(r"(?:the\s+)?(?:(?:fiscal|financial)\s+)?year\s+ended\s+(?:[A-Z][a-z]+\s+)?(?:\d{1,2},?\s+)?$|"
                             r"(?:fiscal|financial)\s+(?:year\s+)?$", re.I)


def period_matches(text):
    """[(start, end, year_int)] for every period label in text."""
    out = []
    for m in PERIOD_RE.finditer(text):
        g = m.groupdict()
        if g["a1"]:
            y = int(g["a1"][:2] + g["a2"]) if int(g["a2"]) >= int(g["a1"][2:]) else int(g["a1"]) + 1
        elif g["b1"]:
            y = int(g["b1"][:2] + g["b2"]) if int(g["b2"]) >= int(g["b1"][2:]) else int(g["b1"]) + 1
        elif g["c"]:
            y = int(g["c"])
        elif g["d"]:
            y = 2000 + int(g["d"])
        else:
            y = int(g["e"])
        rel = REL_LABEL_RE.search(text[:m.start()])
        st = m.start()
        pre = LABEL_PREFIX_RE.search(text[:st])
        if pre and not rel:
            st = pre.start()
        if rel:
            dr = (rel.group("dir") or rel.group("dir2") or rel.group("dir3") or rel.group("dir4") or rel.group("dir5")
                  or rel.group("dir6") or rel.group("dir7")).lower()
            y += -1 if re.search(r"before|preced|ahead|earlier|prior", dr) else 1
            st = rel.start()
        out.append((st, m.end(), y))
    return out


CLAUSE_CUT_RE = re.compile(r"[,;:]|(?<!year)(?<!right)(?<!just)(?<!ately)(?<!ectly)\s(?:after|before)\s|\s(?:to|and|when|while|whereas|but|compared|versus|vs\.?|against|from|which|as|"
                           r"than|whereas|although|though|up|down)\s", re.I)


def near_right(text_right):
    """Only the words right after a mention, up to the first clause break."""
    m = CLAUSE_CUT_RE.search(text_right)
    return text_right[:m.start()] if m else text_right


############################################



def local_period(text_right, text_left, prev_owned=False):
    """Period marker nearest to a mention: look right first (clause-limited), then left (nearest)."""
    text_right = near_right(text_right)
    if prev_owned:
        owned = len(near_right(text_left))
        text_left = " " * owned + text_left[owned:]
    for txt, take_last in ((text_right, False), (text_left, True)):
        cands = []
        for a, b, y in period_matches(txt):
            if take_last and NON_REPORT_YEAR_RE.search(txt[:a]):
                continue
            cands.append((a, ("year", y)))
        for m in PREV_RE.finditer(txt):
            cands.append((m.start(), ("prev", None)))
        for m in CUR_RE.finditer(txt):
            cands.append((m.start(), ("cur", None)))
        if cands:
            cands.sort(key=lambda c: c[0])
            return cands[-1][1] if take_last else cands[0][1]
    return None


SUPERSEDED_RE = re.compile(
    r"(first|initially|originally|earlier|previously|provisionally)\s+(?:been\s+)?(?:reported|stated|published|"
    r"announced|given|put|quoted|shown|recorded|estimated|listed)|first\s+reported|superseded|"
    r"provisional|preliminary|original\s+(?:figure|estimate|number|count|report)\s+(?:of|was)|"
    r"originally|initially|earlier\s+(?:filing|figure|report|estimate|number|count|statement|disclosure|update)|"
    r"\bfirst\s+(?:been\s+)?[a-z]+ed\b|revised-away|earlier\s+(?:[\w-]+\s+){0,3}version|older\s+version|superseded\s+version|"
    r"\b(?:early|earlier|initial|first)\s+(?:reports?|estimates?|figures?|filings?)\b", re.I)
REVISED_RE = re.compile(r"revis|correct|restat|updat|replaced\s+by|true\s+(?:count|figure|number)|"
                        r"reconcil\w*\s+(?:figure|total|count|number)|final\s+(?:figure|count)|now\s+stands", re.I)


def revision_status(left, row_label=""):
    """'old' (superseded original), 'new' (explicit revision) or '' (plain)."""
    txt = (row_label + " " + left) if row_label else left
    if row_label:
        if re.search(r"superseded|first reported|original(?!\))", row_label, re.I) and not re.search(r"revised|replaces", row_label, re.I):
            return "old"
        if re.search(r"revised|replaces|corrected|restated", row_label, re.I):
            return "new"
    seg = re.split(r"[;:]|\bbut\b|\band\s+(?:that|the|this)\b", left)[-1]
    seg2 = re.split(r",\s+and\b", seg)[-1]
    if len(re.findall(r"[A-Za-z]+", seg2)) >= 3:
        seg = seg2
    if re.search(r"revised-away|earlier\s+(?:[\w-]+\s+){0,3}version|older\s+version|superseded\s+version", seg, re.I):
        return "old"
    rv = [m.start() for m in REVISED_RE.finditer(seg)]
    sp = [m.start() for m in SUPERSEDED_RE.finditer(seg)]
    if rv and sp and sp[-1] > rv[-1] and re.search(r"replac\w*\s+(?:the\s+|an?\s+)?(?:\w+\s+){0,2}$", seg[:sp[-1]], re.I):
        return "old"
    if rv:
        return "new"
    if sp:
        return "old"
    if REVISED_RE.search(left) and not SUPERSEDED_RE.search(seg) and re.search(
            r"\b(?:figure|number|count|amount|total|value|rate|price)\s+(?:of|is|was|now\s+stands\s+at|stands\s+at|at)\s*$|\bto\s*$", seg, re.I):
        return "new"
    return ""


SUPERSEDED_RIGHT_RE = re.compile(
    r"^[^.;]{0,40}?\b(?:but|though|however|although)\b,?\s+(?:that|this|it|the\s+(?:figure|number|count|amount|value))\s+"
    r"(?:figure\s+|number\s+|count\s+)?(?:was|has\s+been|had\s+been|is|got)\s+(?:later\s+|since\s+|subsequently\s+|then\s+|now\s+)?"
    r"(?:revised|restated|corrected|updated|replaced|superseded)\b|"
    r"^[^.;]{0,40}?\bbut\s+was\s+(?:later\s+|since\s+|subsequently\s+)?(?:revised|restated|corrected|updated)\b|"
    r"^\s*,?\s*(?:and|but)\s+(?:has|had)\s+(?:since\s+|now\s+|subsequently\s+|later\s+)?been\s+(?:revised|restated|corrected|updated|replaced|superseded)\b|"
    r"^\s*,?\s*and\s+was\s+(?:later\s+|since\s+|subsequently\s+)(?:revised|restated|corrected|updated|replaced|superseded)\b|"
    r"^[^.;]{0,30}?;\s*(?:this|that|it)\s+(?:figure\s+|number\s+|rate\s+|price\s+|count\s+)?(?:was|has\s+been|had\s+been)\s+(?:later\s+|since\s+|subsequently\s+)?(?:revised|restated|corrected|updated|replaced|superseded)\b|"
    r"^\s*,?\s*(?:and|but)\s+the\s+(?:revised|corrected|updated|restated|new)\s+(?:figure|number|count|total|amount|value)\s+(?:now\s+)?(?:replaces|supersedes)\s+(?:it|that|this)\b", re.I)


def superseded_by_right(right):
    """'X, but that was later revised to Y' -> X is the superseded figure (the cue sits after the number)."""
    return bool(SUPERSEDED_RIGHT_RE.search(right))


RATE_MONTH_RE = re.compile(r"^\W*(?:\w+\s+){0,2}?(?:per|each|every|a)\s+month\b|^\W*monthly\b", re.I)
RATE_DAY_RE = re.compile(r"^\W*(?:\w+\s+){0,2}?(?:per|each|every|a)\s+day\b|^\W*daily\b", re.I)


############################################

def rate_of(m):
    """'month' / 'day' / '' from the words right after the mention, the row label, or the left words."""
    lab = (m.row_label + " " + m.col_header + " " + m.table_header) if m.in_table else ""
    if m.in_table:
        if re.search(r"per month|monthly|each month|a month|average .*month", lab, re.I):
            return "month"
        if re.search(r"per day|daily|each day|a day|every day", lab, re.I):
            return "day"
        return ""
    if RATE_MONTH_RE.search(m.right):
        return "month"
    if RATE_DAY_RE.search(m.right):
        return "day"
    tail = m.left[-60:]
    cmp_ = r"(?!.*\b(?:compared\s+(?:with|to)|against|versus|vs\.?|than)\b)"
    if re.search(r"\b(monthly|per month|each month|a month)\b" + cmp_ + r"[^.]*$", tail, re.I) and not re.search(r"\bannual|\byear(ly)?\s+total", tail, re.I):
        return "month"
    if re.search(r"\b(daily|per day|each day|every day|a day)\b" + cmp_ + r"[^.]*$", tail, re.I):
        return "day"
    return ""


PAREN_RES = [
    re.compile(r",\s*(?:which|that)\s+(?:also\s+|additionally\s+)?(?:include|includes|take\s+in|takes\s+in|carry|carries|cover|covers|add|adds|layer|layers|stack|stacks)\b[^.;]{0,220}?"
               r"(?:operating[\s-]+(?:expenses?|costs?|cost\s+line|figure)|operating\s+measure)[^,;.]*,", re.I),
    re.compile(r",\s*(?:which|that|who)\b[^,;]*,", re.I),
    re.compile(r",\s*(?:covering|including|excluding|net of|a separate|a different|a distinct|separate|distinct|not)\b[^,;]*,", re.I),
    re.compile(r",\s*(?:meaning|being|i\.e\.|that is|defined as|calculated as|computed as|struck after)\b[^,;]*,", re.I),
    re.compile(r",\s*(?:the\s+(?:cost|expense|money|spend)\s+of|unrelated\s+to|separate\s+from|distinct\s+from|independent\s+of|apart\s+from|representing|reflecting|denoting)\b[^,;]*,", re.I),
    re.compile(r",\s*(?:after|once|when|by)\s+(?:deducting|subtracting|taking\s+away|removing|netting(?:\s+off)?)\b[^,;]*,", re.I),
    re.compile(r",\s*(?:that|this|the)\s+(?:profit|figure|measure|amount|number)\s+being\b[^,;]*,", re.I),
    re.compile(r",[^,;]*\b(?:combining|combined|comprising|together)\b[^,;]*,", re.I),
    re.compile(r"[,(]\s*(?:both\s+)?(?:inpatient|outpatient)\s+(?:plus|and|\+|&)\s+(?:inpatient|outpatient)(?:\s+(?:services|care|combined|together))?\s*[,:)]", re.I),
    re.compile(r"\([^)]*\)"),
    re.compile(r"\b(?:not|never)\s+(?:be\s+)?(?:counted|included|treated|added|part|read|considered|confused)\b[^,.;]*", re.I),
    re.compile(r"\b(?:separate(?:ly)?|distinct|different|apart|outside|excluded|excluding)\s+(?:stream\s+)?(?:from|of|to)?\s*(?:the\s+)?(?:total\s+)?(?:in)?patient revenue\b", re.I),
    re.compile(r"\b(?:and\s+|but\s+)?not\s+(?:part\s+of\s+|included\s+in\s+|counted\s+in\s+)?(?:the\s+)?(?:total\s+)?patient\s+(?:revenue|income)\b", re.I),
]


def clean_left(left):
    s = left
    for r in PAREN_RES:
        s = r.sub(" ", s)
    return s


def classify(m, specs):
    """specs: list of (name, kind, right_re, left_re). kind in {'money','pct','count'}."""
    kind = "money" if m.money else ("pct" if m.pct else "count")
    cands = [s for s in specs if s[1] == kind]
    if m.in_table:
        lab = f"{m.row_label} {m.col_header}"
        best = None
        for name, _, _, lre in cands:
            mt = lre.search(lab)
            if mt and (best is None or mt.start() < best[0]):
                best = (mt.start(), name)
        if best is None and m.table_header:
            for name, _, _, lre in cands:
                if lre.search(m.table_header):
                    return name
        return best[1] if best else None
    for name, _, rre, _ in cands:
        if rre is not None and rre.search(m.right):
            return name
    for left in (clean_left(m.left), m.left):
        best = None
        for name, _, _, lre in cands:
            for mt in lre.finditer(left):
                if best is None or mt.end() > best[0]:
                    best = (mt.end(), name)
        if best:
            return best[1]
    return None

