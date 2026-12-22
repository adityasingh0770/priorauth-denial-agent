"""Tools the agent can call. Each takes plain data and returns a dict, so every call
can be logged in the agent's trace."""
import math
import re
from collections import Counter

from .policies import POLICIES, BY_CPT

# ---------------------------------------------------------------- retrieval (BM25)
_TOKEN = re.compile(r"[a-z0-9]+(?:\.[a-z0-9]+)?")
_STOP = set("a an the of or and for to with is are be in on as at by such than no not more".split())


def tokenize(text):
    return [t for t in _TOKEN.findall(text.lower()) if t not in _STOP]


class BM25:
    def __init__(self, docs, k1=1.5, b=0.75):
        self.docs = [tokenize(d) for d in docs]
        self.k1, self.b = k1, b
        self.avgdl = sum(map(len, self.docs)) / len(self.docs)
        df = Counter(t for d in self.docs for t in set(d))
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}
        self.tf = [Counter(d) for d in self.docs]

    def scores(self, query):
        q = tokenize(query)
        out = []
        for tf, d in zip(self.tf, self.docs):
            s = 0.0
            for t in q:
                if t in tf:
                    f = tf[t]
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * len(d) / self.avgdl))
            out.append(s)
        return out


_INDEX = BM25([f"{p['title']} {' '.join(p['cpt'])} {p['text']}" for p in POLICIES])


def search_policies(query, k=3):
    """Rank policies for a free-text query. Returns ids and scores, best first."""
    s = _INDEX.scores(query)
    order = sorted(range(len(POLICIES)), key=lambda i: -s[i])[:k]
    return {"results": [{"policy_id": POLICIES[i]["id"], "score": round(s[i], 3)} for i in order if s[i] > 0]}


def lookup_policy(cpt):
    """Exact lookup of the policy that covers a service code."""
    p = BY_CPT.get(cpt)
    return {"found": p is not None, "policy_id": p["id"] if p else None}


# ---------------------------------------------------------------- coding checks
def check_dx_codes(icd10, policy):
    """Is at least one diagnosis code on the claim covered for this service?"""
    if not icd10:
        return {"ok": False, "reason": "no diagnosis code on claim"}
    hits = [c for c in icd10 if any(c.startswith(p) for p in policy["covered_dx_prefixes"])]
    return {"ok": bool(hits), "matched": hits,
            "reason": "" if hits else f"none of {icd10} are covered for {policy['cpt'][0]}"}


def check_auth(claim, policy):
    """Is prior auth needed, and is an approved one on file?"""
    needed = policy["prior_auth"]
    limit = policy["criteria"].get("visit_limit_without_auth")
    if limit and claim.get("visit_number", 0) > limit:
        needed = True
    return {"required": needed, "on_file": bool(claim.get("auth_number"))}


# ---------------------------------------------------------------- evidence extraction
_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
        "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "a": 1, "an": 1}
_CONSERVATIVE = r"(physical therapy|physiotherapy|physio|\bpt\b|nsaids?|ibuprofen|naproxen|meloxicam|home exercise|bracing|brace|chiropractic|steroid injection|injection|conservative (?:care|therapy|treatment|management))"
_NEG = re.compile(r"\b(no|not|never|denies|without|declined|has not|hasn't|yet to|did not|didn't)\b")
_HEDGE = re.compile(r"\b(unclear|uncertain|possibly|reportedly|unsure|unknown|conflicting|per patient, may)\b")
_DUR = re.compile(r"\b(\d+(?:\.\d+)?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|a|an)"
                  r"(?:\s*(?:-|to)\s*\d+)?\s*(?:-\s*)?(weeks?|wks?|months?|mos?)\b(?:\s+and\s+a\s+half)?")


def _sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.;!?])\s+", text) if s.strip()]


def _negated(sentence, start):
    window = sentence[max(0, start - 40):start].lower()
    return bool(_NEG.search(window))


def _weeks(match):
    n = match.group(1).lower()
    n = float(_NUM.get(n, n)) if not n.replace(".", "").isdigit() else float(n)
    unit = match.group(2).lower()
    w = n * 4.345 if unit.startswith("mo") else n
    if "and a half" in match.group(0).lower():
        w += (4.345 if unit.startswith("mo") else 1) / 2
    return w


def extract_conservative_weeks(note):
    """Weeks of conservative treatment the note documents, per mention."""
    found = []
    for s in _sentences(note):
        low = s.lower()
        for m in re.finditer(_CONSERVATIVE, low):
            if _negated(low, m.start()):
                continue
            durs = [(_weeks(d), d.start()) for d in _DUR.finditer(low)]
            if not durs:
                continue
            w = min(durs, key=lambda d: abs(d[1] - m.start()))[0]
            found.append({"weeks": round(w, 1), "sentence": s, "hedged": bool(_HEDGE.search(low))})
            break
    return {"mentions": found}


_RED_FLAGS = {
    "spine": r"(cauda equina|saddle (?:anesthesia|numbness)|bowel or bladder|bladder (?:incontinence|retention)|"
             r"progressive (?:weakness|neurological deficit|numbness)|foot drop|history of (?:cancer|malignancy)|"
             r"metastatic|fever|osteomyelitis|compression fracture|trauma)",
    "knee": r"(locking|locks|catching|instability|gives way|giving way|effusion|acute (?:injury|trauma))",
}


def find_phrase(note, pattern):
    """Return the first non-negated sentence that matches pattern."""
    for s in _sentences(note):
        low = s.lower()
        m = re.search(pattern, low)
        if m and not _negated(low, m.start()):
            return {"found": True, "sentence": s, "hedged": bool(_HEDGE.search(low))}
    return {"found": False}


def find_red_flags(note, body_part):
    return find_phrase(note, _RED_FLAGS[body_part])


def extract_number(note, pattern):
    m = re.search(pattern, note, re.I)
    return float(m.group(1)) if m else None


TOOLS = {
    "lookup_policy": lookup_policy,
    "search_policies": search_policies,
    "check_dx_codes": check_dx_codes,
    "check_auth": check_auth,
    "extract_conservative_weeks": extract_conservative_weeks,
    "find_red_flags": find_red_flags,
    "find_phrase": find_phrase,
    "extract_number": extract_number,
}
