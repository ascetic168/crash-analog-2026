# -*- coding: utf-8 -*-
"""Second follow-up scenario posterior for the 2026-12-16 update report.

Same Dirichlet-over-partition method as the 11/8 original and the 11/21
follow-up, re-conditioned on data through 2026-12-15:

  - Partition stays three-way over E2 (-15~-25%) / E3 (-25~-40%) / E4 (<=-40%).
    E1 remains dead (-15% crossed 2026-11-19); the 12/03 rally top (-11.6%)
    does not resurrect it — terminal depth is measured over 24 months.
  - f1 empirical: NDX touch--20% cohort (n=8 historical, unchanged from the
    11/21 run — history does not move). The live episode still has NOT
    closed below -20% (max close-basis drawdown -19.84% on 11/20), so the
    conditioning set is the same as 11/21's, by construction.
  - f2 high-CAPE subset of that cohort (n=4), unchanged.
  - f3 GSY-implied, kept at the 11/21 baseline (.15,.35,.50): the December
    evidence cuts both ways — sector crash deepened (NVDA broke its pre-
    rally low and crossed -50%; AI-infra basket re-approaching -40%) and
    two new transmission channels turned on (Fed HIKED 12/09, Oracle/AI
    credit spreads near the 400bp trigger), but the index level held above
    its 11/20 lows and hyperscalers stayed contained (-11%). A premise
    strengthening is not a conditional-distribution shift; the credit-tilt
    variant below shows what would move it.
  - Timing: per-asset cohorts, anchored on each asset's actual position —
    NDX/TAIEX: 11/20 low unbroken (16-17 trading days) -> "already in"
    branch; NVDA: crossed -50% on 12/15 -> the -50% touch cohort's
    touch->trough distribution; plus LPPL rolling clusters through 12/15.

Outputs -> ../output_update2/scenario_posterior_update2.json
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import beta as Beta

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "output_update2"

BOUNDS = ["E2", "E3", "E4"]  # E1 dead since 2026-11-19

cond = json.loads((OUT / "analogs_conditional.json").read_text(encoding="utf-8"))["conditional"]
live = json.loads((OUT / "live_snapshot.json").read_text(encoding="utf-8"))["live"]

LIVE_PEAK = "2026-10-06"


def freq_from_detail(detail, bounds=BOUNDS):
    rows = [r for r in detail if r["peak"] != LIVE_PEAK]
    n = len(rows)
    v = {k: 0.0 for k in bounds}
    for r in rows:
        dd = r["eventual_max_dd"]
        if dd > -25:
            v["E2"] += 1
        elif dd > -40:
            v["E3"] += 1
        else:
            v["E4"] += 1
    return {k: v[k] / n for k in bounds}, n


# ---------------------------------------------------------------- NDX three-way
f1, n1 = freq_from_detail(cond["NDX"]["20"]["detail"])
hi = [r for r in cond["NDX"]["20"]["detail"]
      if r.get("cape_at_episode_start") and r["cape_at_episode_start"] > 35
      and r["peak"] != LIVE_PEAK]
f2, n2 = freq_from_detail(hi)
f1_15, n1_15 = freq_from_detail(cond["NDX"]["15"]["detail"])   # sensitivity: -15% cohort

# GSY-implied conditional index distribution, given sector crash in progress
f3 = {"E2": 0.15, "E3": 0.35, "E4": 0.50}        # unchanged from 11/21
f3_low = {"E2": 0.25, "E3": 0.40, "E4": 0.35}    # containment variant (11/21 soft)
f3_credit = {"E2": 0.10, "E3": 0.30, "E4": 0.60}  # NEW: December credit+Fed tilt
for v, name in [(f3, "f3"), (f3_low, "f3_low"), (f3_credit, "f3_credit")]:
    assert abs(sum(v.values()) - 1) < 1e-9, name

W1, W2, W3 = 0.45, 0.25, 0.30
pooled = {k: W1 * f1[k] + W2 * f2[k] + W3 * f3[k] for k in BOUNDS}
s = sum(pooled.values())
pooled = {k: pooled[k] / s for k in BOUNDS}

K = 24
alpha = {k: K * pooled[k] for k in BOUNDS}
marg = {}
for k in BOUNDS:
    a = alpha[k]
    marg[k] = {"point": round(pooled[k], 4),
               "median": round(float(Beta.ppf(0.50, a, K - a)), 4),
               "q10": round(float(Beta.ppf(0.10, a, K - a)), 4),
               "q90": round(float(Beta.ppf(0.90, a, K - a)), 4)}

a34 = alpha["E3"] + alpha["E4"]
agg = {"p_terminal_le25": {
    "point": round(pooled["E3"] + pooled["E4"], 4),
    "median": round(float(Beta.ppf(0.50, a34, K - a34)), 4),
    "q10": round(float(Beta.ppf(0.10, a34, K - a34)), 4),
    "q90": round(float(Beta.ppf(0.90, a34, K - a34)), 4)}}

# ---------------------------------------------------------------- TAIEX / NVDA cohorts
f_taiex, n_taiex = freq_from_detail(cond["TAIEX"]["25"]["detail"])
f_nvda25, n_nvda25 = freq_from_detail(cond["NVDA"]["25"]["detail"])
f_nvda50, n_nvda50 = freq_from_detail(cond["NVDA"]["50"]["detail"])


def _bq(f, k, q):
    a = k * f + 0.5
    b = k * (1 - f) + 0.5
    return round(float(Beta.ppf(q, a, b)), 4)


k_tw = n_taiex + 3  # Jeffreys smoothing sample weight (small n, as before)
marg_taiex = {k: {"point": round(f_taiex[k], 4), "median": _bq(f_taiex[k], k_tw, 0.5),
                  "q10": _bq(f_taiex[k], k_tw, 0.10), "q90": _bq(f_taiex[k], k_tw, 0.90)}
              for k in BOUNDS}
agg["taiex_p_terminal_le40"] = {
    "point": round(f_taiex["E4"], 4),
    "median": _bq(f_taiex["E4"], k_tw, 0.5),
    "q10": _bq(f_taiex["E4"], k_tw, 0.10),
    "q90": _bq(f_taiex["E4"], k_tw, 0.90)}

# ---------------------------------------------------------------- sensitivity
def pool_with(w3, w1=0.45, w2=None, f3v=None, f1v=None):
    w2 = (1 - w1 - w3) if w2 is None else w2
    f3v = f3v if f3v is not None else f3
    f1v = f1v if f1v is not None else f1
    v = {k: w1 * f1v[k] + w2 * f2[k] + w3 * f3v[k] for k in BOUNDS}
    s = sum(v.values())
    return {k: v[k] / s for k in BOUNDS}


sens = {
    "pure_empirical touch20 (w1=1)": pool_with(0.0, w1=1.0, w2=0.0),
    "pure_empirical touch15 (w1=1)": pool_with(0.0, w1=1.0, w2=0.0, f1v=f1_15),
    "baseline (w3=0.30)": pooled,
    "half_GSY (w3=0.15)": pool_with(0.15),
    "GSY_soft/containment (f3'=soft)": pool_with(0.30, f3v=f3_low),
    "GSY_credit_tilt (f3'=credit)": pool_with(0.30, f3v=f3_credit),
    "pure_GSY (w3=1)": pool_with(1.0, w1=0.0, w2=0.0),
}

# ---------------------------------------------------------------- timing
def cohort_months(key, depth):
    rows = [r for r in cond[key][str(depth)]["detail"] if r["peak"] != LIVE_PEAK]
    return [float(r["months_to_trough"]) for r in rows]


cohorts = {
    "NDX_touch20": cohort_months("NDX", 20),
    "TAIEX_touch25": cohort_months("TAIEX", 25),
    "NVDA_touch25": cohort_months("NVDA", 25),
    "NVDA_touch50": cohort_months("NVDA", 50),
}
qs50 = {q: float(np.quantile(sorted(cohorts["NVDA_touch50"]), q)) for q in (0.25, 0.50, 0.75)}
anchor_nvda = pd.Timestamp(live["NVDA"]["last_date"])  # 2026-12-15 = -50% touch
cal50 = {q: str((anchor_nvda + pd.DateOffset(days=int(m * 30.44))).date())
         for q, m in qs50.items()}

timing = {"2026-12（指數 11/20 低點守住即為 11 月見谷；NVDA 12 月內見谷為其群組 q25）": 0.35,
          "2027Q1（NVDA -50% 群組中位數 0.7 個月、NDX live tc 2027-01~03、TAIEX tc 叢集 2027-01）": 0.45,
          "2027Q2 之後（2000 型慢崩盤尾；TAIEX tc 分布長尾）": 0.20}
assert abs(sum(timing.values()) - 1) < 1e-9

result = {
    "as_of": "2026-12-15",
    "partition_note": ("E1 已於 2026-11-19 出局；12-03 反彈高點 (-11.6%) 不復活 E1（終點深度為 24 個月口徑）。"
                       "分割維持 E2/E3/E4 三元。NDX 至 12-15 未曾收盤低於 -20%（最大收盤回檔 -19.84%, 11/20），"
                       "故 f1 的條件群組與 11/21 相同（觸及 -20%），點機率亦與 11/21 相同——"
                       "12 月上半的新證據沒有移動深度後驗，移動的是觸發條件與時點分布。"),
    "live_conditions": {k: {"drawdown_pct": v["drawdown_pct"],
                            "close_low_since_1120": v["close_low_since_1120"],
                            "first_close_at_or_below": v["first_close_at_or_below"]}
                        for k, v in live.items()},
    "streams": {f"f1_NDX_touch20_n{n1}": f1, f"f1_15_NDX_touch15_n{n1_15}": f1_15,
                f"f2_highCAPE_touch20_n{n2}": f2,
                "f3_GSY_realized_unchanged": f3, "f3_soft_variant": f3_low,
                "f3_credit_tilt_variant": f3_credit},
    "weights": {"f1": W1, "f2": W2, "f3": W3},
    "dirichlet_k": K,
    "posterior": marg,
    "p_sums_to_one": round(sum(pooled.values()), 12),
    "taiex": {"f_touch25_hist": f_taiex, "n_hist": n_taiex, "marginal": marg_taiex},
    "nvda": {"f_touch25_hist": f_nvda25, "n_hist_25": n_nvda25,
             "f_touch50_hist": f_nvda50, "n_hist_50": n_nvda50},
    "aggregates": agg,
    "sensitivity": sens,
    "timing": {"partition": timing,
               "cohort_touch_to_trough_months": cohorts,
               "nvda_touch50_quantiles_months": qs50,
               "nvda_touch50_calendar_from_1215": cal50},
}

(OUT / "scenario_posterior_update2.json").write_text(
    json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

print("=== live conditions (close basis) ===")
for k, v in live.items():
    lb = v["close_low_since_1120"]
    print(f"  {k:6} dd {v['drawdown_pct']:>7.2f}%  vs 11/20 low gap {lb['current_gap_pct']:+.2f}%  broken: {lb['broken']}")

print("\n=== streams (each sums to 1 over E2/E3/E4) ===")
for name, f in result["streams"].items():
    print(f"  {name}: " + "  ".join(f"{k}={f[k]:.3f}" for k in BOUNDS))
print(f"\nweights: f1={W1} f2={W2} f3={W3}")
print("pooled point vector:", {k: round(v, 4) for k, v in pooled.items()},
      " sum =", round(sum(pooled.values()), 10))
print(f"\nDirichlet k={K} -> marginal (median [q10, q90]):")
for k in BOUNDS:
    m = marg[k]
    print(f"  {k}: {m['median']:.3f}  [{m['q10']:.3f}, {m['q90']:.3f}]")
print("\nsensitivity (E4 / P(<=-25%)):")
for name, vec in sens.items():
    print(f"  {name}: E4={vec['E4']:.3f}  P(<=-25%)={vec['E3'] + vec['E4']:.3f}")
print(f"\nTAIEX -25% hist cohort (n={n_taiex}):", {k: round(v, 3) for k, v in f_taiex.items()},
      " marginal:", marg_taiex["E4"])
print(f"NVDA -25% hist cohort (n={n_nvda25}):", {k: round(v, 3) for k, v in f_nvda25.items()})
print(f"NVDA -50% hist cohort (n={n_nvda50}):", {k: round(v, 3) for k, v in f_nvda50.items()})
print("\ntiming:", json.dumps(timing, ensure_ascii=False))
print("NVDA -50% m2t quantiles (months):", {k: round(v, 2) for k, v in qs50.items()}, "->", cal50)
print("cohort m2t:", {k: [round(x, 1) for x in v] for k, v in cohorts.items()})
print("\naggregates:")
for k, v in agg.items():
    print(f"  {k}: point {v['point']:.3f}  median {v['median']:.3f}  [{v['q10']:.3f}, {v['q90']:.3f}]")
