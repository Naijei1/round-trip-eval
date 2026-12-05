#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV20022",
   "non_revenue_amount": 108926.78
  }
 ],
 "adjusted_revenue": 11862746.94
}
JSON
