#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV35406",
   "non_revenue_amount": 100205.23
  }
 ],
 "adjusted_revenue": 1879561.65
}
JSON
