# Author: Saksham Verma
"""Company extractor: revenue, operating expenses and operating profit per fiscal year."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parse import parse
from facts import period_matches, revision_status, clean_left, near_right, NON_REPORT_YEAR_RE

C = lambda p: re.compile(p, re.I)
ORG_RE = re.compile(r"\b([A-Z][a-z]+)\s+(?:Corp|Corporation|Group|Industries|Holdings|Enterprises|Technologies|Ltd|Limited)\b")
RIVAL_KW = C(r"\b(?:rival|competitor|peer|yardstick)\b")
FORECAST_KW = C(r"guidance|guided\s+(?:for|to|towards|that)|guides?\s+(?:for|to|towards)|guiding\s+(?:for|to|towards)|management\s+guides|forecast|outlook|projected|projection|targeted|budgeted")
FORECAST_NEXT = C(r"^\W*(?:[QA]:\s*)?(?:that|this|it)\s+(?:is|was|remains)\s+(?:a\s+|only\s+a\s+)?(?:forecast|projection|estimate|forward-looking)")
REV_KW = C(r"revenue|sales|turnover|top[\s-]line")
OPEX_KW = C(r"operating[\s-]+(?:expenses|costs|expenditure|expense)|\bopex\b")
OP_KW = C(r"operating\s+(?:profit|loss)|\bebit\b|operating\s+income|operating\s+at\s+a\s+loss")
LOSS_KW = C(r"operating\s+loss|operating\s+at\s+a\s+loss")
CONNECT_ONLY = C(r"^(?:[\s,;]|\band\b|\bto\b|\bthen\b|\bwhile\b|\bversus\b|\bvs\b|\bagainst\b|\bcompared\b|\bwith\b|\bfrom\b|"
                 r"\bin\b|\bfor\b|\bthe\b|\byear\b|\bended\b|\bmarch\b|\bfiscal\b|\bfy\b|\bbefore\b|\bafter\b|\bearlier\b|"
                 r"\blater\b|\ba\b|\bof\b|\brespectively\b|\bfollowing\b|\bprevious\b|\bprior\b|\bnext\b|\bthat\b|"
                 r"\d{2,4}|[-–/]|fy)*$")
NET_KW = C(r"net\s+profit|profit\s+after\s+tax|\bpat\b|net\s+income|bottom[\s-]line")
TOTEXP_KW = C(r"total\s+(?:expenses|costs|expenditure)|(?:wider|broader)\s+(?:total|figure|measure|aggregate)|all-in\s+expenses")
MCAP_KW = C(r"market\s+cap")
CAPEX_KW = C(r"capital\s+expenditure|capex|new\s+facility|investment\s+in")
UP_KW = C(r"\b(?:rose|rise|risen|rising|grew|grow|growth|increase[ds]?|increasing|climb\w*|up|jump\w*|gain\w*|added|"
          r"expand\w*|improv\w*|higher|edged up|advanced|step(?:ped)? up)\b")
DOWN_KW = C(r"\b(?:fell|fall|falling|fallen|slipp\w*|declin\w*|drop\w*|decrease[ds]?|down|contract\w*|dip\w*|lower|"
            r"shrank|shrink\w*|eased|softened|slid|slide)\b")
REL_PREV = C(r"\bthe\s+year\s+(?:that\s+)?(?:preceded|came\s+before)\b|\bthe\s+year\s+before\s+that\b|"
             r"\bthe\s+year\s+(?:immediately|directly|right|just)\s+(?:preceding|before)\b(?!\s+(?:FY|fiscal|financial|\d|the|that|it))|"
             r"\b(?:the\s+)?(?:prior|previous|preceding)[\s-]+(?:fiscal\s+|financial\s+)?year\b|\ba\s+year\s+(?:earlier|before|ago)\b|^\s*earlier\b|"
             r"\bthe\s+year\s+before\b(?!\s+(?:FY|fiscal|\d|the))|\bthe\s+earlier\s+year\b|\bthat\s+same\s+earlier\s+year\b|\blast\s+year\b")
REL_NEXT = C(r"\b(?:the\s+)?(?:following|next|subsequent|succeeding)[\s-]+(?:fiscal\s+|financial\s+)?year\b|\ba\s+year\s+later\b|"
             r"\bthe\s+year\s+(?:immediately\s+|directly\s+|right\s+|just\s+)?(?:following|after)\b(?!\s+(?:FY|fiscal|financial|\d|the|that|it))|"
             r"\bthe\s+year\s+that\s+followed\b|\bthe\s+year\s+after\s+that\b|\bthe\s+following\s+one\b")
REL_SAME = C(r"\b(?:that|the\s+same|this|that\s+same)\s+(?:fiscal\s+|financial\s+)?year\b|\bthat\s+year's\b|"
             r"\b(?:that|the)\s+same\s+(?:following|preceding|previous|next|prior|earlier|later)\s+year\b")
REL_PREVREF = C(r"\bthat\s+(?:same\s+)?(?:preceding|previous|prior|earlier)\s+(?:fiscal\s+)?year\b|"
                r"\bthe\s+(?:preceding|previous|prior|earlier)\s+year\s+(?:described|mentioned|discussed|noted|shown)\s+(?:above|earlier|before)")
REL_NEXTREF = C(r"\bthat\s+(?:same\s+)?(?:following|next|later|subsequent)\s+(?:fiscal\s+)?year\b|"
                r"\bthe\s+(?:following|next|later|subsequent)\s+year\s+(?:described|mentioned|discussed|noted|shown)\s+(?:above|earlier|before)")
MONEY_RIGHT = [(C(r"^\s*(?:of|in|for|as|towards|on)\s+(?:new\s+)?(?:capital\s+expenditure|capex|a\s+new\s+facility|new\s+facilit)"), "capex"),
               (C(r"^\s*(?:of|in|for)\s+(?:its\s+|the\s+)?total\s+(?:expenses|costs)"), "totexp"),
               (C(r"^\s*(?:of|in)\s+(?:its\s+|the\s+)?operating\s+(?:expenses|costs)"), "opex"),
               (C(r"^\s*(?:of|in)\s+(?:its\s+|the\s+)?operating\s+profit"), "op"),
               (C(r"^\s*(?:of|in)\s+(?:its\s+|the\s+)?(?:revenue|sales|turnover)"), "rev"),
               (C(r"^\s*(?:of|in)\s+(?:its\s+|the\s+)?net\s+profit"), "net")]
REL_LATEST = C(r"\bthe\s+(?:most\s+recent|latest)\s+(?:completed\s+|reported\s+|full\s+)?(?:fiscal\s+|financial\s+)?(?:year|period)\b")
BASE_FROM = C(r"\b(?:up|down|higher|lower|rising|falling)\s+from\s+(?:₹|Rs\.?|INR)?\s*[\d,.]+\s*(?:lakh|crore|cr|million|billion)?\s+(?:in|for)\s+(?:the\s+)?$")
LATEST = 9999
NAME_DEF = C(r"(?:which|that)\s+(?:the\s+\w+|we|it|they|management|this\s+\w+)\s+(?:calls?|refers?\s+to\s+as|describes?\s+as|terms?|labels?)\s+(?:as\s+)?(?:the\s+)?((?:following|preceding|previous|prior|next)\s+year)")
REL_PHRASE = C(r"(?:preceding|previous|prior|following|next|earlier|later|subsequent)\s+(?:fiscal\s+|financial\s+)?year")
BASE_PREP = C(r"(?:against|over|compared\s+(?:with|to)|from|relative\s+to|versus|vs\.?)\s+(?:the\s+)?(?:revenue\s+(?:of|in|for)\s+)?$|"
               r"(?:against|over|compared\s+(?:with|to)|relative\s+to|versus)\s+(?:the|its)\s+(?:level|figure|base|total|line)\s+(?:(?:shown|reported|given|recorded|stated|seen|achieved|posted|booked|listed)\s+)?(?:in\s+the\s+(?:table|chart)\s+)?(?:for|in|of)\s+(?:the\s+)?$|"
               r"\b(?:well\s+|far\s+|comfortably\s+)?(?:above|below|ahead\s+of|short\s+of)\s+(?:the\s+)?(?:revised\s+|reported\s+|restated\s+|original\s+)?$|"
               r"(?-i:\bon)\s+(?:the\s+)?$|\bthan\s+(?:in\s+|for\s+)?(?:the\s+)?$")
NEXT_ANCHOR = os.environ.get("RR_NEXT_ANCHOR", "last")
OPEX_RIGHT = C(r"^\s*(?:on\s+(?:its\s+)?operations|(?:in|as|on)\s+(?:total\s+)?operating\s+(?:expenses|costs))")


BETWEEN_RE = C(r"\bthe\s+year\s+(?:that\s+(?:sits|falls|lies|comes)\s+)?between\b")
INBETWEEN_RE = C(r"\bthe\s+(?:year\s+in\s+between|middle\s+year|in-between\s+year|intervening\s+year)\b")


def _markers(text):
    out = [(a, b, "abs", y) for a, b, y in period_matches(text) if not NON_REPORT_YEAR_RE.search(text[:a])]
    for bm in BETWEEN_RE.finditer(text):
        inner = [x for x in out if x[0] >= bm.end() and x[0] - bm.end() < 60][:2]
        if len(inner) == 2 and re.search(r"^\s*(?:the\s+)?\S*\s*\S*\s*\S*\s*\S*\s*and\s", text[inner[0][1]:inner[1][0] + 4] + " "):
            out = [x for x in out if x not in inner]
            out.append((bm.start(), inner[1][1], "abs", (inner[0][3] + inner[1][3]) // 2))
            REFS["between"] = (inner[0][3] + inner[1][3]) // 2
        elif not inner and "between" in REFS:
            out.append((bm.start(), bm.end(), "abs", REFS["between"]))
    for ib in INBETWEEN_RE.finditer(text):
        if not any(a <= ib.start() < b for a, b, _, _ in out):
            out.append((ib.start(), ib.end(), "abs", REFS["between"]) if "between" in REFS else (ib.start(), ib.end(), "mid", None))
    out.sort()
    for rx, k in ((REL_LATEST, "latest"), (REL_PREVREF, "prevref"), (REL_NEXTREF, "nextref"), (REL_SAME, "same"), (REL_PREV, "prev"), (REL_NEXT, "next")):
        for m in rx.finditer(text):
            if not any(a <= m.start() < b or m.start() <= a < m.end() for a, b, _, _ in out):
                out.append((m.start(), m.end(), k, None))
    return sorted(out)


REFS = {}


def _resolve(mk, ctx_year):
    kind, y = mk[2], mk[3]
    if kind == "abs":
        return y
    if kind in ("prevref", "nextref"):
        return REFS.get(kind, ctx_year)
    if kind == "mid":
        return ctx_year
    if kind == "latest":
        return LATEST
    if ctx_year is None:
        return None
    if ctx_year >= 5000 and kind == "next":
        return ctx_year
    return ctx_year + {"prev": -1, "next": 1, "same": 0}[kind]


def _free_anchor(named, kind):
    ys = sorted(set(y for y in named if y < 5000))
    gaps = [y for y in range(ys[0], ys[-1]) if y not in ys] if ys else []
    if len(gaps) == 1:
        return gaps[0] - 1 if kind == "next" else gaps[0] + 1
    return max(ys) if kind == "next" else min(ys)


def org_names(text):
    lines = [l for l in text.split("\n") if l.strip()]
    title = lines[0] if lines else ""
    names = [m.group(1) for m in ORG_RE.finditer(text)]
    tn = [m.group(1) for m in ORG_RE.finditer(title)]
    own = tn[0] if tn else (names[0] if names else (re.findall(r"[A-Z][a-z]+", title) or [""])[0])
    others = {n for n in names if n != own}
    return own, others


def org_patterns(text):
    own, others = org_names(text)
    lines = [l for l in text.split("\n") if l.strip()]
    title = lines[0] if lines else ""
    full = [m.group(0) for m in ORG_RE.finditer(text)]
    tfull = [m.group(0) for m in ORG_RE.finditer(title)]
    own_full = tfull[0] if tfull else (full[0] if full else None)
    clash = sorted({f for f in full if own_full and f.split()[0] == own and f != own_full})
    if clash:
        sufs = "|".join(re.escape(f.split()[1]) for f in clash)
        own_rx = re.compile(rf"\b{re.escape(own)}\b(?!\s+(?:{sufs})\b)")
        alts = [re.escape(n) for n in sorted(others)] + [re.escape(f) for f in clash]
        oth_rx = re.compile(r"\b(?:" + "|".join(alts) + r")\b")
    else:
        own_rx = re.compile(rf"\b{re.escape(own)}\b") if own else re.compile(r"(?!x)x")
        oth_rx = re.compile(r"\b(?:" + "|".join(map(re.escape, sorted(others))) + r")\b") if others else None
    return own, others, own_rx, oth_rx


def extract(text, debug=False):
    doc = parse(text)
    own, others, own_rx, oth_re = org_patterns(text)

    def has_other(t):
        return bool(oth_re and oth_re.search(t))

    ctx_year, ctx_is_rel = None, False
    last_abs_year = None
    phrase_year = {}
    phrase_defs = {}
    for s0 in doc.sentences:
        if s0.in_table:
            for cell in [c for c in s0.text.strip().strip("|").split("|")]:
                rp0 = REL_PHRASE.search(cell)
                ab0 = [mk for mk in _markers(cell) if mk[2] == "abs"]
                if rp0 and ab0 and re.search(r"before|after|preced|follow", cell[rp0.end():], re.I):
                    phrase_defs.setdefault(rp0.group(0).lower(), ab0[0][3])
    REFS.clear()
    REFS_AT = {}
    prev_info = None
    sent_year, sent_rel, sent_first, ctx_before, sent_other, sent_chain = {}, {}, {}, {}, {}, {}
    prev_other = False
    named = [mk[3] for s0 in doc.sentences if not FORECAST_KW.search(s0.text)
             for mk in _markers(s0.text) if mk[2] == "abs" and not NON_REPORT_YEAR_RE.search(s0.text[:mk[0]])]
    for s in doc.sentences:
        mk0 = _markers(s.text)
        if ctx_year is None and named and mk0 and mk0[0][2] in ("prev", "next") and not s.in_table:
            same_abs = [mk[3] for mk in mk0 if mk[2] == "abs"]
            ctx_year = same_abs[0] if same_abs else _free_anchor(named, mk0[0][2])
        ctx_before[s.sid] = ctx_year
        sent_chain[s.sid] = ctx_is_rel
        REFS_AT[s.sid] = dict(REFS)
        is_fc = bool(FORECAST_KW.search(s.text))
        mks = [mk for mk in _markers(s.text) if not BASE_PREP.search(s.text[:mk[0]]) and not BASE_FROM.search(s.text[:mk[0]])]
        if mks and mks[0][2] in ("latest", "mid") and any(mk[2] == "abs" for mk in mks):
            mks = [mk for mk in mks if mk[2] not in ("latest", "mid")]
        rel, sy = (ctx_is_rel and not mks and not s.in_table), ctx_year
        if mks and not s.in_table and len(mks) > 1 and mks[0][2] != "abs" and mks[1][2] == "abs" \
                and mks[1][0] - mks[0][1] < 40 and re.match(r"^[\s,(]*(?:the\s+one|that\s+is|i\.e\.|namely|the\s+year|which\s+(?:was|is))?", s.text[mks[0][1]:mks[1][0]], re.I) \
                and not BASE_PREP.search(s.text[:mks[1][0]]) and re.search(r"just|immediately|right|the one|that is|namely", s.text[mks[0][1]:mks[1][1]], re.I):
            mks = mks[1:]
        if mks and not s.in_table:
            k0 = mks[0][2]
            if k0 == "abs":
                sy = mks[0][3]
            elif k0 == "same":
                sy = ctx_year
            elif k0 in ("prevref", "nextref"):
                sy = _resolve(mks[0], ctx_year)
            elif k0 in ("prev", "next") and REL_PHRASE.search(s.text[mks[0][0]:mks[0][1] + 5]) \
                    and REL_PHRASE.search(s.text[mks[0][0]:mks[0][1] + 5]).group(0).lower() in phrase_defs \
                    and re.match(r"^\s*the\s", s.text[mks[0][0]:mks[0][1]], re.I):
                sy = phrase_defs[REL_PHRASE.search(s.text[mks[0][0]:mks[0][1] + 5]).group(0).lower()]
            elif prev_info and prev_info[1] == k0 and not prev_info[2]:
                sy, rel = prev_info[0], True
            elif k0 == "prev" and re.search(r"\b(?:revenue|sales|top line)\b[^.;]{0,40}\b(?:rose|fell|grew|slipped|declined|climbed|increased|decreased|jumped|dropped|edged|dipped)\b[^%;]{0,40}(?:%|per\s?cent|percent)", s.text, re.I) \
                    and not [mk for mk in mks if mk[2] == "abs"]:
                sy = ctx_year
            elif k0 in ("prev", "next") and re.search(r"\b(?:rose|fell|grew|slipped|declined|climbed|increased|decreased|jumped|dropped|edged)\b[^%;]{0,30}(?:%|per\s?cent|percent)|"
                                                       r"\b(?:rise|fall|growth|increase|decline)\s+(?:in\s+revenue\s+)?of\s+[\d.]+\s*(?:%|per)", s.text, re.I) \
                    and [mk for mk in _markers(s.text) if mk[2] == "abs" and BASE_PREP.search(s.text[:mk[0]])]:
                base_mk = [mk for mk in _markers(s.text) if mk[2] == "abs" and BASE_PREP.search(s.text[:mk[0]])][0]
                sy, rel = base_mk[3] + 1, False
            else:
                later_abs = [mk for mk in mks[1:] if mk[2] == "abs"]
                if later_abs and k0 in ("prev", "next"):
                    gap = s.text[mks[0][1]:later_abs[0][0]]
                    lab_txt = s.text[later_abs[0][0]:later_abs[0][1]]
                    if (len(gap) < 15 and re.fullmatch(r"[\s,(]*(?:in|for|i\.e\.|namely)?\s*", gap, re.I)) \
                            or re.search(r"before|after|preced|follow|earlier|later", lab_txt, re.I):
                        sy = later_abs[0][3]
                    else:
                        sy, rel = later_abs[0][3] + (-1 if k0 == "prev" else 1), True
                else:
                    anchor_y = last_abs_year if (ctx_is_rel and last_abs_year is not None) else ctx_year
                    sy, rel = _resolve(mks[0], anchor_y), True
        sent_year[s.sid], sent_rel[s.sid] = sy, rel
        sent_first[s.sid] = mks[0][0] if mks else None
        dm = NAME_DEF.search(s.text)
        if dm and not s.in_table:
            ab_before = [mk for mk in _markers(s.text[:dm.start()]) if mk[2] == "abs"]
            if ab_before:
                phrase_defs[dm.group(1).lower()] = ab_before[-1][3]
        if not s.in_table:
            prev_info = (sy, mks[0][2] if mks else None, bool(s.mentions))
        if not s.in_table and sy is not None and mks and mks[0][2] in ("prev", "next"):
            ph = REL_PHRASE.search(s.text[mks[0][0]:mks[0][1] + 5])
            if ph:
                phrase_year.setdefault(ph.group(0).lower(), []).append((s.sid, sy))
        if not s.in_table:
            for mk in _markers(s.text):
                txt = s.text[mk[0]:mk[1]].lower()
                if mk[2] == "prev":
                    REFS["prevref"] = (sy if sy is not None else ctx_year or 0) - 1 if (sy or ctx_year) else REFS.get("prevref")
                elif mk[2] == "next":
                    REFS["nextref"] = (sy if sy is not None else ctx_year or 0) + 1 if (sy or ctx_year) else REFS.get("nextref")
                elif mk[2] == "abs" and re.search(r"preced|before|prior|earlier", txt):
                    REFS["prevref"] = mk[3]
                elif mk[2] == "abs" and re.search(r"follow|after|later", txt):
                    REFS["nextref"] = mk[3]
            if mks and mks[0][2] == "prev" and not BASE_PREP.search(s.text[:mks[0][0]]):
                REFS["prevref"] = sy
            if mks and mks[0][2] == "next" and not BASE_PREP.search(s.text[:mks[0][0]]):
                REFS["nextref"] = sy
        if sy is not None and not s.in_table and not is_fc:
            if mks or sy != ctx_year:
                ctx_is_rel = rel
            ctx_year = sy
            if mks and mks[0][2] == "abs":
                last_abs_year = sy
            abs_all = [mk for mk in mks if mk[2] == "abs"]
            if len(abs_all) > 1 and mks[0][2] == "abs":
                ctx_year = last_abs_year = abs_all[-1][3]
        o = has_other(s.text) or (prev_other and re.match(r"^\W*(?:(?:in|for|during)\b[^,]{0,40},?\s*)?(?:it|its|the rival|the competitor)\b", s.text, re.I)
                                  and not own_rx.search(s.text))
        sent_other[s.sid] = bool(o)
        prev_other = bool(o) if not s.in_table else prev_other

    heading_of_line, cur_head = {}, ""
    first_nonblank = next((i for i, l in enumerate(doc.lines) if l.strip()), 0)
    for li, line in enumerate(doc.lines):
        hm = re.match(r"^\s*\*\*(.+?)\*\*\s*:?\s*(?:\([^)]*\))?\s*$", line) or re.match(r"^\s*\*([^*]{3,60})\*\s*$", line)
        if hm and li != first_nonblank and len(hm.group(1).split()) <= 9:
            cur_head = hm.group(1)
        elif hm and li == first_nonblank:
            cur_head = ""
        elif not line.strip():
            pass
        heading_of_line[li] = cur_head
    sent_fc = {}
    for k, s0 in enumerate(doc.sentences):
        fc = bool(FORECAST_KW.search(s0.text))
        nxt = doc.sentences[k + 1].text if k + 1 < len(doc.sentences) else ""
        prv = doc.sentences[k - 1].text if k > 0 else ""
        if FORECAST_NEXT.search(nxt):
            fc = True
        if s0.text.lstrip().startswith("A:") and prv.lstrip().startswith("Q:") and FORECAST_KW.search(prv):
            fc = True
        sent_fc[s0.sid] = fc
    facts = []
    last_meas = None
    tbl_year, tbl_phrase, tbl_row_year = {}, {}, {}
    for m in doc.mentions:
        sent = m.sent
        head = heading_of_line.get(m.line, "")
        REFS.clear(); REFS.update(REFS_AT.get(m.sent_id, {}))
        if m.in_table:
            label_cells = [c for c in m.row_cells[1:max(m.cell_idx, 1)]
                           if not re.search(r"₹|\bRs\b|\bINR\b|%|per\s?cent|lakh|crore|\bcr\b|million|billion", c, re.I)]
            cell_before = m.cell.split(m.raw)[0] if m.raw and m.raw in m.cell else ""
            lab = f"{m.row_label if m.cell_idx > 0 else ''} {' '.join(label_cells)} {m.col_header} {cell_before}".strip()
            labs = lab + " " + m.table_header
        else:
            lab, labs = None, None
        left = clean_left(m.left)
        ctx = lab if m.in_table else left
        kind = "money" if m.money else ("pct" if m.pct else "count")
        meas = None
        if kind == "money":
            cands = []
            for name, rx in (("rev", REV_KW), ("opex", OPEX_KW), ("op", OP_KW), ("net", NET_KW), ("totexp", TOTEXP_KW),
                             ("mcap", MCAP_KW), ("capex", CAPEX_KW)):
                for mt in rx.finditer(ctx):
                    cands.append((mt.start() if m.in_table else -mt.end(), name))
            if not cands and not m.in_table:
                for name, rx in (("rev", REV_KW), ("opex", OPEX_KW), ("op", OP_KW), ("net", NET_KW), ("totexp", TOTEXP_KW),
                                 ("mcap", MCAP_KW), ("capex", CAPEX_KW)):
                    for mt in rx.finditer(m.left):
                        cands.append((-mt.end(), name))
            if m.in_table and not cands:
                corner_c = m.table_header.split("|")[0].strip() if m.table_header else ""
                hits = [name for name, rx in (("rev", REV_KW), ("opex", OPEX_KW), ("op", OP_KW)) if rx.search(corner_c)]
                if len(hits) == 1:
                    cands = [(0, hits[0])]
            if m.in_table and not cands:
                intro = next((x for x in reversed(doc.sentences[:m.sent_id]) if not x.in_table), None)
                if intro is not None and m.para - intro.para <= 1:
                    hits = [name for name, rx in (("rev", REV_KW), ("opex", OPEX_KW), ("op", OP_KW)) if rx.search(intro.text)]
                    if len(hits) == 1:
                        cands = [(0, hits[0])]
            if m.in_table and not cands:
                outro = next((x for x in doc.sentences[m.sent_id + 1:] if not x.in_table), None)
                if outro is not None and outro.para - m.para <= 1 and re.search(r"\btable\b|\bthese\b|\babove\b|\bfigures\b", outro.text, re.I):
                    hits = [name for name, rx in (("rev", REV_KW), ("opex", OPEX_KW), ("op", OP_KW)) if rx.search(outro.text)]
                    if len(hits) == 1:
                        cands = [(0, hits[0])]
            mr = next((name for rx, name in MONEY_RIGHT if rx.search(m.right)), None) if not m.in_table else None
            last_cl = re.split(r",\s*(?:and|while|whereas|but)\b|;", clean_left(m.left))[-1] if not m.in_table else ""
            subj_kw = None
            if not m.in_table and re.search(r"\b(?:they|these|it)\s+(?:were|was|had\s+been|amounted|came|stood|totalled|totaled|ran)\b", last_cl, re.I) \
                    and not any(rx.search(last_cl) for rx in (REV_KW, OPEX_KW, OP_KW, NET_KW, TOTEXP_KW, MCAP_KW, CAPEX_KW)):
                hits = [(mt.start(), name) for name, rx in (("rev", REV_KW), ("opex", OPEX_KW), ("op", OP_KW), ("net", NET_KW), ("totexp", TOTEXP_KW))
                        for mt in [rx.search(sent)] if mt]
                subj_kw = min(hits)[1] if hits else None
            if mr:
                meas = mr
            elif subj_kw:
                meas = subj_kw
            elif OPEX_RIGHT.search(m.right):
                meas = "opex"
            elif cands:
                meas = sorted(cands)[0][1]
            if meas == "rev" and OPEX_KW.search(near_right(m.right) or ""):
                pass
        elif kind == "pct":
            seg = ctx if m.in_table else re.split(r";", ctx)[-1]
            rn = near_right(m.right)
            g_pos = max([x.end() for x in UP_KW.finditer(seg)] + [x.end() for x in DOWN_KW.finditer(seg)] +
                        [x.end() for x in re.finditer(r"growth", seg, re.I)] + [-1])
            o_pos = max([x.end() for x in OPEX_KW.finditer(seg)] + [x.end() for x in re.finditer(
                r"absorb\w*|consum\w*|cost\s+(?:base|share|ratio)|expense\s+(?:ratio|share)|ran at|stood at|held at|\btook\b|equal to|represented|"
                r"share of (?:that year's )?revenue|to revenue", seg, re.I)] + [-1])
            if re.match(r"^\s*of\s+(?:that\s+year's\s+|the\s+|its\s+|that\s+)?(?:(?:fiscal\s+|FY\s?)?\d{2,4}(?:-\d{2})?\s+)?(?:revised\s+)?(?:revenue|sales|turnover|it\b|top line)", rn, re.I):
                meas = "opex_pct"
            elif g_pos >= 0 or o_pos >= 0:
                meas = "growth" if g_pos > o_pos else "opex_pct"
                clause = re.split(r",\s*(?:and|while|but)\b|;|\band\s+that\b", seg)[-1] if not m.in_table else seg
                if meas == "growth" and not (REV_KW.search(clause) or re.search(r"growth|top line|added", clause, re.I) or m.in_table) \
                        and not (re.search(r"\bit\s+(?:had\s+)?(?:rose|grew|increased|climbed|fell|declined|slipped|dropped|jumped|edged|moved|expanded)", clause, re.I)
                                 and facts and facts[-1]["meas"] == "rev" and m.sent_id - facts[-1]["m"].sent_id <= 1):
                    meas = "opex_pct" if re.search(r"cost|expense", clause, re.I) else None
            if meas is None and m.idx_in_sent > 0 and facts and facts[-1]["meas"] in ("opex_pct", "growth") and len(m.left) < 90:
                meas = facts[-1]["meas"]
            if meas is None and m.idx_in_sent == 0 and facts and facts[-1]["meas"] in ("opex_pct", "growth") \
                    and facts[-1]["m"].para == m.para and facts[-1]["m"].pct \
                    and re.search(r"\b(?:it|they|that|this|these)\b", m.left, re.I):
                meas = facts[-1]["meas"]
        status = revision_status(m.left, m.row_label if m.in_table else "")
        if m.in_table and re.search(r"original|superseded|first reported", lab or "", re.I) and not re.search(r"revised|replaces", lab or "", re.I):
            status = "old"
        if meas is None and status == "new" and last_meas:
            meas = last_meas
        if meas is None and kind == "money" and not m.in_table and re.search(r"\b(?:booked|earned|posted|recorded|reported|generated)\s*$", clean_left(m.left)[-25:], re.I) \
                and REV_KW.search(sent):
            meas = "rev"
        if meas == "opex" and not m.in_table and TOTEXP_KW.search(sent):
            seg = re.split(r";", m.left)[-1]
            has_tot, has_op = bool(TOTEXP_KW.search(seg)), bool(OPEX_KW.search(seg))
            if has_tot and not has_op:
                meas = "totexp"
            elif has_tot and has_op and re.search(r"(?:different|distinct|separate|broader|wider|not)\b[^.]{0,80}operating[\s-]+(?:expense|cost)", seg, re.I):
                meas = "totexp"
        if meas is None and kind == "money" and not m.in_table and re.search(
                r"\b(?:earmarked|set\s+aside|allocated|budgeted|plans?\s+to\s+(?:spend|invest)|planned|committed|will\s+invest|to\s+invest)\b[^.;]{0,25}$",
                m.left, re.I):
            meas = "capex"
        if meas is None and kind == "money" and not m.in_table:
            lc = clean_left(m.left)[-60:]
            if re.search(r"\b(?:they|these)\s+(?:were|had\s+been|amounted|came|stood|totalled|totaled|ran|rose|fell|climbed|eased)\b", lc, re.I) \
                    and not any(rx.search(lc) for rx in (REV_KW, OP_KW, NET_KW, TOTEXP_KW)):
                meas = "opex"
            elif re.search(r"\b(?:it|revenue)\s+(?:had\s+)?(?:grown|grew|rose|climbed|increased|reached|stood|was|came|moved)\b[^.;]*$", lc, re.I) \
                    and not any(rx.search(lc) for rx in (OPEX_KW, OP_KW, NET_KW, TOTEXP_KW)) \
                    and not (facts and facts[-1]["m"].sent_id == m.sent_id and facts[-1]["meas"] in ("opex", "op")):
                meas = "rev"
            elif re.search(r"\b(?:we|the\s+company|the\s+group|it|\w+)\s+(?<!first\s)(?<!originally\s)(?<!initially\s)(?:booked|reported|posted|recorded|earned)\s*$", lc, re.I) \
                    and not re.search(r"(?:first|originally|initially|earlier)\s+(?:reported|posted|recorded)\s*$", lc, re.I) \
                    and not any(rx.search(lc) for rx in (OPEX_KW, OP_KW, NET_KW, TOTEXP_KW)) and not CAPEX_KW.search(lc):
                meas = "rev"
            elif status in ("old", "new") and facts and facts[-1]["meas"] in ("rev", "opex", "op") \
                    and facts[-1]["m"].para == m.para and m.sent_id - facts[-1]["m"].sent_id <= 1 \
                    and not any(rx.search(lc) for rx in (REV_KW, OPEX_KW, OP_KW, NET_KW, TOTEXP_KW)):
                meas = facts[-1]["meas"]
        if meas is None and kind == "money" and head and status != "new":
            same_sent_prev = facts and facts[-1]["m"].sent_id == m.sent_id and facts[-1]["meas"]
            if not same_sent_prev:
                for name, rx in (("rev", REV_KW), ("opex", OPEX_KW), ("op", OP_KW), ("net", NET_KW), ("totexp", TOTEXP_KW)):
                    if rx.search(head):
                        meas = name
                        break
        any_kw = any(rx.search(clean_left(m.left)) for rx in (REV_KW, OPEX_KW, OP_KW, NET_KW, TOTEXP_KW, MCAP_KW, CAPEX_KW))
        if (meas is None and kind != "count" and facts and facts[-1]["meas"] and facts[-1]["meas"] not in ("mcap", "capex")
                and (facts[-1]["m"].money == m.money) and not any_kw and not m.in_table and not facts[-1]["m"].in_table):
            same_sent = facts[-1]["m"].sent_id == m.sent_id
            prev_sent_same_para = (facts[-1]["m"].para == m.para and m.idx_in_sent == 0)
            pron = re.search(r"\b(?:it|they|this|these|that|the figure|that figure)\s+(?:had\s+|has\s+|have\s+)?(?:\w+\s+){0,2}?"
                             r"(?:rose|fell|grew|was|were|stood|reached|came|climbed|slipped|declined|increased|decreased|moved|"
                             r"eased|dropped|jumped|edged|brought|back|amounted|totalled|totaled)\b", m.left, re.I)
            if same_sent or (prev_sent_same_para and (pron or re.match(r"^\W*(?:(?:for|in|during)\b[^,]{0,40},?\s*)?(?:they|it|this|these|the figure|that figure)\b", sent, re.I))):
                meas = facts[-1]["meas"]
        if (meas is None and kind == "money" and facts and facts[-1]["meas"] in ("opex_pct", "growth") and not m.in_table
                and facts[-1]["m"].para == m.para and m.sent_id - facts[-1]["m"].sent_id <= 1
                and re.search(r"\b(?:they|it)\s+(?:were|was|stood|came|amounted|reached|totalled)\b", m.left, re.I) and not any_kw):
            meas = "opex" if facts[-1]["meas"] == "opex_pct" else "rev"
        year, rel, rel_dir = None, False, 0
        use = None
        unanchored = False
        pa = []
        sid = m.sent_id
        if m.in_table:
            pm = _markers(lab) or _markers(m.table_header)
            pa = [mk for mk in pm if mk[2] == "abs"]
            prev_rows = [v for (pp, ln), v in tbl_row_year.items() if pp == m.para and ln < m.line]
            anchor = prev_rows[-1] if prev_rows else ctx_before.get(sid)
            prev_sent = next((x for x in reversed(doc.sentences[:sid]) if not x.in_table), None)
            rel_phrase = re.sub(r"[^a-z ]", "", (m.row_label or "").lower()).strip()
            rp = REL_PHRASE.search(lab)
            rpk = rp.group(0).lower() if rp else None
            non_base = [mk for mk in pm if not BASE_PREP.search(lab[:mk[0]])]
            if not non_base and heading_of_line.get(m.line) and _markers(heading_of_line.get(m.line, "")):
                hm_ = [mk for mk in _markers(heading_of_line[m.line]) if mk[2] == "abs"]
                if hm_:
                    year = hm_[0][3]
                    pa = []
                    pm = []
            if year is None and not pm and ctx_before.get(sid) is not None and not FORECAST_KW.search(lab):
                year = ctx_before.get(sid)
            if year is not None:
                pass
            elif pa:
                year = pa[0][3]
            elif pm and rpk and rpk in tbl_phrase:
                year = tbl_phrase[rpk]
            elif pm and not _markers(f"{m.row_label} {' '.join(label_cells)}") and _markers(m.col_header) \
                    and [mk for mk in _markers(m.table_header) if mk[2] == "abs"]:
                hdr_years = [mk[3] for mk in _markers(m.table_header) if mk[2] == "abs"]
                k_col = _markers(m.col_header)[0][2]
                year = (min(hdr_years) - 1) if k_col == "prev" else ((max(hdr_years) + 1) if k_col == "next" else None)
                rel = False
            elif pm and prev_rows:
                year = anchor if pm[0][2] == "same" else _resolve(pm[0], anchor)
                rel = pm[0][2] != "same"
            elif pm and rpk and rpk in phrase_year and [v for v in phrase_year[rpk] if v[0] < sid]:
                year = [v for v in phrase_year[rpk] if v[0] < sid][-1][1]
            elif pm and prev_sent is not None and re.search(r"\btable\b", prev_sent.text, re.I) \
                    and _markers(prev_sent.text) and sent_year.get(prev_sent.sid) is not None and m.para - prev_sent.para <= 2:
                year = sent_year[prev_sent.sid]
            elif pm:
                if anchor is None and named and pm[0][2] in ("prev", "next"):
                    anchor = _free_anchor(named, pm[0][2])
                    unanchored = True
                year = anchor if pm[0][2] == "same" else _resolve(pm[0], anchor)
                rel = pm[0][2] != "same"
            if year is not None:
                tbl_year[m.para] = year
                tbl_row_year.setdefault((m.para, m.line), year)
                rp = REL_PHRASE.search(lab)
                if rp and pa:
                    tbl_phrase.setdefault(rp.group(0).lower(), year)
        else:
            sy = sent_year.get(sid)
            rn = near_right(m.right)
            left_start = m._s - len(m.left)
            mk_r = [(m._e + mk[0], mk) for mk in _markers(rn)]
            mk_l = [(left_start + mk[0], mk) for mk in _markers(m.left) if not BASE_PREP.search(m.left[:mk[0]])]
            use = mk_r[0] if mk_r else (mk_l[-1] if mk_l else None)
            wm = re.search(r",?\s*(?:whose\b|when\s+(?:we|it|they|the\s+company|revenue|sales|operating\s+(?:expenses|costs)|expenses|costs|the\s+ratio|the\s+figure|the\s+cost\s+line)\s+(?:had\s+)?"
                           r"(?:booked|recorded|earned|posted|reported|was|were|stood|came|amounted|absorbed|consumed|ran|totalled|totaled))[^,;]*$", m.left, re.I)
            if wm:
                pre_whose = m.left[:wm.start()]
                mk_w = _markers(pre_whose)
                if mk_w:
                    use = (left_start + mk_w[-1][0], mk_w[-1])
            if use is None:
                year, rel = sy, sent_rel.get(sid, False)
                if facts and facts[-1]["m"].sent_id == sid and facts[-1].get("local_mk") and facts[-1]["year"] is not None:
                    year, rel = facts[-1]["year"], facts[-1]["rel"]
            else:
                pos, mk = use
                if mk[2] == "abs":
                    year = mk[3]
                elif mk[2] == "same":
                    year, rel = sy, sent_rel.get(sid, False)
                elif sent_first.get(sid) is not None and pos <= sent_first[sid] + 2:
                    year, rel = sy, sent_rel.get(sid, False)
                else:
                    prev_y = facts[-1]["year"] if (facts and facts[-1]["m"].sent_id == sid and facts[-1]["year"]) else sy
                    year, rel = _resolve(mk, prev_y), True
                rel_dir = {"prev": -1, "next": 1}.get(mk[2], 0)
        base_year = None
        if meas == "growth" and not m.in_table:
            after = m.right
            mk_after = _markers(after)
            if mk_after:
                pre = after[:mk_after[0][0]]
                if BASE_PREP.search(pre):
                    k_after = mk_after[0][2]
                    if k_after == "same":
                        b = ctx_before.get(m.sent_id)
                    elif k_after in ("prevref", "nextref"):
                        b = REFS_AT.get(m.sent_id, {}).get(k_after, _resolve(mk_after[0], ctx_before.get(m.sent_id)))
                    else:
                        b = _resolve(mk_after[0], sent_year.get(m.sent_id) if k_after != "abs" else None)
                        php = REL_PHRASE.search(after[mk_after[0][0]:mk_after[0][1] + 5])
                        if k_after in ("prev", "next") and php and php.group(0).lower() in phrase_year:
                            earlier_defs = [v for v in phrase_year[php.group(0).lower()] if v[0] < m.sent_id]
                            if earlier_defs:
                                b = earlier_defs[-1][1]
                    base_year = b
                    mk_before = [mk for mk in _markers(m.left) if mk[2] == "abs"]
                    if mk_before:
                        year = mk_before[-1][3]
                    elif len(mk_after) > 1 and re.search(r"\bin\s*$", after[:mk_after[1][0]][-6:]) \
                            and not re.search(r"[,;]|\band\b", after[mk_after[0][1]:mk_after[1][0]]):
                        year = _resolve(mk_after[1], b)
                    elif b is not None:
                        year = b + 1
                    if len(mk_after) >= 2 and re.search(r"\bin\s+$", after[:mk_after[0][0]]) is None:
                        pass
                elif re.search(r"\bin\s+(?:the\s+)?$", pre) and len(mk_after) >= 2:
                    pre2 = after[mk_after[0][1]:mk_after[1][0]]
                    year = _resolve(mk_after[0], sent_year.get(m.sent_id))
                    if BASE_PREP.search(pre2):
                        base_year = _resolve(mk_after[1], year)
        if meas == "growth" and m.in_table:
            pm = _markers(lab)
            base_mk = [mk for mk in pm if BASE_PREP.search(lab[:mk[0]])]
            main_mk = [mk for mk in pm if mk not in base_mk]
            if base_mk:
                base_year = _resolve(base_mk[0], year) if base_mk[0][2] != "abs" else base_mk[0][3]
                if main_mk:
                    year = main_mk[0][3] if main_mk[0][2] == "abs" else _resolve(main_mk[0], base_year)
                elif base_year is not None:
                    year = base_year + 1
            elif len(pm) >= 2:
                year, base_year = _resolve(pm[0], None), _resolve(pm[1], None)
                if year is not None and base_year is not None and year < base_year:
                    year, base_year = base_year, year
            if year is not None:
                tbl_year[m.para] = year
                rp2 = REL_PHRASE.search(lab)
                if rp2 and main_mk and main_mk[0][2] != "abs":
                    tbl_phrase[rp2.group(0).lower()] = year
        sign = 1
        if meas == "growth":
            seg = (m.left[-60:] + " " + near_right(m.right)) if not m.in_table else f"{lab} {m.cell}"
            ups = [x.end() for x in UP_KW.finditer(seg)]
            downs = [x.end() for x in DOWN_KW.finditer(seg)]
            if downs and (not ups or max(downs) > max(ups)):
                sign = -1
        if m.in_table:
            corner = m.table_header.split("|")[0].strip() if m.table_header else ""
            other = has_other(lab) or has_other(m.row_label) or has_other(corner) or (has_other(head) and not own_rx.search(lab))
            if not other and not REV_KW.search(lab) and not OPEX_KW.search(lab) and not OP_KW.search(lab):
                intro_t = next((x.text for x in reversed(doc.sentences[:m.sent_id]) if not x.in_table), "")
                if has_other(intro_t) and not own_rx.search(intro_t):
                    other = True
        else:
            other = sent_other[m.sent_id] or (has_other(head) and not own_rx.search(sent))
            if other and oth_re is not None and not head:
                first_oth = oth_re.search(sent)
                if first_oth and first_oth.start() > m._e and not re.match(r"^\W*(?:[QA]:\s*)?(?:it|its|the\s+rival|the\s+competitor|they|their)\b", sent, re.I):
                    other = False
            if other and own_rx.search(m.left) and not has_other(m.left):
                other = False
        forecast = bool(FORECAST_KW.search(lab)) if m.in_table else sent_fc.get(m.sent_id, False)
        value = m.value
        if meas == "op" and LOSS_KW.search((lab or "") if m.in_table else m.left[-40:]):
            value = -value
        if rel and rel_dir == 0 and sent_rel.get(sid):
            rel_dir = 1
        local_abs = bool((m.in_table and pa) or (not m.in_table and use is not None and use[1][2] == "abs"))
        f = dict(meas=meas, value=value, year=year, rel=rel, rel_dir=rel_dir, unanchored=unanchored, local_abs=local_abs, local_mk=(not m.in_table and use is not None), chain=sent_chain.get(m.sent_id, False) and not m.in_table, base_year=base_year, sign=sign, status=status, other=other,
                 forecast=forecast, raw=m.raw, m=m)
        facts.append(f)
        if meas and status == "old":
            last_meas = meas
        elif meas:
            last_meas = meas
    own_f = [f for f in facts if not f["other"] and not f["forecast"] and f["status"] != "old" and f["meas"] and f["year"]]
    expl_years = [f["year"] for f in own_f if f["year"] < 5000]
    if any(f["year"] >= 5000 for f in own_f) and expl_years:
        latest_y = max(expl_years) + 1
        for f in own_f:
            if f["year"] >= 5000:
                f["year"] = f["year"] - LATEST + latest_y
            if f.get("base_year") is not None and f["base_year"] >= 5000:
                f["base_year"] = f["base_year"] - LATEST + latest_y
    own_f = [f for f in own_f if f["year"] < 5000]
    expl = sorted({f["year"] for f in own_f if not f["rel"] and f["meas"] in ("rev", "opex", "op", "opex_pct", "growth")})
    if expl:
        gaps = [y for y in range(expl[0], expl[-1]) if y not in expl]
        rel_out = [f for f in own_f if f["rel"] and (f["year"] < expl[0] or f["year"] > expl[-1])]
        for f in own_f:
            if f.get("unanchored") and gaps:
                f["year"] = gaps[0]
        if len(gaps) == 1 and rel_out and len({f["year"] for f in rel_out}) == 1:
            for f in rel_out:
                f["year"] = gaps[0]
    for f in own_f:
        if f["rel"]:
            twin = [g for g in own_f if not g["rel"] and g["meas"] == f["meas"] and g["year"] != f["year"]
                    and abs(g["value"] - f["value"]) <= 1e-6 * max(1.0, abs(f["value"]))]
            if twin:
                f["year"], f["rel"] = twin[0]["year"], False
    explicit = {}
    for f in own_f:
        if not f["rel"]:
            explicit.setdefault(f["year"], set()).add(f["meas"])
    if explicit:
        lo, hi = min(explicit), max(explicit)
        expl_vals = {}
        for g in own_f:
            if not g["rel"]:
                expl_vals.setdefault((g["year"], g["meas"]), []).append(g["value"])
        for f in own_f:
            same_fact = any(abs(v - f["value"]) <= 1e-6 * max(1.0, abs(v)) for v in expl_vals.get((f["year"], f["meas"]), []))
            if f["rel"] and f["meas"] in explicit.get(f["year"], set()) and not same_fact:
                chain = f.get("chain", False)
                fwd = (f.get("rel_dir", 1) < 0) if chain else (f.get("rel_dir", 1) >= 0)
                for d in ((1, -1, 2, -2) if fwd else (-1, 1, -2, 2)):
                    y2 = f["year"] + d
                    if lo <= y2 <= hi + (1 if d > 0 and not chain else 0) and f["meas"] not in explicit.get(y2, set()):
                        old_y = f["year"]
                        for g in own_f:
                            if g["rel"] and g["m"].sent_id == f["m"].sent_id and g["year"] == old_y:
                                g["year"] = y2
                        break
    tab, actual_years, ops, t = _build(own_f)
    repaired = None
    if ops is None and actual_years:
        weak = [f for f in own_f if f["meas"] in ("rev", "opex", "opex_pct", "op", "growth") and not f.get("local_abs")]
        weak.sort(key=lambda f: (not f["rel"], f["m"].sent_id))
        tried = set()
        cands = []
        for f in weak:
            key = (f["m"].sent_id, f["year"])
            if key in tried:
                continue
            tried.add(key)
            group = [g for g in own_f if g["m"].sent_id == f["m"].sent_id and g["year"] == f["year"] and not g.get("local_abs")]
            for d in (1, -1):
                for g in group:
                    g["year"] += d
                tab2, ay2, ops2, t2 = _build(own_f)
                if ops2 is not None:
                    n_conf = sum(len(tab2.get(y, {}).get("_conflicts", [])) for y in (t2 - 2, t2 - 1, t2))
                    cands.append(dict(raw=f["m"].raw, d=d, ops=ops2, t=t2, rel=f["rel"], n_conf=n_conf, size=len(group),
                                      jumps=_rev_jumps({y: v for y, v in tab2.items() if t2 - 2 <= y <= t2})))
                    if repaired is None:
                        tab, actual_years, ops, t = tab2, ay2, ops2, t2
                        repaired = (f["m"].raw, d)
                for g in group:
                    g["year"] -= d
        if repaired is None:
            by_key = {}
            for f in own_f:
                if f["meas"] in ("rev", "opex", "opex_pct", "op") and f["status"] != "new":
                    by_key.setdefault((f["year"], f["meas"]), []).append(f)
            clashing = [f for v in by_key.values() if len({g["value"] for g in v}) > 1 for f in v]
            for f in clashing:
                for d in (-1, 1):
                    f["year"] += d
                    tab2, ay2, ops2, t2 = _build(own_f)
                    if ops2 is not None:
                        n_conf = sum(len(tab2.get(y, {}).get("_conflicts", [])) for y in (t2 - 2, t2 - 1, t2))
                        cands.append(dict(raw=f["m"].raw, d=d, ops=ops2, t=t2, rel=f["rel"], n_conf=n_conf, size=1, clash=True, fact=f,
                                          jumps=_rev_jumps(tab2)))
                    f["year"] -= d
            if not cands:
                groups = {}
                for f in own_f:
                    if f["meas"] in ("rev", "opex", "opex_pct", "op", "growth"):
                        groups.setdefault((f["m"].sent_id, f["year"]), []).append(f)
                for (sid_, y_), grp in groups.items():
                    for d in (-1, 1):
                        for g in grp:
                            g["year"] += d
                        tab2, ay2, ops2, t2 = _build(own_f)
                        if ops2 is not None:
                            n_conf = sum(len(tab2.get(y, {}).get("_conflicts", [])) for y in (t2 - 2, t2 - 1, t2))
                            cands.append(dict(raw=grp[0]["m"].raw, d=d, ops=ops2, t=t2, rel=grp[0]["rel"], n_conf=n_conf, size=len(grp),
                                              clash=True, group=grp, jumps=_rev_jumps({y: v for y, v in tab2.items() if t2 - 2 <= y <= t2})))
                        for g in grp:
                            g["year"] -= d
            if not cands:
                years_all = sorted({f["year"] for f in own_f if f["meas"] in ("rev", "opex", "opex_pct", "op", "growth")})
                for y_ in years_all:
                    grp = [f for f in own_f if f["year"] == y_ and f["meas"] in ("rev", "opex", "opex_pct", "op", "growth")]
                    for d in (-1, 1):
                        if any(f["year"] == y_ + d for f in own_f if f["meas"] in ("rev", "opex", "opex_pct", "op")):
                            continue
                        for g in grp:
                            g["year"] += d
                        tab2, ay2, ops2, t2 = _build(own_f)
                        if ops2 is not None:
                            n_conf = sum(len(tab2.get(y, {}).get("_conflicts", [])) for y in (t2 - 2, t2 - 1, t2))
                            cands.append(dict(raw=grp[0]["m"].raw, d=d, ops=ops2, t=t2, rel=grp[0]["rel"], n_conf=n_conf, size=len(grp),
                                              clash=True, group=grp, jumps=_rev_jumps({y: v for y, v in tab2.items() if t2 - 2 <= y <= t2})))
                        for g in grp:
                            g["year"] -= d
            if cands:
                best = min(cands, key=lambda c: (c["n_conf"], c["jumps"][0], c["jumps"][1]))
                if "group" in best:
                    for g in best["group"]:
                        g["year"] += best["d"]
                    best["fact"] = {"year": 0}
                best["fact"]["year"] += best["d"]
                tab, actual_years, ops, t = _build(own_f)
                repaired = (best["raw"], best["d"])
                for c in cands:
                    c.pop("fact", None)
                    c.pop("group", None)
    out = {"own": own, "years": actual_years, "table": tab}
    if actual_years:
        out["last_year"] = t
        if ops is not None:
            out["OP1"], out["OP2"], out["OP3"] = ops
            if repaired:
                out["repaired"] = repaired
                out["repair_cands"] = cands
    if debug:
        print(f"  own={own!r} others={others}")
        for f in facts:
            m = f["m"]
            print(f"  {str(f['meas']):8s} {f['value']:>16,.2f} y={f['year']} b={f['base_year']} sg={f['sign']:+d} st={f['status'] or '-':3s} "
                  f"oth={int(f['other'])} fc={int(f['forecast'])} {f['raw'][:18]!r:20s} "
                  + (f"«{m.left[-50:]}» ‹{m.right[:30]}›" if not m.in_table else f"[{' | '.join(m.row_cells)} || {m.col_header}]"))
        for y in sorted(tab):
            print(f"   {y}: " + ", ".join(f"{k}={v:,.2f}" if isinstance(v, float) else f"{k}={v}" for k, v in tab[y].items()))
        print("  =>", {k: v for k, v in out.items() if k != "table"})
    return out


def _rev_jumps(tab):
    import math
    ys = sorted(y for y in tab if tab[y].get("rev", 0) > 0)
    bad, tot = 0, 0.0
    for a, b in zip(ys, ys[1:]):
        if b == a + 1:
            r = math.log(tab[b]["rev"] / tab[a]["rev"])
            bad += r > 0.32 or r < -0.12
            tot += abs(r)
    for y, d in tab.items():
        if d.get("rev", 0) > 0 and "opex" in d:
            q = d["opex"] / d["rev"]
            bad += q < 0.60 or q > 1.10
    return bad, tot


def _build(own_f):
    tab = {}
    alts = {}
    for f in own_f:
        d = tab.setdefault(f["year"], {})
        k = f["meas"]
        if k in ("rev", "opex") and f["status"] != "new":
            alts.setdefault((f["year"], k), []).append(f["value"])
        if k == "growth":
            d["growth"] = f["sign"] * f["value"]
            if f["base_year"] is not None:
                d["growth_base"] = f["base_year"]
        else:
            if k in d and f["status"] != "new":
                d.setdefault("_dups", []).append(k)
                if k in d.get("_new", []):
                    continue
                if abs(d[k] - f["value"]) > 1e-6 * max(1.0, abs(d[k])):
                    d.setdefault("_conflicts", []).append(("dup", k))
            d[k] = f["value"]
            if f["status"] == "new":
                d.setdefault("_new", []).append(k)
    years = sorted(tab)
    explicit_rev = {y for y in tab if "rev" in tab[y]}
    for y in years:
        d = tab[y]
        g, b = d.get("growth"), d.get("growth_base", y - 1)
        if g is not None and y in explicit_rev and b in explicit_rev and \
                abs(tab[b]["rev"] * (1 + g / 100) - d["rev"]) > 0.01 * abs(d["rev"]):
            d.setdefault("_conflicts", []).append(("growth", "rev"))
        if "op" in d and "rev" in d and "opex" in d and abs(d["rev"] - d["opex"] - d["op"]) > 0.01 * max(abs(d["op"]), 1e5):
            d.setdefault("_conflicts", []).append(("op", "rev-opex"))
        if "opex" in d and "opex_pct" in d and "rev" in d and abs(d["rev"] * d["opex_pct"] / 100 - d["opex"]) > 0.01 * abs(d["opex"]):
            d.setdefault("_conflicts", []).append(("opex", "pct"))
    def ratio_ok(rev, opex):
        return rev > 0 and 0.60 <= opex / rev <= 1.10

    def jump_ok(a, b):
        import math
        return a > 0 and b > 0 and -0.25 <= math.log(b / a) <= 0.32

    for (y, k), vals in alts.items():
        d = tab[y]
        if k in d.get("_new", []) or len({round(v, 3) for v in vals}) < 2:
            continue
        def score(v):
            sc = 0
            if k == "opex" and "rev" in d:
                sc += not ratio_ok(d["rev"], v)
            if k == "rev":
                if "opex" in d:
                    sc += not ratio_ok(v, d["opex"])
                if y - 1 in tab and "rev" in tab[y - 1] and (y - 1, "rev") not in alts:
                    sc += not jump_ok(tab[y - 1]["rev"], v)
                if y + 1 in tab and "rev" in tab[y + 1] and (y + 1, "rev") not in alts:
                    sc += not jump_ok(v, tab[y + 1]["rev"])
            return sc
        best = min(vals, key=score)
        if score(d[k]) > score(best):
            d[k] = best
            d.setdefault("_resolved", []).append(("dup", k))
    for y in years:
        d = tab[y]
        if "opex" in d and "opex_pct" in d and "rev" in d and "opex" not in d.get("_new", []) \
                and not ratio_ok(d["rev"], d["opex"]) and 0.60 <= d["opex_pct"] / 100 <= 1.10:
            del d["opex"]
            d.setdefault("_resolved", []).append(("opex", "pct"))
        g, b = d.get("growth"), d.get("growth_base", y - 1)
        if g is not None and "rev" in d and b in tab and "rev" in tab[b] and "rev" not in d.get("_new", []):
            rg = tab[b]["rev"] * (1 + g / 100)
            if abs(rg - d["rev"]) > 0.01 * abs(d["rev"]) and not jump_ok(tab[b]["rev"], d["rev"]) and jump_ok(tab[b]["rev"], rg):
                d["rev"] = rg
                d.setdefault("_resolved", []).append(("growth", "rev"))
    for _ in range(3):
        for y in years:
            d = tab[y]
            g = d.get("growth")
            if g is None:
                continue
            b = d.get("growth_base", y - 1)
            if "rev" not in d and b in tab and "rev" in tab[b]:
                d["rev"] = tab[b]["rev"] * (1 + g / 100)
            if "rev" in d and (b not in tab or "rev" not in tab[b]):
                tab.setdefault(b, {})["rev"] = d["rev"] / (1 + g / 100)
        years = sorted(tab)
    for y in years:
        d = tab[y]
        if "op" not in d:
            if "rev" in d and "opex" in d:
                d["op"] = d["rev"] - d["opex"]
            elif "rev" in d and "opex_pct" in d:
                d["op"] = d["rev"] * (1 - d["opex_pct"] / 100)
    actual_years = sorted(y for y in tab if any(k in tab[y] for k in ("rev", "opex", "op", "opex_pct")))
    if not actual_years:
        return tab, actual_years, None, None
    t = actual_years[-1]
    ops = [tab.get(y, {}).get("op") for y in (t - 2, t - 1, t)]
    return tab, actual_years, (ops if all(v is not None for v in ops) else None), t


def _ctx_for_rel(doc, m, sent_year):
    return sent_year.get(m.sent_id)


if __name__ == "__main__":
    import pandas as pd
    df = pd.read_csv(sys.argv[1], dtype={"id": str})
    for i in sys.argv[2:]:
        r = df.loc[df.id == i].iloc[0]
        print(f"===== {i} target={r.get('target', '?')}")
        extract(r.text, debug=True)
