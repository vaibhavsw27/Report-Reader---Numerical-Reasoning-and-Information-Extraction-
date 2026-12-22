"""Real-estate report extractor: total apartments N, booked apartments B, current price per unit P (rupees)."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parse import parse
from facts import revision_status, clean_left, near_right, superseded_by_right

C = lambda p: re.compile(p, re.I)
PHASE2 = C(r"second phase|phase\s*(?:2|ii|two|b)\b|next phase|^\W*(?:in|for|across|within)\s+(?:the\s+)?(?:following|subsequent|later)\s+(?:phases?|stages?)\b|phase-two|upcoming\s+phase|second\s+stage|stage\s*(?:2|ii|two)\b|next\s+stage|second\s+tranche|"
           r"(?:^|[.;:]\s*|\b(?:while|whereas)\s+|,\s*and\s+)(?:the\s+)?(?:later|subsequent|following)\s+(?:phases?|stages?)(?:\s+of\s+(?:the\s+)?\w[\w-]*(?:\s+\w[\w-]*){0,2})?\s+(?:were|was|is|are|has|have|hold|holds|contain|contains|comprise|comprises|add|adds|will|offer|offers|cover|covers)\b")
PREVPROJ = C(r"previous project|earlier project|last project|sold out|another project|sister project|nearby project")
LAUNCH = C(r"launch|initial\s+(?:price|rate|offer)|originally\s+(?:priced|offered|sold)|earlier\s+on\b|opened\s+for\s+(?:sales?|bookings?)|went\s+on\s+sale|"
           r"when\s+(?:it|the\s+project|sales)\s+(?:was\s+|were\s+)?(?:first\s+)?(?:offered|opened|launched|began|started)|opening price|introductory")
CURRENT = C(r"current|present|now\b|today|live\b|prevailing|holds|at the moment|latest|presently")
APT = r"(?:apartments?|units?|flats?|homes?|residences?)"
PROJ_SUFFIX = (r"(?:Towers|Enclave|Residency|Residences|Skyline|Greens|Heights|Gardens|Park|Vista|Meadows|Homes|"
               r"Square|Court|Nest|Villas|Woods|Hills|Valley|Crest|Palms|Avenue|City|Township|Paradise|Retreat|"
               r"Springs|Grove|Terraces|Plaza|Habitat|Horizon|Pride|Royale|Signature|Elite|One|Arcade|Lakes?)")
PROJ_RE = re.compile(rf"\b([A-Z][a-z]+|[A-Z]{{3,}})\s+(?:{PROJ_SUFFIX}|{PROJ_SUFFIX.upper()})\b")


def _count_kind(m):
    """Role of a plain-number mention from the words around it."""
    r, l = m.right, clean_left(m.left)
    rn = near_right(r)
    if m.in_table:
        lab = f"{' '.join(m.row_cells[:max(m.cell_idx, 1)])} {m.col_header}"
        if PREVPROJ.search(lab):
            return "prev_project"
        lab = PROJ_RE.sub(" ", lab)
        lab_l = lab.lower()
        if re.search(r"unsold|unbooked|remaining|still available|yet to be (?:sold|booked)|inventory (?:left|remaining|available)", lab_l):
            return "unsold"
        if re.search(r"booked|sold|booking|\bsales\b", lab_l) and not PREVPROJ.search(lab):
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
            row_l = PROJ_RE.sub(" ", " ".join(m.row_cells[:max(m.cell_idx, 1)])).lower()
            if re.search(r"total|number of", row_l) and not re.search(r"size|sq|square|carpet", row_l):
                return "total"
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
    if re.match(rf"^\s*{APT}\s+(?:per|in\s+each|in\s+every|in\s+a|to\s+each|to\s+a)\s+(?:tower|block|building)\b", r, re.I) or \
            (re.match(rf"^\s*{APT}\b", r, re.I) and re.search(r"(?:every|each|per|a)\s+(?:tower|block|building)\s+(?:carries|has|holds|contains|houses|comprises)\s*$", l[-60:], re.I)
             and not re.search(r"\bfloors?\b", l[-60:], re.I)):
        return "per_tower"
    if re.match(r"^\s*(?:square\s+feet|sq\.?\s*ft|sqft|square\s+foot)", r, re.I):
        if re.match(r"^\s*(?:square\s+feet|sq\.?\s*ft|sqft|square\s+foot)\s+(?:of\s+)?(?:the\s+|a\s+)?(?:clubhouse|club\s+house|amenit)", r, re.I):
            return "club"
        return "club" if re.search(r"clubhouse|club house|amenit", l[-60:], re.I) else "size"
    if re.match(r"^\s*acres?\b", r, re.I):
        return "land"
    if re.match(r"^\s*(?:swimming\s+)?pools?\b", r, re.I):
        return "pools"
    if PREVPROJ.search(l[-70:]) or PREVPROJ.search(rn):
        return "prev_project"
    if re.match(r"^\s*(?:out\s+)?of\s+(?:the\s+|its\s+|a\s+total\s+of\s+)?$", r, re.I) and m.idx_in_sent + 1 < m.n_in_sent:
        aft = m.after[len(r):][:90]
        if re.search(r"unsold|unbooked|remain|still available|yet to be", aft, re.I):
            return "unsold"
        if re.search(r"\bbook|\bsold\b(?!\s+out)|taken|reserved|spoken for", aft, re.I):
            return "booked"
    if re.search(r"\b(?:out\s+of|of\s+the|of\s+its|from\s+a\s+total\s+of)\s*$", l, re.I) and re.match(rf"^\s*(?:{APT})\b", r, re.I) \
            and not re.search(r"(?:every|each|per|a)\s+floor\b[^.,;]{0,25}$", l[-60:], re.I):
        return "total"
    if re.match(rf"^\s*(?:{APT}\s+)?(?:are\s+|is\s+|were\s+|remain\s+|still\s+|are\s+still\s+|lie\s+)+(?:still\s+)?(?:unsold|unbooked|available)", r, re.I) \
            or re.match(rf"^\s*{APT}\s+(?:still\s+|remain\s+|that\s+remain\s+)?(?:unsold|unbooked)", r, re.I) \
            or re.match(rf"^\s*(?:{APT}\s+)?(?:are\s+|is\s+|remain\s+|still\s+)*(?:(?:yet|still)\s+to\s+be\s+(?:sold|booked)|left\s+to\s+(?:sell|book)|on\s+(?:sale|offer)\b|unsold)", r, re.I) \
            or re.match(rf"^\s*(?:{APT}\s+)?(?:still\s+)?remain(?:s|ing)?\s*(?:[.,;]|$|unsold|unbooked|available|for\s+sale|on\s+(?:sale|offer)|to\s+be\s+(?:sold|booked)|in\s+(?:stock|inventory)|with\s+the\s+developer)", r, re.I):
        return "unsold"
    if re.match(rf"^\s*(?:{APT}\s+)?(?:(?:have|has|had|are|were|is)\s+)?(?:already\s+|now\s+)?(?:been\s+)?(?:booked|sold|taken|reserved|spoken\s+for|allotted|purchased|bought)", r, re.I) \
            or re.match(rf"^\s*(?:{APT}\s+)?(?:have|has|had)\s+(?:already\s+|now\s+)?found\s+(?:buyers|owners|takers)", r, re.I) \
            or re.match(rf"^\s*{APT}\s+(?:already\s+)?booked", r, re.I) or re.match(rf"^\s*of them (?:are|have)", r, re.I):
        return "booked"
    if re.match(rf"^\s*{APT}\b", r, re.I) or re.match(rf"^\s*of them", r, re.I):
        if re.search(r"(?:every|each|per|a)\s+floor\b[^.,;]{0,25}$|floor\s+(?:carries|has|holds|contains|houses)\s*$", l[-60:], re.I):
            return "per_floor"
        if re.search(r"unsold|unbooked|remains?\s+(?:available|unsold|on\s+offer|on\s+sale)|still\s+(?:available|on\s+offer|on\s+sale)|(?:yet|still)\s+to\s+be\s+(?:sold|booked)", rn, re.I):
            return "unsold"
        if re.search(r"\bbook|\bsold\b(?!\s+out)", rn + " " + r[:30], re.I) and not re.search(r"in total|planned", rn, re.I):
            return "booked"
        if re.search(r"unsold|unbooked|still\s+available|left\s+to\s+(?:sell|be\s+sold|book|be\s+booked)|inventory\s+(?:left|remaining)|remaining\s+inventory", l[-60:], re.I) \
                and not re.search(r"total|comprises", l[-40:], re.I):
            return "unsold"
        if re.search(r"\bbook\w*|\bsold\b", l[-40:], re.I) and not re.search(r"total|comprises", l[-40:], re.I):
            return "booked"
        cl = re.split(r"[,;]|\band\b", l)[-1]
        if re.search(r"(?:developer|company|promoter|builder)\s+(?:still\s+)?(?:holds?|retains?|has\s+left|is\s+left\s+with)\s*$", cl, re.I):
            return "unsold"
        if re.search(r"taken\s+up|snapped\s+up|picked\s+up|found\s+buyers|reserved|buyers?\s+(?:now\s+|already\s+)?(?:hold|own|have\s+bought|have\s+purchased)", cl, re.I):
            return "booked"
        cl2 = re.sub(r"head\s+of\s+sales|sales\s+(?:head|team|office|gallery|director|manager|chief)", " ", cl, flags=re.I)
        if re.search(r"\bbook\w*|\bsales\b|\bsold\b(?!\s+out)", cl2, re.I) and not re.search(r"total|comprises|overall|in all", cl2, re.I) \
                and not re.search(r"in\s+total|in\s+all\b|altogether", rn, re.I):
            return "booked"
        return "total"
    if re.match(rf"^\s*(?:unsold|unbooked)\s+{APT}", r, re.I):
        return "unsold"
    if re.match(rf"^\s*(?:booked|sold)\s+{APT}", r, re.I):
        return "booked"
    if re.search(r"\b(?:out\s+of\s+(?:a\s+total\s+of\s+|the\s+)?|(?:a|the)\s+total\s+of\s+)$", l, re.I):
        return "total"
    if re.search(r"unsold|unbooked", l[-75:], re.I):
        return "unsold"
    if re.search(r"booked|bookings|\bsold\b(?!\s+out)", l[-75:], re.I) and not re.search(r"\bsold\s+for\s*$", l, re.I):
        return "booked"
    if re.search(rf"total\s+{APT}|{APT}\s+in\s+total|number of {APT}", l[-90:], re.I) and not re.search(r"\bbook|\bsold\b(?!\s+out)|unsold", l[-40:], re.I):
        return "total"
    if re.search(r"apartment size|size of an apartment|average apartment|measures|unit size", l[-50:], re.I):
        return "size"
    if re.search(r"\b(?:the\s+)?(?:revised\s+|new\s+|corrected\s+|updated\s+)?total\s+(?:now\s+|currently\s+)?(?:stands|is|comes|came|reads|has\s+been\s+revised|was\s+revised)\s+(?:at\s+|to\s+)?$", l[-60:], re.I):
        return "total"
    return None

####################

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
        cell_pre = re.split(r"[;|]", m.before)[-1]
        if LAUNCH.search(cell_pre) and not CURRENT.search(cell_pre):
            return per, "launch"
        if CURRENT.search(cell_pre) and not LAUNCH.search(cell_pre):
            return per, "current"
        lp, cp = [x.start() for x in LAUNCH.finditer(lab)], [x.start() for x in CURRENT.finditer(lab)]
        if lp and cp:
            k = len(re.findall(r"(?:₹|Rs\.?|INR)\s*\d", m.before))
            first, second = ("launch", "current") if lp[0] < cp[0] else ("current", "launch")
            return per, (first if k == 0 else second)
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
        elif re.search(rf"(?:apartment|unit|flat|home)s?,?\s+(?:which|that)\s+(?:once\s+|first\s+|originally\s+)?(?:cost|sold\s+for|went\s+for|was\s+priced\s+at)\s*$", tail, re.I) or \
                (re.search(r"\b(?:sells?|sold|selling|goes|going|went|trades?|trading|priced|offered|available)\s+(?:at|for)\s*$", tail, re.I)
                 and re.search(rf"\b{APT}\b", m.sent, re.I) and not re.search(r"square\s+f(?:oo|ee)t|sq\.?\s*ft", tail, re.I)):
            per = "unit"
        elif re.search(rf"price|per\s+{APT}|{APT}\s+(?:was\s+)?priced|cost of an apartment|average\s+(?:apartment|unit|flat)\s+(?:now\s+)?(?:was|is|costs?|sold\s+for|went\s+for)|"
                       rf"(?:apartment|unit|flat)\s+(?:that\s+)?(?:now\s+)?(?:costs?|sold\s+for|went\s+for)", tail, re.I):
            per = "unit"
    if per is None:
        return None, None
    r = re.sub(r"\bsince\s+(?:the\s+)?(?:project'?s?\s+)?launch\w*", "", r, flags=re.I)
    if re.search(r"\bfrom\s*$", l) and re.match(r"^\s*(?:(?:per|a|/)\s*(?:square\s+f(?:oo|ee)t|sq\.?\s*ft|sqft|apartment|unit)\s*)?to\b", r, re.I):
        return per, "launch"
    if re.match(r"^\s*(?:(?:per|a|/)\s*(?:square\s+f(?:oo|ee)t|sq\.?\s*ft|sqft|apartment|unit)\s*)?,?\s*(?:which|that)\s+(?:was|is)\s+the\s+(?:earlier|lower|launch|original|initial|opening|starting)\b", r, re.I):
        return per, "launch"
    if re.match(r"^\s*(?:(?:per|a|/)\s*(?:square\s+f(?:oo|ee)t|sq\.?\s*ft|sqft|apartment|unit)\s*)?,?\s*(?:whereas|while|but|compared\s+with|against)\s+(?:the\s+)?(?:current|present|prevailing|latest|today's)\b", r, re.I) \
            and re.search(r"\bthen\b|\b(?:19|20)\d\d\b|\bat\s+the\s+time\b|\binitially\b|\bat\s+first\b", l[-70:], re.I):
        return per, "launch"
    after = near_right(re.sub(r"^\s*(?:per|a|/)\s*(?:square\s+f(?:oo|ee)t|sq\.?\s*ft|sqft|apartment|unit)\b", "", r, flags=re.I))
    after = re.split(r"\bcompar\w*|\bwith\s+(?:a|an|the)\b", after)[0]
    own_clause = re.split(r"[,;]|\b(?:compar\w*|whereas|while|against|versus|vs\.?|but|than|from|and\s+the)\b", r, maxsplit=1)[0][:100]
    aside = r"\(\s*[^()]*?\b(?:was|is|were|are|of|at|stood|stands)\s*$"
    after, own_clause = re.sub(aside, "", after), re.sub(aside, "", own_clause)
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
    if _fronted_launch(m):
        return per, "launch"
    clause = re.split(r";|,\s*(?:whereas|while|but|and)\b|\bwhereas\b|\bwhile\b", l)[-1]
    lpos = max([x.end() for x in LAUNCH.finditer(clause)] + [-1])
    cpos = max([x.end() for x in CURRENT.finditer(clause)] + [-1])
    if lpos >= 0 or cpos >= 0:
        return per, ("launch" if lpos > cpos else "current")
    if re.search(r"\bto\s*$", l):
        return per, "current"
    return per, "current"


UNFLAG_SENT = None
UNFLAG_KIND = "other"
LAST_REV_SIDS = []
COUNT_POLICY = "near_last"
LAST_DECOY_SIDS = []
OTHER_PROJ_KW = C(r"sister project|another project|other project|second project|neighbouring project|nearby project|"
                  r"a separate project|its other|group's other")
PRON = C(r"^\W*(?:(?:in|at|for|across|of)\b[^,]{0,40},?\s*)?(?:it|its|there|that project)\b|\bthere\b")


def _fronted_launch(m):
    """A fronted 'At launch, ...' clause makes the prices in it launch prices."""
    seg = re.split(r";", m.before)[-1]
    th = re.search(r"\b(?:noted|said|reported|explained|added|confirmed|observed)\s+that\s+(?=(?:soon|shortly|just|right|at|after|initially|originally)\b)", seg, re.I)
    if th:
        seg = seg[th.end():]
    fm = re.match(r"^\W*(?:A:\s*)?(?:(?:earlier\s+on|initially|at\s+first|originally)\b\s*,?\s*)?(?:(?:soon\s+|shortly\s+|just\s+|right\s+)?(?:at|after)\s+(?:the\s+time\s+of\s+)?(?:its\s+|the\s+)?launch|at\s+the\s+(?:outset|start)|earlier\s+on\b|initially\b|at\s+first\b|originally\b|when\s+(?:it|the\s+project|sales)\s+(?:was\s+|were\s+)?(?:first\s+)?(?:offered|opened|launched|began|started))\b", seg, re.I)
    if fm and not CURRENT.search(seg[fm.end():]) and not re.search(r"\bto\s*$", m.left):
        return True
    return bool(re.search(r"\b(?:rate|price)\s+(?:back\s+)?then\s+(?:was|stood|of)\s*$", m.left, re.I) and LAUNCH.search(m.before)
                and not CURRENT.search(m.left))


def _money_kind_when(m):
    l = clean_left(m.left)
    if LAUNCH.search(near_right(m.right)):
        return "launch"
    if _fronted_launch(m):
        return "launch"
    return "launch" if (LAUNCH.search(l[-40:]) and not re.search(r"\bto\s*$", l)) else "current"



#############################################################################################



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
        first_num = min([mm._s for mm in s.mentions] + [len(t)])
        subj = t[:first_num]
        if o and own and re.search(rf"\b{re.escape(own)}\b", subj, re.I) and not (oth_re and oth_re.search(subj)) and not OTHER_PROJ_KW.search(subj) \
                and not PHASE2.search(subj):
            o = False
        if not o and prev_other and s.para == prev_para and PRON.search(t) and not (own and re.search(rf"\b{re.escape(own)}\b", t, re.I)):
            o = True
        sent_other[s.sid] = o
        prev_other, prev_para = o, s.para
    facts = []
    heading, head_of_line = "", {}
    first_nonblank = next((i for i, l in enumerate(doc.lines) if l.strip()), 0)
    for li, line in enumerate(doc.lines):
        hm = re.match(r"^\s*\*\*(.+?)\*\*\s*:?\s*$", line) or re.match(r"^\s*([A-Z][^.|*]{2,80}?):\s*$", line)
        if hm and li != first_nonblank and len(hm.group(1).split()) <= 9:
            heading = hm.group(1)
        head_of_line[li] = heading
        im = re.match(r"^\s*\*\*([^*]{1,40}?)[.:]?\*\*[.:]?\s+\S", line)
        if im and not hm and li != first_nonblank and PHASE2.search(im.group(1)):
            head_of_line[li] = im.group(1)
    for m in doc.mentions:
        status = revision_status(m.left, m.row_label if m.in_table else "")
        if not status and not m.in_table and superseded_by_right(m.right):
            status = "old"
        if not status and not m.in_table and re.match(r"^\s*(?:(?:per|a)\s+(?:square\s+f(?:oo|ee)t|sq\.?\s*ft|unit|apartment)\s+)?replaces\b", m.right, re.I):
            status = "new"
        ctx_sent = m.sent if not m.in_table else f"{m.row_label} {m.col_header} {m.table_header}"
        head = head_of_line.get(m.line, "")
        phase2 = bool(PHASE2.search(f"{m.row_label} {m.col_header}" if m.in_table else ctx_sent) or PHASE2.search(head)
                      or OTHER_PROJ_KW.search(head) or (oth_re and oth_re.search(head) and not (own and re.search(rf"\b{re.escape(own)}\b", head, re.I))))
        if m.in_table:
            corner = m.table_header.split("|")[0].strip() if m.table_header else ""
            if OTHER_PROJ_KW.search(f"{m.row_label} {m.col_header} {corner}") or PHASE2.search(corner) \
                    or (oth_re and oth_re.search(f"{m.row_label} {m.col_header} {corner}")):
                phase2 = True
        elif sent_other[m.sent_id]:
            if not (own and re.search(rf"\b{re.escape(own)}\b", m.left, re.I) and not (oth_re and oth_re.search(m.left))):
                phase2 = True
        if phase2 and not m.in_table and not PHASE2.search(head) and not PHASE2.search(m.before) \
                and own and re.search(rf"\b{re.escape(own)}\b", m.before, re.I) and not PHASE2.search(near_right(m.right)) \
                and not OTHER_PROJ_KW.search(m.before) and not (oth_re and oth_re.search(m.before)):
            phase2 = False
        if m.pct:
            loc = re.split(r"[,;]|\b(?:and|while|whereas|but)\b", clean_left(m.left))[-1] + " " + near_right(m.right)
            if re.search(r"unsold|unbooked|remain|still\s+available|(?:yet|still)\s+to\s+be\s+(?:sold|booked)|on\s+(?:sale|offer)", loc, re.I):
                kind = "unsold_pct"
            elif re.search(r"book|sold", ctx_sent, re.I):
                kind = "booked_pct"
            else:
                kind = None
            when = None
        elif m.money:
            kind, when = _money_kind(m)
            if kind is None and facts and facts[-1]["m"].sent_id == m.sent_id and facts[-1]["m"].money \
                    and facts[-1]["kind"] and facts[-1]["kind"].split("_")[0] in ("sqft", "unit") and len(m.left) < 40:
                kind = facts[-1]["kind"].split("_")[0]
                lc = clean_left(m.left)[-45:]
                r40 = re.sub(r"\bsince\s+(?:the\s+)?launch\w*", "", m.right[:40], flags=re.I)
                lpos = max([x.end() for x in LAUNCH.finditer(lc)] + [-1])
                cpos = max([x.end() for x in CURRENT.finditer(lc)] + [-1])
                if re.search(r"\bto\s*$", lc):
                    when = "current"
                elif CURRENT.search(near_right(r40)) and not LAUNCH.search(near_right(r40)):
                    when = "current"
                elif LAUNCH.search(near_right(r40)) and not CURRENT.search(near_right(r40)):
                    when = "launch"
                elif lpos != cpos:
                    when = "launch" if lpos > cpos else "current"
                else:
                    when = "current" if (LAUNCH.search(facts[-1]["m"].right[:40]) or facts[-1]["kind"].endswith("launch")) else _money_kind_when(m)
            if kind in ("sqft", "unit"):
                kind = f"{kind}_{when}"
        else:
            kind, when = _count_kind(m), None
        if status == "new" and facts and not m.money:
            olds = [f for f in facts if f["status"] == "old" and f["kind"] and not f["m"].money
                    and m.sent_id - f["m"].sent_id <= 2]
            if olds and (kind is None or not re.match(r"^\s*(?:apartments?|units?|towers?|floors?|square)", m.right, re.I)
                         or (kind == "total" and olds[-1]["kind"] in ("booked", "unsold")
                             and not re.search(r"\btotal\b|\bin\s+all\b|comprises|overall|altogether", clean_left(m.left)[-60:] + " " + near_right(m.right), re.I))):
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
                else:
                    prev_f = [f for f in facts if f["m"].sent_id == prev_s.sid and f["kind"] and not f["m"].money and not f["m"].pct]
                    if prev_f and status == "new":
                        kind = prev_f[-1]["kind"]
                        if not prev_f[-1]["status"]:
                            prev_f[-1]["status"] = "old"
        if kind in ("sqft_current", "sqft_launch") and m.value >= 2e5:
            kind = kind.replace("sqft", "unit")
        elif kind in ("unit_current", "unit_launch") and m.value < 1e5:
            kind = kind.replace("unit", "sqft")
        f = dict(kind=kind, value=m.value, status=status, phase2=phase2, raw=m.raw, m=m)
        facts.append(f)

    global LAST_DECOY_SIDS
    LAST_DECOY_SIDS = sorted({f["m"].sent_id for f in facts if f["phase2"] and not f["m"].in_table})
    global LAST_REV_SIDS
    LAST_REV_SIDS = sorted({f["m"].sent_id for f in facts if f["status"] in ("old", "new") and not f["phase2"] and not f["m"].in_table})
    if UNFLAG_SENT is not None:
        for f in facts:
            if f["m"].sent_id == UNFLAG_SENT:
                if UNFLAG_KIND == "old":
                    f["status"] = ""
                else:
                    f["phase2"] = False
    NEVER_DECOY = ("booked_pct", "unsold_pct", "unsold", "towers", "floors", "per_floor", "per_tower", "size",
                   "sqft_current", "sqft_launch", "unit_launch")

    def pick(kind):
        c = [f for f in facts if f["kind"] == kind and not f["phase2"] and f["status"] != "old"]
        if not c and kind in NEVER_DECOY:
            c = [f for f in facts if f["kind"] == kind and f["status"] != "old" and not f.get("decoy_by_form")]
        if len(c) > 1 and any(f["status"] == "new" for f in c):
            c = [f for f in c if f["status"] == "new"]
        elif len(c) > 1 and kind in ("total", "booked", "unit_current") and len({f["value"] for f in c}) > 1:
            tainted = {f["m"].para for f in facts if f["phase2"] and not f["m"].in_table}
            clean = [f for f in c if f["m"].para not in tainted]
            if clean and len({f["value"] for f in clean}) == 1 and len(clean) < len(c):
                c = clean
            elif kind in ("total", "booked"):
                near = COUNT_POLICY == "near_last" and c[0]["m"].para == c[-1]["m"].para and abs(c[-1]["m"].sent_id - c[0]["m"].sent_id) <= 1
                c = c[-1:] if near else [f for f in c if f["value"] == c[0]["value"]]
            elif kind == "unit_current":
                pos = {id(f): k for k, f in enumerate(facts)}
                a_, b_ = pos[id(c[0])], pos[id(c[-1])]
                between = [g for g in facts[a_ + 1:b_] if g["kind"] in ("total", "booked", "unsold", "booked_pct", "unsold_pct")]
                ratio = c[-1]["value"] / c[0]["value"]
                same_sent = c[0]["m"].sent_id == c[-1]["m"].sent_id
                if between or (not same_sent and not (1.0 <= ratio <= 1.65)):
                    c = [f for f in c if f["value"] == c[0]["value"]]
        if len(c) > 1 and kind == "sqft_current" and not any(f["status"] == "new" for f in c):
            cnt = {}
            for f in c:
                cnt[f["value"]] = cnt.get(f["value"], 0) + 1
            top = max(cnt, key=lambda v: (cnt[v], v))
            c = [f for f in c if f["value"] != top] + [f for f in c if f["value"] == top]
        return c

    have = {k: bool(pick(k)) for k in ("towers", "floors", "per_floor", "booked_pct", "unsold_pct", "unsold", "sqft_current", "size")}
    decoy_kinds = set()
    if have["towers"] and have["floors"] and have["per_floor"]:
        decoy_kinds.add("total")
    if have["booked_pct"] or have["unsold_pct"] or have["unsold"]:
        decoy_kinds.add("booked")
    if have["sqft_current"] and have["size"]:
        decoy_kinds.add("unit_current")
    decoy_sents = {f["m"].sent_id for f in facts if f["kind"] in decoy_kinds and not f["phase2"] and f["status"] != "old"
                   and not f["m"].in_table}
    if decoy_sents:
        for f in facts:
            if f["kind"] in ("total", "booked", "unit_current") and f["m"].sent_id in decoy_sents and not f["m"].in_table:
                f["phase2"] = True
                f["decoy_by_form"] = True
    out = {}
    for k in ("total", "booked", "unsold", "booked_pct", "unsold_pct", "per_tower", "towers", "floors", "per_floor", "size", "club", "land",
              "unit_current", "unit_launch", "sqft_current", "sqft_launch"):
        c = pick(k)
        if c:
            out[k], out["n_" + k] = c[-1]["value"], len(c)
    if decoy_kinds:
        out["decoy_kinds"] = ",".join(sorted(decoy_kinds))
    own_vals = lambda k: sorted({f["value"] for f in facts if f["kind"] == k and not f["phase2"] and f["status"] != "old"})
    if not (("sqft_current" in out and "size" in out) or "unit_current" in out):
        if len(own_vals("sqft_launch")) >= 2 and "size" in out:
            out["sqft_current"], out["P_fallback"] = own_vals("sqft_launch")[-1], "max launch rate"
        elif len(own_vals("unit_launch")) >= 2:
            out["unit_current"], out["P_fallback"] = own_vals("unit_launch")[-1], "max launch price"
    no_n = not ("total" in out or all(k in out for k in ("towers", "floors", "per_floor")) or ("towers" in out and "per_tower" in out))
    if no_n and len(own_vals("booked")) >= 2 and not any(k in out for k in ("unsold", "booked_pct", "unsold_pct")):
        bv = own_vals("booked")
        out["total"], out["booked"], out["N_fallback"] = bv[-1], bv[0], "two booked counts"
    no_b = not any(k in out for k in ("booked", "booked_pct", "unsold_pct", "unsold"))
    n_tfp = out["towers"] * out["floors"] * out["per_floor"] if all(k in out for k in ("towers", "floors", "per_floor")) else None
    if no_b and n_tfp:
        stray = [f for f in facts if f["kind"] == "total" and f.get("decoy_by_form") and f["status"] != "old" and f["value"] < n_tfp]
        kw_ph2 = any(f["phase2"] and not f.get("decoy_by_form") for f in facts)
        if len(stray) == 1 and not kw_ph2:
            out["booked"], out["B_fallback"] = stray[0]["value"], "stray total as booked"
    if all(k in out for k in ("towers", "floors", "per_floor")):
        out["N"], out["N_src"] = out["towers"] * out["floors"] * out["per_floor"], "towers*floors*per_floor"
    elif "total" in out:
        out["N"], out["N_src"] = out["total"], "direct"
    elif "towers" in out and "per_tower" in out:
        out["N"], out["N_src"] = out["towers"] * out["per_tower"], "towers*per_tower"
    elif "booked" in out and "unsold" in out:
        out["N"], out["N_src"] = out["booked"] + out["unsold"], "booked+unsold"
    if "booked_pct" in out and "N" in out:
        out["B"], out["B_src"] = out["booked_pct"] / 100 * out["N"], "pct"
    elif "unsold_pct" in out and "N" in out:
        out["B"], out["B_src"] = (100 - out["unsold_pct"]) / 100 * out["N"], "100-unsold_pct"
    elif "unsold" in out and "N" in out:
        out["B"], out["B_src"] = out["N"] - out["unsold"], "N-unsold"
    elif "booked" in out:
        out["B"], out["B_src"] = out["booked"], "direct"
    if "sqft_current" in out and "size" in out:
        out["P"], out["P_src"] = out["sqft_current"] * out["size"], "rate*size"
    elif "unit_current" in out:
        out["P"], out["P_src"] = out["unit_current"], "unit"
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

