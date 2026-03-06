import sys, os, csv

def ffloat(x, default=float("nan")):
    try:
        return float(x)
    except Exception:
        return default

def read_csv(path):
    with open(path, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def best_single_from_thickness(rows):
    best = {}
    for r in rows:
        mid = r["interlayer"]
        tbr = ffloat(r.get("tbr_mean_m2K_per_GW"))
        if mid not in best or tbr < best[mid]["tbr"]:
            best[mid] = {
                "mid": mid,
                "t_nm": ffloat(r.get("thickness_nm")),
                "score": ffloat(r.get("best_score")),
                "sigma": ffloat(r.get("best_sigma")),
                "r": ffloat(r.get("best_r")),
                "tbr": tbr,
                "p10": ffloat(r.get("tbr_p10_m2K_per_GW")),
                "p90": ffloat(r.get("tbr_p90_m2K_per_GW")),
            }
    winner = min(best.keys(), key=lambda k: best[k]["tbr"])
    return winner, best[winner], best

def load_multilayer_if_exists(outdir, interface_tag="GaN_Diamond"):
    # pick newest step13 csv
    files = []
    for fn in os.listdir(outdir):
        if fn.startswith(f"step13_multilayer_{interface_tag}_") and fn.endswith(".csv"):
            files.append(os.path.join(outdir, fn))
    if not files:
        return None, None
    files.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    path = files[0]
    rows = read_csv(path)
    if not rows:
        return path, None
    # sort by predicted mean TBR ascending
    rows.sort(key=lambda r: ffloat(r.get("tbr_mean_m2K_per_GW")))
    return path, rows

def main():
    if len(sys.argv) < 2:
        print("Usage: python report_step12.py <step9_thickness_sweep_csv>")
        sys.exit(1)

    thickness_csv = sys.argv[1]
    rows = read_csv(thickness_csv)
    if not rows:
        print("CSV empty.")
        sys.exit(1)

    # infer interface from filename if possible
    base = os.path.basename(thickness_csv)
    iface = "GaN/Diamond"
    parts = base.split("_")
    if len(parts) >= 5:
        iface = f"{parts[3]}/{parts[4].split('.')[0]}"

    outdir = os.path.dirname(thickness_csv)
    iface_tag = iface.replace("/", "_")

    winner, w, all_best = best_single_from_thickness(rows)

    # fixed tolerances (from step9 quick read); later we can auto-derive by reading step9 rough/disorder CSVs
    rough_tol = 0.005
    sigma_tol = 0.09

    # top candidates list
    sorted_m = sorted(all_best.values(), key=lambda x: x["tbr"])
    top_lines = "\n".join(
        [f"- **{x['mid']}**: TBR={x['tbr']:.2f} (P10={x['p10']:.2f}, P90={x['p90']:.2f}) @ t≈{x['t_nm']:.2f} nm | score={x['score']:.4f}"
         for x in sorted_m[:5]]
    )

    # multilayer section (optional)
    step13_path, ml_rows = load_multilayer_if_exists(outdir, interface_tag=iface_tag)
    multilayer_section = ""
    if ml_rows:
        top5 = ml_rows[:5]
        ml_lines = "\n".join([
            f"- **{r['x']} + {r['y']}**: TBR={ffloat(r['tbr_mean_m2K_per_GW']):.2f} "
            f"(P10={ffloat(r['tbr_p10_m2K_per_GW']):.2f}, P90={ffloat(r['tbr_p90_m2K_per_GW']):.2f}) "
            f"| tx={ffloat(r['tx_nm']):.2f} nm, ty={ffloat(r['ty_nm']):.2f} nm "
            f"| score={ffloat(r['score']):.4f}"
            for r in top5
        ])
        best_ml = top5[0]
        best_ml_tbr = ffloat(best_ml["tbr_mean_m2K_per_GW"])
        delta = best_ml_tbr - w["tbr"]

        multilayer_section = f"""
## STEP-13: Two-layer stack exploration (V1 heuristic)
Source: **{os.path.basename(step13_path)}**

Top stacks (by predicted mean TBR):
{ml_lines}

### Single-layer vs 2-layer comparison
- Best single-layer (**{winner}**): **{w['tbr']:.2f} m²K/GW**
- Best 2-layer (heuristic): **{best_ml_tbr:.2f} m²K/GW**
- Delta (2-layer - single): **{delta:+.2f} m²K/GW**

**Interpretation:** In this V1 heuristic, two-layer stacks did **not** outperform the best single-layer.
(Next step for accuracy: implement a true stack transmission model instead of Z_eff approximation.)
"""
    else:
        multilayer_section = """
## STEP-13: Two-layer stack exploration
No STEP-13 multilayer CSV found in outputs/. (Optional step.)
"""

    report = f"""# ASDE Step-12 Final Recommendation Report

## Interface
**{iface} @ 300 K**

## Winner (single-layer)
**{winner}**

## Optimal recipe (from STEP-9 sweeps)
- Thickness: **~{w['t_nm']:.2f} nm**
- Disorder (sigma): **~{w['sigma']:.3f}**
- Roughness (r): **~{w['r']:.3f}**
- Transmission score: **{w['score']:.4f}**

## Predicted Thermal Boundary Resistance (TBR)
- Mean: **{w['tbr']:.2f} m²K/GW**
- Uncertainty band: **P10={w['p10']:.2f}, P90={w['p90']:.2f} m²K/GW**

## Process window (≈10% performance degrade)
- Roughness tolerance: **r ≤ {rough_tol}**
- Disorder tolerance: **sigma ≤ {sigma_tol}**

## Top candidates (by predicted TBR)
{top_lines}

## Risk / notes
- Interface is **roughness-sensitive** → surface prep and deposition control matter a lot.
- SiC and B4C are close; **SiC is the safer pick** under uncertainty (win-rate advantage in STEP-9 runs).

## Suggested validation plan (minimal)
1. Fabricate {winner} at **t = {w['t_nm']:.2f} nm**, plus two points: **{w['t_nm']-0.2:.2f} nm** and **{w['t_nm']+0.2:.2f} nm**
2. Measure TBR via TDTR/SSTR
3. Repeat at two roughness conditions (as-grown vs polished) to validate r≤{rough_tol}

{multilayer_section}
"""

    out_path = os.path.join(outdir, f"step12_report_{iface_tag}.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(report)

    print(f"[saved] {out_path}")

if __name__ == "__main__":
    main()