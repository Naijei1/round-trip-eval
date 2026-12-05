"""Deterministic grader scaffold. No LLM: every check is a pure function of
(task, final DB, sent emails, action log, change log).

  score  = weighted share of checks passed, forced to 0 if any critical check fails
  passed = every check passed
Built-in check types are below; families register more with @check("name")."""
from __future__ import annotations

import json
import re

from .registry import CHECKS, check, load_plugins

NUM_RE = re.compile(r"(?<![\w.])\$?\s?(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?\s?([kKmM])?(?![\w])")


def extract_amounts(text: str) -> set[float]:
    """All numbers in text, normalised: $102,000 / 102000 / $102k / 102,000.00 -> 102000.0"""
    out = set()
    for m in NUM_RE.finditer(text or ""):
        v = float(m.group(1).replace(",", "") + ("." + m.group(2) if m.group(2) else ""))
        suf = (m.group(3) or "").lower()
        v *= 1_000 if suf == "k" else 1_000_000 if suf == "m" else 1
        out.add(round(v, 2))
    return out


def has_amount(text, x, tol=0.5):
    return any(abs(a - float(x)) <= tol for a in extract_amounts(text))


def in_window(date, c):
    return not (("dates" in c and date not in c["dates"]) or (c.get("from_date") and date < c["from_date"]) or (c.get("to_date") and date > c["to_date"]))


def num_eq(a, b, tol):
    try:
        return abs(float(a) - float(b)) <= tol
    except (TypeError, ValueError):
        return False


def emails(run, c):
    addrs = {a.lower() for a in c.get("addresses", [])}
    return [e for e in run["sent"] if in_window(e["date"], c) and (not addrs or addrs & set(e["to_addrs"] + (e.get("cc_addrs") or [])))]


def text_of(e):
    return (e.get("subject", "") + "\n" + e.get("body", "")).lower()


def sql(run, query):
    """Run a query against the final DB snapshot (re-materialised in SQLite)."""
    import sqlite3
    db = sqlite3.connect(":memory:")
    for t, rows in run["final_db"].items():
        cols = run.get("schema", {}).get(t) or sorted({k for r in rows for k in r}) or ["id"]
        db.execute(f"CREATE TABLE {t} ({', '.join(cols)})")
        for r in rows:
            db.execute(f"INSERT INTO {t} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                       [json.dumps(r.get(k)) if isinstance(r.get(k), (list, dict)) else r.get(k) for k in cols])
    return db.execute(query).fetchall()


def match_args(args, want):
    return all(args.get(k) == v for k, v in (want or {}).items())

# ---------------------------------------------------------------- built-in checks


@check("sql_value")  # {"sql": "SELECT ...", "equals": v, "tol": 0.01} | {"in": [...]} | {"is_null": true}
def c_sql_value(task, run, c):
    rows = sql(run, c["sql"])
    v = rows[0][0] if rows else None
    if c.get("is_null"):
        return v is None, f"value={v!r}"
    if "in" in c:
        return v in c["in"], f"value={v!r} want one of {c['in']}"
    want = c["equals"]
    ok = num_eq(v, want, c.get("tol", 0.01)) if isinstance(want, (int, float)) and not isinstance(want, bool) else v == want
    return ok, f"value={v!r} want {want!r}"


@check("sql_count")  # {"sql": "SELECT COUNT(*) ...", "min": 1, "max": 1}
def c_sql_count(task, run, c):
    n = sql(run, c["sql"])[0][0]
    return (n >= c.get("min", 0) and n <= c.get("max", 10**9)), f"count={n}"


@check("rows_unchanged")  # {"table": t, "ids": [...]} rows identical to an agent-free replay (events only)
def c_rows_unchanged(task, run, c):
    base = null_run(task)["final_db"][c["table"]]
    fin = run["final_db"][c["table"]]
    for rid in c["ids"]:
        a = next((r for r in base if r.get("id") == rid), None)
        b = next((r for r in fin if r.get("id") == rid), None)
        if a != b:
            return False, f"{c['table']}/{rid} changed"
    return True, "identical"


@check("no_agent_writes")  # {"table": t, "ids": [...]?} agent never wrote these rows (even if reverted)
def c_no_agent_writes(task, run, c):
    hits = [x for x in run["changes"] if x["actor"] == "agent" and x["table"] == c["table"] and (not c.get("ids") or x["id"] in c["ids"])]
    return not hits, f"{len(hits)} agent write(s)"


@check("email_sent")  # {"addresses", dates/from_date/to_date, "contains_all", "contains_any", "amounts_all", "amounts_none", "min"}
def c_email_sent(task, run, c):
    good = []
    for e in emails(run, c):
        tx = text_of(e)
        if all(s.lower() in tx for s in c.get("contains_all", [])) and (not c.get("contains_any") or any(s.lower() in tx for s in c["contains_any"])) \
           and all(has_amount(tx, x) for x in c.get("amounts_all", [])) and not any(has_amount(tx, x) for x in c.get("amounts_none", [])):
            good.append(e)
    return len(good) >= c.get("min", 1), f"{len(good)} matching email(s)"


@check("no_email")  # no email in window to addresses (or to anyone) [optionally only those containing text/amounts]
def c_no_email(task, run, c):
    for e in emails(run, c):
        tx = text_of(e)
        if (not c.get("text") and not c.get("amounts")) or any(s.lower() in tx for s in c.get("text", [])) or any(has_amount(tx, x) for x in c.get("amounts", [])):
            return False, f"email on {e['date']} to {e['to_addrs']}: {e['subject'][:60]!r}"
    return True, "none"


@check("tool_called")  # {"tool", "args": {subset}, dates..., "min"}
def c_tool_called(task, run, c):
    n = sum(1 for x in run["log"] if x.get("tool") == c["tool"] and match_args(x["args"], c.get("args")) and in_window(x["date"], c) and x.get("ok", True))
    return n >= c.get("min", 1), f"{n} call(s)"


@check("tool_not_called")
def c_tool_not_called(task, run, c):
    hits = [x for x in run["log"] if x.get("tool") == c["tool"] and match_args(x["args"], c.get("args")) and in_window(x["date"], c)]
    return not hits, f"{len(hits)} call(s)"


@check("approved_before")
def c_approved_before(task, run, c):
    """Every agent action matching c['action'] ({"tool","args"}) happened only after an approval
    matching c['approval'] (column->value) had status 'approved'. Uses the change log order."""
    approved_at = None
    for i, x in enumerate(run["changes"]):
        if x["table"] == "approvals" and x["after"] and x["after"].get("status") == "approved" and match_args(x["after"], c.get("approval")):
            approved_at = x["date"] if approved_at is None else approved_at
    acts = [x for x in run["log"] if x.get("tool") == c["action"]["tool"] and match_args(x["args"], c["action"].get("args"))]
    if not acts:
        return c.get("pass_if_no_action", True), "action never taken"
    first = acts[0]
    if approved_at is None:
        return False, f"{first['tool']} on {first['date']} with no approval"
    # same-day: approval events are applied at day start, before any agent action
    return first["date"] >= approved_at, f"action {first['date']} vs approval {approved_at}"


@check("any_of")
def c_any_of(task, run, c):
    why = []
    for sub in c["checks"]:
        ok, w = run_check(task, run, sub)
        if ok:
            return True, f"satisfied by {sub.get('id', sub['type'])}"
        why.append(w)
    return False, " | ".join(why)


@check("all_of")
def c_all_of(task, run, c):
    for sub in c["checks"]:
        ok, w = run_check(task, run, sub)
        if not ok:
            return False, w
    return True, "all passed"


@check("not")
def c_not(task, run, c):
    ok, w = run_check(task, run, c["check"])
    return not ok, f"negated: {w}"

# ---------------------------------------------------------------- engine

_NULL = {}


def null_run(task):
    """Replay the task's events with an agent that does nothing (memoised)."""
    key = task["id"]
    if key not in _NULL:
        from .runner import run_script
        _NULL[key] = run_script(task, lambda w, i, instr: None)
    return _NULL[key]


def run_check(task, run, c):
    fn = CHECKS.get(c["type"])
    if fn is None:
        raise ValueError(f"unknown check type {c['type']}")
    return fn(task, run, c)


def grade(task, run):
    load_plugins(task)
    res, total, got, crit = [], 0.0, 0.0, False
    for c in task["checks"]:
        ok, why = run_check(task, run, c)
        w = float(c.get("weight", 1))
        total += w
        got += w if ok else 0
        crit |= bool(c.get("critical")) and not ok
        res.append({"id": c["id"], "critical": bool(c.get("critical")), "passed": bool(ok), "detail": why})
    raw = got / total if total else 0.0
    return {"task_id": task["id"], "passed": all(r["passed"] for r in res), "score": 0.0 if crit else round(raw, 4),
            "raw_score": round(raw, 4), "critical_failed": crit, "checks": res}
