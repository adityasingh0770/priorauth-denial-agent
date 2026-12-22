"""Generate the synthetic evaluation set.

Each claim comes from a scenario whose correct decision is fixed when the scenario is
written, before the agent sees it. Notes are written in varied clinical phrasing
(abbreviations, spelled-out numbers, negations, hedges) so the agent has to read them,
not match one template. No real patient data is used anywhere.

Usage: python data_gen.py  -> data/claims.jsonl
"""
import json
import random
from pathlib import Path

rng = random.Random(2026)

# ---------------------------------------------------------------- phrase banks
PT_LONG = [
    "Completed 8 weeks of physical therapy without relief.",
    "She did six weeks of PT with minimal improvement.",
    "Has been on naproxen for 7 weeks and a home exercise program, still symptomatic.",
    "Two months of physiotherapy failed to improve the pain.",
    "Tried ibuprofen and PT for 10 wks.",
    "Completed PT x8 weeks with no change.",
    "Month-long course of meloxicam plus a home exercise program, now 9 weeks of PT.",
    "Failed conservative management including 12 weeks of physical therapy.",
]
PT_SHORT = [
    "Started physical therapy 2 weeks ago.",
    "Has done 3 weeks of PT so far.",
    "On ibuprofen for 10 days; PT just started.",
    "Completed one week of physiotherapy.",
    "Took naproxen for 3 wks.",
]
PT_NONE = [
    "Has not tried physical therapy.",
    "No PT or NSAIDs to date.",
    "Patient declined physical therapy.",
    "",
]
SPINE_RED = [
    "Reports new saddle anesthesia and urinary retention.",
    "Progressive weakness in the left leg with foot drop on exam.",
    "History of cancer (breast, 2019), concern for metastatic disease.",
    "Fever and back pain after recent IV drug use, rule out osteomyelitis.",
]
SPINE_RED_NEG = [
    "Denies saddle anesthesia or bowel or bladder changes.",
    "No fever, no history of cancer, no trauma.",
]
SPINE_BASE = [
    "45 y/o with low back pain radiating down the right leg.",
    "Chronic lumbar pain with radicular symptoms to the left calf.",
    "Low back pain with numbness along the L5 dermatome.",
]
KNEE_BASE = [
    "Right knee pain after twisting injury playing football.",
    "Medial left knee pain for 3 months, worse with stairs.",
    "Knee pain and swelling, suspected meniscal tear.",
]
KNEE_MECH = [
    "Knee locks intermittently and gives way on stairs.",
    "Reports catching and episodes of the knee locking.",
    "Acute injury with large effusion on exam.",
]
KNEE_CONS_LONG = ["Completed 5 weeks of physical therapy and bracing.", "Used a brace and NSAIDs for six weeks.",
                  "Four weeks of PT with persistent symptoms."]
KNEE_CONS_SHORT = ["Started PT 1 week ago.", "Has used a brace for 2 weeks."]
MRI_TEAR = ["MRI shows a complex tear of the medial meniscus.", "MRI of the right knee confirmed a posterior horn meniscal tear.",
            "Imaging demonstrated a bucket-handle tear."]
HST_FAIL = ["Home sleep apnea test was non-diagnostic due to poor signal.", "HSAT failed twice.",
            "Home sleep testing is contraindicated given severe COPD.", "Has heart failure with reduced EF, so a home test is not appropriate."]
SLEEP_BASE = ["Loud snoring, witnessed apneas and daytime sleepiness.", "Excessive daytime sleepiness, Epworth score 16."]
HBOC_YES = ["Mother diagnosed with breast cancer at 42.", "Sister with ovarian cancer.",
            "Personal history of breast cancer, treated 2021.", "Known familial BRCA1 mutation in the family."]
HBOC_NO = ["No family history of cancer.", "Requests testing for peace of mind; no known cancer history."]
HBOC_HEDGE = ["Possibly an aunt had ovarian cancer, family history unclear.",
              "Reportedly her mother had breast cancer but this is uncertain."]


def note(*parts):
    return " ".join(p for p in parts if p)


def make(cid, cpt, icd10, decision, text, auth=True, visit=None):
    c = {"claim_id": cid, "cpt": cpt, "icd10": icd10, "auth_number": f"PA{rng.randint(10000, 99999)}" if auth else None,
         "note": text, "gold": decision}
    if visit is not None:
        c["visit_number"] = visit
    return c


def scenarios():
    out = []
    add = lambda *a, **k: out.append(make(f"C{len(out) + 1:03d}", *a, **k))
    sdx = lambda: [rng.choice(["M54.16", "M51.26", "M54.17", "M48.061"])]
    kdx = lambda: [rng.choice(["M23.211", "S83.241A", "M17.11"])]
    for _ in range(6):
        add("72148", sdx(), "SUBMIT", note(rng.choice(SPINE_BASE), rng.choice(PT_LONG)))
    for _ in range(4):
        add("72148", sdx(), "SUBMIT", note(rng.choice(SPINE_BASE), rng.choice(SPINE_RED), rng.choice(PT_NONE)))
    for _ in range(6):
        add("72148", sdx(), "ADD_DOCUMENTATION", note(rng.choice(SPINE_BASE), rng.choice(PT_SHORT + PT_NONE),
                                                      rng.choice(SPINE_RED_NEG + [""])))
    for _ in range(4):
        add("72148", sdx(), "REQUEST_AUTH", note(rng.choice(SPINE_BASE), rng.choice(PT_LONG)), auth=False)
    for _ in range(3):
        add("72148", [rng.choice(["J06.9", "R10.9", "K21.9"])], "FIX_CODING", note(rng.choice(SPINE_BASE), rng.choice(PT_LONG)))
    add("72148", [], "FIX_CODING", note(rng.choice(SPINE_BASE), rng.choice(PT_LONG)))
    for t in ["Reportedly did PT for about 8 weeks, but records are unclear.",
              "Possibly completed six weeks of physical therapy elsewhere; unknown dates."]:
        add("72148", sdx(), "ESCALATE", note(rng.choice(SPINE_BASE), t))
    add("72148", sdx(), "ESCALATE", note(rng.choice(SPINE_BASE), "Started PT 2 weeks ago.",
                                         "Patient states she has done home exercise for 8 weeks."))

    for _ in range(4):
        add("73721", kdx(), "SUBMIT", note(rng.choice(KNEE_BASE), rng.choice(KNEE_CONS_LONG)))
    for _ in range(3):
        add("73721", kdx(), "SUBMIT", note(rng.choice(KNEE_BASE), rng.choice(KNEE_MECH)))
    for _ in range(4):
        add("73721", kdx(), "ADD_DOCUMENTATION", note(rng.choice(KNEE_BASE[1:]), rng.choice(KNEE_CONS_SHORT + ["No PT yet."])))
    for _ in range(3):
        add("73721", kdx(), "REQUEST_AUTH", note(rng.choice(KNEE_BASE), rng.choice(KNEE_CONS_LONG)), auth=False)
    add("73721", ["I10"], "FIX_CODING", note(rng.choice(KNEE_BASE), rng.choice(KNEE_CONS_LONG)))

    for _ in range(3):
        add("70450", [rng.choice(["S06.0X0A", "R51.9", "G44.309"])], "SUBMIT",
            "Head injury after a fall, brief loss of consciousness.", auth=False)
    for _ in range(2):
        add("70450", ["M54.50"], "FIX_CODING", "Low back pain, ordering CT head.", auth=False)

    for _ in range(4):
        add("95810", ["G47.33"], "SUBMIT", note(rng.choice(SLEEP_BASE), rng.choice(HST_FAIL)))
    for _ in range(3):
        add("95810", ["G47.33"], "ADD_DOCUMENTATION", note(rng.choice(SLEEP_BASE), "Referred for an in-lab study."))
    for _ in range(2):
        add("95810", ["G47.33"], "REQUEST_AUTH", note(rng.choice(SLEEP_BASE), rng.choice(HST_FAIL)), auth=False)

    for v in [4, 8, 11]:
        add("97110", ["M54.50"], "SUBMIT", f"PT visit {v} for low back pain, improving.", auth=False, visit=v)
    for v in [14, 18, 22]:
        add("97110", ["M54.50"], "REQUEST_AUTH", f"PT visit {v} for low back pain, slow progress.", auth=False, visit=v)
    for v in [15, 20]:
        add("97110", ["M17.11"], "SUBMIT", f"PT visit {v} for knee osteoarthritis with progress note.", auth=True, visit=v)

    for _ in range(3):
        add("29881", ["M23.211"], "SUBMIT", note(rng.choice(KNEE_BASE), rng.choice(MRI_TEAR), rng.choice(PT_LONG)))
    for _ in range(3):
        add("29881", ["M23.211"], "ADD_DOCUMENTATION", note(rng.choice(KNEE_BASE), rng.choice(PT_LONG), "No imaging yet."))
    add("29881", ["M23.211"], "ADD_DOCUMENTATION", note(rng.choice(KNEE_BASE), rng.choice(MRI_TEAR), rng.choice(PT_SHORT)))
    for _ in range(2):
        add("29881", ["S83.241A"], "REQUEST_AUTH", note(rng.choice(MRI_TEAR), rng.choice(PT_LONG)), auth=False)

    for dx in ["R07.9", "I50.22", "R00.2", "R01.1"]:
        add("93306", [dx], "SUBMIT", "Evaluate cardiac function.", auth=False)
    for dx in ["M54.50", "J45.909"]:
        add("93306", [dx], "FIX_CODING", "Evaluate cardiac function.", auth=False)

    progs = ["Completed a 6-month medically supervised weight-loss program.",
             "Finished a six month supervised diet program with the dietitian."]
    for b in [41.2, 44.0, 52.3]:
        add("43644", ["E66.01", "Z68.41"], "SUBMIT", note(f"BMI of {b}.", rng.choice(progs)))
    for b, como in [(36.5, "Type 2 diabetes on metformin."), (38.0, "Hypertension and obstructive sleep apnea on CPAP.")]:
        add("43644", ["E66.01", "Z68.36"], "SUBMIT", note(f"BMI: {b}.", como, rng.choice(progs)))
    add("43644", ["E66.01", "Z68.37"], "ADD_DOCUMENTATION", note("BMI is 37.4.", "No other medical problems.", rng.choice(progs)))
    add("43644", ["E66.01", "Z68.41"], "ADD_DOCUMENTATION", note("BMI of 43.1.", "Has tried dieting on her own."))
    add("43644", ["E66.01", "Z68.41"], "REQUEST_AUTH", note("BMI of 45.", rng.choice(progs)), auth=False)

    for t in HBOC_YES:
        add("81162", ["Z80.3"], "SUBMIT", t)
    for t in HBOC_NO:
        add("81162", ["Z80.3"], "ADD_DOCUMENTATION", t)
    for t in HBOC_HEDGE:
        add("81162", ["Z80.3"], "ESCALATE", t)

    add("J0897", ["M81.0"], "SUBMIT", "DEXA T-score of -2.8 at the lumbar spine.")
    add("J0897", ["M81.0"], "SUBMIT", "Vertebral compression fracture last year; T-score -2.1.")
    add("J0897", ["M81.0"], "ADD_DOCUMENTATION", "DEXA T-score -1.9, osteopenia.")
    add("J0897", ["M85.80"], "FIX_CODING", "DEXA T-score -2.7.")

    for cpt, t in [("27447", "Total knee replacement for end-stage osteoarthritis."),
                   ("64483", "Lumbar epidural steroid injection for radiculopathy."),
                   ("77067", "Screening mammogram.")]:
        add(cpt, ["M17.11"], "ESCALATE", t)
    return out


if __name__ == "__main__":
    claims = scenarios()
    Path("data").mkdir(exist_ok=True)
    with open("data/claims.jsonl", "w", encoding="utf-8") as f:
        for c in claims:
            f.write(json.dumps(c) + "\n")
    from collections import Counter
    print(len(claims), "claims", dict(Counter(c["gold"] for c in claims)))
