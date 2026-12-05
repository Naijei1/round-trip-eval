#!/bin/bash
# Oracle: writes the ground-truth labels as the agent's audit.
set -euo pipefail
mkdir -p /app/output
cat > /app/output/audit.json <<'JSON'
{
 "flags": [
  {
   "invoice_id": "INV99600",
   "non_revenue_amount": 469737.95
  }
 ],
 "adjusted_revenue": 3191663.35
}
JSON
