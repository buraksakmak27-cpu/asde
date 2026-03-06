# materials_db.py
# Expanded materials database for ASDE STEP-10
# Acoustic impedance values are rough engineering estimates
# Z = density * sound_velocity  (Rayl)

from dataclasses import dataclass
from typing import Dict

@dataclass(frozen=True)
class Material:
    name: str
    Z: float  # acoustic impedance (Rayl)


# ----------------------------------------------------
# MATERIAL DATABASE
# ----------------------------------------------------

MATERIALS: Dict[str, Material] = {

    # ---- endpoints ----
    "GaN": Material("GaN", 3.0e7),
    "Diamond": Material("Diamond", 6.0e7),

    # ------------------------------------------------
    # Carbides
    # ------------------------------------------------
    "SiC": Material("SiC", 4.2e7),
    "B4C": Material("B4C", 4.4e7),
    "TiC": Material("TiC", 4.8e7),
    "ZrC": Material("ZrC", 5.0e7),
    "HfC": Material("HfC", 5.3e7),
    "TaC": Material("TaC", 5.1e7),
    "WC": Material("WC", 5.6e7),
    "Mo2C": Material("Mo2C", 4.9e7),
    "NbC": Material("NbC", 4.7e7),
    "VC": Material("VC", 4.5e7),
    "Cr3C2": Material("Cr3C2", 4.6e7),
    "Fe3C": Material("Fe3C", 4.2e7),

    # ------------------------------------------------
    # Nitrides
    # ------------------------------------------------
    "AlN": Material("AlN", 3.2e7),
    "BN": Material("BN", 2.5e7),
    "Si3N4": Material("Si3N4", 2.6e7),
    "TiN": Material("TiN", 4.5e7),
    "ZrN": Material("ZrN", 4.8e7),
    "HfN": Material("HfN", 5.0e7),
    "TaN": Material("TaN", 4.9e7),
    "VN": Material("VN", 4.6e7),
    "NbN": Material("NbN", 4.7e7),
    "CrN": Material("CrN", 4.4e7),
    "ScN": Material("ScN", 3.8e7),

    # ------------------------------------------------
    # Borides
    # ------------------------------------------------
    "TiB2": Material("TiB2", 5.4e7),
    "ZrB2": Material("ZrB2", 5.6e7),
    "HfB2": Material("HfB2", 5.8e7),
    "CrB2": Material("CrB2", 5.1e7),
    "NbB2": Material("NbB2", 5.3e7),
    "TaB2": Material("TaB2", 5.4e7),

    # ------------------------------------------------
    # Oxides
    # ------------------------------------------------
    "SiOx_amorphous": Material("SiOx_amorphous", 1.5e7),
    "SiO2": Material("SiO2", 1.6e7),
    "Al2O3": Material("Al2O3", 3.0e7),
    "HfO2": Material("HfO2", 3.6e7),
    "ZrO2": Material("ZrO2", 3.4e7),
    "TiO2": Material("TiO2", 3.2e7),
    "MgO": Material("MgO", 2.7e7),
    "ZnO": Material("ZnO", 2.9e7),

    # ------------------------------------------------
    # Carbon-like
    # ------------------------------------------------
    "DLC_proxy": Material("DLC_proxy", 2.8e7),
    "aC_amorphous": Material("aC_amorphous", 2.3e7),
    "Graphene": Material("Graphene", 2.0e7),

    # ------------------------------------------------
    # 2D materials
    # ------------------------------------------------
    "MoS2": Material("MoS2", 2.1e7),
    "WS2": Material("WS2", 2.2e7),

    # ------------------------------------------------
    # Metals
    # ------------------------------------------------
    "Ti": Material("Ti", 2.7e7),
    "Cr": Material("Cr", 3.9e7),
    "W": Material("W", 5.7e7),
    "Mo": Material("Mo", 5.3e7),
    "Ni": Material("Ni", 4.6e7),
    "Cu": Material("Cu", 4.2e7),
    "Pt": Material("Pt", 5.0e7),
    "Au": Material("Au", 4.8e7),
    "Al": Material("Al", 1.7e7),
}


def get_Z(material_name: str) -> float:
    if material_name not in MATERIALS:
        raise KeyError(f"Unknown material: {material_name}")
    return MATERIALS[material_name].Z


# ----------------------------------------------------
# Material classification (used by optimizer/reporting)
# ----------------------------------------------------

INTERLAYER_CLASS = {}

for m in MATERIALS:
    if m in ["GaN", "Diamond"]:
        INTERLAYER_CLASS[m] = "endpoint"

    elif m in ["SiC","B4C","TiC","ZrC","HfC","TaC","WC","Mo2C","NbC","VC","Cr3C2","Fe3C"]:
        INTERLAYER_CLASS[m] = "carbide"

    elif m in ["AlN","BN","Si3N4","TiN","ZrN","HfN","TaN","VN","NbN","CrN","ScN"]:
        INTERLAYER_CLASS[m] = "nitride"

    elif m in ["TiB2","ZrB2","HfB2","CrB2","NbB2","TaB2"]:
        INTERLAYER_CLASS[m] = "boride"

    elif m in ["SiOx_amorphous","SiO2","Al2O3","HfO2","ZrO2","TiO2","MgO","ZnO"]:
        INTERLAYER_CLASS[m] = "oxide"

    elif m in ["DLC_proxy","aC_amorphous","Graphene"]:
        INTERLAYER_CLASS[m] = "carbon"

    elif m in ["MoS2","WS2"]:
        INTERLAYER_CLASS[m] = "2D"

    else:
        INTERLAYER_CLASS[m] = "metal"


def get_interlayer_class(material_name: str) -> str:
    if material_name not in INTERLAYER_CLASS:
        return "unknown"
    return INTERLAYER_CLASS[material_name]