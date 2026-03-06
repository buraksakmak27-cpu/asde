# asde_optimizer.py
import numpy as np
import math
from materials_db import get_Z, get_interlayer_class

# =========================
# STEP 6+: Paper-anchored calibration (AUTO)
# =========================

PROFILE = "auto"  # "auto" | "conservative" | "aggressive"

CALIBRATION_PROFILES = {
    "conservative": {
        "good_TBR_m2K_per_GW": 9.0,
        "bad_TBR_m2K_per_GW": 34.0,
        "score_good": 0.80,
        "score_bad": 0.20,
        "thickness_scale_nm": 10.0,   # raw*10 = nm convention
        "score_floor": 1e-6,
    },
    "aggressive": {
        "good_TBR_m2K_per_GW": 4.0,
        "bad_TBR_m2K_per_GW": 22.0,
        "score_good": 0.80,
        "score_bad": 0.20,
        "thickness_scale_nm": 10.0,
        "score_floor": 1e-6,
    }
}

def clamp(x, a, b):
    return max(a, min(b, x))

def pick_profile(interface, interlayer) -> str:
    """
    Auto profile selection by interlayer class.
    - carbide -> aggressive
    - oxide   -> conservative
    - else    -> conservative
    """
    if PROFILE in ("conservative", "aggressive"):
        return PROFILE

    cls = get_interlayer_class(interlayer)
    if cls == "carbide":
        return "aggressive"
    if cls == "oxide":
        return "conservative"
    return "conservative"

def get_cal(interface, interlayer):
    prof = pick_profile(interface, interlayer)
    return CALIBRATION_PROFILES[prof], prof

def thickness_to_nm(thickness, scale_nm: float = 10.0):
    # default added => no more "missing scale_nm"
    return float(thickness) * float(scale_nm)

# -----------------------------
# Paper-aware thickness bands
# -----------------------------
def recommend_thickness_band_nm(interlayer: str, t_nm: float):
    cls = get_interlayer_class(interlayer)
    if cls == "carbide":
        return (1.70, 2.50)
    if interlayer == "SiOx_amorphous":
        return (2.30, 2.80)
    tol = 0.30
    return (t_nm * (1 - tol), t_nm * (1 + tol))

# -----------------------------
# Paper-anchored score->TBR mapping
# -----------------------------
def map_score_to_TBR_m2K_per_GW(score, CAL=None):
    """
    Backward compatible:
      - map_score_to_TBR_m2K_per_GW(score)              -> uses conservative default
      - map_score_to_TBR_m2K_per_GW(score, CAL=dict)    -> uses given CAL
    """
    if CAL is None:
        CAL = CALIBRATION_PROFILES["conservative"]

    good = CAL["good_TBR_m2K_per_GW"]
    bad = CAL["bad_TBR_m2K_per_GW"]
    score_good = CAL["score_good"]
    score_bad = CAL["score_bad"]
    score_floor = CAL["score_floor"]

    s = clamp(float(score), score_floor, 1.0 - 1e-9)

    t = (s - score_bad) / (score_good - score_bad)
    t = clamp(t, 0.0, 1.0)

    log_bad = math.log(float(bad))
    log_good = math.log(float(good))
    log_tbr = (1 - t) * log_bad + t * log_good
    return math.exp(log_tbr)

# -----------------------------
# Core physics-inspired proxies
# -----------------------------
def transmission(Za: float, Zb: float) -> float:
    if Za <= 0 or Zb <= 0:
        return 0.0
    T = (4 * Za * Zb) / ((Za + Zb) ** 2)
    return clamp(float(T), 0.0, 1.0)

def thickness_factor_vec(t, t0=0.05, t1=0.50):
    t = np.asarray(t, dtype=float)
    t = np.maximum(t, 1e-9)
    return (1 - np.exp(-t / t0)) * np.exp(-t / t1)

def disorder_factor_vec(sigma, alpha=1.2):
    sigma = np.asarray(sigma, dtype=float)
    sigma = np.clip(sigma, 0.0, 1.0)
    return np.exp(-alpha * sigma)

def roughness_factor_vec(r, beta=8.0):
    r = np.asarray(r, dtype=float)
    r = np.clip(r, 0.0, 1.0)
    return np.exp(-beta * r)

def interlayer_effect_vec(Z1: float, Zmid: float, Z2: float, t, sigma, roughness):
    """
    Vectorized interface score.
    Accepts scalars or arrays (np.asarray used inside factors).
    """
    T1 = transmission(Z1, Zmid)
    T2 = transmission(Zmid, Z2)
    base = (T1 * T2)

    score = base
    score = score * thickness_factor_vec(t)
    score = score * disorder_factor_vec(sigma)
    score = score * roughness_factor_vec(roughness)
    return np.clip(score, 0.0, 1.0)

def interlayer_effect(Z1: float, Zmid: float, Z2: float, t: float, sigma: float, roughness: float) -> float:
    """
    Scalar wrapper (Step-9 grid loops like this).
    """
    return float(interlayer_effect_vec(Z1, Zmid, Z2, t, sigma, roughness))

# -----------------------------
# ASDE: fast candidate-based search (random + local refine)
# -----------------------------
def run_asde_interface_search(
    interface=("GaN", "Diamond"),
    temperature_K=300,
    interlayer_candidates=("SiC", "B4C", "TiC", "AlN", "BN", "SiOx_amorphous", "DLC_proxy"),
    n_random_per_material=40000,
    refine_steps=2,
    refine_grid=(30, 18, 18),
    seed=7,
):
    mat1, mat2 = interface
    Z1 = float(get_Z(mat1))
    Z2 = float(get_Z(mat2))

    rng = np.random.default_rng(seed)

    t_lo, t_hi = 0.001, 2.0
    sigma_lo, sigma_hi = 0.05, 0.60
    r_lo, r_hi = 0.02, 0.50

    top_candidates = []
    best = {"score": -1.0}

    for mid in interlayer_candidates:
        Zmid = float(get_Z(mid))

        ts = rng.uniform(t_lo, t_hi, n_random_per_material)
        sigmas = rng.uniform(sigma_lo, sigma_hi, n_random_per_material)
        rs = rng.uniform(r_lo, r_hi, n_random_per_material)

        scores = interlayer_effect_vec(Z1, Zmid, Z2, ts, sigmas, rs)
        i_best = int(np.argmax(scores))

        local_best = {
            "score": float(scores[i_best]),
            "interlayer": mid,
            "Z_mid": Zmid,
            "thickness": float(ts[i_best]),
            "sigma": float(sigmas[i_best]),
            "roughness_r": float(rs[i_best]),
        }

        center = local_best.copy()
        for _ in range(refine_steps):
            t0 = center["thickness"]
            s0 = center["sigma"]
            r0 = center["roughness_r"]

            dt = 0.20 * (t_hi - t_lo)
            ds = 0.20 * (sigma_hi - sigma_lo)
            dr = 0.20 * (r_hi - r_lo)

            tmin, tmax = clamp(t0 - dt, t_lo, t_hi), clamp(t0 + dt, t_lo, t_hi)
            smin, smax = clamp(s0 - ds, sigma_lo, sigma_hi), clamp(s0 + ds, sigma_lo, sigma_hi)
            rmin, rmax = clamp(r0 - dr, r_lo, r_hi), clamp(r0 + dr, r_lo, r_hi)

            t_grid = np.linspace(tmin, tmax, refine_grid[0])
            s_grid = np.linspace(smin, smax, refine_grid[1])
            r_grid = np.linspace(rmin, rmax, refine_grid[2])

            best_here = center.copy()
            for t in t_grid:
                for s in s_grid:
                    for r in r_grid:
                        sc = interlayer_effect(Z1, Zmid, Z2, float(t), float(s), float(r))
                        if sc > best_here["score"]:
                            best_here = {
                                "score": float(sc),
                                "interlayer": mid,
                                "Z_mid": Zmid,
                                "thickness": float(t),
                                "sigma": float(s),
                                "roughness_r": float(r),
                            }
            center = best_here

        target = 0.90 * center["score"]
        rs_scan = np.linspace(0.0, 0.8, 161)
        ok = []
        for rr in rs_scan:
            sc = interlayer_effect(Z1, Zmid, Z2, center["thickness"], center["sigma"], float(rr))
            if sc >= target:
                ok.append(rr)
        r_allow = float(max(ok)) if ok else 0.0

        candidate = {
            "score": center["score"],
            "interlayer": center["interlayer"],
            "Z_mid": center["Z_mid"],
            "thickness": center["thickness"],
            "sigma": center["sigma"],
            "roughness_r": center["roughness_r"],
            "max_roughness_allowed_r": r_allow,
            "paper_support": 1,
            "sensitivity_penalty": 0.25,
        }
        top_candidates.append(candidate)

        if candidate["score"] > best.get("score", -1.0):
            best = candidate.copy()

    result = {
        "Interface": f"{mat1} / {mat2}",
        "Temperature_K": int(temperature_K),
        "Best_transmission_score": float(best["score"]),
        "Best_interlayer": best["interlayer"],
        "Optimal_Z_mid": float(best["Z_mid"]),
        "Optimal_thickness": float(best["thickness"]),
        "Optimal_disorder_sigma": float(best["sigma"]),
        "Optimal_roughness_r": float(best["roughness_r"]),
        "Max_roughness_allowed_r": float(best["max_roughness_allowed_r"]),
        "Notes": "Fast search (vectorized random + refine).",
    }

    top_candidates = sorted(top_candidates, key=lambda x: x["score"], reverse=True)
    return result, top_candidates


if __name__ == "__main__":
    interface = ("GaN", "Diamond")
    temperature_K = 300

    res, top_candidates = run_asde_interface_search(interface=interface, temperature_K=temperature_K)
    print("OK import + run:", res["Best_interlayer"], res["Best_transmission_score"])