import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from families.round_trip.gen import build
from families.round_trip.plugin import BASELINES, connect, grade, run_sql


def _tasks(tmp_path):
    return build(seed=7, out_dir=tmp_path)


def test_deterministic(tmp_path):
    a = build(seed=7, out_dir=tmp_path); b = build(seed=7, out_dir=tmp_path)
    assert [t["labels"] for t in a] == [t["labels"] for t in b]


def test_scale_and_labels(tmp_path, monkeypatch):
    ts = _tasks(tmp_path)
    assert len(ts) == 8
    for t in ts:
        assert t["fake_revenue"] > 0 and all(i in t["invoice_amounts"] for i in t["labels"])
        assert all(0 < v <= t["invoice_amounts"][i] + 0.01 for i, v in t["labels"].items())




def test_grader_oracle_and_baselines():
    files = sorted((ROOT / "tasks").glob("round_trip__s0_t*.json"))
    if not files:
        import pytest; pytest.skip("build tasks first")
    for f in files:
        t = json.load(open(f)); con = connect(t)
        assert grade(t, BASELINES["oracle_labels"](t, con))["passed"]
        for b in ("flag_none", "flag_every_reciprocal", "naive_cycle_detector"):
            assert not grade(t, BASELINES[b](t, con))["passed"], (b, t["id"])


def test_grader_partial_and_garbage():
    f = sorted((ROOT / "tasks").glob("round_trip__s0_t*.json"))[0]
    t = json.load(open(f))
    assert grade(t, None)["passed"] is False
    g = grade(t, {"flags": [{"invoice_id": "NOPE"}, "junk"], "adjusted_revenue": "x"})
    assert g["recall_usd"] == 0 and g["adj_error"] == 1.0


def test_sql_readonly():
    f = sorted((ROOT / "tasks").glob("round_trip__s0_t*.json"))[0]
    con = connect(json.load(open(f)))
    assert "error" in run_sql(con, "DELETE FROM invoices")
    assert "error" in run_sql(con, "SELECT 1; DROP TABLE invoices")
    assert run_sql(con, "SELECT COUNT(*) FROM invoices")["rows"][0][0] > 2000
