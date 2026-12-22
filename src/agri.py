"""Farm-cooperative report extractor: own-cooperative yield, realised price, cost per acre, area."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parse import parse
from facts import local_period, period_matches, revision_status, clean_left, near_right, PREV_RE, NON_REPORT_YEAR_RE, superseded_by_right

C = lambda p: re.compile(p, re.I)
UNFLAG_SENT = None
UNFLAG_KIND = "other"
LAST_TAG_SIDS = {}
PICK_POLICY = "sent_aware"
LAST_DECOY_SIDS = []
ORG_SUFFIX = r"(?:Farmers\s+Producer\s+Company|Agro\s+Producer\s+Cooperative|Producer\s+Company|Krishak\s+Sahakari\s+Samiti|Kisan\s+Samiti|Agro\s+Cooperative|Kisan\s+FPO|FPO|Cooperative|Samiti|Sangh|Society)"
ORG_RE = re.compile(rf"\b((?:[A-Z][a-z]+\s+){{1,3}}?){ORG_SUFFIX}\b")
ORG_STOP = {"The", "This", "That", "Our", "Its", "A", "An", "Each", "Every", "Neighbouring", "Neighboring",
            "Neighbour", "Local", "Nearby", "Government", "Farmer", "Farmers", "District", "State", "Member"}
OTHER_KW = C(r"\bneighbou?r(?:ing|s)?\b")
PRONOUN = C(r"^\W*(?:[QA]:\s*)?(?:(?:in|during|for|across|over)\b[^,]{0,45},?\s*)?(?:it|its|their|they|(?:that|this)\s+(?:cooperative|co-operative|society|samiti|producer\s+company|company|organi[sz]ation|group|body|federation|union|fpo))\b|\bit\s+(?:achieved|realised|spent|reported|managed|averaged|obtained|had|has|recorded)")
OWN_KW = C(r"\b(?:our|we|the cooperative's|the samiti's|the fpo's|the company's|(?<!its )(?<!their )members)\b")

MSP_KW = C(r"\bmsp\b|minimum support|support price|policy price|support level")
MANDI_KW = C(r"mandi|modal|open[- ]market|market (?:price|rate|benchmark)")
SUBSIDY_KW = C(r"subsid")
PART_KW = C(r"fertili[sz]er\s+(?:alone|is only|cost\b|component|accounted|was|came|at\b)|of which fertili[sz]er|by\s+itself\s+(?:it\s+)?cost|cost\s+by\s+itself|"
            r"(?:one|a|only a|only one)\s+component|component of|fertili[sz]er\b[^.]{0,25}\bcomponent")
COST_KW = C(r"cost|spent|spend|expense|expenditure|outlay")
PROD_KW = C(r"production|produced|output|harvest(?:ed)?\b|crop came|total crop")
WH_KW = C(r"warehouse|storage|capacity|godown")
COMP_LIST = C(r"seed\s*,\s*fertili[sz]er|fertili[sz]er\s*,\s*labour")
REAL_RIGHT = C(r"^\s*(?:(?:per|a|/)\s*quintal\s+)?(?:average\s+)?(?:that\s+|which\s+)?(?:we|our members|members|the cooperative|it)\s+"
               r"(?:actually\s+)?(?:realised|realized|obtained|got|received)\b")


def org_key(name):
    w = name.split()
    while w and w[0] in ORG_STOP:
        w = w[1:]
    return w[0] if w else ""


def unit_of(m):
    """Unit cue for a mention from the words right after it, the cell/label, or the clause before it."""
    r = m.right
    lab = f"{m.row_label} {m.col_header} {m.cell}" if m.in_table else ""
    if re.match(r"^\s*(?:quintals?|qtl)\s*(?:per|an|a|/)\s*acre", r, re.I):
        return "q_per_acre"
    if re.match(r"^\s*(?:per|a|/)\s*quintal", r, re.I):
        return "per_quintal"
    if re.match(r"^\s*(?:per|an|a|/)\s*acre", r, re.I):
        return "per_acre"
    if re.match(r"^\s*(?:quintals?|qtl)\b", r, re.I):
        return "quintals"
    if re.match(r"^\s*(?:tonnes?|tons?|mt)\b", r, re.I):
        return "tonnes"
    if re.match(r"^\s*acres?\b", r, re.I):
        return "acres"
    if re.match(r"^\s*(?:mm|millimet)", r, re.I):
        return "mm"
    if re.match(r"^\s*(?:member\s+)?(?:farmers|members|growers)\b", r, re.I):
        return "farmers"
    if m.in_table:
        if re.search(r"quintals?\s+per\s+acre|yield", lab, re.I):
            return "q_per_acre"
        if re.search(r"per\s+quintal|price", lab, re.I):
            return "per_quintal"
        if re.search(r"per[\s-]+acre", lab, re.I):
            return "per_acre"
        if re.search(r"\btonnes?\b|\btons?\b", lab, re.I):
            return "tonnes"
        if re.search(r"quintals?", lab, re.I):
            return "quintals"
        if re.search(r"acres?|area", lab, re.I):
            return "acres"
        if re.search(r"\bmm\b|rain", lab, re.I):
            return "mm"
        if re.search(r"farmers|members", lab, re.I):
            return "farmers"
        th = m.table_header
        if re.search(r"per\s+quintal", th, re.I):
            return "per_quintal"
        if re.search(r"per[\s-]+acre", th, re.I):
            return "per_acre"
        return ""
    if m.word and not m.money:
        return ""
    lw = re.sub(r"^\s*(?:(?:quintals?\s+)?(?:per|an|a|/)\s*(?:quintal|acre)\w*)", "", clean_left(m.left))
    tail = re.split(r"[;]|,\s*(?:and|whereas|while|but)\b", lw)[-1]
    if re.search(r"per\s+quintal", tail, re.I):
        return "per_quintal"
    if re.search(r"per[\s-]+acre", tail, re.I):
        return "per_acre"
    if re.search(r"yield", tail, re.I) and not m.money:
        return "q_per_acre"
    return ""


def classify_agri(m, unit):
    left = clean_left(m.left)
    clause = re.split(r"[;]|,\s*(?:and|whereas|while|but|which compares)\b", left)[-1]
    ctx = f"{m.row_label} {m.col_header} {m.cell}" if m.in_table else clause
    wide = f"{m.row_label} {m.col_header} {m.cell}" if m.in_table else left
    rnear = near_right(m.right.split("|")[0] if m.in_table else m.right)
    if m.money:
        rc = re.match(r"^\s*(?:(?:per|a|/)\s*quintal\s+)?as\s+(?:the\s+|its\s+|our\s+)?(?:average\s+)?(realised|realized|support|msp|minimum support|government|mandi|modal|market)", m.right, re.I)
        if rc:
            w = rc.group(1).lower()
            return "price" if w.startswith("reali") else ("mandi" if w in ("mandi", "modal", "market") else "msp")
        if SUBSIDY_KW.search(ctx) or SUBSIDY_KW.search(rnear):
            return "subsidy"
        if unit in ("per_quintal", "") and REAL_RIGHT.match(m.right):
            return "price"
        if unit == "per_quintal":
            if MSP_KW.search(ctx):
                return "msp"
            if MANDI_KW.search(ctx):
                return "mandi"
            return "price"
        if PART_KW.search(ctx) or PART_KW.search(rnear) or (m.in_table and PART_KW.search(m.cell)):
            return "cost_part"
        lt = left[-90:]
        if not m.in_table and re.search(r"\bfertili[sz]er\b(?!\s*,\s*labour)(?!\s+and\s+labour)", lt, re.I) \
                and not re.search(r"seed\s*,\s*fertili[sz]er|seed\s+and\s+fertili[sz]er", lt, re.I):
            return "cost_part"
        if unit == "per_acre":
            return "cost_acre"
        if COST_KW.search(ctx):
            return "cost_total"
        if re.search(r"price|realis|realiz", ctx, re.I):
            if MSP_KW.search(ctx):
                return "msp"
            if MANDI_KW.search(ctx):
                return "mandi"
            return "price"
        if COST_KW.search(wide):
            return "cost_total"
        if not m.in_table and (COMP_LIST.search(m.left) or COMP_LIST.search(rnear)):
            return "cost_total"
        return None
    if m.pct:
        return None
    if unit == "q_per_acre":
        return "yield"
    if unit == "acres":
        return "area"
    if unit == "mm":
        return "rain"
    if unit == "farmers":
        return "members"
    if unit in ("quintals", "tonnes"):
        if WH_KW.search(ctx[-45:]) or WH_KW.search(rnear) or re.match(r"^\s*(?:tonnes?|tons?)\s+(?:of\s+)?(?:storage\s+)?capacity", m.right, re.I):
            return "wh"
        if WH_KW.search(ctx) and not PROD_KW.search(ctx):
            return "wh"
        if PROD_KW.search(ctx) or PROD_KW.search(wide) or unit == "quintals":
            return "prod_t" if unit == "tonnes" else "prod_q"
        return "wh"
    return None


def extract(text, debug=False):
    doc = parse(text)
    orgs = [org_key(m.group(1)) for m in ORG_RE.finditer(text)]
    orgs = [o for o in orgs if o and o not in ORG_STOP]
    own = orgs[0] if orgs else ""
    others = {o for o in orgs if o != own}
    years = []
    for s in doc.sentences:
        for a, b, y in period_matches(s.text):
            if not NON_REPORT_YEAR_RE.search(s.text[:a]):
                years.append(y)
    cur_year = max(years) if years else None
    head_other, cur = {}, False
    for li, line in enumerate(doc.lines):
        hm = re.match(r"^\s*(?:\*\*(.+?)\*\*|#+\s*(.+))\s*:?\s*$", line)
        if hm and li > 0:
            h = hm.group(1) or hm.group(2)
            cur = bool(OTHER_KW.search(h) or any(re.search(rf"\b{re.escape(o)}\b", h) for o in others))
        head_other[li] = cur
    sent_other, prev_other, prev_para, prev_text = {}, False, -1, ""
    for s in doc.sentences:
        t = s.text
        first_num = min([mm._s for mm in s.mentions] + [len(t)])
        subject = t[:first_num]
        has_other = bool(OTHER_KW.search(t) or any(re.search(rf"\b{re.escape(o)}\b", t) for o in others))
        qa_cont = t.lstrip().startswith("A:") and prev_text.lstrip().startswith("Q:")
        if (not has_other and (s.para == prev_para or qa_cont) and prev_other and PRONOUN.search(t) and not OWN_KW.search(subject)):
            has_other = True
        if (not has_other and head_other.get(s.line) and not (own and re.search(rf"\b{re.escape(own)}\b", subject))
                and not OWN_KW.search(subject)):
            has_other = True
        sent_other[s.sid] = has_other
        prev_other, prev_para, prev_text = has_other, s.para, t
    facts, last_meas, last_sid = [], None, -9
    for m in doc.mentions:
        unit = unit_of(m)
        meas = classify_agri(m, unit)
        if meas == "cost_total" and m.value < 1e6:
            meas = "cost_acre"
        if meas == "cost_acre" and m.value < 8000 and re.search(r"fertili[sz]er", m.sent, re.I):
            meas = "cost_part"
        elif meas == "cost_acre" and m.value > 5e5:
            meas = "cost_total"
        if meas is None and m.money and not m.in_table and m.sent.lstrip().startswith("A:"):
            q = next((x.text for x in reversed(doc.sentences[:m.sent_id]) if x.text.lstrip().startswith("Q:")), "")
            if COST_KW.search(q) and not SUBSIDY_KW.search(q):
                meas = "cost_acre" if unit == "per_acre" else "cost_total"
        status = revision_status(m.left, m.row_label if m.in_table else "")
        if not status and not m.in_table and superseded_by_right(m.right):
            status = "old"
        if status == "new" and last_meas and m.sent_id - last_sid <= 1 and (meas is None or (unit == "" and not m.in_table)):
            meas = last_meas
        if m.in_table:
            lab = f"{' '.join(m.row_cells[:max(m.cell_idx, 1)])} {m.col_header}"
            pm = period_matches(lab) or period_matches(m.table_header)
            prev = bool(PREV_RE.search(lab)) or bool(pm and cur_year and pm[-1][2] < cur_year)
            other = bool(OTHER_KW.search(lab) or any(re.search(rf"\b{re.escape(o)}\b", lab) for o in others)
                         or (head_other.get(m.line) and not (own and re.search(rf"\b{re.escape(own)}\b", lab))))
        else:
            lp = local_period(m.right, m.left, prev_owned=m.idx_in_sent > 0)
            if lp is None:
                sent_ms = doc.sentences[m.sent_id].mentions
                pre = sent_ms[0].before if sent_ms else m.before
                pm = [x for x in period_matches(pre) if not NON_REPORT_YEAR_RE.search(pre[:x[0]])]
                if PREV_RE.search(pre):
                    lp = ("prev", None)
                elif pm:
                    lp = ("year", pm[-1][2])
            prev = lp is not None and (lp[0] == "prev" or (lp[0] == "year" and cur_year is not None and lp[1] < cur_year))
            other = sent_other[m.sent_id]
            hits_o = [h for h in [OTHER_KW.search(m.sent)] + [re.search(rf"\b{re.escape(o)}\b", m.sent) for o in others] if h]
            oth_hit = min(hits_o, key=lambda h: h.start()) if hits_o else None
            nr = near_right(m.right)[:60]
            names_after = bool(OTHER_KW.search(nr) or any(re.search(rf"\b{re.escape(o)}\b", nr) for o in others))
            if other and oth_hit and oth_hit.start() >= len(m.before) + len(m.raw) and not PRONOUN.search(m.sent) \
                    and not head_other.get(m.line) and not names_after:
                other = False
            last_clause = re.split(r"[,;]|\bbut\b|\bwhile\b|\bwhereas\b", m.left)[-1]
            if other and re.search(rf"\b{re.escape(own)}\b|\bour\b|\bthe cooperative\b|\bthe samiti\b|\bthe fpo\b|\bthe company\b", last_clause, re.I) \
                    and not (OTHER_KW.search(last_clause) or any(re.search(rf"\b{re.escape(o)}\b", last_clause) for o in others)):
                other = False
        f = dict(meas=meas, unit=unit, value=m.value, status=status, prev=prev, other=other, raw=m.raw, m=m)
        facts.append(f)
        if meas and status == "old":
            last_meas, last_sid = meas, m.sent_id

    global LAST_DECOY_SIDS, LAST_TAG_SIDS
    prose = [f for f in facts if f.get("m") is not None and not f["m"].in_table]
    LAST_DECOY_SIDS = sorted({f["m"].sent_id for f in prose if f["other"]})
    LAST_TAG_SIDS = {"other": LAST_DECOY_SIDS, "prev": sorted({f["m"].sent_id for f in prose if f["prev"] and not f["other"]}),
                     "old": sorted({f["m"].sent_id for f in prose if f["status"] in ("old", "new") and not f["other"]})}
    if UNFLAG_SENT is not None:
        for f in facts:
            if f.get("m") is not None and f["m"].sent_id == UNFLAG_SENT:
                if UNFLAG_KIND == "other":
                    f["other"] = False
                elif UNFLAG_KIND == "prev":
                    f["prev"] = False
                elif UNFLAG_KIND == "old":
                    f["status"] = ""

    def pick(meas):
        c = [f for f in facts if f["meas"] == meas and not f["other"] and not f["prev"] and f["status"] != "old"]
        if len(c) > 1 and any(f["status"] == "new" for f in c):
            c = [f for f in c if f["status"] == "new"]
        elif len(c) > 1 and len({f["value"] for f in c}) > 1 and PICK_POLICY != "last":
            tainted = {f["m"].para for f in facts if f.get("m") is not None and f["other"] and not f["m"].in_table}
            clean = [f for f in c if f["m"].para not in tainted]
            if PICK_POLICY == "sent_aware" and len({f["m"].sent_id for f in c}) == 1:
                c = c[-1:]
            elif PICK_POLICY in ("taint_first", "sent_aware") and clean and len({f["value"] for f in clean}) == 1:
                c = clean
            else:
                c = [f for f in c if f["value"] == c[0]["value"]]
        return c

    out = {"own": own, "cur_year": cur_year}
    for k in ("yield", "area", "price", "rain", "wh", "members", "msp", "mandi", "subsidy",
              "prod_q", "prod_t", "cost_acre", "cost_total", "cost_part"):
        c = pick(k)
        if c:
            out[k], out["n_" + k] = c[-1]["value"], len(c)
    if "prod_q" in out:
        out["prod"] = out["prod_q"]
    elif "prod_t" in out:
        out["prod"] = out["prod_t"] * 10
    areas = pick("area")
    if len(areas) > 1 and (out.get("prod") or out.get("cost_total")):
        def exact(a):
            sc = 0
            if out.get("prod"):
                q = out["prod"] / a
                sc += abs(q * 10 - round(q * 10)) < 1e-6
            if out.get("cost_total"):
                q = out["cost_total"] / a
                sc += abs(q / 50 - round(q / 50)) < 1e-6
            return sc
        scores = [exact(f["value"]) for f in areas]
        best = max(scores)
        if best > 0 and scores.count(best) == 1:
            out["area"] = areas[scores.index(best)]["value"]
    if "yield" in out and not (out.get("prod") and out.get("area") and abs(out["yield"] - out["prod"] / out["area"]) > 0.03 * out["yield"]):
        out["YLD"], out["yld_src"] = out["yield"], "direct"
    elif out.get("prod") and out.get("area"):
        out["YLD"], out["yld_src"] = out["prod"] / out["area"], "prod/area" if "yield" not in out else "prod/area (direct disagrees)"
    if "cost_acre" in out and not (out.get("cost_total") and out.get("area") and abs(out["cost_acre"] - out["cost_total"] / out["area"]) > 0.03 * out["cost_acre"]):
        out["COST"], out["cost_src"] = out["cost_acre"], "per_acre"
    elif out.get("cost_total") and out.get("area"):
        out["COST"], out["cost_src"] = out["cost_total"] / out["area"], "total/area" if "cost_acre" not in out else "total/area (direct disagrees)"
    decoy_sids = set()
    if "direct disagrees" in str(out.get("yld_src")):
        decoy_sids |= {f["m"].sent_id for f in pick("yield") if f.get("m") is not None and not f["m"].in_table}
    if "direct disagrees" in str(out.get("cost_src")):
        decoy_sids |= {f["m"].sent_id for f in pick("cost_acre") if f.get("m") is not None and not f["m"].in_table}
    if decoy_sids:
        prices = pick("price")
        keep = [f for f in prices if f.get("m") is None or f["m"].sent_id not in decoy_sids]
        if keep and len(keep) < len(prices):
            out["price"], out["price_src"] = keep[-1]["value"], "price outside the decoy sentences"
    if debug:
        print(f"  own={own!r} others={others} cur_year={cur_year}")
        for f in facts:
            m = f["m"]
            print(f"  {str(f['meas']):10s} {f['unit'] or '-':11s} {f['value']:>14,.2f} st={f['status'] or '-':3s} "
                  f"prev={int(f['prev'])} oth={int(f['other'])} {f['raw'][:18]!r:20s} "
                  + (f"«{m.left[-50:]}» ‹{m.right[:26]}›" if not m.in_table else f"[{m.row_label} | {m.col_header} | {m.cell[:30]}]"))
        print("  =>", {k: (round(v, 3) if isinstance(v, float) else v) for k, v in out.items()})
    return out


if __name__ == "__main__":
    import pandas as pd
    df = pd.read_csv(sys.argv[1], dtype={"id": str})
    for i in sys.argv[2:]:
        r = df.loc[df.id == i].iloc[0]
        print(f"===== {i} target={r.get('target', '?')}")
        extract(r.text, debug=True)
