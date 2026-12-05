#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV22292",
   "non_revenue_amount": 103273.13
  }
 ],
 "adjusted_revenue": 3273435.76
}
JSON
