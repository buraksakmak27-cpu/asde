# md_to_pdf.py
import os
import re
import sys
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

def wrap_line(text, font_name, font_size, max_width):
    """Simple word-wrap for ReportLab."""
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if stringWidth(test, font_name, font_size) <= max_width:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines

def md_to_plain_lines(md_text):
    lines = md_text.splitlines()
    out = []
    for ln in lines:
        ln = ln.rstrip()

        # headings
        if ln.startswith("# "):
            out.append(("H1", ln[2:].strip()))
            continue
        if ln.startswith("## "):
            out.append(("H2", ln[3:].strip()))
            continue

        # bullets
        if ln.startswith("- "):
            out.append(("BULLET", "• " + ln[2:].strip()))
            continue

        # numbered list "1. ..."
        if re.match(r"^\d+\.\s+", ln):
            out.append(("NORMAL", ln.strip()))
            continue

        # bold **text** -> just remove markers
        ln = ln.replace("**", "")

        # empty line -> spacer
        if ln.strip() == "":
            out.append(("SPACER", ""))
        else:
            out.append(("NORMAL", ln.strip()))
    return out

def render_pdf(md_path):
    with open(md_path, "r", encoding="utf-8") as f:
        md = f.read()

    items = md_to_plain_lines(md)

    out_pdf = os.path.splitext(md_path)[0] + ".pdf"

    c = canvas.Canvas(out_pdf, pagesize=A4)
    width, height = A4

    margin_x = 54
    margin_top = 54
    margin_bottom = 54
    y = height - margin_top

    def new_page():
        nonlocal y
        c.showPage()
        y = height - margin_top

    max_width = width - 2 * margin_x

    # fonts
    FONT_H1 = ("Helvetica-Bold", 16)
    FONT_H2 = ("Helvetica-Bold", 13)
    FONT_N  = ("Helvetica", 11)

    for kind, text in items:
        if kind == "SPACER":
            y -= 10
            if y < margin_bottom:
                new_page()
            continue

        if kind == "H1":
            font, size = FONT_H1
            c.setFont(font, size)
            y -= 6
            if y < margin_bottom:
                new_page()
            c.drawString(margin_x, y, text)
            y -= 18
            continue

        if kind == "H2":
            font, size = FONT_H2
            c.setFont(font, size)
            if y < margin_bottom:
                new_page()
            c.drawString(margin_x, y, text)
            y -= 14
            continue

        # NORMAL / BULLET
        font, size = FONT_N
        c.setFont(font, size)

        wrapped = wrap_line(text, font, size, max_width)
        for wline in wrapped:
            if y < margin_bottom:
                new_page()
                c.setFont(font, size)
            c.drawString(margin_x, y, wline)
            y -= 14

    c.save()
    print(f"[saved] {out_pdf}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python md_to_pdf.py <report.md>")
        raise SystemExit(1)
    render_pdf(sys.argv[1])