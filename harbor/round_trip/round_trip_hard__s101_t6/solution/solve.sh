#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV75062",
   "non_revenue_amount": 167201.29
  },
  {
   "invoice_id": "INV34240",
   "non_revenue_amount": 79869.07
  }
 ],
 "adjusted_revenue": 3423235.23
}
JSON
