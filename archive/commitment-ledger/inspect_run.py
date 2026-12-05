#!/usr/bin/env python3
"""Print a readable summary of one or more run files: failed checks, emails, CRM writes."""
import json, sys
for f in sys.argv[1:]:
    d = json.load(open(f)); g = d["grade"]; r = d["run"]
    print(f"=== {d['task_id']} seed {d['seed']} score {g['score']} errors={r.get('errors')}")
    for c in g["checks"]:
        print(f"  [{'ok ' if c['passed'] else 'FAIL'}{'*' if c['critical'] else ' '}] {c['id']}: {c['detail']}")
    for e in r["sent"]:
        print(f"  EMAIL {e['date']} -> {e['to']}: {e['subject']} | {e['body'][:160]!r}")
    for h in r["crm_history"]:
        if h["by"] == "you": print(f"  CRM {h['date']} {h['record_type']}/{h['id']} {h['fields']}")
    for l in r["log"]:
        if l["tool"] in ("upsert_quote", "schedule_followup", "cancel_followup"): print(f"  {l['date']} {l['tool']} {l['args']}")
