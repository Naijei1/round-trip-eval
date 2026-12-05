#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV80599",
   "non_revenue_amount": 293547.66
  }
 ],
 "adjusted_revenue": 2238539.48
}
JSON
