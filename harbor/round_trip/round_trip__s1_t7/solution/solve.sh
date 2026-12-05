#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV65637",
   "non_revenue_amount": 234415.31
  },
  {
   "invoice_id": "INV25294",
   "non_revenue_amount": 93600.0
  },
  {
   "invoice_id": "INV90184",
   "non_revenue_amount": 93600.0
  },
  {
   "invoice_id": "INV90268",
   "non_revenue_amount": 93600.0
  },
  {
   "invoice_id": "INV50707",
   "non_revenue_amount": 93600.0
  }
 ],
 "adjusted_revenue": 2197675.61
}
JSON
