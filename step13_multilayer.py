# step13_multilayer.py (PARAMETRIZED)
# STEP-13: 2-layer stack discovery (fast scan + bootstrap only on finalists)

import os
import csv
import time
import math
import argparse
from typing import Tuple, List, Dict

import numpy as np

from materials_db import get_Z, get_interlayer_class, MATERIALS
from asde_optimizer import interlayer_effect_vec as interlayer_effect

try:
    from asde_calibration import bootstrap_predict_tbr
    HAS_BOOTSTRAP = True
except Exception:
    HAS_BOOTSTRAP = False

try:
    from asde_optimizer import map_score_to_TBR_m2K_per_GW
    HAS_MAP = True
except Exception:
    HAS_MAP = False


def ensure_outputs_dir() -> str:
    outdir = os.path.join(os.getcwd(), "outputs")
    os.makedirs(outdir, exist_ok=True)
    return outdir

def now_tag() -> str:
    return time.strftime("%Y%m%d-%H%M%S")

def nm_to_raw_t(thickness_nm: float, scale_nm: float = 10.0) -> float:
    return float(thickness_nm) / float(scale_nm)

def candidate_interlayers() -> List[str]:
    mids = []
    for k in MATERIALS.keys():
        if get_interlayer_class(k) != "endpoint":
            mids.append(k)
    return mids

def stack_score(interface: Tuple[str, str], x: str, y: str, tx_nm: float, ty_nm: float, sigma: float, r: float) -> float:
    m1, m2 = interface
    Z1 = float(get_Z(m1))
    Z2 = float(get_Z(m2))
    Zx = float(get_Z(x))
    Zy = float(get_Z(y))

    # effective layer (heuristic V1)
    Z_eff = math.sqrt(Zx * Zy)
    t_eff_nm = float(tx_nm + ty_nm)
    t_raw = nm_to_raw_t(t_eff_nm)
    return float(interlayer_effect(Z1, Z_eff, Z2, t_raw, float(sigma), float(r)))

def predict_tbr(interface: Tuple[str, str], score: float, n_boot: int = 200) -> Dict[str, float]:
    if HAS_BOOTSTRAP:
        cal = bootstrap_predict_tbr(interface=interface, score=float(score), n_boot=int(n_boot), allow_transfer=False)
        return {
            "mean": float(cal["tbr_mean_m2K_per_GW"]),
            "p10": float(cal["tbr_p10_m2K_per_GW"]),
            "p90": float(cal["tbr_p90_m2K_per_GW"]),
        }
    if HAS_MAP:
        tbr = float(map_score_to_TBR_m2K_per_GW(float(score)))
        return {"mean": tbr, "p10": tbr, "p90": tbr}
    return {"mean": float("nan"), "p10": float("nan"), "p90": float("nan")}

def write_csv(path: str, rows: List[Dict], fieldnames: List[str]):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow(r)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--m1", default="GaN")
    ap.add_argument("--m2", default="Diamond")
    ap.add_argument("--T", type=int, default=300)
    ap.add_argument("--prefilter_N", type=int, default=25)
    ap.add_argument("--topK", type=int, default=60)
    ap.add_argument("--n_boot", type=int, default=200)
    args = ap.parse_args()

    interface = (args.m1, args.m2)
    temperature_K = int(args.T)

    outdir = ensure_outputs_dir()
    tag = now_tag()

    mids = candidate_interlayers()

    # grids (modest)
    t_grid = np.linspace(0.4, 1.8, 8)      # nm per layer
    sigma_grid = np.array([0.05, 0.08, 0.12])
    r_grid = np.array([0.00, 0.005, 0.01])

    # prefilter around geometric mean
    Z_target = math.sqrt(get_Z(interface[0]) * get_Z(interface[1]))
    mids_sorted = sorted(mids, key=lambda m: abs(math.log(get_Z(m) / Z_target)))
    mids_sorted = mids_sorted[:int(args.prefilter_N)]

    print("\n==============================")
    print("🚀 STEP-13: 2-LAYER STACK DISCOVERY (FAST)")
    print("==============================")
    print(f"Interface: {interface[0]} / {interface[1]} @ {temperature_K} K")
    print(f"Candidates considered: {len(mids_sorted)} (pre-filtered from {len(mids)})")
    print(f"Calibration available: bootstrap={HAS_BOOTSTRAP}, has_map={HAS_MAP}")
    print("Mode: scan by SCORE, then bootstrap only top-K\n")

    scanned = 0
    scored_rows = []

    # Stage A: scan by score only
    for x in mids_sorted:
        for y in mids_sorted:
            if x == y:
                continue
            for tx in t_grid:
                for ty in t_grid:
                    for s in sigma_grid:
                        for r in r_grid:
                            sc = stack_score(interface, x, y, float(tx), float(ty), float(s), float(r))
                            scored_rows.append({
                                "x": x, "y": y,
                                "tx_nm": float(tx), "ty_nm": float(ty),
                                "t_eff_nm": float(tx + ty),
                                "sigma": float(s), "r": float(r),
                                "score": float(sc),
                            })
                            scanned += 1

    scored_rows.sort(key=lambda row: row["score"], reverse=True)
    K = int(args.topK)
    finalists = scored_rows[:K]

    print(f"[info] scanned combos: {scanned}")
    print(f"[info] calibrating top-K finalists: {K}\n")

    # Stage B: bootstrap only top-K
    final_rows = []
    for row in finalists:
        tbr = predict_tbr(interface, row["score"], n_boot=int(args.n_boot))
        out = dict(row)
        out.update({
            "tbr_mean_m2K_per_GW": float(tbr["mean"]),
            "tbr_p10_m2K_per_GW": float(tbr["p10"]),
            "tbr_p90_m2K_per_GW": float(tbr["p90"]),
        })
        final_rows.append(out)

    final_rows.sort(key=lambda row: float(row["tbr_mean_m2K_per_GW"]))

    print("Top 10 stacks (by predicted mean TBR):")
    for i, row in enumerate(final_rows[:10], 1):
        print(f"{i:>2}. {row['x']} + {row['y']} | "
              f"tx={row['tx_nm']:.2f} nm, ty={row['ty_nm']:.2f} nm | "
              f"score={row['score']:.4f} | "
              f"TBR={row['tbr_mean_m2K_per_GW']:.2f} (P10={row['tbr_p10_m2K_per_GW']:.2f}, P90={row['tbr_p90_m2K_per_GW']:.2f})")

    csv_path = os.path.join(outdir, f"step13_multilayer_{interface[0]}_{interface[1]}_{tag}.csv")
    write_csv(csv_path, final_rows, fieldnames=list(final_rows[0].keys()))
    print(f"\n[saved] {csv_path}")
    print("\n✅ STEP-13 done.")

if __name__ == "__main__":
    main()