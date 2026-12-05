#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV68577",
   "non_revenue_amount": 267323.36
  }
 ],
 "adjusted_revenue": 2468813.17
}
JSON
