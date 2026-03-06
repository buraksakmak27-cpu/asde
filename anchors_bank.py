# anchors_bank.py (STEP-11 improved + canonical interface fix)

from dataclasses import dataclass
from typing import List, Optional, Tuple

__all__ = ["Anchor", "ANCHORS", "canonical_interface", "get_anchors", "anchors_summary"]


@dataclass(frozen=True)
class Anchor:
    """
    A paper anchor that ties a proxy score to a physical TBR.

    interface: ("GaN","Diamond")  (order-insensitive via canonicalization)
    process_family: "bonded", "direct_growth", "carbide_interlayer" ...
    tbr_m2K_per_GW: paper reported (or derived) TBR
    score_hint: expected proxy score for this anchor condition
    thickness_nm: optional
    weight: relative trust/importance in calibration (1.0 = strong, 0.1 = weak prior)
    temp_K: optional
    source: optional (doi / short ref)
    note: free text
    """
    interface: Tuple[str, str]
    process_family: str
    tbr_m2K_per_GW: float
    score_hint: float
    thickness_nm: Optional[float] = None
    weight: float = 1.0
    temp_K: Optional[float] = 300.0
    source: str = ""
    note: str = ""


def canonical_interface(interface: Tuple[str, str]) -> Tuple[str, str]:
    """
    Order-insensitive interface key:
    ('GaN','Diamond') == ('Diamond','GaN')
    """
    return tuple(sorted(interface))


# =====================================================
# Anchor bank
# =====================================================

ANCHORS: List[Anchor] = [

    # =====================================================
    # Xu et al. – Hybrid SAB bonded GaN/Diamond
    # (Strong anchors for GaN/Diamond bonding regime)
    # =====================================================

    Anchor(
        interface=("GaN", "Diamond"),
        process_family="bonded_SiOx_ultrathin",
        tbr_m2K_per_GW=8.3,
        score_hint=0.80,
        thickness_nm=2.5,
        weight=1.0,
        note="Hybrid SAB ultrathin layer"
    ),
    Anchor(
        interface=("GaN", "Diamond"),
        process_family="bonded_SiOx_ultrathin",
        tbr_m2K_per_GW=18.0,
        score_hint=0.55,
        thickness_nm=3.1,
        weight=1.0,
        note="Hybrid SAB intermediate thickness"
    ),
    Anchor(
        interface=("GaN", "Diamond"),
        process_family="bonded_SiOx_ultrathin",
        tbr_m2K_per_GW=26.0,
        score_hint=0.40,
        thickness_nm=4.2,
        weight=1.0,
        note="Hybrid SAB thicker interlayer"
    ),
    Anchor(
        interface=("GaN", "Diamond"),
        process_family="bonded_SiOx_ultrathin",
        tbr_m2K_per_GW=34.0,
        score_hint=0.20,
        thickness_nm=5.3,
        weight=1.0,
        note="Hybrid SAB thick interlayer"
    ),

    # =====================================================
    # Typical GaN/Diamond bonding literature range
    # (Useful but weaker than paper-specific curve)
    # =====================================================

    Anchor(
        interface=("GaN", "Diamond"),
        process_family="bonded_generic",
        tbr_m2K_per_GW=15.0,
        score_hint=0.65,
        thickness_nm=2.0,
        weight=0.6,
        note="Typical bonded interface literature range"
    ),
    Anchor(
        interface=("GaN", "Diamond"),
        process_family="bonded_generic",
        tbr_m2K_per_GW=22.0,
        score_hint=0.45,
        thickness_nm=3.0,
        weight=0.6,
        note="Typical bonded interface literature mid-range"
    ),
    Anchor(
        interface=("GaN", "Diamond"),
        process_family="bonded_generic",
        tbr_m2K_per_GW=40.0,
        score_hint=0.15,
        thickness_nm=5.0,
        weight=0.5,
        note="Typical thicker bonding layer"
    ),

    # =====================================================
    # Aller et al. – Diamond / AlGaN carbide interlayer
    # IMPORTANT: Not the same interface as GaN/Diamond.
    # Use as WEAK priors only when allow_transfer=True.
    # =====================================================

    Anchor(
        interface=("Diamond", "AlGaN"),
        process_family="carbide_interlayer_record",
        tbr_m2K_per_GW=3.4,
        score_hint=0.92,
        thickness_nm=2.0,
        weight=0.15,
        note="B4C interlayer record-low TBR (transfer prior only)"
    ),
    Anchor(
        interface=("Diamond", "AlGaN"),
        process_family="carbide_interlayer",
        tbr_m2K_per_GW=3.7,
        score_hint=0.88,
        thickness_nm=2.0,
        weight=0.15,
        note="SiC interlayer record-ish (transfer prior only)"
    ),
    Anchor(
        interface=("Diamond", "AlGaN"),
        process_family="carbide_interlayer",
        tbr_m2K_per_GW=6.1,
        score_hint=0.72,
        thickness_nm=2.0,
        weight=0.12,
        note="B4C interlayer (higher Al fraction) (transfer prior only)"
    ),
    Anchor(
        interface=("Diamond", "AlGaN"),
        process_family="carbide_interlayer",
        tbr_m2K_per_GW=8.4,
        score_hint=0.60,
        thickness_nm=2.0,
        weight=0.12,
        note="SiC interlayer mid-range (transfer prior only)"
    ),
    Anchor(
        interface=("Diamond", "AlGaN"),
        process_family="direct_growth_baseline",
        tbr_m2K_per_GW=21.6,
        score_hint=0.25,
        weight=0.10,
        note="Direct growth baseline (transfer prior only)"
    ),
]


# =====================================================
# Interface filtering
# =====================================================

def get_anchors(interface: Tuple[str, str], allow_transfer: bool = False) -> List[Anchor]:
    """
    Returns anchors for an interface (order-insensitive).
    If allow_transfer=True, include related-system anchors as WEAK priors.
    Related rule: share at least one endpoint with the target interface.
    """
    interface_c = canonical_interface(interface)

    exact = [x for x in ANCHORS if canonical_interface(x.interface) == interface_c]
    if not allow_transfer:
        return exact

    related: List[Anchor] = []
    for x in ANCHORS:
        if canonical_interface(x.interface) == interface_c:
            continue

        x_if = canonical_interface(x.interface)
        if (x_if[0] in interface_c) or (x_if[1] in interface_c):
            related.append(x)

    return exact + related


def anchors_summary(interface: Tuple[str, str]) -> str:
    interface_c = canonical_interface(interface)

    exact = [x for x in ANCHORS if canonical_interface(x.interface) == interface_c]
    rel = [
        x for x in ANCHORS
        if canonical_interface(x.interface) != interface_c
        and (
            canonical_interface(x.interface)[0] in interface_c
            or canonical_interface(x.interface)[1] in interface_c
        )
    ]

    def wsum(lst: List[Anchor]) -> float:
        return float(sum(a.weight for a in lst))

    return (
        f"Anchors summary for {interface} (canonical={interface_c}):\n"
        f"  exact: {len(exact)} (weight sum={wsum(exact):.2f})\n"
        f"  related-eligible: {len(rel)} (weight sum={wsum(rel):.2f})\n"
    )


if __name__ == "__main__":
    print(anchors_summary(("GaN", "Diamond")))
    print(anchors_summary(("Diamond", "GaN")))