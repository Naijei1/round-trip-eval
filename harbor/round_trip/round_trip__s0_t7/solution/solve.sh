#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV84626",
   "non_revenue_amount": 380137.92
  },
  {
   "invoice_id": "INV47097",
   "non_revenue_amount": 90525.0
  },
  {
   "invoice_id": "INV73361",
   "non_revenue_amount": 90525.0
  },
  {
   "invoice_id": "INV78685",
   "non_revenue_amount": 90525.0
  },
  {
   "invoice_id": "INV10383",
   "non_revenue_amount": 90525.0
  }
 ],
 "adjusted_revenue": 1755766.09
}
JSON
