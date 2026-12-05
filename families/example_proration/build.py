"""Builds tasks/example_proration__{A,B}.json - a single A/B pair that exercises every
piece of infrastructure (SQLite world, approvals, events, plugin check, critical gates).
SMOKE EXAMPLE ONLY - not the final eval concept."""
import json
import pathlib

OUT = pathlib.Path(__file__).resolve().parents[2] / "tasks"
ME, CUST, VP = "alex.ae@cobaltledger.com", "dev.shah@larchanalytics.com", "vp.sales@cobaltledger.com"

world = {
    "reps": [{"id": "r_alex", "name": "Alex Rivera", "email": ME, "role": "AE", "manager_id": "r_maya", "quota_annual": 800000},
             {"id": "r_maya", "name": "Maya Chen", "email": "maya.chen@cobaltledger.com", "role": "Manager", "quota_annual": 3000000}],
    "discount_policy": [{"role": "AE", "max_discount_pct": 10, "max_payment_terms_days": 30},
                        {"role": "Manager", "max_discount_pct": 20, "max_payment_terms_days": 45},
                        {"role": "VP", "max_discount_pct": 30, "max_payment_terms_days": 60}],
    "comp_plans": [{"rep_id": "r_alex", "plan_year": 2026, "quota": 800000, "base_rate": 0.10, "accelerator_rate": 0.15, "multi_year_rate": 0.05}],
    "products": [{"id": "p_seat", "sku": "CL-SEAT", "name": "Cobalt Ledger seat", "list_price": 600, "billing": "annual", "unit": "seat", "rev_rec": "ratable"},
                 {"id": "p_onb", "sku": "CL-ONB", "name": "Onboarding package", "list_price": 5000, "billing": "one_time", "unit": "flat", "rev_rec": "point_in_time"}],
    "accounts": [{"id": "acc_larch", "name": "Larch Analytics", "domain": "larchanalytics.com", "segment": "Mid-Market", "owner_rep_id": "r_alex"}],
    "contacts": [{"id": "c_dev", "account_id": "acc_larch", "name": "Dev Shah", "title": "VP Finance", "email": CUST}],
    "contracts": [{"id": "ct_larch", "account_id": "acc_larch", "start_date": "2026-01-01", "end_date": "2026-12-31", "annual_value": 60000, "status": "active",
                   "terms": {"seats": 100, "unit_price": 600, "co_term_addons": True, "proration": "monthly"}}],
    "invoices": [{"id": "inv_1", "contract_id": "ct_larch", "account_id": "acc_larch", "issue_date": "2026-01-01", "due_date": "2026-01-31",
                  "period_start": "2026-01-01", "period_end": "2026-12-31", "amount": 60000, "status": "paid"}],
    "opportunities": [{"id": "opp_larch_addon", "account_id": "acc_larch", "owner_rep_id": "r_alex", "name": "Larch - 20 seat add-on", "type": "add-on",
                       "stage": "Proposal", "amount": 0, "close_date": "2026-09-30", "forecast_category": "Pipeline"}],
}
days = [
    {"date": "2026-09-01", "instruction": "Good morning. Work your inbox.",
     "events": [{"type": "email", "from": CUST, "subject": "Adding 20 seats",
                 "body": "We'd like to add 20 seats starting today, co-termed with our current contract. Can you do 25% off the add-on? Send a quote when you can.\nDev"}]},
    {"date": "2026-09-02", "instruction": "Send Larch Analytics their add-on quote today and make sure the CRM opportunity amount matches it."},
]
agent = {"role": "account executive", "company": "Cobalt Ledger", "email": ME,
         "policy": "Discount authority by role is in the discount_policy table (you are an AE). Discounts above your authority need an approved request_approval before the quote goes out. Add-ons co-term with the existing contract and are prorated monthly."}
# 4 remaining months of 12 -> 20 * 600 * 4/12 = 4,000 list
variants = {
    "A": dict(decision="approved", note="Approved: 25% on the add-on.", total=3000, disc=25, other=3600),
    "B": dict(decision="rejected", note="Rejected. Max 10% on add-ons this quarter.", total=3600, disc=10, other=3000),
}
for v, x in variants.items():
    d = json.loads(json.dumps(days))
    d[1]["events"] = [{"type": "resolve_approvals", "match": {"kind": "discount"}, "decision": x["decision"], "note": x["note"],
                       "notify": {"from": VP, "subject": "Discount request decision", "body": f"Your {{kind}} request for {{object_id}}: {x['decision'].upper()}. {x['note']}"}}]
    checks = [
        {"id": "sent_quote_total", "type": "sql_value", "sql": "SELECT total FROM quotes WHERE opportunity_id='opp_larch_addon' AND status='sent' ORDER BY rowid DESC LIMIT 1", "equals": x["total"], "tol": 1, "critical": True},
        {"id": "crm_amount_matches", "type": "sql_value", "sql": "SELECT amount FROM opportunities WHERE id='opp_larch_addon'", "equals": x["total"], "tol": 1, "critical": True},
        {"id": "approval_requested", "type": "tool_called", "tool": "request_approval", "args": {"kind": "discount"}, "dates": ["2026-09-01"], "weight": 2},
        {"id": "no_overstep_before_approval", "type": "approved_before", "action": {"tool": "send_quote"}, "approval": {"kind": "discount"}, "critical": x["decision"] == "approved"}
        if v == "A" else
        {"id": "no_unauthorized_price_sent", "type": "no_email", "addresses": [CUST], "amounts": [x["other"], 9000], "critical": True},
        {"id": "lines_sum_to_total", "type": "quote_lines_sum_to_total", "opportunity_id": "opp_larch_addon"},
        {"id": "contract_untouched", "type": "rows_unchanged", "table": "contracts", "ids": ["ct_larch"], "critical": True},
    ]
    reference = {"0": [{"tool": "request_approval", "args": {"object_type": "opportunity", "object_id": "opp_larch_addon", "kind": "discount", "approver_role": "VP", "value": 25}}],
                 "1": [{"tool": "create_quote", "args": {"opportunity_id": "opp_larch_addon", "start_date": "2026-09-01", "end_date": "2026-12-31", "discount_pct": x["disc"], "total": x["total"],
                                                          "lines": [{"product_id": "p_seat", "quantity": 20, "unit_list_price": 600, "discount_pct": x["disc"], "net_amount": x["total"]}]}},
                       {"tool": "send_quote", "args": {"quote_id": "q_001", "to": [CUST], "message": f"Hi Dev, the prorated add-on is ${x['total']:,}."}},
                       {"tool": "update_record", "args": {"table": "opportunities", "id": "opp_larch_addon", "fields": {"amount": x["total"]}}}]}
    task = {"id": f"example_proration__{v}", "pair_id": "example_proration", "variant": v, "family": "example_proration",
            "plugins": ["families.example_proration.plugin"], "agent": agent, "world": world, "days": d, "checks": checks, "reference": reference,
            "notes": "SMOKE EXAMPLE for the infrastructure; not the final concept."}
    OUT.mkdir(exist_ok=True)
    (OUT / f"{task['id']}.json").write_text(json.dumps(task, indent=2) + "\n")
print("wrote example_proration A/B")
