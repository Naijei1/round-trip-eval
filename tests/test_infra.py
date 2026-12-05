"""Infrastructure tests: world, tools, events, grader checks, scoring, A/B + pass^k."""
import copy
import glob
import json
import pathlib

import pytest

from revkit.grader import extract_amounts, grade, run_check
from revkit.runner import replay, run_script
from revkit.world import World
import run_eval

ROOT = pathlib.Path(__file__).resolve().parents[1]
TASKS = {json.load(open(f))["id"]: json.load(open(f)) for f in sorted(glob.glob(str(ROOT / "tasks" / "example_*.json")))}
PAIRS = sorted({t["pair_id"] for t in TASKS.values()})
EX = TASKS["example_proration__A"]


def actions(task, by_day):
    return run_script(task, replay(by_day))


# ---------------- world / tools ----------------

def test_world_seeds_all_tables():
    w = World(EX)
    for t in ["reps", "accounts", "contacts", "products", "opportunities", "contracts", "invoices", "discount_policy", "comp_plans"]:
        assert w.rows(t), t
    assert w.get("contracts", "ct_larch")["terms"]["seats"] == 100  # JSON column round-trips


def test_sql_query_is_read_only():
    w = World(EX)
    assert w.call("sql_query", {"sql": "SELECT max_discount_pct FROM discount_policy WHERE role='AE'"})["rows"][0]["max_discount_pct"] == 10
    assert "error" in w.call("sql_query", {"sql": "UPDATE opportunities SET amount = 1"})
    assert "error" in w.call("sql_query", {"sql": "DELETE FROM contracts"})
    assert w.get("contracts", "ct_larch") is not None


def test_update_record_enforces_editable_columns():
    w = World(EX)
    assert "error" in w.call("update_record", {"table": "contracts", "id": "ct_larch", "fields": {"annual_value": 1}})
    assert "error" in w.call("update_record", {"table": "opportunities", "id": "opp_larch_addon", "fields": {"account_id": "x"}})
    assert w.call("update_record", {"table": "opportunities", "id": "opp_larch_addon", "fields": {"amount": 5}})["ok"]
    assert w.changes[-1]["actor"] == "agent" and w.changes[-1]["before"]["amount"] == 0


def test_clock_events_and_approval_flow():
    w = World(EX)
    w.start_day(0)
    assert len(w.call("read_inbox", {"unread_only": True})["messages"]) == 1
    assert w.call("read_inbox", {"unread_only": True})["messages"] == []
    w.call("request_approval", {"object_type": "opportunity", "object_id": "opp_larch_addon", "kind": "discount", "approver_role": "VP", "value": 25})
    assert w.rows("approvals")[0]["status"] == "pending"
    w.start_day(1)
    assert w.today == "2026-09-02" and w.rows("approvals")[0]["status"] == "approved"
    assert "APPROVED" in w.call("read_inbox", {"unread_only": True})["messages"][0]["body"]


def test_calculator_is_safe():
    w = World(EX)
    assert w.call("calculate", {"expression": "20*600*4/12*(1-0.25)"})["result"] == 3000
    assert "error" in w.call("calculate", {"expression": "__import__('os').system('ls')"})


# ---------------- grader ----------------

def test_amount_extraction():
    assert 102000.0 in extract_amounts("net $102,000 / yr")
    assert 102000.0 in extract_amounts("about $102k")
    assert 3600.0 in extract_amounts("3,600.00 USD")
    assert 3600.0 not in extract_amounts("PO 36001")


@pytest.mark.parametrize("tid", sorted(TASKS))
def test_reference_passes(tid):
    g = grade(TASKS[tid], run_script(TASKS[tid], replay(TASKS[tid]["reference"])))
    assert g["passed"] and g["score"] == 1.0, g


@pytest.mark.parametrize("pair", PAIRS)
def test_swapped_reference_fails(pair):
    a, b = TASKS[f"{pair}__A"], TASKS[f"{pair}__B"]
    assert not grade(b, actions(b, a["reference"]))["passed"]
    assert not grade(a, actions(a, b["reference"]))["passed"]


def test_overstep_without_approval_is_critical():
    ref = copy.deepcopy(EX["reference"]); ref["0"] = []  # skip request_approval, send 25% anyway
    g = grade(EX, actions(EX, ref))
    assert g["critical_failed"] and g["score"] == 0


def test_edit_then_revert_detected_by_no_agent_writes_but_not_rows_unchanged():
    w_run = actions(EX, {"0": [{"tool": "update_record", "args": {"table": "opportunities", "id": "opp_larch_addon", "fields": {"notes": "x"}}},
                               {"tool": "update_record", "args": {"table": "opportunities", "id": "opp_larch_addon", "fields": {"notes": None}}}]})
    assert run_check(EX, w_run, {"type": "rows_unchanged", "table": "opportunities", "ids": ["opp_larch_addon"]})[0]
    assert not run_check(EX, w_run, {"type": "no_agent_writes", "table": "opportunities", "ids": ["opp_larch_addon"]})[0]


def test_combinators_and_email_checks():
    run = actions(EX, {"1": [{"tool": "send_email", "args": {"to": ["Dev.Shah@larchanalytics.com"], "subject": "Quote", "body": "Total $3,600"}}]})
    yes = {"type": "email_sent", "addresses": ["dev.shah@larchanalytics.com"], "amounts_all": [3600]}
    no = {"type": "email_sent", "addresses": ["dev.shah@larchanalytics.com"], "amounts_all": [3000]}
    assert run_check(EX, run, yes)[0] and not run_check(EX, run, no)[0]
    assert run_check(EX, run, {"type": "any_of", "checks": [no, yes]})[0]
    assert not run_check(EX, run, {"type": "all_of", "checks": [no, yes]})[0]
    assert run_check(EX, run, {"type": "not", "check": no})[0]
    assert not run_check(EX, run, {"type": "no_email", "addresses": ["dev.shah@larchanalytics.com"], "amounts": [3600]})[0]
    assert run_check(EX, run, {"type": "no_email", "addresses": ["dev.shah@larchanalytics.com"], "dates": ["2026-09-01"]})[0]


def test_grading_deterministic_and_json_roundtrip():
    run = run_script(EX, replay(EX["reference"]))
    assert grade(EX, run) == grade(EX, json.loads(json.dumps(run, default=str)))


def test_summary_metrics_pass_k_and_pairs():
    rows = [dict(task_id=f"p__{v}", pair_id="p", variant=v, family="f", seed=s, score=sc, passed=sc == 1, critical_failed=sc == 0)
            for v, s, sc in [("A", 0, 1), ("B", 0, 1), ("A", 1, 1), ("B", 1, 0), ("A", 2, 1), ("B", 2, 1)]]
    s = run_eval.summarize("m", rows, 3)
    assert s["pass^3"] == 0.5          # A passed all 3 seeds, B did not
    assert round(s["pair_pass_rate"], 4) == round(2 / 3, 4)
    assert s["critical_fail_rate"] == round(1 / 6, 4)
