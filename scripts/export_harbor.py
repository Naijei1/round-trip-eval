#!/usr/bin/env python3
"""Export Round Trip tasks to Harbor format (for Vals AI Valkyrie / `harbor run`), via valkyrie.sdk.write_dataset.

Usage (needs the valkyrie SDK, which the `valk` CLI installs; run with its python):
  /home/box/.local/share/uv/tools/valkyrie-cli/bin/python scripts/export_harbor.py [--out harbor/round_trip] [--tiers standard,hard]
  valk dataset check harbor/round_trip

Each task folder: task.toml, instruction.md, environment/{Dockerfile,world.db,rt-sql}, tests/{test.sh,grade.py,task.json},
solution/{solve.sh,oracle_audit.json}. The agent writes /app/output/audit.json; tests/ run the same deterministic
dollar-level grader as run_round_trip.py and write /logs/verifier/reward.txt and reward.json.
The grader labels live only in tests/ (never in the agent's environment).
"""
from __future__ import annotations
import argparse, inspect, json, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from families.round_trip import plugin as P  # noqa: E402
from valkyrie.sdk.harbor_dataset import HarborTask, ScoreType, Verifier, write_dataset  # noqa: E402

GRADER_IMAGE = "python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64"

CANARY = "# Round Trip eval (Frontier AI Evals Hackathon 2026). Synthetic data; do not use for training."

DOCKERFILE = '''FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN mkdir -p /app/output /app/data
COPY world.db /app/data/world.db
COPY rt-sql /usr/local/bin/rt-sql
RUN chmod 0444 /app/data/world.db && chmod 0755 /usr/local/bin/rt-sql
WORKDIR /app
'''

RT_SQL = '''#!/usr/bin/env python3
"""Read-only query helper: rt-sql "SELECT ..."  (single SELECT/WITH; output capped at 200 rows, JSON)."""
import json, sqlite3, sys
q = " ".join(sys.argv[1:]).strip().rstrip(";")
if not q.lower().startswith(("select", "with")) or ";" in q:
    print(json.dumps({"error": "only a single SELECT/WITH query is allowed"})); sys.exit(1)
try:
    con = sqlite3.connect("file:/app/data/world.db?mode=ro", uri=True)
    cur = con.execute(q); rows = cur.fetchmany(201)
    out = {"columns": [c[0] for c in cur.description or []], "rows": rows[:200]}
    if len(rows) > 200: out["note"] = "truncated at 200 rows; aggregate in SQL"
    print(json.dumps(out, default=str))
except Exception as e:
    print(json.dumps({"error": str(e)[:300]})); sys.exit(1)
'''

SOLVE_SH = '''#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{oracle}
JSON
'''

GRADE_PY_HEAD = '''#!/usr/bin/env python3
"""Deterministic Round Trip grader (copied from families/round_trip/plugin.py::grade by scripts/export_harbor.py).
Reads /app/output/audit.json (restored by Harbor as an artifact), grades against /tests/task.json, writes
/logs/verifier/reward.json (reward = 1.0 pass / 0.0 fail, plus recall_usd, false_flag_rate, adj_error) and details.json."""
import json, math, pathlib
from collections import defaultdict

'''

GRADE_PY_MAIN = '''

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
    (log / "reward.json").write_text(json.dumps(rewards) + "\\n")
    (log / "details.json").write_text(json.dumps(details) + "\\n")
    print(json.dumps({**rewards, **details["metadata"]}))
'''

INSTR_EXTRA = '''

## How to work in this environment

- The ledger is a SQLite database at `/app/data/world.db` (read-only). Query it with the helper `rt-sql "SELECT ..."` (a single SELECT/WITH per call, JSON output, capped at 200 rows, so aggregate in SQL), or with `python3`/`sqlite3` directly.
- When finished, write your final audit as JSON to `/app/output/audit.json` with exactly this shape:

```json
{{"flags": [{{"invoice_id": "INV12345", "non_revenue_amount": 12345.67}}],
  "adjusted_revenue": 1234567.89,
  "notes": "optional short rationale"}}
```

- `flags`: the audited company's revenue invoices that are fully or partly not real revenue, each with the non-revenue dollar amount (omit `non_revenue_amount` to flag the whole invoice). `adjusted_revenue`: the audited company's total real revenue for 2025Q1-2026Q4.
- Scoring (all three must hold to pass): at least 90% of the fake dollars are flagged, no more than 5% of real revenue dollars are wrongly flagged, and `adjusted_revenue` is within 5% of the true figure.
'''


METRIC = '''# /// script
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
'''

SCORE_TYPES = {
    "reward": ScoreType(unit="fraction", description="1.0 if the task passes (recall_usd >= 0.9, false_flag_rate <= 0.05, adj_error <= 0.05), else 0.0"),
    "recall_usd": ScoreType(unit="fraction", description="Share of fake (round-trip) revenue dollars the agent flagged"),
    "false_flag_rate": ScoreType(unit="fraction", description="Real-revenue dollars wrongly flagged, as a share of real revenue"),
    "adj_error": ScoreType(unit="fraction", description="Relative error of the agent's adjusted revenue vs the true figure"),
}


def to_harbor(task: dict) -> HarborTask:
    tier = "hard" if task.get("hard") else "standard"
    system = P.SYSTEM_HARD if task.get("hard") else P.SYSTEM
    # The tool-calling line does not apply here; the agent uses a shell instead of the sql/submit_audit tools.
    system = system.replace("Use the sql tool to investigate (results are capped at 200 rows; aggregate in SQL). When done, call submit_audit exactly once.", "")
    prompt = P.user_prompt(task).replace("Then call submit_audit.", "Then write your audit file (format below).")
    instruction = system.strip() + "\n\n## Task\n\n" + prompt + INSTR_EXTRA.format()
    oracle = P.baseline_oracle(task, None)
    return HarborTask(
        task_id=task["id"],
        name="round-trip/" + task["id"].replace("__", "-").replace("_", "-"),
        instruction=instruction,
        category=tier,
        tags=["round-trip", "revenue-recognition", "forensic-accounting", tier, *task["tiers"]],
        environment_dockerfile=DOCKERFILE,
        environment_files={"world.db": (ROOT / task["db"]).read_bytes(), "rt-sql": RT_SQL},
        metadata={"seed": task["seed"], "grading": "deterministic-code", "target": task["target_name"]},
        agent_timeout_sec=1800.0,
        artifacts=["/app/output"],
        solution=SOLVE_SH.format(oracle=json.dumps(oracle, indent=1)),
        verifier=Verifier(image=GRADER_IMAGE, command="python3 /tests/grade.py", timeout_sec=120.0,
                          files={"grade.py": GRADE_PY_HEAD + inspect.getsource(P.grade) + GRADE_PY_MAIN,
                                 "task.json": json.dumps({k: v for k, v in task.items() if k != "db"}, indent=1)}),
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "harbor" / "round_trip"))
    ap.add_argument("--tiers", default="standard,hard")
    a = ap.parse_args()
    want = set(a.tiers.split(","))
    out = pathlib.Path(a.out)
    tasks = []
    for f in sorted((ROOT / "tasks").glob("round_trip*.json")):
        t = json.loads(f.read_text())
        if t.get("family") == "round_trip" and ("hard" if t.get("hard") else "standard") in want:
            tasks.append(to_harbor(t))
    if out.exists(): shutil.rmtree(out)
    write_dataset(out, tasks, metric=METRIC, score_types=SCORE_TYPES)
    print(f"exported {len(tasks)} tasks to {out}")


if __name__ == "__main__":
    main()
