"""Pre-bill review agent.

For each claim it plans a sequence of tool calls (policy lookup, coding check, prior-auth
check, evidence extraction), verifies its own citations, and returns a structured decision.
Low-confidence or conflicting cases are escalated to a human reviewer instead of guessed.
"""
from .policies import BY_ID
from . import tools as T

DECISIONS = ["SUBMIT", "REQUEST_AUTH", "ADD_DOCUMENTATION", "FIX_CODING", "ESCALATE"]
CARC = {"REQUEST_AUTH": "CO-197", "ADD_DOCUMENTATION": "CO-50", "FIX_CODING": "CO-11"}

IMAGING_CONFIRMS_TEAR = r"(mri|imaging)[^.;]*(shows|showed|confirms|confirmed|demonstrates|demonstrated|revealed|reveals)[^.;]*tear"
HST_FAILED = (r"((home sleep (?:apnea )?test|hsat|\bhst\b)[^.;]*(non-?diagnostic|failed|inconclusive|"
              r"contraindicated|technically inadequate))|contraindicat|severe copd|heart failure|neuromuscular")
COMORBIDITY = r"(type 2 diabetes|t2dm|diabetes|hypertension|\bhtn\b|sleep apnea|\bosa\b)"
DIET_6MO = r"((6|six)[- ]month[^.;]*(supervised|program|diet))|(supervised[^.;]*(6|six|seven|eight|nine|twelve) months)"
HBOC_HISTORY = (r"((mother|sister|daughter|father|brother|aunt|first-degree relative)[^.;]*(breast|ovarian) cancer)|"
                r"(personal history of (breast|ovarian) cancer)|((familial|known)[^.;]*brca[^.;]*mutation)|(brca[^.;]*carrier)")
FRACTURE = r"(fragility fracture|hip fracture|vertebral (?:compression )?fracture|wrist fracture after a fall)"
BMI = r"bmi(?:\s+of|\s+is|:)?\s*(\d+(?:\.\d+)?)"
TSCORE = r"t-?score(?:\s+of|\s+is|:)?\s*(-\d+(?:\.\d+)?)"


class Agent:
    def __init__(self, escalate_below=0.6):
        self.escalate_below = escalate_below

    def _call(self, trace, name, **kwargs):
        out = T.TOOLS[name](**kwargs)
        shown = {k: (v if k != "policy" else v["id"]) for k, v in kwargs.items() if k not in ("note", "claim")}
        trace.append({"tool": name, "args": shown, "result": out})
        return out

    def review(self, claim):
        trace, evidence, reasons = [], [], []
        note = claim.get("note", "")

        def done(decision, policy_id=None, confidence=0.95):
            if decision != "ESCALATE" and confidence < self.escalate_below:
                reasons.append(f"confidence {confidence:.2f} below {self.escalate_below}; sent to a reviewer")
                decision = "ESCALATE"
            ok = self._verify(note, policy_id, claim.get("cpt"), evidence)
            if not ok and decision != "ESCALATE":
                reasons.append("citation check failed; sent to a reviewer")
                decision = "ESCALATE"
            return {"claim_id": claim["claim_id"], "decision": decision, "carc_risk": CARC.get(decision),
                    "policy_id": policy_id, "reasons": reasons, "evidence": evidence,
                    "confidence": round(confidence, 2), "trace": trace}

        # 1. which policy covers this service?
        hit = self._call(trace, "lookup_policy", cpt=claim.get("cpt", ""))
        if not hit["found"]:
            cands = self._call(trace, "search_policies", query=note, k=3)["results"]
            reasons.append(f"no policy for service code {claim.get('cpt')}; closest: "
                           + ", ".join(c["policy_id"] for c in cands))
            return done("ESCALATE")
        policy = BY_ID[hit["policy_id"]]
        pid = policy["id"]

        # 2. coding: diagnosis must support the service
        dx = self._call(trace, "check_dx_codes", icd10=claim.get("icd10", []), policy=policy)
        if not dx["ok"]:
            reasons.append(dx["reason"])
            return done("FIX_CODING", pid)

        # 3. prior authorization
        auth = self._call(trace, "check_auth", claim=claim, policy=policy)
        if auth["required"] and not auth["on_file"]:
            reasons.append(f"{policy['title']} needs prior authorization and none is on file")
            return done("REQUEST_AUTH", pid)

        # 4. medical necessity
        status, conf = self._medical_necessity(policy, note, trace, evidence, reasons)
        if status == "conflict":
            return done("ESCALATE", pid, conf)
        if status == "unmet":
            return done("ADD_DOCUMENTATION", pid, conf)
        reasons.append("coverage, coding, authorization and documentation checks passed")
        return done("SUBMIT", pid, conf)

    # ------------------------------------------------------------------
    def _medical_necessity(self, policy, note, trace, evidence, reasons):
        c = policy["criteria"]
        conf = 0.95

        def cite(r):
            if r.get("found") or r.get("sentence"):
                evidence.append(r["sentence"])

        if "conservative_weeks" in c:
            need = c["conservative_weeks"]
            if c.get("red_flags_override"):
                part = "spine" if policy["id"] == "POL-IMG-001" else "knee"
                rf = self._call(trace, "find_red_flags", note=note, body_part=part)
                if rf["found"] and not rf["hedged"]:
                    cite(rf)
                    reasons.append("red flag documented, conservative-therapy requirement waived")
                    return "met", conf
            ms = self._call(trace, "extract_conservative_weeks", note=note)["mentions"]
            if any(m["hedged"] for m in ms):
                for m in ms:
                    cite(m)
                reasons.append("conservative-therapy history is hedged or uncertain in the note")
                return "conflict", 0.4
            weeks = [m["weeks"] for m in ms]
            if weeks and min(weeks) < need <= max(weeks) and len(set(weeks)) > 1:
                for m in ms:
                    cite(m)
                reasons.append(f"note gives conflicting durations {sorted(set(weeks))} against a {need}-week rule")
                return "conflict", 0.45
            if not weeks or max(weeks) < need:
                for m in ms:
                    cite(m)
                reasons.append(f"needs {need} weeks of conservative therapy; note documents "
                               f"{max(weeks) if weeks else 'none'}")
                return "unmet", conf
            cite(max(ms, key=lambda m: m["weeks"]))

        if c.get("requires_imaging_confirmation"):
            r = self._call(trace, "find_phrase", note=note, pattern=IMAGING_CONFIRMS_TEAR)
            if not r["found"]:
                reasons.append("no imaging confirmation of the tear in the note")
                return "unmet", conf
            cite(r)

        if c.get("requires_hst_failed"):
            r = self._call(trace, "find_phrase", note=note, pattern=HST_FAILED)
            if not r["found"]:
                reasons.append("no failed or contraindicated home sleep test documented")
                return "unmet", conf
            cite(r)

        if "bmi_min" in c:
            bmi = self._call(trace, "extract_number", note=note, pattern=BMI)
            como = self._call(trace, "find_phrase", note=note, pattern=COMORBIDITY)
            diet = self._call(trace, "find_phrase", note=note, pattern=DIET_6MO)
            if bmi is None:
                reasons.append("BMI not documented")
                return "unmet", conf
            bmi_ok = bmi >= c["bmi_min"] or (bmi >= c["bmi_min_with_comorbidity"] and como["found"])
            if not bmi_ok:
                reasons.append(f"BMI {bmi} does not meet the threshold")
                return "unmet", conf
            if not diet["found"]:
                reasons.append("6-month supervised weight-loss program not documented")
                return "unmet", conf
            evidence.append(next(s for s in T._sentences(note) if "bmi" in s.lower()))
            cite(diet)
            if bmi < c["bmi_min"]:
                cite(como)

        if c.get("requires_family_or_personal_history"):
            r = self._call(trace, "find_phrase", note=note, pattern=HBOC_HISTORY)
            if not r["found"]:
                reasons.append("no qualifying personal or family cancer history documented")
                return "unmet", conf
            if r["hedged"]:
                cite(r)
                reasons.append("family history is uncertain")
                return "conflict", 0.4
            cite(r)

        if "tscore_max" in c:
            t = self._call(trace, "extract_number", note=note, pattern=TSCORE)
            fx = self._call(trace, "find_phrase", note=note, pattern=FRACTURE)
            if fx["found"]:
                cite(fx)
            elif t is not None and t <= c["tscore_max"]:
                evidence.append(next(s for s in T._sentences(note) if "score" in s.lower()))
            else:
                reasons.append(f"T-score {t} above {c['tscore_max']} and no fragility fracture")
                return "unmet", conf
        return "met", conf

    @staticmethod
    def _verify(note, policy_id, cpt, evidence):
        """Every cited sentence must appear in the note, and the cited policy must cover the code."""
        if policy_id and cpt not in BY_ID[policy_id]["cpt"]:
            return False
        return all(e in note for e in evidence)
