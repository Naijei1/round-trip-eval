"""results/round_trip/*/summary.json -> results/round_trip_chart.png (fake $ caught vs real $ wrongly flagged, plus pass rate)."""
import glob, json, pathlib
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
TIER = sys.argv[1] if len(sys.argv) > 1 else "round_trip"   # round_trip | round_trip_hard
rows = [json.load(open(f))["summary"] for f in sorted(glob.glob(str(ROOT / f"results/{TIER}/*/summary.json"))) if "/_" not in f and "oracle" not in f]
fig, (ax, bx) = plt.subplots(1, 2, figsize=(13, 5.5), gridspec_kw={"width_ratios": [1.5, 1]})
ax.fill_between([0, 5], 90, 101, color="green", alpha=0.12, label="pass zone (>=90% caught, <=5% wrongly flagged)")
top = 0
for s in sorted(rows, key=lambda r: r["real_usd_wrongly_flagged"]):
    base = s["name"].startswith("baseline_")
    x, y = s["real_usd_wrongly_flagged"] * 100, s["fake_usd_caught"] * 100
    ax.scatter(x, y, s=80, marker="s" if base else "o", color="gray" if base else "tab:blue", zorder=3)
    name = s["name"].replace("baseline_", "baseline: ")
    if y > 90 and x < 10:
        ax.annotate(name, (x, y), textcoords="offset points", xytext=(40, -18 - 14 * top), fontsize=8, arrowprops=dict(arrowstyle="-", lw=0.5)); top += 1
    else:
        ax.annotate(name, (x, y), textcoords="offset points", xytext=(6, 4), fontsize=8)
ax.set_xlabel("Real revenue wrongly flagged (% of real $)"); ax.set_ylabel("Fake round-trip revenue caught (% of fake $)")
ax.set_ylim(-3, 103); ax.set_xlim(-2, max(85, max(r["real_usd_wrongly_flagged"] * 100 for r in rows) + 25)); ax.grid(alpha=0.3); ax.legend(loc="lower right", fontsize=8)
ax.set_title(("HARD tier - " if "hard" in TIER else "Standard tier - ") + "catch circular revenue, don't flag real trade")
order = sorted(rows, key=lambda r: r["pass_rate"])
bx.barh([r["name"].replace("baseline_", "baseline: ") for r in order], [r["pass_rate"] * 100 for r in order],
        color=["gray" if r["name"].startswith("baseline_") else "tab:blue" for r in order])
for i, r in enumerate(order): bx.text(r["pass_rate"] * 100 + 1, i, f"{r['pass_rate']:.0%} (n={r['n']})", va="center", fontsize=8)
bx.set_xlim(0, 115); bx.set_xlabel("Task pass rate (%)"); bx.set_title(f"Pass rate ({max(r['n'] for r in rows)} tasks, 2 seeds)")
fig.tight_layout(); fig.savefig(ROOT / f"results/{TIER}_chart.png", dpi=150); print("saved")
