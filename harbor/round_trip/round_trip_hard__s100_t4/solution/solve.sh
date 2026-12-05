#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV55391",
   "non_revenue_amount": 71625.0
  },
  {
   "invoice_id": "INV45082",
   "non_revenue_amount": 71625.0
  },
  {
   "invoice_id": "INV73235",
   "non_revenue_amount": 71625.0
  },
  {
   "invoice_id": "INV64904",
   "non_revenue_amount": 71625.0
  },
  {
   "invoice_id": "INV76621",
   "non_revenue_amount": 146635.85
  }
 ],
 "adjusted_revenue": 5483895.56
}
JSON
