#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV79380",
   "non_revenue_amount": 284400.0
  }
 ],
 "adjusted_revenue": 1964748.54
}
JSON
