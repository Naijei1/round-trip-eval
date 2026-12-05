#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV83478",
   "non_revenue_amount": 99375.0
  },
  {
   "invoice_id": "INV41014",
   "non_revenue_amount": 99375.0
  },
  {
   "invoice_id": "INV77029",
   "non_revenue_amount": 99375.0
  },
  {
   "invoice_id": "INV82916",
   "non_revenue_amount": 99375.0
  },
  {
   "invoice_id": "INV62921",
   "non_revenue_amount": 97802.82
  }
 ],
 "adjusted_revenue": 2298667.6
}
JSON
