"""
export_report.py
----------------
Makes Word (.docx) and PDF copies of reports/management_report.md.
Needs pandoc (and LibreOffice for the PDF). Not part of the main system:
the system itself only needs Python.

    python tools/export_report.py
"""

import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(PROJECT_DIR, "reports", "management_report.md")
DOCX = os.path.join(PROJECT_DIR, "reports", "Management_Report.docx")


def widen_tables(markdown):
    """Give each table column a width that matches its longest cell, by
    writing that many dashes in the separator line (pandoc reads this)."""
    lines = markdown.split("\n")
    output = []
    i = 0
    while i < len(lines):
        if lines[i].startswith("|") and i + 1 < len(lines) and lines[i + 1].startswith("|---"):
            block = [lines[i]]
            j = i + 2
            while j < len(lines) and lines[j].startswith("|"):
                block.append(lines[j])
                j += 1
            cells = [row.strip("|").split(" | ") for row in block]
            widths = [max(16, min(45, max(len(row[c].strip()) if c < len(row) else 0 for row in cells)))
                      for c in range(len(cells[0]))]
            output.append(block[0])
            output.append("|" + "|".join("-" * w for w in widths) + "|")
            output.extend(block[1:])
            i = j
        else:
            output.append(lines[i])
            i += 1
    return "\n".join(output)


def make_reference_docx(folder):
    """Pandoc's default styles with 11 pt body text and 10 pt table and list text."""
    ref = os.path.join(folder, "ref.docx")
    with open(ref, "wb") as f:
        f.write(subprocess.run(["pandoc", "--print-default-data-file", "reference.docx"],
                               check=True, capture_output=True).stdout)
    unpacked = os.path.join(folder, "ref")
    with zipfile.ZipFile(ref) as z:
        z.extractall(unpacked)
    styles_path = os.path.join(unpacked, "word", "styles.xml")
    with open(styles_path, encoding="utf-8") as f:
        styles = f.read()
    styles = styles.replace('<w:sz w:val="24" />\n        <w:szCs w:val="24" />',
                            '<w:sz w:val="22" />\n        <w:szCs w:val="22" />', 1)
    styles = styles.replace(
        '<w:spacing w:before="36" w:after="36" />\n    </w:pPr>\n  </w:style>',
        '<w:spacing w:before="20" w:after="20" />\n    </w:pPr>\n'
        '    <w:rPr><w:sz w:val="20" /><w:szCs w:val="20" /></w:rPr>\n  </w:style>', 1)
    with open(styles_path, "w", encoding="utf-8") as f:
        f.write(styles)
    os.remove(ref)
    with zipfile.ZipFile(ref, "w", zipfile.ZIP_DEFLATED) as z:
        for root, _, files in os.walk(unpacked):
            for name in files:
                full = os.path.join(root, name)
                z.write(full, os.path.relpath(full, unpacked))
    return ref


def main():
    if shutil.which("pandoc") is None:
        print("pandoc is not installed - cannot export.")
        sys.exit(1)
    with open(SOURCE, encoding="utf-8") as f:
        markdown = widen_tables(f.read())
    with tempfile.TemporaryDirectory() as tmp:
        md_path = os.path.join(tmp, "report.md")
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(markdown)
        ref = make_reference_docx(tmp)
        subprocess.run(["pandoc", md_path, "-o", DOCX, "--reference-doc", ref, "--columns", "40"], check=True)
    print("Saved", DOCX)
    office = shutil.which("soffice") or shutil.which("libreoffice")
    if office:
        subprocess.run([office, "--headless", "--convert-to", "pdf", "--outdir",
                        os.path.dirname(DOCX), DOCX], check=True, capture_output=True)
        print("Saved", DOCX.replace(".docx", ".pdf"))
    else:
        print("LibreOffice not found - PDF skipped (open the .docx and 'Save as PDF').")


if __name__ == "__main__":
    main()
