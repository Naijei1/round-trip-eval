#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV49863",
   "non_revenue_amount": 67125.0
  },
  {
   "invoice_id": "INV46387",
   "non_revenue_amount": 67125.0
  },
  {
   "invoice_id": "INV67399",
   "non_revenue_amount": 67125.0
  },
  {
   "invoice_id": "INV38007",
   "non_revenue_amount": 67125.0
  }
 ],
 "adjusted_revenue": 2715061.12
}
JSON
