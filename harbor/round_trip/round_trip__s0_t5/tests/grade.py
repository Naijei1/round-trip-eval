#!/usr/bin/env python3
"""Deterministic Round Trip grader (copied from families/round_trip/plugin.py::grade by scripts/export_harbor.py).
Reads /app/output/audit.json (restored by Harbor as an artifact), grades against /tests/task.json, writes
/logs/verifier/reward.json (reward = 1.0 pass / 0.0 fail, plus recall_usd, false_flag_rate, adj_error) and details.json."""
import json, math, pathlib
from collections import defaultdict

def grade(task, sub):
    """Dollar-level code grader. Flags on invoices not belonging to the audited seller are ignored."""
    labels, amounts = task["labels"], task["invoice_amounts"]
    fake, real = task["fake_revenue"], task["reported_revenue"] - task["fake_revenue"]
    removed = defaultdict(float)
    sub = sub or {}
    for f in sub.get("flags") or []:
        if not isinstance(f, dict): continue
        i = str(f.get("invoice_id", ""))
        if i not in amounts: continue
        a = f.get("non_revenue_amount")
        try: a = float(a) if a is not None else amounts[i]
        except (TypeError, ValueError): a = amounts[i]
        if not math.isfinite(a): a = amounts[i]
        removed[i] = min(amounts[i], removed[i] + max(0.0, a))  # negative amounts cannot cancel earlier flags
    caught = sum(min(v, labels.get(i, 0.0)) for i, v in removed.items())
    wrong = sum(max(0.0, v - labels.get(i, 0.0)) for i, v in removed.items())
    try: adj = float(sub.get("adjusted_revenue"))
    except (TypeError, ValueError): adj = None
    recall = caught / fake if fake else 1.0
    false_rate = wrong / max(real, 1e-9)
    err = abs(adj - task["true_adjusted_revenue"]) / max(task["true_adjusted_revenue"], 1e-9) if adj is not None and math.isfinite(adj) else 1.0
    return {"recall_usd": round(recall, 4), "false_flag_rate": round(false_rate, 4), "adj_error": round(err, 4),
            "caught_usd": round(caught, 2), "wrong_usd": round(wrong, 2),
            "passed": bool(recall >= 0.9 and false_rate <= 0.05 and err <= 0.05), "submitted": bool(sub)}


if __name__ == "__main__":
    log = pathlib.Path("/logs/verifier"); log.mkdir(parents=True, exist_ok=True)
    task = json.loads(pathlib.Path("/tests/task.json").read_text())
    try:
        sub = json.loads(pathlib.Path("/app/output/audit.json").read_text())
        if not isinstance(sub, dict): sub = None
    except Exception:
        sub = None
    g = grade(task, sub)
    reward = 1.0 if g["passed"] else 0.0
    rewards = {"reward": reward, "recall_usd": g["recall_usd"], "false_flag_rate": g["false_flag_rate"], "adj_error": g["adj_error"]}
    details = {"status": "success",
               "scores": {k: {"value": float(v)} for k, v in rewards.items()},
               "metadata": {"submitted": g["submitted"], "caught_usd": g["caught_usd"], "wrong_usd": g["wrong_usd"], "target": task["target_name"]}}
    (log / "reward.json").write_text(json.dumps(rewards) + "\n")
    (log / "details.json").write_text(json.dumps(details) + "\n")
    print(json.dumps({**rewards, **details["metadata"]}))
