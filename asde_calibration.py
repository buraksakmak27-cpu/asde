# asde_calibration.py
import math
import random
from typing import List, Tuple, Dict, Optional

from anchors_bank import get_anchors, Anchor


def _clamp(x: float, a: float, b: float) -> float:
    return max(a, min(b, x))


def fit_log_linear_mapping(
    anchors: List[Anchor],
    score_floor: float = 1e-6,
    transfer_downweight: float = 0.35,
) -> Tuple[float, float]:
    """
    Fit: log(TBR) = a + b*score   (b should be negative)
    Weighted least squares using anchor.score_hint as x.
    - For transfer anchors (interface mismatch), caller should pass already downweighted anchors,
      or we downweight based on process_family / interface externally.
    Returns (a,b).
    """
    if len(anchors) < 2:
        raise ValueError("Need at least 2 anchors to fit mapping.")

    xs = []
    ys = []
    ws = []

    for an in anchors:
        s = _clamp(float(an.score_hint), score_floor, 1.0 - 1e-9)
        tbr = max(float(an.tbr_m2K_per_GW), 1e-12)
        xs.append(s)
        ys.append(math.log(tbr))

        # simple weighting heuristic: record-like anchors slightly higher
        w = 1.0
        if "record" in an.process_family:
            w = 1.2
        if "transfer" in an.note.lower():
            w *= transfer_downweight
        ws.append(w)

    # Weighted least squares for a,b
    # minimize sum w*(y-(a+b*x))^2
    W = sum(ws)
    xbar = sum(w * x for w, x in zip(ws, xs)) / W
    ybar = sum(w * y for w, y in zip(ws, ys)) / W

    num = sum(w * (x - xbar) * (y - ybar) for w, x, y in zip(ws, xs, ys))
    den = sum(w * (x - xbar) ** 2 for w, x in zip(ws, xs))
    if den <= 1e-18:
        raise ValueError("Degenerate anchors: all score_hint nearly identical.")

    b = num / den
    a = ybar - b * xbar
    return a, b


def predict_tbr_from_score(score: float, a: float, b: float) -> float:
    s = _clamp(float(score), 1e-6, 1.0 - 1e-9)
    return math.exp(a + b * s)  # m^2 K/GW


def bootstrap_predict_tbr(
    interface: Tuple[str, str],
    score: float,
    n_boot: int = 250,
    allow_transfer: bool = True,
    seed: int = 7,
) -> Dict[str, float]:
    """
    Uses anchors_bank.get_anchors() and bootstraps mapping fit to estimate uncertainty.
    Returns mean, p10, p90, n_used
    """
    rng = random.Random(seed)

    # Get anchors
    anchors = get_anchors(interface, allow_transfer=allow_transfer)

    # Mark transfer anchors with a note so fitter downweights if desired
    # (simple rule: exact interface anchors normal, others add "transfer" note)
    exact = [a for a in anchors if a.interface == interface]
    transfer = [a for a in anchors if a.interface != interface]

    normalized: List[Anchor] = []
    normalized.extend(exact)
    for t in transfer:
        normalized.append(
            Anchor(
                interface=t.interface,
                process_family=t.process_family,
                tbr_m2K_per_GW=t.tbr_m2K_per_GW,
                score_hint=t.score_hint,
                thickness_nm=t.thickness_nm,
                note=(t.note + " | transfer"),
            )
        )

    if len(normalized) < 2:
        raise ValueError("Not enough anchors. Add more anchors to anchors_bank.py")

    preds = []
    for _ in range(n_boot):
        sample = [rng.choice(normalized) for __ in range(len(normalized))]
        a, b = fit_log_linear_mapping(sample)
        preds.append(predict_tbr_from_score(score, a, b))

    preds.sort()
    mean = sum(preds) / len(preds)
    p10 = preds[int(0.10 * (len(preds) - 1))]
    p90 = preds[int(0.90 * (len(preds) - 1))]
    return {
        "tbr_mean_m2K_per_GW": mean,
        "tbr_p10_m2K_per_GW": p10,
        "tbr_p90_m2K_per_GW": p90,
        "n_anchors_used": float(len(normalized)),
        "n_boot": float(n_boot),
    }