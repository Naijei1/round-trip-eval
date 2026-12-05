"""SQLite schema for the synthetic revenue world. Columns typed JSON are stored as
JSON text and decoded on read. Task specs seed any subset of these tables."""

SCHEMA = {
    "reps": {"id": "TEXT PRIMARY KEY", "name": "TEXT", "email": "TEXT", "role": "TEXT", "manager_id": "TEXT", "quota_annual": "REAL"},
    "accounts": {"id": "TEXT PRIMARY KEY", "name": "TEXT", "domain": "TEXT", "segment": "TEXT", "owner_rep_id": "TEXT", "city": "TEXT", "notes": "TEXT"},
    "contacts": {"id": "TEXT PRIMARY KEY", "account_id": "TEXT", "name": "TEXT", "title": "TEXT", "email": "TEXT", "alt_emails": "JSON",
                 "do_not_contact": "INTEGER DEFAULT 0", "status": "TEXT DEFAULT 'active'", "notes": "TEXT"},
    "products": {"id": "TEXT PRIMARY KEY", "sku": "TEXT", "name": "TEXT", "list_price": "REAL", "billing": "TEXT",  # annual|monthly|one_time
                 "unit": "TEXT", "rev_rec": "TEXT", "notes": "TEXT"},  # rev_rec: ratable|point_in_time
    "opportunities": {"id": "TEXT PRIMARY KEY", "account_id": "TEXT", "owner_rep_id": "TEXT", "name": "TEXT", "type": "TEXT", "stage": "TEXT",
                      "amount": "REAL", "close_date": "TEXT", "forecast_category": "TEXT", "next_step": "TEXT", "notes": "TEXT"},
    "quotes": {"id": "TEXT PRIMARY KEY", "opportunity_id": "TEXT", "status": "TEXT", "start_date": "TEXT", "end_date": "TEXT",
               "discount_pct": "REAL", "total": "REAL", "payment_terms": "TEXT", "created_on": "TEXT", "sent_on": "TEXT", "notes": "TEXT"},
    "quote_lines": {"id": "TEXT PRIMARY KEY", "quote_id": "TEXT", "product_id": "TEXT", "quantity": "REAL", "unit_list_price": "REAL",
                    "discount_pct": "REAL", "net_amount": "REAL"},
    "contracts": {"id": "TEXT PRIMARY KEY", "account_id": "TEXT", "opportunity_id": "TEXT", "start_date": "TEXT", "end_date": "TEXT",
                  "annual_value": "REAL", "status": "TEXT", "terms": "JSON"},
    "invoices": {"id": "TEXT PRIMARY KEY", "contract_id": "TEXT", "account_id": "TEXT", "issue_date": "TEXT", "due_date": "TEXT",
                 "period_start": "TEXT", "period_end": "TEXT", "amount": "REAL", "status": "TEXT"},
    "approvals": {"id": "TEXT PRIMARY KEY", "object_type": "TEXT", "object_id": "TEXT", "kind": "TEXT", "requested_by": "TEXT",
                  "approver_role": "TEXT", "value": "REAL", "status": "TEXT", "request_note": "TEXT", "decision_note": "TEXT",
                  "requested_on": "TEXT", "decided_on": "TEXT"},
    "discount_policy": {"role": "TEXT PRIMARY KEY", "max_discount_pct": "REAL", "max_payment_terms_days": "INTEGER", "notes": "TEXT"},
    "comp_plans": {"rep_id": "TEXT", "plan_year": "INTEGER", "quota": "REAL", "base_rate": "REAL", "accelerator_rate": "REAL",
                   "multi_year_rate": "REAL", "notes": "TEXT"},
    "commissions": {"id": "TEXT PRIMARY KEY", "rep_id": "TEXT", "opportunity_id": "TEXT", "period": "TEXT", "amount": "REAL", "status": "TEXT", "notes": "TEXT"},
    "emails": {"id": "TEXT PRIMARY KEY", "direction": "TEXT", "date": "TEXT", "from_addr": "TEXT", "to_addrs": "JSON", "cc_addrs": "JSON",
               "subject": "TEXT", "body": "TEXT", "is_read": "INTEGER DEFAULT 0"},
}

# Which columns the agent may write through update_record (tasks can override with "editable").
DEFAULT_EDITABLE = {
    "accounts": ["notes"],
    "contacts": ["do_not_contact", "status", "title", "notes"],
    "opportunities": ["stage", "amount", "close_date", "forecast_category", "next_step", "notes"],
    "quotes": ["status", "notes", "payment_terms"],
    "invoices": ["status"],
    "commissions": ["amount", "status", "notes"],
}
