"""Extraction structurée : titres, listes, tableaux, pages, qualité OCR, nature des documents."""
import shutil

import pytest

from src.extraction.structured import (
    blocks_from_pages, build_sections, extract_structured, heading_level, structured_from_text,
    summarize_quality, page_quality, valid_word_ratio,
)
from src.tdr_rag.sections import assign_theme, classify_document

FR_TEXT = (
    "Le présent rapport décrit la situation des coopératives agricoles de la région. "
    "La méthodologie repose sur une enquête auprès des ménages et des entretiens."
)


def test_heading_detection_rules():
    assert heading_level("1. Contexte et justification") == 1
    assert heading_level("2.1 Objectif général") == 2
    assert heading_level("III. MÉTHODOLOGIE") == 1
    assert heading_level("MÉTHODOLOGIE DE L'ÉTUDE") == 1
    assert heading_level("1. le consultant devra produire un rapport détaillé.") == 0
    assert heading_level("Introduction ............................ 3") == 0  # sommaire
    assert heading_level("- les taux de couverture cibles") == 0  # élément de liste


def test_themes_of_sections():
    assert assign_theme("2.2 Objectifs spécifiques") == "objectifs"
    assert assign_theme("4. Méthodologie et approche") == "methodologie"
    assert assign_theme("7. Produits livrables") == "livrables"
    assert assign_theme("8. Durée et chronogramme") == "calendrier"
    assert assign_theme("Zone d'intervention") == "zone"
    assert assign_theme("Bénéficiaires et groupes cibles") == "beneficiaires"
    assert assign_theme("3. Résultats attendus") == "resultats"
    assert assign_theme("Contexte") == "contexte"
    assert assign_theme("Justification de l'étude") == "justification"
    assert assign_theme("Description des tâches") == "activites"
    assert assign_theme("Section sans titre", "L'objectif général est de… Les objectifs spécifiques sont…") == "objectifs"


def test_pages_sections_and_running_headers_from_text_pages():
    pages = [
        "MINISTÈRE DE L'ÉCONOMIE\n1. Contexte\n" + FR_TEXT + "\nPage 1",
        "MINISTÈRE DE L'ÉCONOMIE\n2. Objectifs\n- Analyser la filière.\n- Proposer des actions.\nPage 2",
        "MINISTÈRE DE L'ÉCONOMIE\n3. Méthodologie\n" + FR_TEXT + "\nPage 3",
        "MINISTÈRE DE L'ÉCONOMIE\n4. Livrables\nUn rapport final sera remis.\nPage 4",
    ]
    blocks = blocks_from_pages(pages)
    assert not any("MINISTÈRE" in b.text for b in blocks)  # en-tête répété retiré
    sections = build_sections(blocks)
    titles = [(s.title, s.page_start, s.theme) for s in sections]
    assert ("2. Objectifs", 2, "objectifs") in titles
    assert ("3. Méthodologie", 3, "methodologie") in titles
    objectives = next(s for s in sections if s.title == "2. Objectifs")
    assert [b.kind for b in objectives.blocks] == ["list", "list"]


def test_form_feed_text_keeps_page_numbers():
    doc = structured_from_text("1. Contexte\n" + FR_TEXT + "\f2. Méthodologie\n" + FR_TEXT)
    sections = doc.sections()
    assert sections[0].page_start == 1 and sections[-1].page_start == 2


def test_docx_structure_order_tables_lists_and_pages(tmp_path):
    docx = pytest.importorskip("docx")
    from docx.enum.text import WD_BREAK

    document = docx.Document()
    document.add_heading("Termes de référence", level=0)
    document.add_heading("1. Contexte", level=1)
    document.add_paragraph(FR_TEXT)
    document.add_paragraph("Analyser la filière maïs.", style="List Bullet")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text, table.cell(0, 1).text = "Phase", "Durée"
    table.cell(1, 0).text, table.cell(1, 1).text = "Collecte", "20 jours"
    document.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    document.add_heading("2. Livrables", level=1)
    document.add_paragraph("Un rapport final validé sera remis au commanditaire du projet.")
    path = tmp_path / "tdr.docx"
    document.save(path)

    doc = extract_structured(path)
    kinds = [(b.kind, b.text) for b in doc.blocks]
    # Ordre conservé : le tableau est entre la liste et le saut de page.
    assert kinds.index(("list", "Analyser la filière maïs.")) < kinds.index(("table", "Phase | Durée"))
    sections = {s.title: s for s in doc.sections()}
    assert sections["1. Contexte"].page_start == 1
    assert sections["2. Livrables"].page_start == 2
    assert sections["2. Livrables"].theme == "livrables"
    assert doc.quality["method"] == "docx"


def _pdf_with_text(path, pages):
    canvas = pytest.importorskip("reportlab.pdfgen.canvas")
    c = canvas.Canvas(str(path))
    for lines in pages:
        y = 800
        for line in lines:
            c.drawString(60, y, line)
            y -= 18
        c.showPage()
    c.save()


def test_text_pdf_keeps_pages_and_sections(tmp_path):
    path = tmp_path / "tdr.pdf"
    body = [FR_TEXT[i:i + 90] for i in range(0, len(FR_TEXT), 90)] * 3
    _pdf_with_text(path, [["1. Contexte"] + body, ["2. Objectifs spécifiques"] + body])
    doc = extract_structured(path)
    sections = {s.title: s for s in doc.sections()}
    assert sections["2. Objectifs spécifiques"].page_start == 2
    assert doc.quality["status"] == "ok" and doc.quality["method"] == "texte"


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="Tesseract non installé")
def test_scanned_pdf_is_ocr_read_with_quality_and_pages(tmp_path):
    from PIL import Image, ImageDraw, ImageFont

    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 34)
    except OSError:
        pytest.skip("police DejaVuSans absente")
    page1 = Image.new("L", (1240, 1754), 255)
    draw = ImageDraw.Draw(page1)
    lines = ["1. Contexte et justification", "Le ministère souhaite analyser la filière",
             "du maïs dans la région du Centre-Est.", "2. Objectifs de l'étude",
             "Identifier les contraintes de transformation", "et proposer des actions prioritaires."] * 3
    for i, line in enumerate(lines):
        draw.text((100, 120 + i * 70), line, fill=0, font=font)
    blank = Image.new("L", (1240, 1754), 255)
    path = tmp_path / "scan.pdf"
    page1.save(path, save_all=True, append_images=[blank], resolution=150)

    doc = extract_structured(path, write_sidecar=True)
    quality = doc.quality
    assert quality["method"] == "ocr"
    assert quality["page_count"] == 2
    assert quality["empty_pages"] == [2]
    assert quality["mean_ocr_confidence"] is not None
    assert "maïs" in doc.plain_text() or "mais" in doc.plain_text()
    assert any(s.page_start == 1 for s in doc.sections())
    assert (tmp_path / "scan.ocr.json").is_file()  # OCR conservé pour les fois suivantes


def test_ocr_noise_is_flagged_as_degraded():
    noise = "xqz! rrrr ~~ |||| qqq w3# zzk ll1 ;; vvb " * 20
    assert valid_word_ratio(noise) < 0.5
    assert valid_word_ratio(FR_TEXT) > 0.9
    pages = [page_quality(i, noise, "ocr", 41.0) for i in range(1, 5)] + [page_quality(5, FR_TEXT * 3, "ocr", 92.0)]
    quality = summarize_quality(pages, "ocr")
    assert quality["status"] == "inexploitable"
    assert quality["doubtful_pages"] == [1, 2, 3, 4]
    assert "trop dégradé" in quality["reasons"][0]


def test_document_kind_classification():
    tdr = ("TERMES DE RÉFÉRENCE pour le recrutement d'un consultant. Le consultant devra réaliser "
           "l'étude. Profil du consultant : économiste. Durée de la mission : 30 jours. Livrables attendus.")
    report = ("RAPPORT FINAL de l'étude. Résumé exécutif. L'étude a permis de montrer que… "
              "Conclusions et recommandations. Liste des sigles.")
    assert classify_document("TDR_etude_mais", tdr)["kind"] == "TDR"
    assert classify_document("Rapport final etude mais", report)["kind"] == "RAPPORT_FINAL"
    other = classify_document("Note de calcul plomberie", "Dimensionnement des canalisations d'eau froide.")
    assert other["kind"] == "AUTRE" and other["confidence"] == "faible"
