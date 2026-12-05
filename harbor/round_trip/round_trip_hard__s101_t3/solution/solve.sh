#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV73362",
   "non_revenue_amount": 539288.27
  },
  {
   "invoice_id": "INV19101",
   "non_revenue_amount": 91260.22
  }
 ],
 "adjusted_revenue": 4601450.79
}
JSON
