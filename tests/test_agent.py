import unittest

from priorauth_agent.agent import Agent
from priorauth_agent import tools as T
from priorauth_agent.policies import BY_ID


def claim(**kw):
    base = {"claim_id": "T1", "cpt": "72148", "icd10": ["M54.16"], "auth_number": "PA1", "note": ""}
    base.update(kw)
    return base


class ToolTests(unittest.TestCase):
    def test_weeks_digits_words_months(self):
        for note, want in [("Completed 8 weeks of physical therapy.", 8), ("Did six weeks of PT.", 6),
                           ("Two months of physiotherapy failed.", 8.7), ("PT for 10 wks.", 10)]:
            got = T.extract_conservative_weeks(note)["mentions"]
            self.assertAlmostEqual(got[0]["weeks"], want, places=1, msg=note)

    def test_negated_therapy_is_ignored(self):
        self.assertEqual(T.extract_conservative_weeks("Has not tried physical therapy for 8 weeks.")["mentions"], [])

    def test_negated_red_flag_is_ignored(self):
        self.assertFalse(T.find_red_flags("Denies saddle anesthesia or bowel or bladder changes.", "spine")["found"])
        self.assertTrue(T.find_red_flags("Progressive weakness with foot drop.", "spine")["found"])

    def test_dx_prefix_match(self):
        pol = BY_ID["POL-IMG-001"]
        self.assertTrue(T.check_dx_codes(["M54.16"], pol)["ok"])
        self.assertFalse(T.check_dx_codes(["J06.9"], pol)["ok"])
        self.assertFalse(T.check_dx_codes([], pol)["ok"])

    def test_pt_visit_limit_triggers_auth(self):
        pol = BY_ID["POL-REH-001"]
        self.assertFalse(T.check_auth({"visit_number": 12}, pol)["required"])
        self.assertTrue(T.check_auth({"visit_number": 13}, pol)["required"])

    def test_bm25_finds_policy_from_text(self):
        top = T.search_policies("sleep study polysomnography for apnea")["results"][0]["policy_id"]
        self.assertEqual(top, "POL-SLP-001")


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.agent = Agent()

    def test_clean_claim_submits_with_citation(self):
        note = "Low back pain to the leg. Completed 8 weeks of physical therapy."
        out = self.agent.review(claim(note=note))
        self.assertEqual(out["decision"], "SUBMIT")
        self.assertTrue(all(e in note for e in out["evidence"]))

    def test_missing_auth(self):
        out = self.agent.review(claim(auth_number=None, note="Completed 8 weeks of PT."))
        self.assertEqual((out["decision"], out["carc_risk"]), ("REQUEST_AUTH", "CO-197"))

    def test_short_therapy_needs_documentation(self):
        out = self.agent.review(claim(note="Started PT 2 weeks ago."))
        self.assertEqual((out["decision"], out["carc_risk"]), ("ADD_DOCUMENTATION", "CO-50"))

    def test_red_flag_waives_therapy_rule(self):
        self.assertEqual(self.agent.review(claim(note="New saddle anesthesia and urinary retention."))["decision"], "SUBMIT")

    def test_wrong_dx_is_coding_issue(self):
        self.assertEqual(self.agent.review(claim(icd10=["J06.9"], note="8 weeks of PT."))["decision"], "FIX_CODING")

    def test_hedged_history_escalates(self):
        out = self.agent.review(claim(note="Reportedly did PT for about 8 weeks, records unclear."))
        self.assertEqual(out["decision"], "ESCALATE")

    def test_conflicting_durations_escalate(self):
        out = self.agent.review(claim(note="Started PT 2 weeks ago. Has done home exercise for 8 weeks."))
        self.assertEqual(out["decision"], "ESCALATE")

    def test_unknown_service_escalates_with_candidates(self):
        out = self.agent.review(claim(cpt="27447", note="Total knee replacement."))
        self.assertEqual(out["decision"], "ESCALATE")
        self.assertIn("closest", out["reasons"][0])

    def test_every_tool_call_is_traced(self):
        out = self.agent.review(claim(note="Completed 8 weeks of PT."))
        self.assertEqual([t["tool"] for t in out["trace"]][:3], ["lookup_policy", "check_dx_codes", "check_auth"])

    def test_bad_citation_is_escalated(self):
        self.assertFalse(Agent._verify("note text", "POL-IMG-001", "72148", ["not in the note"]))
        self.assertFalse(Agent._verify("note text", "POL-IMG-001", "73721", []))


if __name__ == "__main__":
    unittest.main()
