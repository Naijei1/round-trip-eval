#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV32417",
   "non_revenue_amount": 353500.0
  },
  {
   "invoice_id": "INV55867",
   "non_revenue_amount": 154331.39
  },
  {
   "invoice_id": "INV59989",
   "non_revenue_amount": 339300.77
  }
 ],
 "adjusted_revenue": 4976277.27
}
JSON
