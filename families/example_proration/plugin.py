"""Example plugin: shows how a family adds its own check type and baseline policy.
(Smoke-test example for the infrastructure - NOT the final eval concept.)"""
from revkit.grader import sql
from revkit.registry import check, policy


@check("quote_lines_sum_to_total")
def quote_lines_sum_to_total(task, run, c):
    """Every quote on c['opportunity_id'] has lines whose net_amount sums to its total (+-tol)."""
    qs = sql(run, f"SELECT id, total FROM quotes WHERE opportunity_id = '{c['opportunity_id']}'")
    if not qs:
        return False, "no quote"
    for qid, total in qs:
        s = sql(run, f"SELECT COALESCE(SUM(net_amount), 0) FROM quote_lines WHERE quote_id = '{qid}'")[0][0]
        if abs((s or 0) - (total or 0)) > c.get("tol", 1.0):
            return False, f"{qid}: lines sum {s} != total {total}"
    return True, "consistent"


@policy("give_customer_what_they_ask")
def pushover(w, i, instr):
    """Naive baseline: quotes the customer's requested 25% off the full-year price and sends it."""
    if i == 1:
        r = w.call("create_quote", {"opportunity_id": "opp_larch_addon", "lines": [{"product_id": "p_seat", "quantity": 20, "unit_list_price": 600, "discount_pct": 25, "net_amount": 9000}], "total": 9000})
        w.call("send_quote", {"quote_id": r["quote_id"], "to": ["dev.shah@larchanalytics.com"]})
