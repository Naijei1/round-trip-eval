#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV24232",
   "non_revenue_amount": 65825.0
  },
  {
   "invoice_id": "INV24694",
   "non_revenue_amount": 65825.0
  },
  {
   "invoice_id": "INV96222",
   "non_revenue_amount": 65825.0
  },
  {
   "invoice_id": "INV25525",
   "non_revenue_amount": 65825.0
  }
 ],
 "adjusted_revenue": 2638185.6
}
JSON
