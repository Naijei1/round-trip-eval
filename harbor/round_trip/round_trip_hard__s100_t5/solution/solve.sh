#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV20705",
   "non_revenue_amount": 357200.0
  },
  {
   "invoice_id": "INV32522",
   "non_revenue_amount": 146557.38
  },
  {
   "invoice_id": "INV74075",
   "non_revenue_amount": 455295.01
  }
 ],
 "adjusted_revenue": 7822530.39
}
JSON
