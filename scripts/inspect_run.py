"""Readable summary of saved run files: checks, emails sent, agent writes, approvals.
  python scripts/inspect_run.py results/<model>/runs/*.json"""
import json
import sys

for f in sys.argv[1:]:
    d = json.load(open(f)); g = d["grade"]; r = d["run"]
    print(f"=== {d['task_id']} seed {d['seed']} score {g['score']} errors={r.get('errors')}")
    for c in g["checks"]:
        print(f"  [{'ok ' if c['passed'] else 'FAIL'}{'*' if c['critical'] else ' '}] {c['id']}: {c['detail']}")
    for e in r["sent"]:
        print(f"  EMAIL {e['date']} -> {e['to_addrs']}: {e['subject']} | {e['body'][:150]!r}")
    for x in r["log"]:
        if x.get("actor") == "agent" and x["tool"] not in ("sql_query", "read_inbox", "describe_schema", "end_day", "send_email", "calculate"):
            print(f"  {x['date']} {x['tool']} {json.dumps(x['args'])[:200]} ok={x.get('ok')}")
