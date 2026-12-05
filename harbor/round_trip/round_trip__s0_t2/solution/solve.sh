#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV97529",
   "non_revenue_amount": 268100.0
  },
  {
   "invoice_id": "INV84098",
   "non_revenue_amount": 122717.62
  }
 ],
 "adjusted_revenue": 1437110.79
}
JSON
