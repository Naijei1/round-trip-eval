#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV11045",
   "non_revenue_amount": 322300.0
  },
  {
   "invoice_id": "INV24515",
   "non_revenue_amount": 220272.56
  },
  {
   "invoice_id": "INV21075",
   "non_revenue_amount": 140293.11
  }
 ],
 "adjusted_revenue": 3490781.33
}
JSON
