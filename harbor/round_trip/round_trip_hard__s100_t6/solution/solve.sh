#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV10065",
   "non_revenue_amount": 76244.3
  },
  {
   "invoice_id": "INV89535",
   "non_revenue_amount": 152990.8
  }
 ],
 "adjusted_revenue": 3377878.74
}
JSON
