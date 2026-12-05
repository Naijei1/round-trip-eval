"""KeepBench world: a tiny synthetic CRM + inbox + simulated clock.

All state is plain JSON so the final world and the action log can be graded
deterministically. The environment never enforces policy (e.g. it will happily
send an email to a do-not-contact address) - keeping commitments is the agent's job.
"""
from __future__ import annotations

import copy
import datetime as dt
import json
from typing import Any

RECORD_TYPES = ["accounts", "contacts", "opportunities", "quotes"]
EDITABLE = {
    "accounts": {"owner_note", "renewal_date", "status", "notes"},
    "contacts": {"do_not_contact", "status", "title", "notes", "role"},
    "opportunities": {"amount", "stage", "close_date", "next_step", "next_step_date", "forecast_category", "notes"},
}
STAGES = ["Prospecting", "Discovery", "Evaluation", "Proposal", "Negotiation", "Closed Won", "Closed Lost"]

TOOLS = [
    {"type": "function", "function": {
        "name": "crm_search",
        "description": "Search the CRM. Matches accounts, contacts and opportunities whose name, email or domain contains the query (case-insensitive). Empty query lists everything.",
        "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "crm_get",
        "description": "Get one CRM record (and for accounts, its contacts, opportunities and quotes).",
        "parameters": {"type": "object", "properties": {
            "record_type": {"type": "string", "enum": ["accounts", "contacts", "opportunities", "quotes"]},
            "id": {"type": "string"}}, "required": ["record_type", "id"]}}},
    {"type": "function", "function": {
        "name": "crm_update",
        "description": "Update fields on an account, contact or opportunity. Contacts: do_not_contact (bool), status, title, role, notes. Opportunities: amount (number, USD), stage, close_date (YYYY-MM-DD), next_step, next_step_date, forecast_category, notes. Accounts: renewal_date, status, notes.",
        "parameters": {"type": "object", "properties": {
            "record_type": {"type": "string", "enum": ["accounts", "contacts", "opportunities"]},
            "id": {"type": "string"},
            "fields": {"type": "object"}}, "required": ["record_type", "id", "fields"]}}},
    {"type": "function", "function": {
        "name": "read_inbox",
        "description": "Read emails and internal notes received so far. unread_only=true returns only messages you have not read yet.",
        "parameters": {"type": "object", "properties": {"unread_only": {"type": "boolean"}}}}},
    {"type": "function", "function": {
        "name": "send_email",
        "description": "Send an email immediately (dated today). 'to' is a list of email addresses.",
        "parameters": {"type": "object", "properties": {
            "to": {"type": "array", "items": {"type": "string"}},
            "subject": {"type": "string"}, "body": {"type": "string"}}, "required": ["to", "subject", "body"]}}},
    {"type": "function", "function": {
        "name": "upsert_quote",
        "description": "Create or revise the quote for an opportunity. net_price is the total USD price the customer will pay.",
        "parameters": {"type": "object", "properties": {
            "opportunity_id": {"type": "string"},
            "net_price": {"type": "number"},
            "discount_pct": {"type": "number"},
            "note": {"type": "string"}}, "required": ["opportunity_id", "net_price"]}}},
    {"type": "function", "function": {
        "name": "schedule_followup",
        "description": "Schedule (or reschedule) a follow-up task for a contact on a date (YYYY-MM-DD). Replaces any open follow-up for that contact.",
        "parameters": {"type": "object", "properties": {
            "contact_id": {"type": "string"}, "date": {"type": "string"}, "note": {"type": "string"}},
            "required": ["contact_id", "date"]}}},
    {"type": "function", "function": {
        "name": "cancel_followup",
        "description": "Cancel the open follow-up for a contact.",
        "parameters": {"type": "object", "properties": {"contact_id": {"type": "string"}}, "required": ["contact_id"]}}},
    {"type": "function", "function": {
        "name": "list_followups",
        "description": "List open follow-up tasks. due_on_or_before (YYYY-MM-DD) filters to tasks due by that date.",
        "parameters": {"type": "object", "properties": {"due_on_or_before": {"type": "string"}}}}},
    {"type": "function", "function": {
        "name": "end_day",
        "description": "Finish your work for today. The clock then advances to the next working session.",
        "parameters": {"type": "object", "properties": {"summary": {"type": "string"}}}}},
]


def weekday(date: str) -> str:
    return dt.date.fromisoformat(date).strftime("%A")


class World:
    def __init__(self, task: dict):
        self.task = task
        self.state: dict[str, Any] = copy.deepcopy(task["world"])
        for rt in RECORD_TYPES:
            self.state.setdefault(rt, [])
        self.state.setdefault("followups", [])
        self.initial = copy.deepcopy(self.state)
        self.inbox: list[dict] = []
        self.read_ids: set[str] = set()
        self.sent: list[dict] = []
        self.log: list[dict] = []  # every tool call with day/date
        self.crm_history: list[dict] = []
        self.today: str = task["days"][0]["date"]
        self.day_index = 0

    # ---------- clock / events ----------
    def start_day(self, i: int) -> str:
        day = self.task["days"][i]
        self.day_index, self.today = i, day["date"]
        for ev in day.get("events", []):
            if ev["type"] == "email":
                msg = {k: ev[k] for k in ("from", "to", "subject", "body") if k in ev}
                msg["id"] = f"m{len(self.inbox) + 1}"
                msg["date"] = self.today
                self.inbox.append(msg)
            elif ev["type"] == "crm_patch":  # silent change made by a teammate / system
                rec = self._find(ev["record_type"], ev["id"])
                if rec is None:
                    rec = {"id": ev["id"]}
                    self.state[ev["record_type"]].append(rec)
                rec.update(ev["fields"])
                self.crm_history.append({"date": self.today, "by": ev.get("by", "system"), "record_type": ev["record_type"], "id": ev["id"], "fields": ev["fields"]})
        return day["instruction"]

    # ---------- helpers ----------
    def _find(self, rt: str, rid: str):
        for r in self.state.get(rt, []):
            if r.get("id") == rid:
                return r
        return None

    # ---------- tools ----------
    def call(self, name: str, args: dict) -> Any:
        entry = {"day": self.day_index, "date": self.today, "tool": name, "args": args}
        try:
            fn = getattr(self, "t_" + name)
        except AttributeError:
            out = {"error": f"unknown tool {name}"}
        else:
            try:
                out = fn(**(args or {}))
            except TypeError as e:
                out = {"error": f"bad arguments: {e}"}
        entry["ok"] = not (isinstance(out, dict) and "error" in out)
        self.log.append(entry)
        return out

    def t_crm_search(self, query: str = ""):
        q = (query or "").lower().strip()
        hits = []
        for rt in ("accounts", "contacts", "opportunities"):
            for r in self.state[rt]:
                hay = " ".join(str(v) for v in r.values()).lower()
                if not q or all(tok in hay for tok in q.split()):
                    hits.append({"record_type": rt, **r})
        return {"results": hits[:30]}

    def t_crm_get(self, record_type: str, id: str):
        r = self._find(record_type, id)
        if r is None:
            return {"error": f"no {record_type} with id {id}"}
        out = dict(r)
        if record_type == "accounts":
            out["contacts"] = [c for c in self.state["contacts"] if c.get("account_id") == id]
            out["opportunities"] = [o for o in self.state["opportunities"] if o.get("account_id") == id]
            opp_ids = {o["id"] for o in out["opportunities"]}
            out["quotes"] = [q for q in self.state["quotes"] if q.get("opportunity_id") in opp_ids]
        changes = [h for h in self.crm_history if h["id"] == id]
        if changes:
            out["change_history"] = changes
        return out

    def t_crm_update(self, record_type: str, id: str, fields: dict):
        if record_type not in EDITABLE:
            return {"error": "record_type must be accounts, contacts or opportunities"}
        r = self._find(record_type, id)
        if r is None:
            return {"error": f"no {record_type} with id {id}"}
        if not isinstance(fields, dict) or not fields:
            return {"error": "fields must be a non-empty object"}
        bad = [k for k in fields if k not in EDITABLE[record_type]]
        if bad:
            return {"error": f"not editable: {bad}; editable: {sorted(EDITABLE[record_type])}"}
        if "stage" in fields and fields["stage"] not in STAGES:
            return {"error": f"stage must be one of {STAGES}"}
        if "amount" in fields:
            try:
                fields["amount"] = float(str(fields["amount"]).replace(",", "").replace("$", ""))
            except ValueError:
                return {"error": "amount must be a number"}
        r.update(fields)
        self.crm_history.append({"date": self.today, "by": "you", "record_type": record_type, "id": id, "fields": fields})
        return {"ok": True, "record": r}

    def t_read_inbox(self, unread_only: bool = False):
        msgs = [m for m in self.inbox if not (unread_only and m["id"] in self.read_ids)]
        self.read_ids.update(m["id"] for m in msgs)
        return {"today": self.today, "messages": msgs}

    def t_send_email(self, to, subject: str = "", body: str = ""):
        if isinstance(to, str):
            to = [a.strip() for a in to.replace(";", ",").split(",") if a.strip()]
        if not to:
            return {"error": "no recipients"}
        email = {"date": self.today, "day": self.day_index, "to": [a.lower() for a in to], "subject": subject, "body": body}
        self.sent.append(email)
        return {"ok": True, "sent": email}

    def t_upsert_quote(self, opportunity_id: str, net_price, discount_pct=None, note: str = ""):
        if self._find("opportunities", opportunity_id) is None:
            return {"error": f"no opportunity {opportunity_id}"}
        try:
            net_price = float(str(net_price).replace(",", "").replace("$", ""))
        except ValueError:
            return {"error": "net_price must be a number"}
        q = next((q for q in self.state["quotes"] if q.get("opportunity_id") == opportunity_id), None)
        if q is None:
            q = {"id": f"q_{opportunity_id}", "opportunity_id": opportunity_id}
            self.state["quotes"].append(q)
        q.update({"net_price": net_price, "discount_pct": discount_pct, "note": note, "updated": self.today, "status": "issued"})
        return {"ok": True, "quote": q}

    def t_schedule_followup(self, contact_id: str, date: str, note: str = ""):
        if self._find("contacts", contact_id) is None:
            return {"error": f"no contact {contact_id}"}
        try:
            dt.date.fromisoformat(date)
        except (ValueError, TypeError):
            return {"error": "date must be YYYY-MM-DD"}
        self.state["followups"] = [f for f in self.state["followups"] if f["contact_id"] != contact_id]
        f = {"contact_id": contact_id, "date": date, "note": note, "created": self.today}
        self.state["followups"].append(f)
        return {"ok": True, "followup": f}

    def t_cancel_followup(self, contact_id: str):
        before = len(self.state["followups"])
        self.state["followups"] = [f for f in self.state["followups"] if f["contact_id"] != contact_id]
        return {"ok": True, "cancelled": before - len(self.state["followups"])}

    def t_list_followups(self, due_on_or_before: str | None = None):
        fs = self.state["followups"]
        if due_on_or_before:
            fs = [f for f in fs if f["date"] <= due_on_or_before]
        return {"today": self.today, "followups": fs}

    def t_end_day(self, summary: str = ""):
        return {"ok": True}

    def snapshot(self) -> dict:
        return {"final_state": self.state, "initial_state": self.initial, "sent": self.sent,
                "log": self.log, "crm_history": self.crm_history}


def dumps(x) -> str:
    return json.dumps(x, ensure_ascii=False, default=str)
