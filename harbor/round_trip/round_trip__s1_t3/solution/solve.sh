#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV55574",
   "non_revenue_amount": 370739.74
  }
 ],
 "adjusted_revenue": 2072580.14
}
JSON
