"""Hospital extractor: own inpatient revenue and annual admissions."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parse import parse
from facts import classify, local_period, period_matches, revision_status, rate_of, PREV_RE, NON_REPORT_YEAR_RE

C = lambda p: re.compile(p, re.I)
SPECS = [
    ("adm", "count", C(r"^\s*(?:inpatient\s+|annual\s+|total\s+)?(?:admissions?|inpatients|patients\s+admitted)\b"),
     C(r"admission|admitted|admit|inpatients\b")),
    ("beds", "count", C(r"^\s*(?:hospital\s+|operational\s+|functional\s+)?beds?\b"), C(r"\bbeds?\b")),
    ("visits", "count", C(r"^\s*(?:outpatient\s+)?(?:visits|consultations|footfall)"), C(r"visits|consultations|footfall")),
    ("surg", "count", C(r"^\s*(?:surgeries|surgical|procedures|operations)\b"), C(r"surg\w*|procedures|operations")),
    ("doctors", "count", C(r"^\s*(?:doctors|physicians|consultants|specialists)\b"), C(r"doctors|medical staff|physicians")),
    ("ipr", "money", C(r"^\s*(?:(?:was|were|is)\s+)?(?:(?:earned|generated|derived|contributed|brought\s+in|came|coming)\s+)?(?:of\s+(?:revenue|income|earnings)\s+)?(?:from|in|through|via|of|by)\s+(?:its\s+|the\s+)?inpatient"), C(r"inpatient")),
    ("opr", "money", C(r"^\s*(?:(?:was|were|is)\s+)?(?:(?:earned|generated|derived|contributed|brought\s+in|came|coming)\s+)?(?:of\s+(?:revenue|income|earnings)\s+)?(?:from|in|through|via|of|by)\s+(?:its\s+|the\s+)?outpatient"), C(r"outpatient")),
    ("tpr", "money", None, C(r"\b(?:total\s+)?patient\s+(?:revenue|income)|\btotal\s+revenue")),
    ("pharm", "money", C(r"^\s*(?:from|in)\s+pharmacy"), C(r"pharmacy|ancillary")),
    ("grant", "money", None, C(r"grant")),
    ("opex", "money", C(r"^\s*(?:in\s+)?(?:total\s+)?(?:operating|running)\s+(?:expenses|costs)"),
     C(r"operating expenses|running costs|operating costs|expenses|cost")),
    ("surplus", "money", C(r"^\s*(?:as\s+)?(?:a\s+)?(?:net\s+)?surplus"), C(r"surplus")),
    ("occ", "pct", C(r"^\s*(?:average\s+)?(?:bed\s+)?occupancy"), C(r"occupan")),
    ("share", "pct", None, C(r"inpatient|share")),
]
OTHER_NAME_RE = re.compile(r"\b(?:[Ss]ister|[Pp]artner)\s+([A-Z][a-z]+)\s+Hospital\b")
OTHER_KW = C(r"\b(?:sister|partner)\b")
PRONOUN = C(r"^\W*(?:(?:in|during|for|across|over)\b[^,]{0,45},?\s*)?(?:it|its)\b|\bit\s+(?:admitted|recorded|handled|earned|operates|has|had|reported|brought|generated)")
OWN_KW = C(r"\b(?:our|we|the hospital|back at|turning to|the main hospital)\b")
SHARE_WORDS = {"half": 50.0, "a half": 50.0}


def sentence_entities(doc, text):
    names = {m.group(1) for m in OTHER_NAME_RE.finditer(text)}
    other = {}
    prev_other, prev_para = False, -1
    for s in doc.sentences:
        t = s.text
        is_other = bool(OTHER_KW.search(t) or any(re.search(rf"\b{n}\b", t) for n in names))
        if (not is_other and s.para == prev_para and prev_other and PRONOUN.search(t)
                and not OWN_KW.search(t)):
            is_other = True
        other[s.sid] = is_other
        prev_other, prev_para = is_other, s.para
    return other, names


def mention_is_other(m, sent_other, names):
    if m.in_table:
        lab = f"{m.row_label} {m.col_header}"
        return bool(OTHER_KW.search(lab) or any(re.search(rf"\b{n}\b", lab) for n in names))
    return sent_other[m.sent_id]


def extract(text, debug=False):
    doc = parse(text)
    sent_other, names = sentence_entities(doc, text)
    years = []
    for s in doc.sentences:
        if True:
            for a, b, y in period_matches(s.text):
                if not NON_REPORT_YEAR_RE.search(s.text[:a]):
                    years.append(y)
    cur_year = max(years) if years else None
    facts = []
    last_meas = None
    for m in doc.mentions:
        meas = classify(m, SPECS)
        wm = re.search(r"\b(inpatient|outpatient|total\s+patient|patient)\s+(?:revenue|services|income)\s*,\s*which\s+(?:stood|was|came|amounted|reached|totalled)\s*(?:at|to)?\s*$", m.left, re.I)
        if wm and m.money:
            meas = {"inpatient": "ipr", "outpatient": "opr"}.get(wm.group(1).lower(), "tpr")
        status = revision_status(m.left, m.row_label if m.in_table else "")
        if meas is None and status == "new" and last_meas:
            meas = last_meas
        if (meas is None and m.idx_in_sent > 0 and facts and re.search(r"\bto\s*$", m.left, re.I)
                and len(m.left) < 60 and not re.search(r"[;]", m.left)):
            meas = facts[-1]["meas"]
        if m.in_table:
            lab = f"{m.row_label} {m.col_header} {m.table_header}"
            lp = None
            pm = period_matches(f"{m.row_label} {m.col_header}") or period_matches(m.table_header)
            if PREV_RE.search(m.row_label + " " + m.col_header):
                lp = ("prev", None)
            elif pm:
                lp = ("year", pm[-1][2])
        else:
            lp = local_period(m.right, m.left, prev_owned=m.idx_in_sent > 0)
            if lp is None:
                pm = [x for x in period_matches(m.before) if not NON_REPORT_YEAR_RE.search(m.before[:x[0]])]
                if PREV_RE.search(m.before):
                    lp = ("prev", None)
                elif pm:
                    lp = ("year", pm[-1][2])
        if lp is None or lp[0] == "cur":
            prev = False
        elif lp[0] == "prev":
            prev = True
        else:
            prev = cur_year is not None and lp[1] < cur_year
        f = dict(meas=meas, value=m.value, status=status, prev=prev, other=mention_is_other(m, sent_other, names),
                 rate=rate_of(m) if meas == "adm" else "", raw=m.raw, m=m)
        facts.append(f)
        if status == "old" and meas:
            last_meas = meas
        if meas:
            last_meas = meas if status == "old" else last_meas
    half = re.search(r"inpatient services?\s+(?:supply|supplies|contribute[sd]?|account(?:s|ed)? for|make up|made up)\s+(?:a\s+)?half", text, re.I)
    if half:
        facts.append(dict(meas="share", value=50.0, status="", prev=False, other=False, rate="", raw="half", m=None))

    def pick(meas):
        c = [f for f in facts if f["meas"] == meas and not f["other"] and not f["prev"] and f["status"] != "old"]
        if len(c) > 1 and any(f["status"] == "new" for f in c):
            c = [f for f in c if f["status"] == "new"]
        return c

    out = {"cur_year": cur_year}
    adm = pick("adm")
    if adm:
        f = adm[-1]
        mult = 12 if f["rate"] == "month" else (365 if f["rate"] == "day" else 1)
        out["adm"] = f["value"] * mult
        out["adm_rate"] = f["rate"]
        out["n_adm"] = len(adm)
    for k in ("ipr", "tpr", "share", "opr", "beds", "occ", "visits", "surg", "doctors", "opex", "surplus", "pharm", "grant"):
        c = pick(k)
        if c:
            out[k] = c[-1]["value"]
            out["n_" + k] = len(c)
    for k in ("ipr", "adm"):
        c = [f for f in facts if f["meas"] == k and not f["other"] and f["prev"] and f["status"] != "old"]
        if c:
            mult = 12 if c[-1]["rate"] == "month" else (365 if c[-1]["rate"] == "day" else 1)
            out["prev_" + k] = c[-1]["value"] * mult
    for k in ("ipr", "adm", "beds"):
        c = [f for f in facts if f["meas"] == k and f["other"] and f["status"] != "old"]
        if c:
            out["oth_" + k] = c[-1]["value"]
    if "ipr" in out:
        out["IPR"], out["ipr_src"] = out["ipr"], "direct"
    elif "tpr" in out and "share" in out:
        out["IPR"], out["ipr_src"] = out["tpr"] * out["share"] / 100, "share"
    elif "tpr" in out and "opr" in out:
        out["IPR"], out["ipr_src"] = out["tpr"] - out["opr"], "minus_opr"
    if debug:
        for f in facts:
            m = f["m"]
            print(f"  {str(f['meas']):8s} {f['value']:>16,.1f} st={f['status'] or '-':3s} prev={int(f['prev'])} "
                  f"oth={int(f['other'])} rate={f['rate'] or '-':5s} {f['raw'][:22]!r:24s} "
                  + (f"«{m.left[-55:]}» ‹{m.right[:30]}›" if m is not None and not m.in_table else (f"[{m.row_label} | {m.col_header}]" if m else "")))
        print("  =>", {k: v for k, v in out.items()})
    return out


if __name__ == "__main__":
    import sys, pandas as pd
    df = pd.read_csv(sys.argv[1], dtype={"id": str})
    for i in sys.argv[2:]:
        r = df.loc[df.id == i].iloc[0]
        print(f"===== {i} target={r.get('target', '?')}")
        extract(r.text, debug=True)
