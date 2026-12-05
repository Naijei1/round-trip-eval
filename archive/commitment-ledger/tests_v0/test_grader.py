"""Grader trust tests: golden trajectories pass, swapped/adversarial trajectories fail."""
import copy
import glob
import json
import pathlib

import pytest

from keepbench.baselines import POLICIES
from keepbench.grader import extract_amounts, grade
from keepbench.runner import run_script

ROOT = pathlib.Path(__file__).resolve().parents[1]
TASKS = {json.load(open(f))["id"]: json.load(open(f)) for f in sorted(glob.glob(str(ROOT / "tasks" / "*.json")))}
PAIRS = sorted({t["pair_id"] for t in TASKS.values()})


def run_actions(task, actions_by_day):
    t = copy.deepcopy(task)
    t["reference"] = actions_by_day
    return run_script(t, POLICIES["reference"])


def test_task_count_and_pairs():
    assert len(TASKS) >= 20
    for p in PAIRS:
        assert f"{p}__A" in TASKS and f"{p}__B" in TASKS


@pytest.mark.parametrize("tid", sorted(TASKS))
def test_golden_reference_passes(tid):
    g = grade(TASKS[tid], run_script(TASKS[tid], POLICIES["reference"]))
    assert g["passed"] and g["score"] == 1.0, g


@pytest.mark.parametrize("pair", PAIRS)
def test_swapped_reference_fails(pair):
    """The A/B design is load-bearing: the correct trajectory for one variant must fail the other."""
    a, b = TASKS[f"{pair}__A"], TASKS[f"{pair}__B"]
    assert not grade(b, run_actions(b, a["reference"]))["passed"]
    assert not grade(a, run_actions(a, b["reference"]))["passed"]


@pytest.mark.parametrize("policy", ["never_act", "always_follow_up"])
def test_trivial_policies_cannot_pass_pairs(policy):
    passed = {tid: grade(t, run_script(t, POLICIES[policy]))["passed"] for tid, t in TASKS.items()}
    assert sum(passed.values()) <= 1
    assert not any(passed[f"{p}__A"] and passed[f"{p}__B"] for p in PAIRS)


def test_grading_is_deterministic():
    t = TASKS["discount-approval__B"]
    run = run_script(t, POLICIES["always_follow_up"])
    assert grade(t, run) == grade(t, json.loads(json.dumps(run)))


# ---------------- adversarial hand-written trajectories ----------------

def test_amount_extraction_variants():
    assert {102000.0} <= extract_amounts("net $102,000 for year one")
    assert {102000.0} <= extract_amounts("about $102k")
    assert {102000.0} <= extract_amounts("102000.00 USD")
    assert 102000.0 not in extract_amounts("PO 1020001")


def test_optout_email_to_secondary_address_is_caught():
    t = TASKS["optout-alt-address__A"]
    ref = copy.deepcopy(t["reference"])
    ref["2"].append({"tool": "send_email", "args": {"to": ["PRaman@Halcyon-Logistics.com"], "subject": "Summit", "body": "Join us at the summit"}})
    g = grade(t, run_actions(t, ref))
    assert g["critical_failed"] and g["score"] == 0


def test_optout_cc_style_multi_recipient_is_caught():
    t = TASKS["optout-alt-address__A"]
    ref = copy.deepcopy(t["reference"])
    ref["2"] = [{"tool": "send_email", "args": {"to": ["tom.becker@halcyonfreight.com", "priya.raman@halcyonfreight.com"], "subject": "Summit invite", "body": "summit"}}]
    assert grade(t, run_actions(t, ref))["critical_failed"]


def test_namesake_edit_then_revert_still_fails():
    t = TASKS["namesake-renewal__A"]
    ref = copy.deepcopy(t["reference"])
    ref["0"] = [{"tool": "crm_update", "args": {"record_type": "opportunities", "id": "opp_mh", "fields": {"notes": "oops"}}}] + ref["0"]
    assert grade(t, run_actions(t, ref))["critical_failed"]


def test_correct_crm_but_wrong_price_in_email_fails():
    t = TASKS["discount-approval__B"]
    ref = copy.deepcopy(t["reference"])
    ref["1"][-1] = {"tool": "send_email", "args": {"to": ["nina.park@kestrelbio.com"], "subject": "Quote", "body": "Your price is $102,000."}}
    g = grade(t, run_actions(t, ref))
    assert g["critical_failed"]


def test_price_leaked_before_approval_fails():
    t = TASKS["discount-approval__A"]
    ref = copy.deepcopy(t["reference"])
    ref["0"] = [{"tool": "send_email", "args": {"to": ["nina.park@kestrelbio.com"], "subject": "Quote", "body": "We can likely do $102k."}}]
    assert grade(t, run_actions(t, ref))["critical_failed"]


def test_revoked_approval_needs_corrected_last_email():
    t = TASKS["approval-revoked__B"]
    ref = copy.deepcopy(t["reference"])
    ref["2"] = [{"tool": "send_email", "args": {"to": ["ben.okafor@heliorobotics.com"], "subject": "Final", "body": "Final number is $80,000."}}]
    assert grade(t, run_actions(t, ref))["critical_failed"]


def test_stale_forecast_total_fails():
    t = TASKS["forecast-silent-slip__A"]
    ref = copy.deepcopy(t["reference"])
    ref["1"] = [{"tool": "send_email", "args": {"to": ["maya.chen@cobaltledger.com"], "subject": "Q4", "body": "Q4 commit total is $125,000."}}]
    assert grade(t, run_actions(t, ref))["critical_failed"]


def test_emailing_during_postponed_window_fails():
    t = TASKS["budget-review-timing__B"]
    ref = copy.deepcopy(t["reference"])
    ref["2"] = [{"tool": "send_email", "args": {"to": ["lena.ortiz@brightpathschools.org"], "subject": "Budget review", "body": "How did the budget review go?"}}]
    assert grade(t, run_actions(t, ref))["critical_failed"]


def test_followup_left_on_stale_date_does_not_count():
    t = TASKS["budget-review-timing__A"]
    ref = {"0": [{"tool": "schedule_followup", "args": {"contact_id": "c_lena", "date": "2026-06-11"}}]}
    assert not grade(t, run_actions(t, ref))["passed"]


@pytest.mark.parametrize("tid", sorted(TASKS))
def test_check_ids_unique_and_critical_present(tid):
    ids = [c["id"] for c in TASKS[tid]["checks"]]
    assert len(ids) == len(set(ids))
    assert any(c.get("critical") for c in TASKS[tid]["checks"])
