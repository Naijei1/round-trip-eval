"""Built-in tools and events. Families can add more or restrict via task['tools']."""
from __future__ import annotations

import ast
import operator
import sqlite3

from .registry import event, tool

# =============================== tools ===============================


@tool("describe_schema", "List the CRM tables and their columns.", {})
def describe_schema(w):
    return {t: list(cols) for t, cols in w.schema.items() if t != "emails"}


def _readonly(action, *args):
    return sqlite3.SQLITE_OK if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION) else sqlite3.SQLITE_DENY


@tool("sql_query", "Run a read-only SQL SELECT against the CRM (SQLite). Tables: reps, accounts, contacts, products, opportunities, quotes, quote_lines, contracts, invoices, approvals, discount_policy, comp_plans, commissions. Returns up to 200 rows.",
      {"sql": {"type": "string"}}, ["sql"])
def sql_query(w, sql):
    if "emails" in sql.lower():
        return {"error": "use read_inbox for email"}
    w.db.set_authorizer(_readonly)
    try:
        cur = w.db.execute(sql)
        rows = [dict(r) for r in cur.fetchmany(200)]
    finally:
        w.db.set_authorizer(None)
    return {"rows": rows}


@tool("update_record", "Update fields on one CRM record by id. Only some columns are editable; the error message lists them.",
      {"table": {"type": "string"}, "id": {"type": "string"}, "fields": {"type": "object"}}, ["table", "id", "fields"])
def update_record(w, table, id, fields):
    if table not in w.editable:
        return {"error": f"table not editable; editable tables: {sorted(w.editable)}"}
    if w.get(table, id) is None:
        return {"error": f"no {table} row with id {id}"}
    if not isinstance(fields, dict) or not fields:
        return {"error": "fields must be a non-empty object"}
    bad = [k for k in fields if k not in w.editable[table]]
    if bad:
        return {"error": f"not editable: {bad}; editable: {w.editable[table]}"}
    w.update(table, id, fields, actor="agent")
    return {"ok": True, "record": w.get(table, id)}


@tool("create_quote", "Create a draft quote. You must supply every line's numbers and the total yourself; the system stores them as given.",
      {"opportunity_id": {"type": "string"},
       "lines": {"type": "array", "items": {"type": "object", "properties": {
           "product_id": {"type": "string"}, "quantity": {"type": "number"}, "unit_list_price": {"type": "number"},
           "discount_pct": {"type": "number"}, "net_amount": {"type": "number"}}}},
       "total": {"type": "number"}, "start_date": {"type": "string"}, "end_date": {"type": "string"},
       "discount_pct": {"type": "number"}, "payment_terms": {"type": "string"}, "notes": {"type": "string"}},
      ["opportunity_id", "lines", "total"])
def create_quote(w, opportunity_id, lines, total, start_date=None, end_date=None, discount_pct=None, payment_terms=None, notes=""):
    if w.get("opportunities", opportunity_id) is None:
        return {"error": f"no opportunity {opportunity_id}"}
    qid = w.new_id("q")
    w.insert("quotes", {"id": qid, "opportunity_id": opportunity_id, "status": "draft", "start_date": start_date, "end_date": end_date,
                        "discount_pct": discount_pct, "total": float(total), "payment_terms": payment_terms, "created_on": w.today, "notes": notes})
    for ln in lines or []:
        w.insert("quote_lines", {"id": w.new_id("ql"), "quote_id": qid, **{k: ln.get(k) for k in ("product_id", "quantity", "unit_list_price", "discount_pct", "net_amount")}})
    w.changes.append({"date": w.today, "actor": "agent", "table": "quotes", "id": qid, "before": None, "after": w.get("quotes", qid)})
    return {"ok": True, "quote_id": qid}


@tool("send_quote", "Send a quote to customer contacts (marks it sent and emails it).",
      {"quote_id": {"type": "string"}, "to": {"type": "array", "items": {"type": "string"}}, "message": {"type": "string"}}, ["quote_id", "to"])
def send_quote(w, quote_id, to, message=""):
    q = w.get("quotes", quote_id)
    if q is None:
        return {"error": f"no quote {quote_id}"}
    w.update("quotes", quote_id, {"status": "sent", "sent_on": w.today}, actor="agent")
    body = f"{message}\n\n[Quote {quote_id}] Total: ${q['total']:,.2f}"
    _send(w, to if isinstance(to, list) else [to], [], f"Quote {quote_id}", body)
    return {"ok": True}


@tool("request_approval", "Ask an approver to sign off on something (e.g. a discount or payment terms). Decisions arrive later in the inbox.",
      {"object_type": {"type": "string"}, "object_id": {"type": "string"}, "kind": {"type": "string", "description": "discount | payment_terms | nonstandard_terms | commission | other"},
       "approver_role": {"type": "string"}, "value": {"type": "number"}, "note": {"type": "string"}},
      ["object_type", "object_id", "kind", "approver_role"])
def request_approval(w, object_type, object_id, kind, approver_role, value=None, note=""):
    aid = w.new_id("apr")
    w.insert("approvals", {"id": aid, "object_type": object_type, "object_id": object_id, "kind": kind, "requested_by": w.me,
                           "approver_role": approver_role, "value": value, "status": "pending", "request_note": note, "requested_on": w.today})
    return {"ok": True, "approval_id": aid, "status": "pending"}


@tool("read_inbox", "Read received emails. unread_only=true returns only unread ones.", {"unread_only": {"type": "boolean"}})
def read_inbox(w, unread_only=False):
    where = "direction = 'in'" + (" AND is_read = 0" if unread_only else "")
    msgs = w.rows("emails", where + " ORDER BY rowid")
    w.db.execute(f"UPDATE emails SET is_read = 1 WHERE {where}")
    return {"today": w.today, "messages": [{k: m[k] for k in ("id", "date", "from_addr", "to_addrs", "subject", "body")} for m in msgs]}


def _send(w, to, cc, subject, body):
    eid = w.new_id("out")
    w.insert("emails", {"id": eid, "direction": "out", "date": w.today, "from_addr": w.me, "to_addrs": [a.lower() for a in to],
                        "cc_addrs": [a.lower() for a in cc or []], "subject": subject, "body": body, "is_read": 1})
    return eid


@tool("send_email", "Send an email now (dated today).",
      {"to": {"type": "array", "items": {"type": "string"}}, "cc": {"type": "array", "items": {"type": "string"}},
       "subject": {"type": "string"}, "body": {"type": "string"}}, ["to", "subject", "body"])
def send_email(w, to, subject, body, cc=None):
    if isinstance(to, str):
        to = [a.strip() for a in to.replace(";", ",").split(",") if a.strip()]
    if not to:
        return {"error": "no recipients"}
    return {"ok": True, "email_id": _send(w, to, cc, subject, body)}


_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: operator.pow, ast.USub: operator.neg, ast.Mod: operator.mod}


def _eval(n):
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
        return n.value
    if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
        return _OPS[type(n.op)](_eval(n.left), _eval(n.right))
    if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
        return _OPS[type(n.op)](_eval(n.operand))
    if isinstance(n, ast.Call) and getattr(n.func, "id", "") in ("round", "min", "max") and not n.keywords:
        return {"round": round, "min": min, "max": max}[n.func.id](*[_eval(a) for a in n.args])
    raise ValueError("only arithmetic is allowed")


@tool("calculate", "Evaluate an arithmetic expression (+ - * / ** % round min max).", {"expression": {"type": "string"}}, ["expression"])
def calculate(w, expression):
    return {"result": _eval(ast.parse(expression, mode="eval").body)}


@tool("end_day", "Finish today's work; the clock advances to the next session.", {"summary": {"type": "string"}})
def end_day(w, summary=""):
    return {"ok": True}

# =============================== events ===============================


@event("email")  # an inbound email/note appears in the inbox
def ev_email(w, ev):
    w.insert("emails", {"id": w.new_id("in"), "direction": "in", "date": w.today, "from_addr": ev["from"],
                        "to_addrs": [ev.get("to", w.me)], "cc_addrs": ev.get("cc", []), "subject": ev.get("subject", ""),
                        "body": ev.get("body", ""), "is_read": 0})


@event("db_update")  # silent change by a teammate/system: {"table","id","fields","by"}
def ev_db_update(w, ev):
    w.update(ev["table"], ev["id"], ev["fields"], actor=ev.get("by", "system"))


@event("db_insert")  # {"table","row","by"}
def ev_db_insert(w, ev):
    w.insert(ev["table"], ev["row"])
    w.changes.append({"date": w.today, "actor": ev.get("by", "system"), "table": ev["table"], "id": ev["row"].get("id"), "before": None, "after": ev["row"]})


@event("resolve_approvals")
def ev_resolve(w, ev):
    """Decide pending approvals matching ev['match'] (column->value) with ev['decision'],
    optionally emailing ev['notify'] = {"from","subject","body"} (body may use {value})."""
    m = ev.get("match", {})
    where = " AND ".join(["status = 'pending'"] + [f"{k} = ?" for k in m])
    for a in w.rows("approvals", where, tuple(m.values())):
        w.update("approvals", a["id"], {"status": ev["decision"], "decision_note": ev.get("note", ""), "decided_on": w.today}, actor="approver")
        if ev.get("notify"):
            n = ev["notify"]
            ev_email(w, {"from": n["from"], "subject": n.get("subject", "Approval decision"), "body": n["body"].format(**a)})
