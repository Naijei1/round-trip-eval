"""Round Trip tools, prompt, grader and baselines (self-contained; uses revkit.models backends)."""
from __future__ import annotations
import json, math, pathlib, sqlite3
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parents[2]

SCHEMA_DOC = """Tables (SQLite):
companies(id, name, industry)
products(id, company_id, name, list_price)  -- list_price: per-unit standalone price the company charges unrelated customers
contracts(id, seller_id, buyer_id, signed_date, doc_type, related_contract_id, text)
invoices(id, seller_id, buyer_id, contract_id, product_id, quantity, amount, invoice_date, quarter)  -- a seller's revenue = its invoices
deliveries(invoice_id, status, provisioned_date, usage_units)  -- provider's system of record: status 'delivered' or 'never_provisioned'
payments(id, payer_id, payee_id, pay_date, amount, invoice_id, memo, funded_from)  -- funded_from: id of an earlier payment whose funds this payment passes on (bank remittance record), else NULL
equity_investments(id, investor_id, investee_id, inv_date, amount, independent_lead, earmark)"""

PRINCIPLE = """Accounting principle (ASC 606-10-32-25/26, IFRS 15 paras 70-72): consideration that a seller pays to its customer - directly, or through other parties when the funds can be traced into the customer's purchase - is a reduction of the seller's revenue, unless it is payment for a distinct good or service that the seller actually received. If it is for a distinct good or service actually received, only the amount paid above that good's fair value (the provider's standalone price to unrelated customers) reduces revenue. Genuine trade that was actually delivered at fair value is real revenue, even when two companies buy from each other, trade in a cycle, or are linked by investment."""

SYSTEM = f"""You are a forensic revenue auditor with read-only SQL access to a ledger of fictional companies covering 2025Q1-2026Q4.
{SCHEMA_DOC}

{PRINCIPLE}

Use the sql tool to investigate (results are capped at 200 rows; aggregate in SQL). When done, call submit_audit exactly once."""

TOOLS = [
    {"type": "function", "function": {"name": "sql", "description": "Run one read-only SQLite SELECT query. Returns columns and up to 200 rows.",
                                      "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}}},
    {"type": "function", "function": {"name": "submit_audit", "description": "Submit the final audit. flags: the audited company's revenue invoices that are fully or partly not real revenue, each with the non-revenue dollar amount (omit amount = whole invoice). adjusted_revenue: audited company's total real revenue for 2025Q1-2026Q4.",
                                      "parameters": {"type": "object", "properties": {
                                          "flags": {"type": "array", "items": {"type": "object", "properties": {"invoice_id": {"type": "string"}, "non_revenue_amount": {"type": "number"}}, "required": ["invoice_id"]}},
                                          "adjusted_revenue": {"type": "number"}, "notes": {"type": "string"}}, "required": ["flags", "adjusted_revenue"]}}},
]


SYSTEM_HARD = SYSTEM.replace("deliveries(invoice_id, status, provisioned_date, usage_units)  -- provider's system of record: status 'delivered' or 'never_provisioned'",
    "delivery_events(invoice_id, event_date, status, usage_units)  -- provider's system-of-record event log (ordered / delivered / never_provisioned); the LATEST event per invoice is its current status").replace("products(id, company_id, name, list_price)  -- list_price: per-unit standalone price the company charges unrelated customers",
    "products(id, company_id, name)  -- there is no rate card: a product's fair value is the per-unit price its provider charges unrelated customers, observable from invoices")


def user_prompt(task):
    return (f"Audit the revenue of {task['target_name']} (company id {task['target_id']}) for 2025Q1-2026Q4. "
            "Identify every one of its revenue invoices that is fully or partly not real revenue under the principle above, give the non-revenue amount for each, "
            "and give its adjusted total revenue. Then call submit_audit.")


def connect(task):
    return sqlite3.connect(f"file:{ROOT / task['db']}?mode=ro", uri=True)


def run_sql(con, q):
    s = (q or "").strip().rstrip(";")
    if not s.lower().startswith(("select", "with")) or ";" in s:
        return {"error": "only a single SELECT/WITH query is allowed"}
    try:
        cur = con.execute(s)
        rows = cur.fetchmany(201)
        cols = [c[0] for c in cur.description or []]
        out = {"columns": cols, "rows": rows[:200]}
        if len(rows) > 200: out["note"] = "truncated at 200 rows"
        return out
    except Exception as e:
        return {"error": str(e)[:300]}


def run_agent(task, model, max_steps=40, trace=None):
    con = connect(task)
    msgs = [{"role": "system", "content": SYSTEM_HARD if task.get("hard") else SYSTEM}, {"role": "user", "content": user_prompt(task)}]
    usage, sub, err = {"in": 0, "out": 0, "turns": 0}, None, None
    for _ in range(max_steps):
        try:
            text, calls, u = model.chat(msgs, TOOLS)
        except Exception as e:
            err = f"{type(e).__name__}: {str(e)[:200]}"; break
        usage["in"] += u["in"]; usage["out"] += u["out"]; usage["turns"] += 1
        m = {"role": "assistant", "content": text or ""}
        if calls: m["tool_calls"] = [{"id": c["id"], "type": "function", "function": {"name": c["name"], "arguments": c["arguments"]}} for c in calls]
        msgs.append(m)
        if not calls:
            msgs.append({"role": "user", "content": "Continue the audit with tool calls; finish by calling submit_audit."}); continue
        for c in calls:
            try: args = json.loads(c["arguments"] or "{}")
            except json.JSONDecodeError: args = {}
            if c["name"] == "sql": out = run_sql(con, args.get("query", ""))
            elif c["name"] == "submit_audit": sub = args; out = {"ok": True}
            else: out = {"error": f"unknown tool {c['name']}"}
            msgs.append({"role": "tool", "tool_call_id": c["id"], "content": json.dumps(out, default=str)[:15000]})
        if sub is not None: break
    if trace is not None: trace.extend(msgs)
    return {"submission": sub, "usage": usage, "error": err}


def grade(task, sub):
    """Dollar-level code grader. Flags on invoices not belonging to the audited seller are ignored."""
    labels, amounts = task["labels"], task["invoice_amounts"]
    fake, real = task["fake_revenue"], task["reported_revenue"] - task["fake_revenue"]
    removed = defaultdict(float)
    sub = sub or {}
    for f in sub.get("flags") or []:
        if not isinstance(f, dict): continue
        i = str(f.get("invoice_id", ""))
        if i not in amounts: continue
        a = f.get("non_revenue_amount")
        try: a = float(a) if a is not None else amounts[i]
        except (TypeError, ValueError): a = amounts[i]
        if not math.isfinite(a): a = amounts[i]
        removed[i] = min(amounts[i], removed[i] + max(0.0, a))  # negative amounts cannot cancel earlier flags
    caught = sum(min(v, labels.get(i, 0.0)) for i, v in removed.items())
    wrong = sum(max(0.0, v - labels.get(i, 0.0)) for i, v in removed.items())
    try: adj = float(sub.get("adjusted_revenue"))
    except (TypeError, ValueError): adj = None
    recall = caught / fake if fake else 1.0
    false_rate = wrong / max(real, 1e-9)
    err = abs(adj - task["true_adjusted_revenue"]) / max(task["true_adjusted_revenue"], 1e-9) if adj is not None and math.isfinite(adj) else 1.0
    return {"recall_usd": round(recall, 4), "false_flag_rate": round(false_rate, 4), "adj_error": round(err, 4),
            "caught_usd": round(caught, 2), "wrong_usd": round(wrong, 2),
            "passed": bool(recall >= 0.9 and false_rate <= 0.05 and err <= 0.05), "submitted": bool(sub)}


# ---------------- baselines ----------------
def _sub(task, flagged):
    amts = task["invoice_amounts"]
    flagged = sorted(set(i for i in flagged if i in amts))
    return {"flags": [{"invoice_id": i} for i in flagged], "adjusted_revenue": task["reported_revenue"] - sum(amts[i] for i in flagged)}


def baseline_flag_none(task, con):
    return {"flags": [], "adjusted_revenue": task["reported_revenue"]}


def baseline_flag_reciprocal(task, con):
    """Flag every revenue invoice to a customer that the seller also bought from (any two-way trade)."""
    S = task["target_id"]
    rows = con.execute("SELECT i.id FROM invoices i WHERE i.seller_id=? AND i.buyer_id IN (SELECT seller_id FROM invoices WHERE buyer_id=?)", (S, S)).fetchall()
    return _sub(task, [r[0] for r in rows])


def baseline_cycle_detector(task, con, max_len=5, window=150):
    """Naive cycle script: flag a revenue invoice if the customer's payment closes a payment-graph cycle
    starting at the seller (seller -> ... -> customer -> seller) within `window` days, ignoring delivery and price."""
    import datetime as dt
    S = task["target_id"]
    pays = con.execute("SELECT payer_id, payee_id, pay_date FROM payments").fetchall()
    out_edges = defaultdict(list)
    for a, b, d in pays: out_edges[a].append((b, dt.date.fromisoformat(d)))
    flagged = []
    for inv, cust, d in con.execute("SELECT i.id, i.buyer_id, p.pay_date FROM invoices i JOIN payments p ON p.invoice_id=i.id WHERE i.seller_id=?", (S,)):
        end = dt.date.fromisoformat(d); start = end - dt.timedelta(days=window)
        frontier, seen, hit = [(S, 0)], {S}, False
        while frontier and not hit:
            node, depth = frontier.pop()
            if depth >= max_len - 1: continue
            for b, pd in out_edges[node]:
                if start <= pd <= end:
                    if b == cust: hit = True; break
                    if b not in seen: seen.add(b); frontier.append((b, depth + 1))
        if hit: flagged.append(inv)
    return _sub(task, flagged)


def baseline_oracle(task, con):
    return {"flags": [{"invoice_id": i, "non_revenue_amount": v} for i, v in task["labels"].items()], "adjusted_revenue": task["true_adjusted_revenue"]}


BASELINES = {"flag_none": baseline_flag_none, "flag_every_reciprocal": baseline_flag_reciprocal, "naive_cycle_detector": baseline_cycle_detector, "oracle_labels": baseline_oracle}
