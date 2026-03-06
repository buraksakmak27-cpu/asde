import argparse
import os
import subprocess
import glob
import time

def newest_file(pattern: str):
    files = glob.glob(pattern)
    if not files:
        return None
    files.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    return files[0]

def run(cmd):
    print("\n$ " + " ".join(cmd))
    subprocess.check_call(cmd)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--m1", default="GaN")
    ap.add_argument("--m2", default="Diamond")
    ap.add_argument("--T", type=int, default=300)
    ap.add_argument("--finalists", nargs="+", default=["SiC", "B4C"])
    ap.add_argument("--n_mc", type=int, default=2500)
    ap.add_argument("--skip_step13", action="store_true")
    args = ap.parse_args()

    m1, m2 = args.m1.strip(), args.m2.strip()
    T = int(args.T)
    finalists = args.finalists
    outdir = os.path.join(os.getcwd(), "outputs")
    os.makedirs(outdir, exist_ok=True)

    # 1) STEP-9
    run(["python", "step9_sweeps.py",
         "--m1", m1, "--m2", m2,
         "--T", str(T),
         "--finalists", *finalists,
         "--n_mc", str(args.n_mc)
    ])

    thickness_csv = newest_file(os.path.join(outdir, f"step9_thickness_sweep_{m1}_{m2}_*.csv"))
    if not thickness_csv:
        raise RuntimeError("No step9 thickness sweep CSV found.")

    print(f"\n[info] Using thickness CSV: {thickness_csv}")

    # 2) STEP-13 (optional)
    if not args.skip_step13:
        # NOTE: your step13 script currently hardcodes interface inside.
        # We run it anyway for now; next upgrade is to parameterize step13 too.
        # If you want it fully parametric, tell me and I’ll patch step13 like we did step9.
        run(["python", "step13_multilayer.py", "--m1", m1, "--m2", m2, "--T", str(T)])

    # 3) STEP-12.3 report (MD)
    run(["python", "report_step12.py", thickness_csv])

    md_report = newest_file(os.path.join(outdir, f"step12_report_{m1}_{m2}.md"))
    if not md_report:
        # fallback: older naming
        md_report = newest_file(os.path.join(outdir, "step12_report_*.md"))
    if not md_report:
        raise RuntimeError("No step12 report md found.")

    print(f"[info] Using MD report: {md_report}")

    # 4) MD -> PDF
    run(["python", "md_to_pdf.py", md_report])

    pdf_report = md_report.replace(".md", ".pdf")
    if not os.path.exists(pdf_report):
        pdf_report = newest_file(os.path.join(outdir, "step12_report_*.pdf"))

    if not pdf_report:
        raise RuntimeError("No PDF report produced.")

    # Summary (we print what we can)
    print("\n==============================")
    print("✅ ASDE ONE-SHOT DONE")
    print("==============================")
    print(f"Interface: {m1} / {m2} @ {T} K")
    print(f"Finalists: {', '.join(finalists)}")
    print(f"Thickness CSV: {thickness_csv}")
    print(f"Report PDF: {pdf_report}")

if __name__ == "__main__":
    main()