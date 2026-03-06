# step9_sweeps.py (PARAMETRIZED)
# STEP-9: Parametric sweeps + robustness for finalist interlayers

import os
import csv
import math
import time
import argparse
from typing import Dict, Tuple, List

import numpy as np

from materials_db import get_Z
from asde_optimizer import (
    run_asde_interface_search,
    interlayer_effect_vec as interlayer_effect
)

# Optional: if you have paper-anchored bootstrap calibration
try:
    from asde_calibration import bootstrap_predict_tbr
    HAS_BOOTSTRAP = True
except Exception:
    HAS_BOOTSTRAP = False

# Optional fallback mapping
try:
    from asde_optimizer import map_score_to_TBR_m2K_per_GW
    HAS_MAP = True
except Exception:
    HAS_MAP = False

# Optional anchors summary (for debug)
try:
    from anchors_bank import get_anchors
    HAS_ANCHORS = True
except Exception:
    HAS_ANCHORS = False


def ensure_outputs_dir() -> str:
    outdir = os.path.join(os.getcwd(), "outputs")
    os.makedirs(outdir, exist_ok=True)
    return outdir

def now_tag() -> str:
    return time.strftime("%Y%m%d-%H%M%S")

def nm_to_raw_t(thickness_nm: float, scale_nm: float = 10.0) -> float:
    return float(thickness_nm) / float(scale_nm)

def raw_t_to_nm(thickness_raw: float, scale_nm: float = 10.0) -> float:
    return float(thickness_raw) * float(scale_nm)

def canonical_interface(interface: Tuple[str, str]) -> Tuple[str, str]:
    # keep consistent with anchors canonicalization
    return tuple(sorted(interface))

def predict_tbr(interface: Tuple[str, str], score: float, n_boot: int = 300, allow_transfer: bool = True) -> Dict[str, float]:
    """
    Returns dict:
      tbr_mean_m2K_per_GW, tbr_p10_m2K_per_GW, tbr_p90_m2K_per_GW
    """
    if HAS_BOOTSTRAP:
        cal = bootstrap_predict_tbr(interface=interface, score=float(score), n_boot=int(n_boot), allow_transfer=bool(allow_transfer))
        return {
            "tbr_mean_m2K_per_GW": float(cal["tbr_mean_m2K_per_GW"]),
            "tbr_p10_m2K_per_GW": float(cal["tbr_p10_m2K_per_GW"]),
            "tbr_p90_m2K_per_GW": float(cal["tbr_p90_m2K_per_GW"]),
        }

    if HAS_MAP:
        tbr = float(map_score_to_TBR_m2K_per_GW(float(score)))
        return {
            "tbr_mean_m2K_per_GW": tbr,
            "tbr_p10_m2K_per_GW": tbr,
            "tbr_p90_m2K_per_GW": tbr,
        }

    return {
        "tbr_mean_m2K_per_GW": float("nan"),
        "tbr_p10_m2K_per_GW": float("nan"),
        "tbr_p90_m2K_per_GW": float("nan"),
    }

def find_best_params_for_interlayer(
    interface: Tuple[str, str],
    temperature_K: int,
    interlayer: str,
    n_random: int = 15000,
    refine_steps: int = 2,
    refine_grid: Tuple[int, int, int] = (20, 14, 14),
    seed: int = 7,
) -> Dict[str, float]:
    res, _ = run_asde_interface_search(
        interface=interface,
        temperature_K=temperature_K,
        interlayer_candidates=(interlayer,),
        n_random_per_material=n_random,
        refine_steps=refine_steps,
        refine_grid=refine_grid,
        seed=seed,
    )

    return {
        "score": float(res["Best_transmission_score"]),
        "thickness_raw": float(res["Optimal_thickness"]),
        "thickness_nm": raw_t_to_nm(float(res["Optimal_thickness"])),
        "sigma": float(res["Optimal_disorder_sigma"]),
        "r": float(res["Optimal_roughness_r"]),
        "r_max_allow": float(res["Max_roughness_allowed_r"]),
        "Z_mid": float(res["Optimal_Z_mid"]),
    }

def optimize_sigma_r_at_thickness(
    interface: Tuple[str, str],
    interlayer: str,
    thickness_nm: float,
    sigma_grid: np.ndarray,
    r_grid: np.ndarray,
) -> Dict[str, float]:
    m1, m2 = interface
    Z1 = float(get_Z(m1))
    Z2 = float(get_Z(m2))
    Zm = float(get_Z(interlayer))

    t_raw = nm_to_raw_t(thickness_nm)

    best = {"score": -1.0, "sigma": None, "r": None}
    for s in sigma_grid:
        for r in r_grid:
            sc = interlayer_effect(Z1, Zm, Z2, float(t_raw), float(s), float(r))
            if sc > best["score"]:
                best = {"score": float(sc), "sigma": float(s), "r": float(r)}
    return best

def thickness_sweep(
    interface: Tuple[str, str],
    temperature_K: int,
    interlayer: str,
    thickness_nm_grid: np.ndarray,
    sigma_grid: np.ndarray,
    r_grid: np.ndarray,
    n_boot: int = 250,
    allow_transfer: bool = True,
) -> List[Dict[str, float]]:
    rows = []
    for t_nm in thickness_nm_grid:
        best = optimize_sigma_r_at_thickness(interface, interlayer, float(t_nm), sigma_grid, r_grid)
        tbr = predict_tbr(interface, best["score"], n_boot=n_boot, allow_transfer=allow_transfer)
        rows.append({
            "interlayer": interlayer,
            "temperature_K": int(temperature_K),
            "thickness_nm": float(t_nm),
            "best_score": float(best["score"]),
            "best_sigma": float(best["sigma"]),
            "best_r": float(best["r"]),
            "tbr_mean_m2K_per_GW": float(tbr["tbr_mean_m2K_per_GW"]),
            "tbr_p10_m2K_per_GW": float(tbr["tbr_p10_m2K_per_GW"]),
            "tbr_p90_m2K_per_GW": float(tbr["tbr_p90_m2K_per_GW"]),
        })
    return rows

def roughness_sweep(interface, interlayer, thickness_nm, sigma, r_grid, n_boot=200, allow_transfer=True):
    m1, m2 = interface
    Z1 = float(get_Z(m1))
    Z2 = float(get_Z(m2))
    Zm = float(get_Z(interlayer))
    t_raw = nm_to_raw_t(thickness_nm)

    rows = []
    for r in r_grid:
        sc = interlayer_effect(Z1, Zm, Z2, float(t_raw), float(sigma), float(r))
        tbr = predict_tbr(interface, sc, n_boot=n_boot, allow_transfer=allow_transfer)
        rows.append({
            "interlayer": interlayer,
            "thickness_nm": float(thickness_nm),
            "sigma": float(sigma),
            "r": float(r),
            "score": float(sc),
            "tbr_mean_m2K_per_GW": float(tbr["tbr_mean_m2K_per_GW"]),
            "tbr_p10_m2K_per_GW": float(tbr["tbr_p10_m2K_per_GW"]),
            "tbr_p90_m2K_per_GW": float(tbr["tbr_p90_m2K_per_GW"]),
        })
    return rows

def disorder_sweep(interface, interlayer, thickness_nm, r, sigma_grid, n_boot=200, allow_transfer=True):
    m1, m2 = interface
    Z1 = float(get_Z(m1))
    Z2 = float(get_Z(m2))
    Zm = float(get_Z(interlayer))
    t_raw = nm_to_raw_t(thickness_nm)

    rows = []
    for s in sigma_grid:
        sc = interlayer_effect(Z1, Zm, Z2, float(t_raw), float(s), float(r))
        tbr = predict_tbr(interface, sc, n_boot=n_boot, allow_transfer=allow_transfer)
        rows.append({
            "interlayer": interlayer,
            "thickness_nm": float(thickness_nm),
            "r": float(r),
            "sigma": float(s),
            "score": float(sc),
            "tbr_mean_m2K_per_GW": float(tbr["tbr_mean_m2K_per_GW"]),
            "tbr_p10_m2K_per_GW": float(tbr["tbr_p10_m2K_per_GW"]),
            "tbr_p90_m2K_per_GW": float(tbr["tbr_p90_m2K_per_GW"]),
        })
    return rows

def robust_win_rate(
    interface: Tuple[str, str],
    temperature_K: int,
    interlayers: Tuple[str, str],
    base_params: Dict[str, Dict[str, float]],
    n_mc: int = 2500,
    thickness_jitter: float = 0.20,
    sigma_range: Tuple[float, float] = (0.05, 0.20),
    r_range: Tuple[float, float] = (0.00, 0.05),
    seed: int = 123,
    allow_transfer: bool = True,
) -> Dict[str, float]:
    rng = np.random.default_rng(seed)

    m1, m2 = interface
    Z1 = float(get_Z(m1))
    Z2 = float(get_Z(m2))

    a, b = interlayers
    Za = float(get_Z(a))
    Zb = float(get_Z(b))

    a_best_t = float(base_params[a]["thickness_nm"])
    b_best_t = float(base_params[b]["thickness_nm"])

    a_wins = b_wins = ties = 0

    for _ in range(int(n_mc)):
        s = float(rng.uniform(*sigma_range))
        r = float(rng.uniform(*r_range))

        ta = float(a_best_t * rng.uniform(1 - thickness_jitter, 1 + thickness_jitter))
        tb = float(b_best_t * rng.uniform(1 - thickness_jitter, 1 + thickness_jitter))

        sc_a = interlayer_effect(Z1, Za, Z2, nm_to_raw_t(ta), s, r)
        sc_b = interlayer_effect(Z1, Zb, Z2, nm_to_raw_t(tb), s, r)

        if HAS_BOOTSTRAP or HAS_MAP:
            tbr_a = predict_tbr(interface, sc_a, n_boot=120, allow_transfer=allow_transfer)["tbr_mean_m2K_per_GW"]
            tbr_b = predict_tbr(interface, sc_b, n_boot=120, allow_transfer=allow_transfer)["tbr_mean_m2K_per_GW"]
            if abs(tbr_a - tbr_b) < 1e-9:
                ties += 1
            elif tbr_a < tbr_b:
                a_wins += 1
            else:
                b_wins += 1
        else:
            if abs(sc_a - sc_b) < 1e-12:
                ties += 1
            elif sc_a > sc_b:
                a_wins += 1
            else:
                b_wins += 1

    total = a_wins + b_wins + ties
    return {
        "A": a, "B": b,
        "A_wins": a_wins, "B_wins": b_wins, "ties": ties,
        "A_winrate": a_wins / total if total else float("nan"),
        "B_winrate": b_wins / total if total else float("nan"),
        "ties_rate": ties / total if total else float("nan"),
        "n_mc": int(total),
    }

def write_csv(path: str, rows: List[Dict[str, float]], fieldnames: List[str]) -> None:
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
    ap.add_argument("--finalists", nargs="+", default=["SiC","B4C"])
    ap.add_argument("--n_mc", type=int, default=2500)
    ap.add_argument("--allow_transfer", action="store_true", default=True)
    ap.add_argument("--no_transfer", action="store_true", default=False)
    args = ap.parse_args()

    interface = (args.m1, args.m2)
    temperature_K = int(args.T)
    finalists = list(args.finalists)

    allow_transfer = bool(args.allow_transfer) and (not bool(args.no_transfer))

    outdir = ensure_outputs_dir()
    tag = now_tag()

    calib_mode = "bootstrap" if HAS_BOOTSTRAP else ("map" if HAS_MAP else "none")

    print("\n==============================")
    print("🚀 STEP-9: SWEEPS + ROBUSTNESS")
    print("==============================")
    print(f"Interface: {interface[0]} / {interface[1]} @ {temperature_K} K")
    print(f"Finalists: {', '.join(finalists)}")
    print(f"Calibration: mode={calib_mode} (bootstrap={HAS_BOOTSTRAP}, has_map={HAS_MAP})")

    if HAS_ANCHORS and HAS_BOOTSTRAP:
        exact = get_anchors(interface, allow_transfer=False)
        with_tr = get_anchors(interface, allow_transfer=True)
        wsum_exact = sum(a.weight for a in exact)
        wsum_tr = sum(a.weight for a in with_tr)
        print(f"[debug anchors] interface={interface} exact={len(exact)} wsum={wsum_exact:.2f} | with_transfer={len(with_tr)} wsum={wsum_tr:.2f}")
    print()

    # 1) Baseline best params
    base_params = {}
    for mid in finalists:
        bp = find_best_params_for_interlayer(interface, temperature_K, mid)
        base_params[mid] = bp
        tbr0 = predict_tbr(interface, bp["score"], n_boot=350, allow_transfer=allow_transfer)
        print(f"- {mid}: score={bp['score']:.4f} | best_thickness≈{bp['thickness_nm']:.2f} nm"
              f" | sigma={bp['sigma']:.3f} | r={bp['r']:.3f} | r_max_allow={bp['r_max_allow']:.3f}"
              f" | TBR≈{tbr0['tbr_mean_m2K_per_GW']:.2f} m^2K/GW")
    print()

    thickness_nm_grid = np.linspace(0.5, 3.0, 26)
    sigma_grid = np.linspace(0.05, 0.25, 11)
    r_grid = np.linspace(0.00, 0.08, 17)

    all_thickness_rows = []
    best_by_interlayer = {}

    for mid in finalists:
        rows = thickness_sweep(interface, temperature_K, mid, thickness_nm_grid, sigma_grid, r_grid, n_boot=220, allow_transfer=allow_transfer)
        all_thickness_rows.extend(rows)

        best_row = min(rows, key=lambda x: x["tbr_mean_m2K_per_GW"]) if (HAS_BOOTSTRAP or HAS_MAP) else max(rows, key=lambda x: x["best_score"])
        best_by_interlayer[mid] = best_row

        print(f"== Thickness sweep best for {mid} ==")
        print(f"   thickness≈{best_row['thickness_nm']:.2f} nm | score={best_row['best_score']:.4f}"
              f" | sigma={best_row['best_sigma']:.3f} | r={best_row['best_r']:.3f}"
              f" | TBR={best_row['tbr_mean_m2K_per_GW']:.2f} (P10={best_row['tbr_p10_m2K_per_GW']:.2f}, P90={best_row['tbr_p90_m2K_per_GW']:.2f}) m^2K/GW")
        print()

    thickness_csv = os.path.join(outdir, f"step9_thickness_sweep_{interface[0]}_{interface[1]}_{tag}.csv")
    write_csv(
        thickness_csv,
        all_thickness_rows,
        fieldnames=[
            "interlayer","temperature_K","thickness_nm",
            "best_score","best_sigma","best_r",
            "tbr_mean_m2K_per_GW","tbr_p10_m2K_per_GW","tbr_p90_m2K_per_GW"
        ],
    )
    print(f"[saved] {thickness_csv}\n")

    # Tolerance sweeps
    for mid in finalists:
        br = best_by_interlayer[mid]
        t_nm = float(br["thickness_nm"])
        s0 = float(br["best_sigma"])
        r0 = float(br["best_r"])

        r_sweep_grid = np.linspace(0.0, 0.12, 25)
        s_sweep_grid = np.linspace(0.05, 0.35, 31)

        rough_rows = roughness_sweep(interface, mid, t_nm, s0, r_sweep_grid, n_boot=180, allow_transfer=allow_transfer)
        dis_rows = disorder_sweep(interface, mid, t_nm, r0, s_sweep_grid, n_boot=180, allow_transfer=allow_transfer)

        if HAS_BOOTSTRAP or HAS_MAP:
            base_tbr = rough_rows[0]["tbr_mean_m2K_per_GW"]
            thresh = base_tbr * 1.10
            r_tol = None
            for rr in rough_rows:
                if rr["tbr_mean_m2K_per_GW"] <= thresh:
                    r_tol = rr["r"]

            base_tbr2 = dis_rows[0]["tbr_mean_m2K_per_GW"]
            thresh2 = base_tbr2 * 1.10
            s_tol = None
            for ss in dis_rows:
                if ss["tbr_mean_m2K_per_GW"] <= thresh2:
                    s_tol = ss["sigma"]
        else:
            base_sc = rough_rows[0]["score"]
            thresh = base_sc * 0.90
            r_tol = None
            for rr in rough_rows:
                if rr["score"] >= thresh:
                    r_tol = rr["r"]

            base_sc2 = dis_rows[0]["score"]
            thresh2 = base_sc2 * 0.90
            s_tol = None
            for ss in dis_rows:
                if ss["score"] >= thresh2:
                    s_tol = ss["sigma"]

        print(f"== Tolerance quick read for {mid} (around best thickness) ==")
        print(f"   center: thickness≈{t_nm:.2f} nm, sigma≈{s0:.3f}, r≈{r0:.3f}")
        print(f"   roughness tolerance (≈10% degrade): r ≤ {r_tol if r_tol is not None else 'n/a'}")
        print(f"   disorder tolerance (≈10% degrade): sigma ≤ {s_tol if s_tol is not None else 'n/a'}")
        print()

        rough_csv = os.path.join(outdir, f"step9_roughness_sweep_{mid}_{interface[0]}_{interface[1]}_{tag}.csv")
        dis_csv = os.path.join(outdir, f"step9_disorder_sweep_{mid}_{interface[0]}_{interface[1]}_{tag}.csv")

        write_csv(rough_csv, rough_rows, fieldnames=list(rough_rows[0].keys()))
        write_csv(dis_csv, dis_rows, fieldnames=list(dis_rows[0].keys()))

        print(f"[saved] {rough_csv}")
        print(f"[saved] {dis_csv}\n")

    # Robust win-rate (only works meaningfully with two interlayers)
    if len(finalists) >= 2:
        win = robust_win_rate(
            interface=interface,
            temperature_K=temperature_K,
            interlayers=(finalists[0], finalists[1]),
            base_params=base_params,
            n_mc=int(args.n_mc),
            thickness_jitter=0.20,
            sigma_range=(0.05, 0.20),
            r_range=(0.00, 0.05),
            seed=123,
            allow_transfer=allow_transfer,
        )

        print("== Robust win-rate (Monte Carlo) ==")
        print(f"   {win['A']} wins: {win['A_wins']}  ({win['A_winrate']*100:.1f}%)")
        print(f"   {win['B']} wins: {win['B_wins']}  ({win['B_winrate']*100:.1f}%)")
        print(f"   ties: {win['ties']} ({win['ties_rate']*100:.1f}%)")
        print(f"   n={win['n_mc']}")
        print()

        win_csv = os.path.join(outdir, f"step9_winrate_{interface[0]}_{interface[1]}_{tag}.csv")
        with open(win_csv, "w", newline="", encoding="utf-8") as f:
            wcsv = csv.writer(f)
            wcsv.writerow(["A","B","A_wins","B_wins","ties","A_winrate","B_winrate","ties_rate","n_mc"])
            wcsv.writerow([win["A"], win["B"], win["A_wins"], win["B_wins"], win["ties"], win["A_winrate"], win["B_winrate"], win["ties_rate"], win["n_mc"]])
        print(f"[saved] {win_csv}\n")

    print("✅ STEP-9 done.")

if __name__ == "__main__":
    main()