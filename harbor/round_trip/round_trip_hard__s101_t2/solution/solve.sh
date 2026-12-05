#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV24603",
   "non_revenue_amount": 484479.23
  }
 ],
 "adjusted_revenue": 7096218.99
}
JSON
