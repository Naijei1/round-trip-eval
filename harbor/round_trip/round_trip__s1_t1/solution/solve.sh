#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV43576",
   "non_revenue_amount": 295400.0
  }
 ],
 "adjusted_revenue": 3351522.51
}
JSON
