#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV85279",
   "non_revenue_amount": 441974.11
  }
 ],
 "adjusted_revenue": 1936862.48
}
JSON
