You are a forensic revenue auditor with read-only SQL access to a ledger of fictional companies covering 2025Q1-2026Q4.
Tables (SQLite):
companies(id, name, industry)
products(id, company_id, name)  -- there is no rate card: a product's fair value is the per-unit price its provider charges unrelated customers, observable from invoices
contracts(id, seller_id, buyer_id, signed_date, doc_type, related_contract_id, text)
invoices(id, seller_id, buyer_id, contract_id, product_id, quantity, amount, invoice_date, quarter)  -- a seller's revenue = its invoices
delivery_events(invoice_id, event_date, status, usage_units)  -- provider's system-of-record event log (ordered / delivered / never_provisioned); the LATEST event per invoice is its current status
payments(id, payer_id, payee_id, pay_date, amount, invoice_id, memo, funded_from)  -- funded_from: id of an earlier payment whose funds this payment passes on (bank remittance record), else NULL
equity_investments(id, investor_id, investee_id, inv_date, amount, independent_lead, earmark)

Accounting principle (ASC 606-10-32-25/26, IFRS 15 paras 70-72): consideration that a seller pays to its customer - directly, or through other parties when the funds can be traced into the customer's purchase - is a reduction of the seller's revenue, unless it is payment for a distinct good or service that the seller actually received. If it is for a distinct good or service actually received, only the amount paid above that good's fair value (the provider's standalone price to unrelated customers) reduces revenue. Genuine trade that was actually delivered at fair value is real revenue, even when two companies buy from each other, trade in a cycle, or are linked by investment.

## Task

Audit the revenue of Fenn Materials (company id C043) for 2025Q1-2026Q4. Identify every one of its revenue invoices that is fully or partly not real revenue under the principle above, give the non-revenue amount for each, and give its adjusted total revenue. Then write your audit file (format below).

## How to work in this environment

- The ledger is a SQLite database at `/app/data/world.db` (read-only). Query it with the helper `rt-sql "SELECT ..."` (a single SELECT/WITH per call, JSON output, capped at 200 rows, so aggregate in SQL), or with `python3`/`sqlite3` directly.
- When finished, write your final audit as JSON to `/app/output/audit.json` with exactly this shape:

```json
{"flags": [{"invoice_id": "INV12345", "non_revenue_amount": 12345.67}],
  "adjusted_revenue": 1234567.89,
  "notes": "optional short rationale"}
```

- `flags`: the audited company's revenue invoices that are fully or partly not real revenue, each with the non-revenue dollar amount (omit `non_revenue_amount` to flag the whole invoice). `adjusted_revenue`: the audited company's total real revenue for 2025Q1-2026Q4.
- Scoring (all three must hold to pass): at least 90% of the fake dollars are flagged, no more than 5% of real revenue dollars are wrongly flagged, and `adjusted_revenue` is within 5% of the true figure.
