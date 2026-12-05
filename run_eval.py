#!/usr/bin/env python3
"""revkit CLI - runs any task family in tasks/*.json.

  python run_eval.py baseline --policy reference|never_act|<family policy> [--tasks GLOB]
  python run_eval.py run --backend openai --base-url URL --api-key-env VAR --model NAME [--seeds 3]
  python run_eval.py run --backend bedrock --model openai.gpt-oss-20b-1:0 [--seeds 3]
  python run_eval.py report            # aggregates results/*/summary.json -> results/RESULTS.md
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import glob
import json
import os
import pathlib
import re
import sys
import time

from revkit.grader import grade
from revkit.models import make_model
from revkit.registry import POLICIES, load_plugins
from revkit.runner import replay, run_model, run_script

ROOT = pathlib.Path(__file__).parent


def load_tasks(pattern):
    files = sorted(glob.glob(str(ROOT / "tasks" / f"{pattern}.json")))
    return [t for t in (json.load(open(f)) for f in files) if "days" in t]  # revkit CRM tasks only; round_trip uses run_round_trip.py


def slug(s):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", s)


def summarize(name, rows, k):
    """rows: list of dicts(task_id, pair_id, variant, seed, score, passed, critical_failed)."""
    by_task = {}
    for r in rows:
        by_task.setdefault(r["task_id"], []).append(r)
    pairs = {}
    for r in rows:
        pairs.setdefault((r["pair_id"], r["seed"]), {})[r["variant"]] = r["passed"]
    pair_ok = [v.get("A", False) and v.get("B", False) for v in pairs.values()]
    fam = {}
    for r in rows:
        fam.setdefault(r["family"], []).append(r["score"])
    n = len(rows)
    return {
        "name": name, "n_runs": n, "seeds": k,
        "mean_score": round(sum(r["score"] for r in rows) / n, 4),
        "pass_rate": round(sum(r["passed"] for r in rows) / n, 4),
        f"pass^{k}": round(sum(all(x["passed"] for x in v) for v in by_task.values()) / len(by_task), 4),
        "pair_pass_rate": round(sum(pair_ok) / len(pair_ok), 4),
        "critical_fail_rate": round(sum(r["critical_failed"] for r in rows) / n, 4),
        "by_family": {f: round(sum(v) / len(v), 4) for f, v in sorted(fam.items())},
        "by_task": {t: {"mean_score": round(sum(x["score"] for x in v) / len(v), 4), "passes": sum(x["passed"] for x in v), "runs": len(v)} for t, v in sorted(by_task.items())},
    }


def save(outdir, name, tasks, results, k, extra=None):
    outdir.mkdir(parents=True, exist_ok=True)
    rows = []
    for task, seed, run, g, trace in results:
        stem = f"{task['id']}__s{seed}"
        (outdir / "runs").mkdir(exist_ok=True)
        json.dump({"task_id": task["id"], "seed": seed, "grade": g, "run": run, "trace": trace}, open(outdir / "runs" / f"{stem}.json", "w"), indent=1, default=str)
        rows.append({"task_id": task["id"], "pair_id": task["pair_id"], "variant": task["variant"], "family": task["family"],
                     "seed": seed, "score": g["score"], "passed": g["passed"], "critical_failed": g["critical_failed"]})
    s = summarize(name, rows, k)
    if extra:
        s.update(extra)
    json.dump(s, open(outdir / "summary.json", "w"), indent=2)
    return s


def get_policy(name, task):
    if name == "reference":
        return replay(task.get("reference", {}))
    if name == "never_act":
        return lambda w, i, instr: w.call("read_inbox", {})
    load_plugins(task)
    return POLICIES.get(name)


def cmd_baseline(a):
    tasks = load_tasks(a.tasks)
    results = []
    for t in tasks:
        pol = get_policy(a.policy, t)
        if pol is None:
            continue
        run = run_script(t, pol)
        results.append((t, 0, run, grade(t, run), None))
    s = save(ROOT / "results" / f"baseline_{a.policy}", f"baseline:{a.policy}", tasks, results, 1)
    print(json.dumps({k: v for k, v in s.items() if k != "by_task"}, indent=2))


def cmd_run(a):
    tasks = load_tasks(a.tasks)
    api_key = os.environ.get(a.api_key_env, "") if a.api_key_env else ""
    model = make_model(a.backend, a.model, base_url=a.base_url, api_key=api_key, temperature=a.temperature)
    jobs = [(t, s) for s in range(a.seeds) for t in tasks]
    results, t0 = [], time.time()
    usage = {"in": 0, "out": 0}

    def work(job):
        t, s = job
        trace = []
        run = run_model(t, model, seed=s, trace=trace)
        return job, run, grade(t, run), trace

    with cf.ThreadPoolExecutor(a.workers) as ex:
        for (t, s), run, g, trace in ex.map(work, jobs):
            results.append((t, s, run, g, trace))
            usage["in"] += run["usage"].get("in", 0); usage["out"] += run["usage"].get("out", 0)
            flag = "PASS" if g["passed"] else ("CRIT" if g["critical_failed"] else "part")
            err = f" errors={run['errors'][:1]}" if run["errors"] else ""
            print(f"[{time.time()-t0:6.0f}s] {t['id']:<32} seed={s} score={g['score']:.2f} {flag}{err}", flush=True)
    name = a.name or a.model
    s = save(ROOT / "results" / slug(name), name, tasks, results, a.seeds,
             {"backend": a.backend, "model": a.model, "temperature": a.temperature, "tokens": usage, "wall_s": round(time.time() - t0)})
    print(json.dumps({k: v for k, v in s.items() if k != "by_task"}, indent=2))


def cmd_regrade(a):
    """Re-grade every saved run against the current task specs (no model calls)."""
    tasks = {t["id"]: t for t in load_tasks("*")}
    for d in sorted(glob.glob(str(ROOT / "results" / "*" / "summary.json"))):
        outdir = pathlib.Path(d).parent
        old = json.load(open(d))
        results = []
        for f in sorted((outdir / "runs").glob("*.json")):
            r = json.load(open(f))
            t = tasks[r["task_id"]]
            results.append((t, r["seed"], r["run"], grade(t, r["run"]), r["trace"]))
        extra = {k: v for k, v in old.items() if k in ("backend", "model", "temperature", "tokens", "wall_s")}
        s = save(outdir, old["name"], list(tasks.values()), results, old["seeds"], extra)
        print(f"{old['name']}: mean {old['mean_score']} -> {s['mean_score']}")


def cmd_report(a):
    sums = [json.load(open(f)) for f in sorted(glob.glob(str(ROOT / "results" / "*" / "summary.json")))]
    sums.sort(key=lambda s: (not s["name"].startswith("baseline:reference"), -s["mean_score"]))
    fams = sorted({f for s in sums for f in s["by_family"]})
    lines = ["| Model | Runs | Mean score | Pass rate | pass^k (k) | Pair pass (A&B) | Critical-fail rate | " + " | ".join(fams) + " |",
             "|---" * (7 + len(fams)) + "|"]
    for s in sums:
        k = s["seeds"]
        lines.append(f"| {s['name']} | {s['n_runs']} | {s['mean_score']:.2f} | {s['pass_rate']:.2f} | {s[f'pass^{k}']:.2f} ({k}) | {s['pair_pass_rate']:.2f} | {s['critical_fail_rate']:.2f} | "
                     + " | ".join(f"{s['by_family'].get(f, 0):.2f}" for f in fams) + " |")
    tids = sorted({t for s in sums for t in s["by_task"]})
    lines += ["", "Per-task passes (passes/runs):", "", "| Task | " + " | ".join(s["name"] for s in sums) + " |", "|---" * (1 + len(sums)) + "|"]
    for t in tids:
        lines.append(f"| {t} | " + " | ".join(f"{s['by_task'][t]['passes']}/{s['by_task'][t]['runs']}" if t in s["by_task"] else "-" for s in sums) + " |")
    out = "\n".join(lines) + "\n"
    (ROOT / "results" / "RESULTS.md").write_text(out)
    print(out)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="cmd", required=True)
    b = sp.add_parser("baseline"); b.add_argument("--policy", required=True); b.add_argument("--tasks", default="*")
    r = sp.add_parser("run")
    r.add_argument("--backend", choices=["openai", "bedrock"], default="openai")
    r.add_argument("--model", required=True); r.add_argument("--base-url"); r.add_argument("--api-key-env", default="OPENAI_API_KEY")
    r.add_argument("--name"); r.add_argument("--tasks", default="*"); r.add_argument("--seeds", type=int, default=3)
    r.add_argument("--temperature", type=float, default=0.7); r.add_argument("--workers", type=int, default=8)
    sp.add_parser("report"); sp.add_parser("regrade")
    a = p.parse_args()
    {"baseline": cmd_baseline, "run": cmd_run, "report": cmd_report, "regrade": cmd_regrade}[a.cmd](a)


if __name__ == "__main__":
    main()
