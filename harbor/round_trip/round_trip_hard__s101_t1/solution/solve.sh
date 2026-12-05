#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV53864",
   "non_revenue_amount": 118157.71
  }
 ],
 "adjusted_revenue": 4241261.25
}
JSON
