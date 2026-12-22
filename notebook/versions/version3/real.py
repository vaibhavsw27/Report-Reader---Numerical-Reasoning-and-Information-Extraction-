"""Real-estate extractor: total apartments, booked apartments and current price per unit."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parse import parse
from facts import revision_status, clean_left, near_right

C = lambda p: re.compile(p, re.I)
PHASE2 = C(r"second phase|phase\s*(?:2|ii|two)\b|next phase|phase-two")
PREVPROJ = C(r"previous project|earlier project|last project|sold out|another project|sister project|nearby project")
LAUNCH = C(r"launch|initial\s+(?:price|rate|offer)|originally\s+(?:priced|offered|sold)|earlier on|"
           r"when\s+(?:it|the\s+project|sales)\s+(?:was\s+|were\s+)?(?:first\s+)?(?:offered|opened|launched|began|started)|opening price|introductory")
CURRENT = C(r"current|present|now\b|today|live\b|prevailing|holds|at the moment|latest|presently")
APT = r"(?:apartments?|units?|flats?|homes?|residences?)"
PROJ_SUFFIX = (r"(?:Towers|Enclave|Residency|Residences|Skyline|Greens|Heights|Gardens|Park|Vista|Meadows|Homes|"
               r"Square|Court|Nest|Villas|Woods|Hills|Valley|Crest|Palms|Avenue|City|Township|Paradise|Retreat|"
               r"Springs|Grove|Terraces|Plaza|Habitat|Horizon|Pride|Royale|Signature|Elite|One|Arcade|Lakes?)")
PROJ_RE = re.compile(rf"\b([A-Z][a-z]+|[A-Z]{{3,}})\s+(?:{PROJ_SUFFIX}|{PROJ_SUFFIX.upper()})\b")


def _count_kind(m):
    r, l = m.right, clean_left(m.left)
    rn = near_right(r)
    if m.in_table:
        lab = f"{' '.join(m.row_cells[:max(m.cell_idx, 1)])} {m.col_header}"
        lab = PROJ_RE.sub(" ", lab)
        lab_l = lab.lower()
        if re.search(r"unsold|unbooked|remaining|still available", lab_l):
            return "unsold"
        if re.search(r"booked|sold", lab_l) and not PREVPROJ.search(lab):
            return "booked"
        if re.search(r"per floor|every floor|each floor|on a floor", lab_l):
            return "per_floor"
        if re.search(r"floors|storeys", lab_l):
            return "floors"
        if re.search(r"towers?|blocks?\b|buildings", lab_l):
            return "towers"
        if re.search(r"clubhouse", lab_l):
            return "club"
        if re.search(r"size|sq\.?\s*ft|square feet|carpet|area of an apartment", lab_l):
            return "size"
        if re.search(r"land|acre", lab_l):
            return "land"
        if re.search(r"pool", lab_l):
            return "pools"
        if re.search(r"total|apartments|units|number of", lab_l):
            return "total"
        return None
    lm = re.search(r"(?:^|[-•*]\s*)([A-Za-z][^:;.]{2,80}):\s*$", m.left)
    if lm and not re.match(rf"^\s*(?:{APT}|towers?|floors?|square|acres?|sq)\b", r, re.I):
        lab_l = PROJ_RE.sub(" ", lm.group(1)).lower()
        for pat, k in ((r"unsold|unbooked|remaining", "unsold"), (r"booked|sold(?!\s+out)", "booked"),
                       (r"per floor|every floor|each floor|on a floor", "per_floor"), (r"floors|storeys", "floors"),
                       (r"towers?|blocks?\b|buildings", "towers"), (r"clubhouse", "club"),
                       (r"size|sq\.?\s*ft|square feet|carpet", "size"), (r"land|acre", "land"), (r"pool", "pools"),
                       (r"total|number of", "total")):
            if re.search(pat, lab_l):
                return k
    if re.match(r"^\s*(?:residential\s+)?towers?\b|^\s*(?:residential\s+)?blocks\b", r, re.I):
        return "towers"
    if re.match(r"^\s*(?:residential\s+)?(?:floors?|storeys?|stories)\b", r, re.I):
        return "floors"
    if re.match(rf"^\s*{APT}\s+(?:on|per|to|in)\s+(?:every|each|a|the)\s+floor|^\s*{APT}\s+per\s+floor|^\s*{APT}\s+on\s+every", r, re.I):
        return "per_floor"
    if re.match(r"^\s*(?:square\s+feet|sq\.?\s*ft|sqft|square\s+foot)", r, re.I):
        return "club" if re.search(r"clubhouse|club house|amenit", l[-60:], re.I) else "size"
    if re.match(r"^\s*acres?\b", r, re.I):
        return "land"
    if re.match(r"^\s*(?:swimming\s+)?pools?\b", r, re.I):
        return "pools"
    if PREVPROJ.search(l[-70:]) or PREVPROJ.search(rn):
        return "prev_project"
    if re.match(rf"^\s*(?:{APT}\s+)?(?:are\s+|is\s+|were\s+|remain\s+|still\s+|are\s+still\s+|lie\s+)+(?:still\s+)?(?:unsold|unbooked|available)", r, re.I) \
            or re.match(rf"^\s*{APT}\s+(?:still\s+|remain\s+|that\s+remain\s+)?(?:unsold|unbooked)", r, re.I):
        return "unsold"
    if re.match(rf"^\s*(?:{APT}\s+)?(?:(?:have|has|had|are|were|is)\s+)?(?:already\s+|now\s+)?(?:been\s+)?(?:booked|sold|taken)", r, re.I) \
            or re.match(rf"^\s*{APT}\s+(?:already\s+)?booked", r, re.I) or re.match(rf"^\s*of them (?:are|have)", r, re.I):
        return "booked"
    if re.match(rf"^\s*{APT}\b", r, re.I) or re.match(rf"^\s*of them", r, re.I):
        if re.search(r"(?:every|each|per|a)\s+floor\b[^.,;]{0,25}$|floor\s+(?:carries|has|holds|contains|houses)\s*$", l[-60:], re.I):
            return "per_floor"
        if re.search(r"unsold|unbooked", rn, re.I):
            return "unsold"
        if re.search(r"\bbook|\bsold\b(?!\s+out)", rn + " " + r[:30], re.I) and not re.search(r"in total|planned", rn, re.I):
            return "booked"
        if re.search(r"\bbook\w*|\bsold\b", l[-40:], re.I) and not re.search(r"total|comprises", l[-40:], re.I):
            return "booked"
        return "total"
    if re.match(rf"^\s*(?:unsold|unbooked)\s+{APT}", r, re.I):
        return "unsold"
    if re.match(rf"^\s*(?:booked|sold)\s+{APT}", r, re.I):
        return "booked"
    if re.search(r"unsold|unbooked", l[-75:], re.I):
        return "unsold"
    if re.search(r"booked|bookings|\bsold\b(?!\s+out)", l[-75:], re.I) and not re.search(r"\bsold\s+for\s*$", l, re.I):
        return "booked"
    if re.search(rf"total\s+{APT}|{APT}\s+in\s+total|number of {APT}", l[-90:], re.I) and not re.search(r"\bbook|\bsold\b(?!\s+out)|unsold", l[-40:], re.I):
        return "total"
    if re.search(r"apartment size|size of an apartment|average apartment|measures|unit size", l[-50:], re.I):
        return "size"
    return None


def _money_kind(m):
    r, l = m.right, clean_left(m.left)
    rn = near_right(r)
    if m.in_table:
        lab = PROJ_RE.sub(" ", f"{' '.join(m.row_cells[:max(m.cell_idx, 1)])} {m.col_header}")
        if re.search(r"construction|spend|capex|cost", lab, re.I):
            return "spend", None
        per = "sqft" if re.search(r"sq\.?\s*ft|square\s+f(?:oo|ee)t|rate", lab, re.I) else "unit"
        in_cell = re.split(r"[;|]", m.right)[0][:30]
        if LAUNCH.search(in_cell):
            return per, "launch"
        if CURRENT.search(in_cell):
            return per, "current"
        when = "launch" if LAUNCH.search(lab) else "current"
        return per, when
    if re.search(r"construction|spend|spent|capex|invest", l[-60:], re.I) and not re.search(r"price|rate", l[-40:], re.I):
        return "spend", None
    per = None
    if re.match(r"^\s*(?:per|a|/)\s*(?:square\s+f(?:oo|ee)t|sq\.?\s*ft|sqft)", r, re.I):
        per = "sqft"
    elif re.match(rf"^\s*(?:per|a|/)\s*{APT}", r, re.I):
        per = "unit"
    else:
        tail = re.split(r";|,\s*(?:whereas|while|but)\b", l)[-1]
        if re.search(r"per\s+(?:square\s+f(?:oo|ee)t|sq\.?\s*ft)|rate", tail, re.I):
            per = "sqft"
        elif re.search(rf"price|per\s+{APT}|{APT}\s+(?:was\s+)?priced|cost of an apartment|average\s+(?:apartment|unit|flat)\s+(?:now\s+)?(?:was|is|costs?|sold\s+for|went\s+for)|"
                       rf"(?:apartment|unit|flat)\s+(?:that\s+)?(?:now\s+)?(?:costs?|sold\s+for|went\s+for)", tail, re.I):
            per = "unit"
    if per is None:
        return None, None
    after = near_right(re.sub(r"^\s*(?:per|a|/)\s*(?:square\s+f(?:oo|ee)t|sq\.?\s*ft|sqft|apartment|unit)\b", "", r, flags=re.I))
    own_clause = re.split(r"[,;]|\b(?:compared|whereas|while|against|versus|vs\.?|but|than|from|and\s+the)\b", r, maxsplit=1)[0][:70]
    left_clause = re.split(r";|,\s*(?:whereas|while|but|and)\b|\bwhereas\b|\bwhile\b", l)[-1]
    if LAUNCH.search(own_clause) and not CURRENT.search(own_clause) and not CURRENT.search(left_clause) \
            and not re.search(r"\bto\s*$", l):
        return per, "launch"
    if re.search(r"\bto\s*$", l) and LAUNCH.search(l[-40:]) and not LAUNCH.search(after):
        return per, "current"
    if LAUNCH.search(after):
        return per, "launch"
    if CURRENT.search(after):
        return per, "current"
    clause = re.split(r";|,\s*(?:whereas|while|but|and)\b|\bwhereas\b|\bwhile\b", l)[-1]
    lpos = max([x.end() for x in LAUNCH.finditer(clause)] + [-1])
    cpos = max([x.end() for x in CURRENT.finditer(clause)] + [-1])
    if lpos >= 0 or cpos >= 0:
        return per, ("launch" if lpos > cpos else "current")
    if re.search(r"\bto\s*$", l):
        return per, "current"
    return per, "current"


OTHER_PROJ_KW = C(r"sister project|another project|other project|second project|neighbouring project|nearby project|"
                  r"a separate project|its other|group's other")
PRON = C(r"^\W*(?:(?:in|at|for|across|of)\b[^,]{0,40},?\s*)?(?:it|its|there|that project)\b|\bthere\b")


def _money_kind_when(m):
    l = clean_left(m.left)
    if LAUNCH.search(near_right(m.right)):
        return "launch"
    return "launch" if (LAUNCH.search(l[-40:]) and not re.search(r"\bto\s*$", l)) else "current"


def extract(text, debug=False):
    doc = parse(text)
    names = [m.group(1).capitalize() for m in PROJ_RE.finditer(text)]
    own = names[0] if names else ""
    others = {n for n in names if n != own}
    oth_re = re.compile(r"\b(?:" + "|".join(map(re.escape, others)) + r")\b", re.I) if others else None
    sent_other, prev_other, prev_para = {}, False, -1
    for s in doc.sentences:
        t = s.text
        o = bool(OTHER_PROJ_KW.search(t) or (oth_re and oth_re.search(t)) or (PHASE2.search(t) and not s.in_table))
        if not o and prev_other and s.para == prev_para and not s.in_table and \
                re.match(r"^\W*(?:it|its|that\s+phase|this\s+phase|the\s+phase|there|in\s+that\s+phase|of\s+these)\b", t, re.I):
            o = True
        if not o and prev_other and s.para == prev_para and not s.in_table and re.search(r"\bthere\b|\bthat phase\b", t, re.I) \
                and not (own and re.search(rf"\b{re.escape(own)}\b", t, re.I)):
            o = True
        if o and own and re.search(rf"\b{re.escape(own)}\b", t, re.I) and not (oth_re and oth_re.search(t)) and not OTHER_PROJ_KW.search(t) \
                and not PHASE2.search(t):
            o = False
        if not o and prev_other and s.para == prev_para and PRON.search(t) and not (own and re.search(rf"\b{re.escape(own)}\b", t, re.I)):
            o = True
        sent_other[s.sid] = o
        prev_other, prev_para = o, s.para
    facts = []
    heading, head_of_line = "", {}
    first_nonblank = next((i for i, l in enumerate(doc.lines) if l.strip()), 0)
    for li, line in enumerate(doc.lines):
        hm = re.match(r"^\s*\*\*(.+?)\*\*\s*:?\s*$", line)
        if hm and li != first_nonblank and len(hm.group(1).split()) <= 9:
            heading = hm.group(1)
        head_of_line[li] = heading
    for m in doc.mentions:
        status = revision_status(m.left, m.row_label if m.in_table else "")
        ctx_sent = m.sent if not m.in_table else f"{m.row_label} {m.col_header} {m.table_header}"
        head = head_of_line.get(m.line, "")
        phase2 = bool(PHASE2.search(f"{m.row_label} {m.col_header}" if m.in_table else ctx_sent) or PHASE2.search(head))
        if m.in_table:
            corner = m.table_header.split("|")[0].strip() if m.table_header else ""
            if OTHER_PROJ_KW.search(f"{m.row_label} {m.col_header} {corner}") or PHASE2.search(corner) \
                    or (oth_re and oth_re.search(f"{m.row_label} {m.col_header} {corner}")):
                phase2 = True
        elif sent_other[m.sent_id]:
            if not (own and re.search(rf"\b{re.escape(own)}\b", m.left, re.I) and not (oth_re and oth_re.search(m.left))):
                phase2 = True
        if m.pct:
            kind = "booked_pct" if re.search(r"book|sold", ctx_sent, re.I) else None
            when = None
        elif m.money:
            kind, when = _money_kind(m)
            if kind is None and facts and facts[-1]["m"].sent_id == m.sent_id and facts[-1]["m"].money \
                    and facts[-1]["kind"] and facts[-1]["kind"].split("_")[0] in ("sqft", "unit") and len(m.left) < 40:
                kind = facts[-1]["kind"].split("_")[0]
                when = "current" if (LAUNCH.search(facts[-1]["m"].right[:40]) or facts[-1]["kind"].endswith("launch")) else _money_kind_when(m)
            if kind in ("sqft", "unit"):
                kind = f"{kind}_{when}"
        else:
            kind, when = _count_kind(m), None
        if status == "new" and facts and not m.money:
            olds = [f for f in facts if f["status"] == "old" and f["kind"] and not f["m"].money
                    and m.sent_id - f["m"].sent_id <= 2]
            if olds and (kind is None or not re.match(r"^\s*(?:apartments?|units?|towers?|floors?|square)", m.right, re.I)):
                kind = olds[-1]["kind"]
        elif kind is None and status == "new" and facts:
            olds = [f for f in facts if f["status"] == "old" and f["kind"]]
            if olds:
                kind = olds[-1]["kind"]
        if kind is None and not m.money and not m.pct and not m.in_table and \
                re.search(r"^\W*(?:it|this|that\s+(?:figure|number|count)|the\s+(?:figure|number|count))\b", m.sent, re.I):
            prev_s = doc.sentences[m.sent_id - 1] if m.sent_id > 0 else None
            if prev_s is not None and prev_s.para == m.para:
                pt = prev_s.text.lower()
                if re.search(rf"total\s+number\s+of\s+{APT}|total\s+{APT}|{APT}\s+in\s+total", pt):
                    kind = "total"
                elif re.search(r"unsold|unbooked", pt):
                    kind = "unsold"
                elif re.search(r"booked|bookings", pt):
                    kind = "booked"
        f = dict(kind=kind, value=m.value, status=status, phase2=phase2, raw=m.raw, m=m)
        facts.append(f)

    def pick(kind):
        c = [f for f in facts if f["kind"] == kind and not f["phase2"] and f["status"] != "old"]
        if len(c) > 1 and any(f["status"] == "new" for f in c):
            c = [f for f in c if f["status"] == "new"]
        return c

    out = {}
    for k in ("total", "booked", "unsold", "booked_pct", "towers", "floors", "per_floor", "size", "club", "land",
              "unit_current", "unit_launch", "sqft_current", "sqft_launch"):
        c = pick(k)
        if c:
            out[k], out["n_" + k] = c[-1]["value"], len(c)
    if "total" in out:
        out["N"], out["N_src"] = out["total"], "direct"
    elif all(k in out for k in ("towers", "floors", "per_floor")):
        out["N"], out["N_src"] = out["towers"] * out["floors"] * out["per_floor"], "towers*floors*per_floor"
    elif "booked" in out and "unsold" in out:
        out["N"], out["N_src"] = out["booked"] + out["unsold"], "booked+unsold"
    if "booked" in out:
        out["B"], out["B_src"] = out["booked"], "direct"
    elif "booked_pct" in out and "N" in out:
        out["B"], out["B_src"] = out["booked_pct"] / 100 * out["N"], "pct"
    elif "unsold" in out and "N" in out:
        out["B"], out["B_src"] = out["N"] - out["unsold"], "N-unsold"
    if "unit_current" in out:
        out["P"], out["P_src"] = out["unit_current"], "unit"
    elif "sqft_current" in out and "size" in out:
        out["P"], out["P_src"] = out["sqft_current"] * out["size"], "rate*size"
    if debug:
        for f in facts:
            m = f["m"]
            print(f"  {str(f['kind']):13s} {f['value']:>16,.2f} st={f['status'] or '-':3s} ph2={int(f['phase2'])} {f['raw'][:18]!r:20s} "
                  + (f"«{m.left[-50:]}» ‹{m.right[:30]}›" if not m.in_table else f"[{' | '.join(m.row_cells)}]"))
        print("  =>", {k: (round(v, 2) if isinstance(v, float) else v) for k, v in out.items()})
    return out


if __name__ == "__main__":
    import pandas as pd
    df = pd.read_csv(sys.argv[1], dtype={"id": str})
    for i in sys.argv[2:]:
        r = df.loc[df.id == i].iloc[0]
        print(f"===== {i} target={r.get('target', '?')}")
        extract(r.text, debug=True)
