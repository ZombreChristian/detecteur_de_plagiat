"""Aperçu des livrables : conversion Word -> PDF -> images (contrôle de mise en page)."""
import subprocess
import sys
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent
PREVIEW = HERE / "preview"
PREVIEW.mkdir(exist_ok=True)

PS = r"""
$ErrorActionPreference = "Stop"
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open("__DOCX__", $false, $true)
    $doc.Fields.Update() | Out-Null
    if ($doc.TablesOfContents.Count -gt 0) { $doc.TablesOfContents.Item(1).Update() }
    $doc.Repaginate()
    $doc.SaveAs([ref]"__PDF__", [ref]17)
    Write-Output ("PAGES=" + $doc.ComputeStatistics(2))
    $doc.Close(0)
} finally {
    $word.Quit()
}
"""


def convert(docx_path: Path, pages=None):
    pdf_path = PREVIEW / (docx_path.stem + ".pdf")
    script = PS.replace("__DOCX__", str(docx_path)).replace("__PDF__", str(pdf_path))
    script_file = PREVIEW / "convert.ps1"
    script_file.write_text(script, encoding="utf-8-sig")
    result = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script_file)],
        capture_output=True, text=True,
    )
    print(result.stdout.strip())
    if result.returncode != 0:
        print(result.stderr[-2000:])
        raise SystemExit(1)

    document = pymupdf.open(pdf_path)
    print(f"{pdf_path.name}: {document.page_count} pages")
    for index in pages or range(min(4, document.page_count)):
        page = document.load_page(index)
        pix = page.get_pixmap(dpi=110)
        out = PREVIEW / f"{docx_path.stem}_p{index + 1}.png"
        pix.save(out)
        print("  ", out.name)


if __name__ == "__main__":
    target = Path(sys.argv[1]).resolve()
    pages = [int(x) for x in sys.argv[2:]] or None
    convert(target, [p - 1 for p in pages] if pages else None)
