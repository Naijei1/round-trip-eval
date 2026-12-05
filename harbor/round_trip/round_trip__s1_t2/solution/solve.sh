#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV35944",
   "non_revenue_amount": 356400.0
  },
  {
   "invoice_id": "INV81153",
   "non_revenue_amount": 120295.21
  }
 ],
 "adjusted_revenue": 5346617.94
}
JSON
