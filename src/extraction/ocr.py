"""OCR des PDF scannés (pages sans couche texte).

Utilise Tesseract (moteur OCR, à installer séparément avec la langue française)
via pytesseract, et pypdfium2 pour convertir les pages du PDF en images.

Tesseract est recherché, dans l'ordre :
  1. la variable d'environnement TESSERACT_CMD (chemin complet de tesseract.exe) ;
  2. le PATH ;
  3. les emplacements d'installation habituels sous Windows.
"""
from __future__ import annotations

import os
import shutil
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

OCR_LANG = os.getenv("OCR_LANG", "fra")
OCR_DPI = int(os.getenv("OCR_DPI", "200"))

_WINDOWS_CANDIDATES = [
    Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
    Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
    Path.home() / "AppData" / "Local" / "Programs" / "Tesseract-OCR" / "tesseract.exe",
]


@lru_cache(maxsize=1)
def tesseract_command() -> str | None:
    """Chemin de l'exécutable Tesseract, ou None s'il est introuvable."""
    configured = os.getenv("TESSERACT_CMD", "").strip()
    if configured and Path(configured).is_file():
        return configured
    found = shutil.which("tesseract")
    if found:
        return found
    for candidate in _WINDOWS_CANDIDATES:
        if candidate.is_file():
            return str(candidate)
    return None


def ocr_unavailable_reason() -> str | None:
    """Explication lisible si l'OCR ne peut pas fonctionner, sinon None."""
    try:
        import pypdfium2  # noqa: F401
        import pytesseract  # noqa: F401
    except ImportError:
        return "bibliothèques OCR absentes : lancer « pip install -r requirements.txt »"
    command = tesseract_command()
    if command is None:
        return (
            "Tesseract n'est pas installé (voir le README, « Installer Tesseract »), "
            "ou son chemin n'est pas indiqué dans TESSERACT_CMD"
        )
    import pytesseract

    pytesseract.pytesseract.tesseract_cmd = command
    try:
        languages = pytesseract.get_languages(config="")
    except Exception as exc:  # pragma: no cover - dépend de l'installation
        return f"Tesseract ne répond pas ({exc})"
    if OCR_LANG not in languages:
        return (
            f"la langue « {OCR_LANG} » n'est pas installée dans Tesseract "
            "(réinstaller Tesseract en cochant la langue French)"
        )
    return None


def _read_page(image) -> dict:
    """Texte d'une image de page et confiance moyenne de Tesseract (0–100)."""
    import pytesseract

    data = pytesseract.image_to_data(
        image, lang=OCR_LANG, output_type=pytesseract.Output.DICT
    )
    lines: dict[tuple, list[str]] = {}
    confidences = []
    for i, word in enumerate(data.get("text", [])):
        word = (word or "").strip()
        if not word:
            continue
        try:
            conf = float(data["conf"][i])
        except (TypeError, ValueError):
            conf = -1.0
        if conf >= 0:
            confidences.append(conf)
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        lines.setdefault(key, []).append(word)
    text_lines, previous = [], None
    for key in sorted(lines):
        if previous is not None and key[:2] != previous[:2]:
            text_lines.append("")  # nouveau paragraphe : ligne vide
        text_lines.append(" ".join(lines[key]))
        previous = key
    return {
        "text": "\n".join(text_lines).strip(),
        "confidence": round(sum(confidences) / len(confidences), 1) if confidences else None,
    }


def ocr_pdf_pages(path: Path, indexes: list[int] | None = None) -> list[dict]:
    """OCR page par page avec numéro de page et confiance.

    Renvoie [{"page": n (à partir de 1), "text": …, "confidence": 0–100 | None}].
    """
    import pypdfium2 as pdfium
    import pytesseract

    pytesseract.pytesseract.tesseract_cmd = tesseract_command()
    pdf = pdfium.PdfDocument(str(path))
    if indexes is None:
        indexes = list(range(len(pdf)))
    indexes = [i for i in indexes if 0 <= i < len(pdf)]
    scale = OCR_DPI / 72
    workers = max(1, min(4, os.cpu_count() or 1))
    results: list[dict] = []
    with ThreadPoolExecutor(workers) as executor:
        for start in range(0, len(indexes), workers):
            batch_indexes = indexes[start:start + workers]
            images = [pdf[i].render(scale=scale).to_pil().convert("L") for i in batch_indexes]
            for index, page in zip(batch_indexes, executor.map(_read_page, images)):
                results.append({"page": index + 1, **page})
    pdf.close()
    return results


def ocr_pdf(path: Path, progress=None) -> str:
    """Texte OCR de toutes les pages d'un PDF (ancien format, sans numéros de page).

    Conservé pour compatibilité : le moteur utilise désormais ocr_pdf_pages()."""
    import pypdfium2 as pdfium
    import pytesseract

    pytesseract.pytesseract.tesseract_cmd = tesseract_command()
    pdf = pdfium.PdfDocument(str(path))
    scale = OCR_DPI / 72
    workers = max(1, min(4, os.cpu_count() or 1))

    def read(image):
        return pytesseract.image_to_string(image, lang=OCR_LANG)

    # Les pages sont converties par petits lots (pdfium n'est pas thread-safe)
    # puis lues en parallèle : la mémoire reste limitée même pour 100+ pages.
    texts = []
    with ThreadPoolExecutor(workers) as executor:
        for start in range(0, len(pdf), workers):
            batch = [
                pdf[index].render(scale=scale).to_pil().convert("L")
                for index in range(start, min(start + workers, len(pdf)))
            ]
            texts.extend(executor.map(read, batch))
    page_count = len(pdf)
    pdf.close()
    if progress:
        progress(page_count)
    return "\n\n".join(text.strip() for text in texts if text.strip())
