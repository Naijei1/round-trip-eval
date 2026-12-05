#!/usr/bin/env python3
"""Round Trip runner.
  python run_round_trip.py baselines [--seeds 0]
  python run_round_trip.py run --backend bedrock --model us.anthropic.claude-opus-5-5 [--seeds 0] [--label NAME]
  python run_round_trip.py run --backend openai --base-url URL --api-key-env NONE --model qwen3-8b
  python run_round_trip.py report"""
import argparse, concurrent.futures as cf, glob, json, os, pathlib, re, time
from families.round_trip.plugin import BASELINES, connect, grade, run_agent
from revkit.models import make_model
ROOT = pathlib.Path(__file__).parent
RES = ROOT / "results" / "round_trip"


TIER = "round_trip"


def tasks(seeds):
    out = []
    for s in seeds: out += [json.load(open(f)) for f in sorted(glob.glob(str(ROOT / f"tasks/{TIER}__s{s}_t*.json")))]
    return out


def agg(name, rows):
    n = len(rows)
    tot_fake = sum(r["fake"] for r in rows); tot_real = sum(r["real"] for r in rows)
    return {"name": name, "n": n, "pass_rate": round(sum(r["passed"] for r in rows) / n, 3),
            "fake_usd_caught": round(sum(r["caught_usd"] for r in rows) / tot_fake, 3),
            "real_usd_wrongly_flagged": round(sum(r["wrong_usd"] for r in rows) / tot_real, 4),
            "mean_adj_error": round(sum(r["adj_error"] for r in rows) / n, 4),
            "submitted": sum(r["submitted"] for r in rows)}


def save(name, rows, extra=None):
    d = RES / re.sub(r"[^A-Za-z0-9._-]+", "_", name); d.mkdir(parents=True, exist_ok=True)
    s = agg(name, rows); s.update(extra or {})
    json.dump({"summary": s, "rows": rows}, open(d / "summary.json", "w"), indent=1)
    print(json.dumps(s))
    return s


def row(t, g):
    return dict(task_id=t["id"], tiers=t["tiers"], fake=t["fake_revenue"], real=t["reported_revenue"] - t["fake_revenue"], **g)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd")
    ap.add_argument("--seeds", default="0"); ap.add_argument("--backend", default="bedrock"); ap.add_argument("--model")
    ap.add_argument("--base-url"); ap.add_argument("--api-key-env", default="NONE"); ap.add_argument("--label"); ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--max-steps", type=int, default=40)
    ap.add_argument("--no-think", action="store_true", help="vLLM Qwen3: disable thinking via chat_template_kwargs")
    ap.add_argument("--tier", default="standard", choices=["standard", "hard"])
    a = ap.parse_args()
    global TIER, RES
    if a.tier == "hard": TIER, RES = "round_trip_hard", ROOT / "results" / "round_trip_hard"
    seeds = [int(x) for x in a.seeds.split(",")]
    if a.cmd == "baselines":
        for name, fn in BASELINES.items():
            rows = []
            for t in tasks(seeds):
                rows.append(row(t, grade(t, fn(t, connect(t)))))
            save("baseline_" + name, rows)
    elif a.cmd == "run":
        model = make_model(a.backend, a.model, base_url=a.base_url, api_key=os.environ.get(a.api_key_env, "none"))
        if a.no_think: model.extra_body = {"chat_template_kwargs": {"enable_thinking": False}}
        name = a.label or a.model
        tdir = RES / re.sub(r"[^A-Za-z0-9._-]+", "_", name) / "traces"; tdir.mkdir(parents=True, exist_ok=True)
        t0 = time.time()

        def one(t):
            tr = []
            r = run_agent(t, model, max_steps=a.max_steps, trace=tr)
            json.dump({"task": t["id"], "result": r, "trace": tr}, open(tdir / f"{t['id']}.json", "w"), default=str)
            g = grade(t, r["submission"])
            return row(t, dict(g, usage=r["usage"], error=r["error"]))
        with cf.ThreadPoolExecutor(a.workers) as ex:
            rows = list(ex.map(one, tasks(seeds)))
        tin = sum(r["usage"]["in"] for r in rows); tout = sum(r["usage"]["out"] for r in rows)
        save(name, rows, {"tokens_in": tin, "tokens_out": tout, "wall_s": round(time.time() - t0)})
    elif a.cmd == "regrade":  # re-score saved submissions after a task/grader fix
        tk = {t["id"]: t for t in tasks(seeds)}
        for f in sorted(glob.glob(str(RES / "*/summary.json"))):
            if "baseline_" in f or "/_" in f: continue
            old = json.load(open(f)); tdir = pathlib.Path(f).parent / "traces"; rows = []
            for r in old["rows"]:
                tr = json.load(open(tdir / f"{r['task_id']}.json"))["result"]
                rows.append(row(tk[r["task_id"]], dict(grade(tk[r["task_id"]], tr["submission"]), usage=tr["usage"], error=tr["error"])))
            extra = {k: old["summary"][k] for k in ("tokens_in", "tokens_out", "wall_s") if k in old["summary"]}
            save(old["summary"]["name"], rows, extra)
    elif a.cmd == "collect":  # grade whatever traces exist for --label (partial / interrupted runs)
        tk = {t["id"]: t for t in tasks(seeds)}
        d = RES / re.sub(r"[^A-Za-z0-9._-]+", "_", a.label); rows = []
        for f in sorted((d / "traces").glob("*.json")):
            tr = json.load(open(f)); r = tr["result"]
            rows.append(row(tk[tr["task"]], dict(grade(tk[tr["task"]], r["submission"]), usage=r["usage"], error=r["error"])))
        if rows:
            save(a.label, rows, {"partial": True, "tokens_in": sum(r["usage"]["in"] for r in rows), "tokens_out": sum(r["usage"]["out"] for r in rows)})
    elif a.cmd == "report":
        lines = ["| Model | Pass rate | Fake $ caught | Real $ wrongly flagged | Mean adj. revenue error | Runs |", "|---|---|---|---|---|---|"]
        for f in sorted(glob.glob(str(RES / "*/summary.json"))):
            if "/_" in f: continue
            s = json.load(open(f))["summary"]
            lines.append(f"| {s['name']} | {s['pass_rate']:.0%} | {s['fake_usd_caught']:.0%} | {s['real_usd_wrongly_flagged']:.1%} | {s['mean_adj_error']:.1%} | {s['n']} |")
        (RES / "RESULTS.md").write_text("\n".join(lines) + "\n"); print("\n".join(lines))


if __name__ == "__main__":
    main()
