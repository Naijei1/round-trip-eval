#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV34072",
   "non_revenue_amount": 286400.0
  },
  {
   "invoice_id": "INV94635",
   "non_revenue_amount": 479341.26
  },
  {
   "invoice_id": "INV14165",
   "non_revenue_amount": 157517.3
  }
 ],
 "adjusted_revenue": 2117202.25
}
JSON
