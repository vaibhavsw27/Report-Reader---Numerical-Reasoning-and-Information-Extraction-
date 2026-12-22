"""Hospital report extractor: own-hospital, current-year inpatient revenue and annual admissions."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parse import parse
from facts import classify, local_period, period_matches, revision_status, rate_of, PREV_RE, NON_REPORT_YEAR_RE, superseded_by_right

C = lambda p: re.compile(p, re.I)
UNFLAG_SENT = None
UNFLAG_KIND = "other"
LAST_TAG_SIDS = {}
PICK_POLICY = "sent_aware"
LAST_DECOY_SIDS = []
SPECS = [
    ("adm", "count", C(r"^\s*(?:inpatient\s+|annual\s+|total\s+)?(?:admissions?|inpatients|patients\s+admitted)\b"),
     C(r"admission|admitted|admit|inpatients\b")),
    ("beds", "count", C(r"^\s*(?:hospital\s+|operational\s+|functional\s+)?beds?\b"), C(r"\bbeds?\b")),
    ("visits", "count", C(r"^\s*(?:outpatient\s+)?(?:visits|consultations|footfall)"), C(r"visits|consultations|footfall")),
    ("surg", "count", C(r"^\s*(?:surgeries|surgical|procedures|operations)\b"), C(r"surg\w*|procedures|operations")),
    ("doctors", "count", C(r"^\s*(?:doctors|physicians|consultants|specialists)\b"), C(r"doctors|medical staff|physicians")),
    ("ipr", "money", C(r"^\s*(?:(?:was|were|is)\s+)?(?:(?:earned|generated|derived|contributed|brought\s+in|came|coming)\s+)?(?:of\s+(?:revenue|income|earnings)\s+)?(?:from|in|through|via|of|by|for)\s+(?:its\s+|the\s+)?inpatient"), C(r"inpatient")),
    ("opr", "money", C(r"^\s*(?:(?:was|were|is)\s+)?(?:(?:earned|generated|derived|contributed|brought\s+in|came|coming)\s+)?(?:of\s+(?:revenue|income|earnings)\s+)?(?:from|in|through|via|of|by|for)\s+(?:its\s+|the\s+)?outpatient"), C(r"outpatient")),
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
PRONOUN = C(r"^\W*(?:(?:in|during|for|across|over)\b[^,]{0,45},?\s*)?(?:it|its|that\s+hospital|this\s+hospital|that\s+facility|this\s+facility|the\s+sister\s+\w+|the\s+partner\s+\w+)\b|\bit\s+(?:admitted|recorded|handled|earned|operates|has|had|reported|brought|generated)")
OWN_KW = C(r"\b(?:our|we|the hospital|back at|turning to|the main hospital)\b")
SHARE_WORDS = {"half": 50.0, "a half": 50.0}


HOSP_NAME_RE = re.compile(r"\b((?:[A-Z][a-z]+\s+){1,3})(?:Hospitals?|Medical\s+Cent(?:re|er)|Institute|Clinic|Healthcare)\b")
NAME_STOP = {"Sister", "Partner", "The", "Our", "This", "That", "Its", "A", "An", "Multispeciality", "Multi", "Speciality",
             "Specialty", "Super", "General", "District", "City", "Medical", "Group", "Main", "New", "Annual", "Inpatient",
             "Outpatient", "Report", "Review", "At", "In", "For", "And", "Of", "To", "From", "With", "By", "On", "As"}


def name_key(s):
    return frozenset(w for w in s.split() if w not in NAME_STOP)


def sentence_entities(doc, text):
    names = {m.group(1) for m in OTHER_NAME_RE.finditer(text)}
    found = [name_key(m.group(1)) for m in HOSP_NAME_RE.finditer(text)]
    found = [k for k in found if k]
    own_key = found[0] if found else frozenset()
    for m in re.finditer(r"\b(?:sister|partner)\b[^.;]{0,40}?\b((?:[A-Z][a-z]+\s+){1,3})(?:Hospitals?|Medical\s+Cent(?:re|er)|Institute|Clinic|Healthcare)\b", text, re.I):
        k = name_key(m.group(1))
        if k and not (k & own_key):
            names |= set(k)
    names = {n for n in names if n and n not in NAME_STOP}
    own_re = re.compile(r"\b(?:" + "|".join(map(re.escape, sorted(own_key))) + r")\b") if own_key else None
    head_other, cur, first_line = {}, False, next((i for i, l in enumerate(doc.lines) if l.strip()), 0)
    for li, line in enumerate(doc.lines):
        hm = re.match(r"^\s*(?:\*\*(.+?)\*\*|#+\s*(.+))\s*:?\s*$", line)
        if hm and li != first_line:
            h = hm.group(1) or hm.group(2)
            cur = bool(OTHER_KW.search(h) or any(re.search(rf"\b{re.escape(n)}\b", h) for n in names))
        head_other[li] = cur
    other = {}
    prev_other, prev_para = False, -1
    for s in doc.sentences:
        t = s.text
        is_other = bool(OTHER_KW.search(t) or any(re.search(rf"\b{re.escape(n)}\b", t) for n in names))
        if (not is_other and s.para == prev_para and prev_other and PRONOUN.search(t)
                and not OWN_KW.search(t)):
            is_other = True
        if not is_other and s.para == prev_para and prev_other and re.search(r"\bthere\b", t, re.I) \
                and not OWN_KW.search(t) and not (own_re and own_re.search(t)):
            is_other = True
        if not is_other and head_other.get(s.line) and not OWN_KW.search(t) and not (own_re and own_re.search(t)):
            is_other = True
        other[s.sid] = is_other
        prev_other, prev_para = is_other, s.para
    return other, names


def mention_is_other(m, sent_other, names):
    if m.in_table:
        corner = m.table_header.split("|")[0].strip() if m.table_header else ""
        lab = f"{' '.join(m.row_cells[:max(m.cell_idx, 1)])} {m.col_header} {corner}"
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
    money_specs = [(name, lre) for name, kind, _, lre in SPECS if kind == "money"]

    def money_topic(t):
        """The money measure a sentence talks about (the earliest money keyword), or None."""
        hits = [(mt.start(), name) for name, lre in money_specs for mt in [lre.search(t)] if mt]
        return min(hits)[1] if hits else None

    sents = doc.sentences
    for m in doc.mentions:
        meas = classify(m, SPECS)
        if meas is None and m.money and not m.in_table and money_topic(m.sent) is None:
            if re.match(r"^\W*(?:A:\s*)?(?:(?:after|following|on)\b[^,]{0,50},\s*)?(?:it|this|that|the\s+(?:figure|amount|number|total|line)|"
                        r"that\s+(?:figure|amount|number)|this\s+(?:figure|amount|number)|the\s+(?:original|earlier|first)\s+(?:figure|amount|estimate))\b",
                        m.sent, re.I) or revision_status(m.left, ""):
                for back in (1, 2):
                    if m.sent_id - back < 0:
                        break
                    tp = money_topic(sents[m.sent_id - back].text)
                    if tp:
                        meas = tp
                        break
        if meas is None and m.money and m.in_table:
            prev_txt = next((x.text for x in reversed(sents[:m.sent_id]) if not x.in_table), "")
            corner = m.table_header.split("|")[0].strip() if m.table_header else ""
            meas = money_topic(corner) or money_topic(prev_txt)
        if m.money and re.search(r";\s*(?:(?:for|in|during)\b[^;]{0,30})?\bit\s+(?:was|were|came|stood|amounted|totalled)\b[^;]*$", m.left, re.I):
            subj = None
            for name, kind, _, lre in SPECS:
                if kind == "money":
                    mt = lre.search(m.sent)
                    if mt and (subj is None or mt.start() < subj[0]):
                        subj = (mt.start(), name)
            if subj:
                meas = subj[1]
        wm = re.search(r"\b(inpatient|outpatient|total\s+patient|patient)\s+(?:revenue|services|income)\s*,\s*which\s+(?:stood|was|came|amounted|reached|totalled)\s*(?:at|to)?\s*$", m.left, re.I)
        if wm and m.money:
            meas = {"inpatient": "ipr", "outpatient": "opr"}.get(wm.group(1).lower(), "tpr")
        status = revision_status(m.left, m.row_label if m.in_table else "")
        if not status and not m.in_table and superseded_by_right(m.right):
            status = "old"
        if meas is None and status == "new" and last_meas:
            meas = last_meas
        if (meas is None and m.idx_in_sent > 0 and facts and re.search(r"\bto\s*$", m.left, re.I)
                and len(m.left) < 60 and not re.search(r"[;]", m.left)):
            meas = facts[-1]["meas"]
        if m.in_table:
            lab = f"{m.row_label} {m.col_header} {m.table_header}"
            lp = None
            before = " ".join(m.row_cells[:max(m.cell_idx, 1)])
            pm = period_matches(f"{before} {m.col_header}") or period_matches(m.table_header)
            if PREV_RE.search(before + " " + m.col_header):
                lp = ("prev", None)
            elif pm:
                lp = ("year", pm[-1][2])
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
        c = [f for f in facts if f["meas"] == meas and not f["other"] and f["status"] != "old"
             and (not f["prev"] or (meas in ("tpr", "opr", "share") and not any(g["meas"] == meas and not g["other"] and not g["prev"]
                                                                                  and g["status"] != "old" for g in facts)))]
        if not c and meas in ("tpr", "opr", "share"):
            c = [f for f in facts if f["meas"] == meas and f["status"] != "old" and not f["prev"]]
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

    out = {"cur_year": cur_year}
    adm = pick("adm")
    mult_of = lambda f: 12 if f["rate"] == "month" else (365 if f["rate"] == "day" else 1)
    if len(adm) > 1 and any(f["value"] * mult_of(f) >= 1000 for f in adm):
        adm = [f for f in adm if f["value"] * mult_of(f) >= 1000]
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
    ipr_c = pick("ipr")
    if len({f["value"] for f in ipr_c}) > 1 and out.get("adm"):
        ok = [f for f in ipr_c if 15000 <= f["value"] / out["adm"] <= 300000]
        if ok and len({f["value"] for f in ok}) == 1:
            out["ipr"] = ok[-1]["value"]
    for k in ("ipr", "adm"):
        c = [f for f in facts if f["meas"] == k and not f["other"] and f["prev"] and f["status"] != "old"]
        if c:
            mult = 12 if c[-1]["rate"] == "month" else (365 if c[-1]["rate"] == "day" else 1)
            out["prev_" + k] = c[-1]["value"] * mult
    for k in ("ipr", "adm", "beds"):
        c = [f for f in facts if f["meas"] == k and f["other"] and f["status"] != "old"]
        if c:
            out["oth_" + k] = c[-1]["value"]
    if "ipr" in out and "tpr" in out and out["ipr"] > out["tpr"] * 1.0001:
        alt = out["tpr"] * out["share"] / 100 if "share" in out else (out["tpr"] - out["opr"] if "opr" in out else None)
        closer = True
        prev_ipr = next((f["value"] for f in reversed(facts) if f["meas"] == "ipr" and f["prev"] and not f["other"] and f["status"] != "old"), None)
        if alt is not None and alt > 0 and prev_ipr:
            import math
            closer = abs(math.log(alt / prev_ipr)) < abs(math.log(out["ipr"] / prev_ipr))
        if alt is not None and 0 < alt < out["tpr"] and closer:
            out["ipr_rejected"] = out.pop("ipr")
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
