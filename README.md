# Round Trip (main eval): quickstart

Can an AI auditor remove circular "round-trip" revenue from a company's books without wrongly flagging real reciprocal trade?
150 fictional companies, ~3,000+ invoices over 8 quarters, in SQLite. Write-up: `WRITEUP.md`. Labeling rule and citations: `../research/round-trip-rule.md`.

```bash
cd /workspace/hackathon-eval
.venv/bin/python families/round_trip/build.py 0 1          # worlds/round_trip_seed{0,1}.sqlite + tasks/round_trip__s{seed}_t{1..8}.json
.venv/bin/python run_round_trip.py baselines --seeds 0,1   # flag_none, flag_every_reciprocal, naive_cycle_detector, oracle_labels
.venv/bin/python run_round_trip.py run --backend bedrock --model us.anthropic.claude-opus-5-5 --label opus-5-5 --seeds 0,1
.venv/bin/python run_round_trip.py run --backend openai --base-url https://nj277--revkit-qwen3-8b-server.us-east.modal.direct/v1 \
    --api-key-env NONE --model qwen3-8b --label qwen3-8b-modal --seeds 0,1 --workers 4 --max-steps 25
.venv/bin/python run_round_trip.py report                  # results/round_trip/RESULTS.md
.venv/bin/python scripts/round_trip_chart.py               # results/round_trip_chart.png
.venv/bin/python -m pytest -q tests
# HARD tier: rate card hidden (derive FV), 4-6 hop split traces, overlapping counterparties, 3x noise, status history
.venv/bin/python families/round_trip/gen.py --hard 100 101
.venv/bin/python run_round_trip.py baselines --tier hard --seeds 100,101
.venv/bin/python run_round_trip.py run --tier hard --backend bedrock --model us.anthropic.claude-opus-5-5 --label opus-5-5 --seeds 100,101 --workers 12
.venv/bin/python run_round_trip.py report --tier hard && .venv/bin/python scripts/round_trip_chart.py round_trip_hard
# interrupted/partial run: grade whatever traces exist
.venv/bin/python run_round_trip.py collect --tier hard --label haiku-5-5 --seeds 100,101
```

- **Family:** `families/round_trip/gen.py` is the seeded generator, with plant-time ground-truth labels. `plugin.py` has the tools, prompt, code grader and baselines.
- **Agent tools:** `sql` (read-only, single SELECT) and `submit_audit(flags=[{invoice_id, non_revenue_amount}], adjusted_revenue)`.
- **Pass rule:** dollars caught >= 90%, real dollars wrongly flagged <= 5%, and adjusted-revenue error <= 5%.
- **Outputs:** traces in `results/round_trip/<model>/traces/`.

---

# revkit: harness for revenue-agent evals (infrastructure only)

Status (Dec 5, 2026): **reusable infrastructure. The eval concept is still open.** The one task pair in `tasks/` (`example_proration`) is a smoke test for the plumbing, not the submission. An earlier concept ("commitment ledger": opt-outs, namesakes, approve/decline) was dropped as too close to Rox's examples. It's kept under `archive/commitment-ledger/` (20 tasks + results from 8 models) for reference only.

## What's here

| Piece | File(s) | What it does |
|---|---|---|
| SQLite revenue world | `revkit/schema.py`, `revkit/world.py` | In-memory SQLite: reps, accounts, contacts, products, opportunities, quotes + quote_lines, contracts, invoices, approvals, discount_policy (authority by role), comp_plans, commissions, emails (inbox and outbox). Simulated clock (one session = one business day). Every agent write and system patch goes into a row-level audit log (`changes`), and every tool call or event goes into the ordered action `log`. The env never enforces policy. It only records. |
| Tools | `revkit/base.py` | `describe_schema`, `sql_query` (read-only, enforced with a SQLite authorizer), `update_record` (per-table column allow-list), `create_quote` (the agent supplies all the math), `send_quote`, `request_approval`, `read_inbox`, `send_email`, `calculate` (safe arithmetic), `end_day`. Tasks can restrict the set with `"tools": [...]`. |
| Events | `revkit/base.py` | `email` (inbound), `db_update` / `db_insert` (silent teammate or system changes), `resolve_approvals` (the approver decides pending requests matching a filter and optionally emails the decision). |
| Agent loop | `revkit/runner.py` | One conversation across a multi-day episode. Each day: advance the clock, apply events, send the instruction, then loop over tool calls until `end_day` (30 steps per day max). `run_script` + `replay` run golden, adversarial, or baseline trajectories through the same env. |
| Model backends | `revkit/models.py` | `--backend openai`: any OpenAI-compatible `/chat/completions` endpoint with tools (vLLM on Modal, Vercel AI Gateway, OpenRouter, Bedrock's OpenAI endpoint). `--backend bedrock`: AWS Bedrock Converse with ambient AWS creds. Cleans up leaked template tokens in tool names (seen with gpt-oss). |
| Grader scaffold | `revkit/grader.py` | Deterministic, no LLM. Built-in checks: `sql_value`, `sql_count` (SQL over the final DB), `rows_unchanged` (vs. an agent-free replay of the events), `no_agent_writes` (catches edit-then-revert), `email_sent` / `no_email` (recipients incl. cc, date windows, text, **amount extraction** that treats $102,000, 102k, and 102,000.00 as the same number), `tool_called` / `tool_not_called`, `approved_before` (an action only after an approval), plus `any_of` / `all_of` / `not`. `critical: true` zeroes the run. Score = weighted share of checks passed. |
| Plugins | `revkit/registry.py` | `@tool`, `@check`, `@event`, `@policy` decorators. A task lists `"plugins": ["families.<name>.plugin"]` to load its family's extra tools, checks, and baselines. |
| CLI and metrics | `run_eval.py` | `run`, `baseline`, `regrade` (re-score saved runs after a check changes, no model calls), `report` (writes `results/RESULTS.md`). Metrics: mean score, pass rate, **pass^k** (task passes on all k seeds), **pair pass rate** (A and B both pass on the same seed), critical-fail rate, per-family and per-task. |
| Modal vLLM server | `modal/serve_vllm.py` | OpenAI-compatible vLLM with `--enable-auto-tool-choice --tool-call-parser hermes` for Qwen3-8B / Qwen2.5-7B (L40S) or Qwen3-32B-FP8 (H100). **Currently blocked: Modal refuses every GPU type until a payment method is added to the nj277 workspace.** |
| Utilities | `scripts/check_endpoint.py`, `scripts/bedrock_openai_token.py`, `scripts/inspect_run.py` | Check that an endpoint returns a tool call, mint a short-lived Bedrock key for the OpenAI-compatible endpoint, and pretty-print runs. |
| Tests | `tests/test_infra.py` | 14 tests: world seeding, read-only SQL, editable columns, clock/event/approval flow, safe calculator, amount parsing, reference passes, **swapped A/B references fail**, overstepping without approval is critical, edit-then-revert detection, combinators, deterministic grading, pass^k and pair math. |

## Task spec (JSON, one file per variant)

```jsonc
{
  "id": "family__A", "pair_id": "family", "variant": "A", "family": "family",
  "plugins": ["families.family.plugin"],          // optional
  "agent": {"role": "...", "company": "...", "email": "...", "policy": "text added to system prompt"},
  "tools": ["sql_query", "..."],                  // optional allow-list
  "world": {"accounts": [...], "contracts": [...], "discount_policy": [...], ...},
  "days": [{"date": "2026-09-01", "instruction": "...", "events": [{"type": "email", ...}]}, ...],
  "checks": [{"id": "...", "type": "sql_value", "sql": "...", "equals": 3000, "critical": true}, ...],
  "reference": {"0": [{"tool": "...", "args": {...}}], "1": [...]}   // golden trajectory, must score 1.0
}
```
To add a family, create `families/<name>/build.py` (writes `tasks/<name>__A.json` and `__B.json`) and optionally a `plugin.py`. See `families/example_proration/`.

## Commands

```bash
cd /workspace/hackathon-eval
python3 -m venv --system-site-packages .venv && .venv/bin/pip install -r requirements.txt   # once
.venv/bin/python -m pytest -q tests
python3 families/example_proration/build.py                   # regenerate example tasks
.venv/bin/python run_eval.py baseline --policy reference      # also never_act, or a family policy
# Bedrock (uses the box's AWS creds, account 402275401617):
.venv/bin/python run_eval.py run --backend bedrock --model moonshotai.kimi-k2.5 --seeds 3
# Any OpenAI-compatible endpoint (Modal vLLM, Vercel AI Gateway, ...):
.venv/bin/python run_eval.py run --backend openai --base-url https://<host>/v1 --api-key-env MY_KEY --model <served-name> --seeds 3
# Bedrock through its OpenAI-compatible endpoint:
export BEDROCK_TOKEN=$(.venv/bin/python scripts/bedrock_openai_token.py)
.venv/bin/python run_eval.py run --backend openai --base-url https://bedrock-runtime.us-east-1.amazonaws.com/openai/v1 --api-key-env BEDROCK_TOKEN --model openai.gpt-oss-20b-1:0
.venv/bin/python run_eval.py report
# Modal (once a payment method is on the workspace):
MODEL_KEY=qwen3-8b env -u MODAL_TOKEN_ID -u MODAL_TOKEN_SECRET ~/.local/bin/modal deploy modal/serve_vllm.py
.venv/bin/python scripts/check_endpoint.py --base-url https://<printed-url>/v1 --model qwen3-8b
```

Bedrock models confirmed to do tool calling via Converse (Dec 5): gpt-oss-20b/120b, qwen3-32b, qwen3-next-80b, ministral-3-8b, mistral-large-3, nova-lite/pro, kimi-k2.5, deepseek-v3.2 (slow), glm-4.7, nemotron-super-3. Not working: gemma-3-27b (no tool calls), llama3-70b (2k max tokens).

## Rerun on Valkyrie / Harbor format

`harbor/round_trip/` holds all 28 Round Trip tasks (16 standard, 12 hard) as Harbor task folders for Vals AI Valkyrie (`harbor run` works too). Each task has an `instruction.md`, an environment (a Dockerfile, the task's SQLite ledger at `/app/data/world.db`, and a read-only `rt-sql` query helper), `tests/` that run the same deterministic dollar-level grader on `/app/output/audit.json`, and a `solution/` that writes the oracle labels. The grader's labels live only in `tests/`, which the agent never sees. The dataset also carries `metric.py` (pass rate and mean recall, false-flag rate and adjusted-revenue error) and `score_types.json`.

```bash
# regenerate (uses the valkyrie SDK that the `valk` CLI installs)
/home/box/.local/share/uv/tools/valkyrie-cli/bin/python scripts/export_harbor.py
valk dataset check harbor/round_trip          # passes with only the "no sample" warnings
# after `valk login` and `valk org use disciples-evals`:
valk dataset push <benchmark>/round-trip harbor/round_trip --tag v1
valk run start --agent oracle --benchmark <benchmark> --dataset <benchmark>/round-trip   # oracle should score 100%
```
