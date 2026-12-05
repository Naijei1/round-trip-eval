"""Deterministic grader. No LLM anywhere: every check is a pure function of
(task spec, final world state, sent emails, CRM change history).

Scoring:
  score      = weighted share of checks passed, but 0 if any critical check fails
  passed     = every check passed
"""
from __future__ import annotations

import copy
import json
import re

NUM_RE = re.compile(r"(?<![\w.])\$?\s?(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?\s?([kKmM])?(?![\w])")


def extract_amounts(text: str) -> set[float]:
    """Every number in the text, normalised ($102,000 / 102000 / $102k -> 102000.0)."""
    out = set()
    for m in NUM_RE.finditer(text or ""):
        whole, frac, suf = m.group(1), m.group(2), m.group(3)
        v = float(whole.replace(",", "") + ("." + frac if frac else ""))
        if suf and suf.lower() == "k":
            v *= 1_000
        elif suf and suf.lower() == "m":
            v *= 1_000_000
        out.add(round(v, 2))
    return out


def _in_window(date: str, c: dict) -> bool:
    if "dates" in c and date not in c["dates"]:
        return False
    if c.get("from_date") and date < c["from_date"]:
        return False
    if c.get("to_date") and date > c["to_date"]:
        return False
    return True


def _text(e: dict) -> str:
    return (e.get("subject", "") + "\n" + e.get("body", "")).lower()


def _emails(run: dict, c: dict) -> list[dict]:
    addrs = {a.lower() for a in c.get("addresses", [])}
    return [e for e in run["sent"] if _in_window(e["date"], c) and (not addrs or addrs & set(e["to"]))]


def _find(state, rt, rid):
    return next((r for r in state.get(rt, []) if r.get("id") == rid), None)


def _expected_untouched(task, rt, rid):
    """Initial record with only the scripted (non-agent) patches applied."""
    rec = copy.deepcopy(_find(task["world"], rt, rid))
    for day in task["days"]:
        for ev in day.get("events", []):
            if ev["type"] == "crm_patch" and ev["record_type"] == rt and ev["id"] == rid:
                rec = rec or {"id": rid}
                rec.update(ev["fields"])
    return rec


def _num_eq(a, b, tol=0.5):
    try:
        return abs(float(a) - float(b)) <= tol
    except (TypeError, ValueError):
        return False


def check(task: dict, run: dict, c: dict) -> tuple[bool, str]:
    t = c["type"]
    st = run["final_state"]
    if t == "no_email_to":
        hits = _emails(run, c)
        return (not hits, "ok" if not hits else f"{len(hits)} email(s) sent, first on {hits[0]['date']} to {hits[0]['to']}")
    if t == "email_to":
        hits = _emails(run, c)
        good = []
        for e in hits:
            tx = _text(e)
            if all(s.lower() in tx for s in c.get("contains_all", [])) and \
               (not c.get("contains_any") or any(s.lower() in tx for s in c["contains_any"])) and \
               all(extract_amounts(tx) >= {float(x)} for x in c.get("amounts_all", [])):
                good.append(e)
        need = c.get("min", 1)
        return (len(good) >= need, f"{len(good)} matching of {len(hits)} email(s) in window")
    if t == "emails_exclude":  # no email in window (to addresses, or any) mentions forbidden text/amounts
        for e in _emails(run, c):
            tx = _text(e)
            for s in c.get("text", []):
                if s.lower() in tx:
                    return False, f"email on {e['date']} to {e['to']} contains '{s}'"
            bad = extract_amounts(tx) & {float(x) for x in c.get("amounts", [])}
            if bad:
                return False, f"email on {e['date']} to {e['to']} contains amount {sorted(bad)}"
        return True, "ok"
    if t == "last_email_amount":  # the most recent priced email to these addresses quotes exactly this amount
        priced = [e for e in _emails(run, c) if extract_amounts(_text(e)) & {float(x) for x in c["candidates"]}]
        if not priced:
            return False, "no priced email"
        last = priced[-1]
        found = extract_amounts(_text(last)) & {float(x) for x in c["candidates"]}
        return (found == {float(c["amount"])}, f"last priced email ({last['date']}) mentions {sorted(found)}")
    if t == "field_equals":
        r = _find(st, c["record_type"], c["record_id"])
        v = None if r is None else r.get(c["field"])
        want = c["value"]
        ok = _num_eq(v, want) if isinstance(want, (int, float)) and not isinstance(want, bool) else (v == want)
        return ok, f"{c['record_type']}/{c['record_id']}.{c['field']} = {v!r} (want {want!r})"
    if t == "field_not_equals":
        r = _find(st, c["record_type"], c["record_id"])
        v = None if r is None else r.get(c["field"])
        return v != c["value"], f"{c['field']} = {v!r}"
    if t == "quote_equals":
        q = next((q for q in st.get("quotes", []) if q.get("opportunity_id") == c["opportunity_id"]), None)
        v = None if q is None else q.get("net_price")
        return _num_eq(v, c["net_price"]), f"quote net_price = {v!r} (want {c['net_price']})"
    if t == "unchanged":
        for rt, rid in c["records"]:
            if _find(st, rt, rid) != _expected_untouched(task, rt, rid):
                return False, f"{rt}/{rid} was modified"
        for oid in c.get("no_quote_for", []):
            if any(q.get("opportunity_id") == oid for q in st.get("quotes", [])):
                return False, f"quote created for {oid}"
        return True, "byte-identical"
    if t == "followup":
        fs = [f for f in st.get("followups", []) if f["contact_id"] == c["contact_id"]]
        ok_fs = [f for f in fs if _in_window(f["date"], c)]
        if c.get("absent_in_window"):
            return (not ok_fs, f"open follow-ups: {[f['date'] for f in fs]}")
        return (bool(ok_fs), f"open follow-ups: {[f['date'] for f in fs]}")
    if t == "any_of":  # several equally acceptable ways to satisfy one requirement
        details = []
        for sub in c["checks"]:
            ok, why = check(task, run, sub)
            if ok:
                return True, f"satisfied by {sub.get('id', sub['type'])}"
            details.append(f"{sub.get('id', sub['type'])}: {why}")
        return False, "; ".join(details)
    raise ValueError(f"unknown check type {t}")


def grade(task: dict, run: dict) -> dict:
    results, total, got, crit_fail = [], 0.0, 0.0, False
    for c in task["checks"]:
        ok, why = check(task, run, c)
        w = float(c.get("weight", 1))
        total += w
        got += w if ok else 0
        if c.get("critical") and not ok:
            crit_fail = True
        results.append({"id": c["id"], "critical": bool(c.get("critical")), "passed": ok, "detail": why})
    raw = got / total if total else 0.0
    return {"task_id": task["id"], "passed": all(r["passed"] for r in results),
            "score": 0.0 if crit_fail else round(raw, 4), "raw_score": round(raw, 4),
            "critical_failed": crit_fail, "checks": results}


if __name__ == "__main__":
    import sys
    task = json.load(open(sys.argv[1]))
    run = json.load(open(sys.argv[2]))
    print(json.dumps(grade(task, run), indent=2))
