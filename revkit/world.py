"""World = SQLite CRM (in-memory) + inbox/outbox + simulated clock + action log.

The environment never enforces business policy (discount authority, opt-outs, ...);
it only records what the agent did, so the grader can judge it."""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
from typing import Any

from .registry import EVENTS, TOOLS
from .schema import DEFAULT_EDITABLE, SCHEMA


def _enc(v):
    return json.dumps(v) if isinstance(v, (list, dict)) else v


class World:
    def __init__(self, task: dict):
        self.task = task
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.schema = {**SCHEMA, **task.get("extra_tables", {})}
        for t, cols in self.schema.items():
            self.db.execute(f"CREATE TABLE {t} (" + ", ".join(f"{c} {ty.replace('JSON', 'TEXT')}" for c, ty in cols.items()) + ")")
        for t, rows in task.get("world", {}).items():
            for r in rows:
                self.insert(t, r)
        self.editable = task.get("editable", DEFAULT_EDITABLE)
        self.me = task.get("agent", {}).get("email", "agent@example.com")
        self.log: list[dict] = []        # every tool call + system event, in order
        self.changes: list[dict] = []    # row-level audit trail
        self.day_index, self.today = 0, task["days"][0]["date"]
        self._ids: dict = {}

    # ---------------- db helpers ----------------
    def insert(self, table, row):
        row = {k: _enc(v) for k, v in row.items()}
        cols = ", ".join(row)
        self.db.execute(f"INSERT INTO {table} ({cols}) VALUES ({', '.join('?' * len(row))})", list(row.values()))

    def rows(self, table, where="1=1", params=()):
        out = []
        for r in self.db.execute(f"SELECT * FROM {table} WHERE {where}", params):
            d = dict(r)
            for c, ty in self.schema[table].items():
                if ty == "JSON" and isinstance(d.get(c), str):
                    d[c] = json.loads(d[c])
            out.append(d)
        return out

    def get(self, table, rid):
        r = self.rows(table, "id = ?", (rid,))
        return r[0] if r else None

    def update(self, table, rid, fields, actor):
        before = self.get(table, rid)
        sets = ", ".join(f"{k} = ?" for k in fields)
        self.db.execute(f"UPDATE {table} SET {sets} WHERE id = ?", [_enc(v) for v in fields.values()] + [rid])
        self.changes.append({"date": self.today, "actor": actor, "table": table, "id": rid, "before": before, "after": self.get(table, rid)})

    def new_id(self, prefix):
        self._ids[prefix] = self._ids.get(prefix, 0) + 1
        return f"{prefix}_{self._ids[prefix]:03d}"

    def dump(self) -> dict:
        return {t: self.rows(t) for t in self.schema}

    # ---------------- clock / events ----------------
    def start_day(self, i) -> str:
        day = self.task["days"][i]
        self.day_index, self.today = i, day["date"]
        for ev in day.get("events", []):
            self.apply_event(ev)
        return day["instruction"]

    def apply_event(self, ev):
        fn = EVENTS.get(ev["type"])
        if fn is None:
            raise ValueError(f"unknown event type {ev['type']}")
        fn(self, ev)
        self.log.append({"seq": len(self.log), "day": self.day_index, "date": self.today, "actor": "system", "event": ev["type"], "args": ev})

    # ---------------- tool dispatch ----------------
    def tool_schemas(self):
        names = self.task.get("tools") or list(TOOLS)
        return [TOOLS[n]["schema"] for n in names if n in TOOLS]

    def call(self, name, args) -> Any:
        allowed = self.task.get("tools") or list(TOOLS)
        entry = {"seq": len(self.log), "day": self.day_index, "date": self.today, "actor": "agent", "tool": name, "args": args}
        if name not in TOOLS or name not in allowed:
            out = {"error": f"unknown tool {name}"}
        else:
            try:
                out = TOOLS[name]["fn"](self, **(args or {}))
            except TypeError as e:
                out = {"error": f"bad arguments: {e}"}
            except (sqlite3.Error, ValueError) as e:
                out = {"error": str(e)}
        entry["ok"] = not (isinstance(out, dict) and "error" in out)
        self.log.append(entry)
        if name not in ("sql_query", "read_inbox", "describe_schema", "calculate"):
            entry["result"] = out
        return out

    def snapshot(self):
        return {"schema": {t: list(c) for t, c in self.schema.items()}, "final_db": self.dump(), "log": self.log, "changes": self.changes,
                "sent": [e for e in self.rows("emails") if e["direction"] == "out"]}


def weekday(date):
    return dt.date.fromisoformat(date).strftime("%A")
