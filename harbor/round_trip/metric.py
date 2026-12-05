# /// script
# requires-python = ">=3.11"
# ///
"""Dataset metric: mean of every reward key over trials (reward = pass rate)."""
import argparse, json

ap = argparse.ArgumentParser(); ap.add_argument("-i", required=True); ap.add_argument("-o", required=True)
a = ap.parse_args()
rows = [json.loads(l) for l in open(a.i) if l.strip()]
rows = [r for r in rows if isinstance(r, dict)]
keys = sorted({k for r in rows for k in r if "/" not in k})
out = {("pass_rate" if k == "reward" else "mean_" + k): (sum(r.get(k, 0.0) for r in rows) / len(rows) if rows else 0.0) for k in keys}
json.dump(out or {"pass_rate": 0.0}, open(a.o, "w"))
