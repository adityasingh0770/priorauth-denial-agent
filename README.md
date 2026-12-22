# Prior-Auth & Denial Prevention Agent

## Why I built this

A large share of medical claims get denied for avoidable reasons: no prior authorization
on file, a diagnosis code that doesn't support the procedure, or a note that never states
why the service was needed. Each denial means rework or an appeal weeks later. I wanted to
see how far a small, auditable agent could get at catching these *before* a claim goes out,
and to measure it honestly on cases it wasn't built on.

## What it does

A pre-bill claim review agent. For each claim it finds the payer policy for the service,
checks the diagnosis codes, checks prior authorization, reads the clinical note for
medical-necessity evidence, verifies its own citations, and returns a structured decision:

| Decision | Meaning | Denial it prevents (CARC) |
|---|---|---|
| `SUBMIT` | clean claim | |
| `REQUEST_AUTH` | prior auth required, none on file | CO-197 |
| `ADD_DOCUMENTATION` | medical-necessity criteria not documented | CO-50 |
| `FIX_CODING` | diagnosis does not support the service | CO-11 |
| `ESCALATE` | unknown service, hedged or conflicting evidence: send to a human | |

Every decision carries the policy it used, the note sentences it relied on, a confidence
score and a full trace of tool calls.

## How it works

- `priorauth_agent/policies.py`: 10 synthetic payer policies (imaging, sleep study, PT visit
  limits, knee arthroscopy, echo, bariatric surgery, BRCA testing, denosumab).
- `priorauth_agent/tools.py`: the agent's tools: exact policy lookup, BM25 policy search,
  ICD-10 coverage check, prior-auth check, and note readers for conservative-therapy duration
  (digits, words, months, negations, hedges), red flags, BMI, T-score and family history.
- `priorauth_agent/agent.py`: plans the tool calls, applies the policy criteria, escalates
  low-confidence or conflicting cases, and checks that every cited sentence is in the note
  and that the cited policy covers the billed code.

## Evaluation

```
python data_gen.py                          # 102-claim dev set from labelled scenarios
python eval.py                              # dev set
python eval.py data/heldout.jsonl heldout   # 40-claim held-out set
python -m unittest discover -s tests -t .   # 16 unit tests
```

The dev set was written while building the rules, so its score (100%) is not a fair
measure. The held-out set was written afterwards in new wording and scored once, with no
tuning after:

| Held-out (40 claims) | |
|---|---|
| Decision accuracy | 87.5% (35/40) |
| Macro F1 | 0.84 |
| Denial catch rate (claims that would be denied, stopped before submit) | 95% |
| Clean-claim pass rate | 90% |
| Policy retrieval recall@1 (BM25, note text) | 100% |
| Grounded citations | 17/17 |

The 5 misses are in `evals/errors_heldout.md`: relative dates ("since mid-October"), worsening
symptoms phrased differently from the red-flag list, "the study was inconclusive" without the
words "home sleep test", a BMI below every threshold read as missing documentation rather than
a coding problem, and a second-degree relative counted as qualifying family history.

## Limits

All policies and claims are synthetic; nothing here comes from a real payer or patient.
Note reading is rule-based, which keeps it auditable but misses phrasing it has not seen.
The natural next step is an LLM extractor behind the same tool interface, scored on the
same held-out set.
