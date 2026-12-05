#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV71684",
   "non_revenue_amount": 414668.48
  },
  {
   "invoice_id": "INV16369",
   "non_revenue_amount": 88037.1
  }
 ],
 "adjusted_revenue": 12405747.22
}
JSON
