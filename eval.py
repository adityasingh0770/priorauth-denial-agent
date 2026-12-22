"""Score the agent against the gold decisions in data/claims.jsonl.

Usage: python eval.py                                 (dev set)
       python eval.py data/heldout.jsonl heldout     (held-out test set)
"""
import json
from collections import Counter, defaultdict
from pathlib import Path

from priorauth_agent.agent import Agent, DECISIONS
from priorauth_agent.policies import BY_CPT
from priorauth_agent.tools import search_policies


def load(path="data/claims.jsonl"):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def main(path="data/claims.jsonl", tag="dev"):
    claims = load(path)
    agent = Agent()
    preds = [agent.review(c) for c in claims]
    gold = [c["gold"] for c in claims]
    pred = [p["decision"] for p in preds]

    n = len(claims)
    correct = sum(g == p for g, p in zip(gold, pred))
    per = {}
    for d in DECISIONS:
        tp = sum(g == d and p == d for g, p in zip(gold, pred))
        fp = sum(g != d and p == d for g, p in zip(gold, pred))
        fn = sum(g == d and p != d for g, p in zip(gold, pred))
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        per[d] = {"precision": round(prec, 3), "recall": round(rec, 3), "f1": round(f1, 3), "support": tp + fn}
    macro_f1 = sum(v["f1"] for v in per.values()) / len(per)

    # denial-risk catch rate: of claims that would be denied (gold not SUBMIT), how many did the agent stop?
    risky = [i for i, g in enumerate(gold) if g != "SUBMIT"]
    caught = sum(pred[i] != "SUBMIT" for i in risky)
    clean = [i for i, g in enumerate(gold) if g == "SUBMIT"]
    passed = sum(pred[i] == "SUBMIT" for i in clean)

    # retrieval: does BM25 over the note text alone find the right policy in the top 3?
    covered = [c for c in claims if c["cpt"] in BY_CPT]
    r1 = r3 = 0
    for c in covered:
        ids = [r["policy_id"] for r in search_policies(c["note"] + " " + c["cpt"], k=3)["results"]]
        want = BY_CPT[c["cpt"]]["id"]
        r1 += ids[:1] == [want]
        r3 += want in ids
    cited = [p for p in preds if p["evidence"]]
    grounded = sum(all(e in c["note"] for e in p["evidence"]) for p, c in zip(preds, claims) if p["evidence"])
    tool_calls = sum(len(p["trace"]) for p in preds)

    results = {
        "claims": n, "accuracy": round(correct / n, 3), "macro_f1": round(macro_f1, 3),
        "denial_catch_rate": round(caught / len(risky), 3), "clean_claim_pass_rate": round(passed / len(clean), 3),
        "retrieval_recall_at_1": round(r1 / len(covered), 3), "retrieval_recall_at_3": round(r3 / len(covered), 3),
        "grounded_citations": f"{grounded}/{len(cited)}", "avg_tool_calls": round(tool_calls / n, 2),
        "per_decision": per, "gold_distribution": dict(Counter(gold)),
        "confusion": {g: dict(Counter(p for gg, p in zip(gold, pred) if gg == g)) for g in DECISIONS},
    }
    Path("evals").mkdir(exist_ok=True)
    Path(f"evals/results_{tag}.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    with open(f"evals/errors_{tag}.md", "w", encoding="utf-8") as f:
        f.write("# Misclassified claims\n\n")
        for c, p in zip(claims, preds):
            if c["gold"] != p["decision"]:
                f.write(f"- **{c['claim_id']}** {c['cpt']} gold {c['gold']}, got {p['decision']}: {c['note']}  \n"
                        f"  reasons: {'; '.join(p['reasons'])}\n")
    print(json.dumps({k: v for k, v in results.items() if k not in ("per_decision", "confusion")}, indent=2))
    print("per decision:", json.dumps(per))
    return results


if __name__ == "__main__":
    import sys
    main(*sys.argv[1:3]) if len(sys.argv) > 1 else main()
