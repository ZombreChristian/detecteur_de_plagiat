"""Extraction structurée des documents (PDF et DOCX).

Le texte n'est plus extrait « à plat » : chaque document devient une suite de
blocs (titre, paragraphe, élément de liste, ligne de tableau, entrée de
sommaire) qui conservent leur numéro de page lorsqu'il est connu. Les blocs
sont ensuite regroupés en sections (titre, niveau, chemin des titres parents,
pages de début et de fin).

- PDF : couche texte page par page (pypdf). Une page sans texte est lue par
  OCR (Tesseract) ; la qualité de chaque page est mesurée (confiance
  Tesseract, proportion de mots plausibles) et les pages vides ou mal
  reconnues sont signalées.
- DOCX : parcours du corps dans l'ordre (paragraphes ET tableaux), styles de
  titres, niveaux de plan, listes. Les numéros de page sont estimés à partir
  des sauts de page enregistrés par Word ; s'il n'y en a aucun, la page est
  « non disponible » (None).

`StructuredDocument.plain_text()` redonne un texte proche de l'ancien format,
utilisé pour la recherche lexicale et la compatibilité avec le reste du code.
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

MIN_TEXT_CHARS = 500
EMPTY_PAGE_CHARS = 20
STRUCTURE_VERSION = 1

BLOCK_KINDS = {"heading", "paragraph", "list", "table", "toc"}


@dataclass
class Block:
    text: str
    kind: str = "paragraph"
    page: int | None = None
    level: int = 0  # niveau de titre (1 = titre principal) ; 0 pour les autres blocs


@dataclass
class Section:
    index: int
    title: str
    level: int
    path: list[str]
    page_start: int | None
    page_end: int | None
    blocks: list[Block] = field(default_factory=list)
    theme: str = "autre"

    @property
    def text(self) -> str:
        return "\n".join(b.text for b in self.blocks if b.kind != "toc")

    def page_label(self) -> str:
        return page_label(self.page_start, self.page_end)


def page_label(start: int | None, end: int | None = None) -> str:
    if start is None:
        return "page non disponible"
    if end is None or end == start:
        return f"p. {start}"
    return f"p. {start}–{end}"


@dataclass
class StructuredDocument:
    source: str
    blocks: list[Block]
    page_count: int | None = None
    quality: dict = field(default_factory=dict)
    version: int = STRUCTURE_VERSION

    # ------------------------------------------------------------------
    def plain_text(self) -> str:
        """Texte à plat : un paragraphe par bloc, séparés par une ligne vide."""
        return "\n\n".join(b.text for b in self.blocks if b.text.strip())

    def sections(self) -> list[Section]:
        return build_sections(self.blocks)

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "source": self.source,
            "page_count": self.page_count,
            "quality": self.quality,
            "blocks": [
                [b.text, b.kind, b.page, b.level] for b in self.blocks
            ],
        }

    @classmethod
    def from_dict(cls, data: dict | None) -> "StructuredDocument | None":
        if not data or not isinstance(data, dict) or not data.get("blocks"):
            return None
        blocks = []
        for item in data["blocks"]:
            if isinstance(item, dict):
                blocks.append(Block(**item))
            else:
                text, kind, page, level = (list(item) + [None, None, None, None])[:4]
                blocks.append(Block(str(text or ""), kind or "paragraph", page, int(level or 0)))
        return cls(
            source=str(data.get("source") or ""),
            blocks=blocks,
            page_count=data.get("page_count"),
            quality=dict(data.get("quality") or {}),
            version=int(data.get("version") or STRUCTURE_VERSION),
        )


# ---------------------------------------------------------------------------
# Détection des titres
# ---------------------------------------------------------------------------
_NUMBERED_RE = re.compile(
    r"^\s*(?P<num>(?:[IVXLC]{1,6}|\d{1,2}(?:\.\d{1,2}){0,3}|[A-H])[\.\)\-–]?)\s+(?P<body>\S.{1,150})$"
)
_KEYWORD_RE = re.compile(
    r"^\s*(?:article|chapitre|section|partie|titre|annexe)\s+[\wIVX]+\b", re.I
)
_TOC_RE = re.compile(r"(?:\.{4,}|…{2,}|(?:\.\s){4,}|_{4,})\s*\d{1,4}\s*$")
_LIST_RE = re.compile(r"^\s*(?:[-–•▪◦●○■□➢►✓*+]|o\s|\(?[a-z]\)|\(?\d{1,2}\))\s*\S")
_SENTENCE_END_RE = re.compile(r"[.!?;:»\"]\s*$")

_HEADING_WORDS = (
    "contexte", "justification", "objectif", "objectifs", "methodologie", "approche",
    "demarche", "activites", "taches", "resultats attendus", "resultats", "livrables",
    "calendrier", "duree", "chronogramme", "zone", "perimetre", "beneficiaires",
    "cibles", "introduction", "conclusion", "recommandations", "resume", "sommaire",
    "profil", "mandat", "objet", "problematique", "presentation", "generalites",
)


def fold(value: str) -> str:
    """Minuscules sans accents (comparaisons robustes)."""
    normalized = unicodedata.normalize("NFKD", str(value or "")).casefold()
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def _numbering_level(num: str) -> int:
    num = num.rstrip(".)-–")
    if re.fullmatch(r"[IVXLC]+", num):
        return 1
    if re.fullmatch(r"[A-H]", num):
        return 2
    return min(4, num.count(".") + 1)


def heading_level(line: str) -> int:
    """Niveau de titre (1–4) si la ligne ressemble à un titre, sinon 0."""
    text = " ".join(line.split())
    if not text or len(text) > 160 or _TOC_RE.search(text):
        return 0
    if _LIST_RE.match(text) and not _NUMBERED_RE.match(text):
        return 0
    letters = [c for c in text if c.isalpha()]
    if len(letters) < 3:
        return 0
    ends_like_sentence = text.endswith((".", ";", ",")) and not text.endswith("..")
    match = _NUMBERED_RE.match(text)
    if match and not ends_like_sentence:
        body = match.group("body").strip()
        first = next((c for c in body if c.isalpha()), "")
        # « 1. le consultant devra … » n'est pas un titre ; « 1. Contexte » l'est.
        if first and first.isupper() and len(body.split()) <= 18:
            return _numbering_level(match.group("num"))
    if _KEYWORD_RE.match(text) and len(text.split()) <= 16 and not ends_like_sentence:
        return 1
    upper_ratio = sum(c.isupper() for c in letters) / len(letters)
    if upper_ratio > 0.85 and 2 <= len(text.split()) <= 14 and not ends_like_sentence:
        return 1
    folded = fold(text).rstrip(" :")
    if len(text) <= 80 and not ends_like_sentence and any(
        folded == word or folded.startswith(word + " ") or folded.endswith(" " + word)
        for word in _HEADING_WORDS
    ):
        return 2
    return 0


# ---------------------------------------------------------------------------
# Sections
# ---------------------------------------------------------------------------
def build_sections(blocks: list[Block]) -> list[Section]:
    """Regroupe les blocs en sections ; conserve l'ordre et la hiérarchie des titres."""
    sections: list[Section] = []
    stack: list[tuple[int, str]] = []
    current = Section(0, "Début du document", 1, ["Début du document"], None, None)

    def close(section: Section) -> None:
        if section.blocks:
            pages = [b.page for b in section.blocks if b.page is not None]
            if pages:
                section.page_start = section.page_start or min(pages)
                section.page_end = max(pages)
            section.index = len(sections)
            sections.append(section)

    for block in blocks:
        if block.kind == "heading":
            close(current)
            level = max(1, block.level or 1)
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, block.text.strip()))
            current = Section(
                0, block.text.strip(), level, [title for _, title in stack],
                block.page, block.page,
            )
            continue
        current.blocks.append(block)
    close(current)

    # Documents sans titres détectés : découpage en parties de taille régulière
    # pour que chaque partie reste repérable (pages) et comparable.
    if len(sections) <= 1 and sections and len(sections[0].text) > 6000:
        sections = _split_untitled(sections[0])

    from src.tdr_rag.sections import assign_theme

    for section in sections:
        section.theme = assign_theme(section.title, section.text, section.path)
    return sections


def _split_untitled(section: Section, size: int = 4000) -> list[Section]:
    parts: list[Section] = []
    chunk: list[Block] = []
    length = 0
    for block in section.blocks:
        chunk.append(block)
        length += len(block.text)
        if length >= size:
            parts.append(chunk)
            chunk, length = [], 0
    if chunk:
        parts.append(chunk)
    result = []
    for number, blocks in enumerate(parts, start=1):
        pages = [b.page for b in blocks if b.page is not None]
        title = f"Partie {number} (sans titre détecté)"
        result.append(Section(
            number - 1, title, 1, [title],
            min(pages) if pages else None, max(pages) if pages else None, blocks,
        ))
    return result


# ---------------------------------------------------------------------------
# Construction des blocs à partir de lignes de texte (PDF, OCR, texte brut)
# ---------------------------------------------------------------------------
def _running_lines(pages: list[list[str]]) -> set[str]:
    """Lignes répétées en haut/bas de la plupart des pages (en-têtes, pieds de page)."""
    if len(pages) < 4:
        return set()
    counter: Counter = Counter()
    for lines in pages:
        edge = [l for l in lines[:3] + lines[-3:] if l.strip()]
        keys = {re.sub(r"\d+", "#", fold(l)).strip() for l in edge}
        counter.update(k for k in keys if 3 <= len(k) <= 120)
    limit = max(3, int(0.5 * len(pages)))
    return {key for key, count in counter.items() if count >= limit}


def blocks_from_pages(page_texts: list[str], first_page: int = 1, with_pages: bool = True) -> list[Block]:
    """Convertit le texte de chaque page en blocs typés (titres, listes, paragraphes)."""
    pages = [[line.rstrip() for line in (text or "").splitlines()] for text in page_texts]
    running = _running_lines(pages)
    blocks: list[Block] = []
    for offset, lines in enumerate(pages):
        page = first_page + offset if with_pages else None
        paragraph: list[str] = []

        def flush() -> None:
            if paragraph:
                text = re.sub(r"\s+", " ", " ".join(paragraph)).strip()
                if text:
                    blocks.append(Block(text, "paragraph", page))
                paragraph.clear()

        for raw in lines:
            line = raw.strip()
            if not line:
                flush()
                continue
            if re.sub(r"\d+", "#", fold(line)).strip() in running:
                continue
            if re.fullmatch(r"(?:page\s*)?\d{1,4}(?:\s*/\s*\d{1,4})?", fold(line)):
                continue  # numéro de page isolé
            if _TOC_RE.search(line):
                flush()
                blocks.append(Block(line, "toc", page))
                continue
            level = heading_level(line)
            if level:
                flush()
                blocks.append(Block(line.rstrip(" :"), "heading", page, level))
                continue
            if _LIST_RE.match(line):
                flush()
                blocks.append(Block(line, "list", page))
                continue
            if blocks and blocks[-1].kind == "list" and not paragraph and line[:1].islower():
                blocks[-1].text += " " + line  # suite d'un élément de liste
                continue
            paragraph.append(line)
            if _SENTENCE_END_RE.search(line) and len(line) < 60:
                flush()  # ligne courte terminée : fin de paragraphe probable
        flush()
    return blocks


def structured_from_text(text: str, source: str = "") -> StructuredDocument:
    """Structure un texte déjà extrait (anciens index, texte collé, anciens fichiers OCR).

    Les sauts de page « \\f » éventuels donnent les numéros de page ; sinon
    les pages sont inconnues.
    """
    text = text or ""
    if "\f" in text:
        pages = text.split("\f")
        blocks = blocks_from_pages(pages, with_pages=True)
        page_count = len(pages)
    else:
        blocks = blocks_from_pages([text], with_pages=False)
        page_count = None
    return StructuredDocument(source=source, blocks=blocks, page_count=page_count,
                              quality={"status": "non_mesuree", "method": "texte"})


# ---------------------------------------------------------------------------
# Qualité d'extraction
# ---------------------------------------------------------------------------
_WORD_RE = re.compile(r"[^\W\d_]{2,}", re.UNICODE)
_VOWELS = set("aeiouyàâäéèêëîïôöùûü")


def valid_word_ratio(text: str) -> float:
    """Proportion de mots « plausibles » (lettres, voyelles, pas de bruit OCR)."""
    tokens = re.findall(r"\S+", text or "")
    if not tokens:
        return 0.0
    good = 0
    for token in tokens:
        word = token.strip(".,;:!?()[]«»\"'’-–")
        if not word:
            continue
        if word.isdigit():
            good += 1
            continue
        if _WORD_RE.fullmatch(word) and any(c in _VOWELS for c in word.lower()):
            if not re.search(r"(.)\1\1", word):
                good += 1
    return good / len(tokens)


def page_quality(page: int, text: str, method: str, ocr_confidence: float | None = None) -> dict:
    from src.tdr_rag import config

    chars = len((text or "").strip())
    ratio = valid_word_ratio(text)
    status = "ok"
    reasons = []
    if chars < EMPTY_PAGE_CHARS:
        status = "vide"
        reasons.append("page vide ou presque vide")
    else:
        if ocr_confidence is not None and ocr_confidence < config.OCR_MIN_CONFIDENCE:
            status = "douteuse"
            reasons.append(f"confiance OCR {ocr_confidence:.0f}/100")
        if ratio < config.OCR_MIN_VALID_WORD_RATIO and chars >= 80:
            status = "douteuse"
            reasons.append(f"{ratio:.0%} de mots plausibles")
    return {
        "page": page, "method": method, "chars": chars,
        "valid_word_ratio": round(ratio, 3),
        "ocr_confidence": None if ocr_confidence is None else round(ocr_confidence, 1),
        "status": status, "reasons": reasons,
    }


def summarize_quality(pages: list[dict], method: str) -> dict:
    """Statut global : ok | degrade | inexploitable, avec les raisons lisibles."""
    total = len(pages)
    empty = [p["page"] for p in pages if p["status"] == "vide"]
    doubtful = [p["page"] for p in pages if p["status"] == "douteuse"]
    chars = sum(p["chars"] for p in pages)
    confidences = [p["ocr_confidence"] for p in pages if p.get("ocr_confidence") is not None]
    reasons = []
    status = "ok"
    if total:
        bad_share = (len(empty) + len(doubtful)) / total
        if doubtful:
            reasons.append(f"{len(doubtful)} page(s) mal reconnue(s) : {_pages_list(doubtful)}")
        if empty:
            reasons.append(f"{len(empty)} page(s) vide(s) ou illisible(s) : {_pages_list(empty)}")
        if chars < MIN_TEXT_CHARS or bad_share >= 0.5:
            status = "inexploitable"
        elif bad_share >= 0.2 or len(doubtful) >= 3:
            status = "degrade"
    elif chars < MIN_TEXT_CHARS:
        status = "inexploitable"
    if status == "inexploitable":
        reasons.insert(0, "document trop dégradé pour une analyse fiable")
    return {
        "status": status,
        "method": method,
        "page_count": total,
        "chars": chars,
        "empty_pages": empty,
        "doubtful_pages": doubtful,
        "mean_ocr_confidence": round(sum(confidences) / len(confidences), 1) if confidences else None,
        "reasons": reasons,
        "pages": pages,
    }


def _pages_list(pages: list[int]) -> str:
    shown = ", ".join(str(p) for p in pages[:12])
    return shown + (" …" if len(pages) > 12 else "")


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------
def _ocr_sidecars(path: Path) -> tuple[Path, Path]:
    return path.with_name(path.stem + ".ocr.json"), path.with_name(path.stem + ".ocr.txt")


def _read_ocr_sidecar(path: Path) -> list[dict] | None:
    """Pages OCR déjà produites : .ocr.json (pages + confiance) ou ancien .ocr.txt."""
    json_path, txt_path = _ocr_sidecars(path)
    if json_path.is_file():
        try:
            data = json.loads(json_path.read_text(encoding="utf-8"))
            return [dict(p) for p in data.get("pages", [])]
        except (OSError, ValueError):
            pass
    if txt_path.is_file():
        text = txt_path.read_text(encoding="utf-8", errors="replace")
        if "\f" in text:
            return [{"page": i, "text": t, "confidence": None}
                    for i, t in enumerate(text.split("\f"), start=1)]
        # Ancien format : pages non séparées, numéros de page inconnus.
        return [{"page": None, "text": text, "confidence": None}]
    return None


def _write_ocr_sidecar(path: Path, pages: list[dict]) -> None:
    json_path, _ = _ocr_sidecars(path)
    try:
        json_path.write_text(
            json.dumps({"version": 1, "pages": pages}, ensure_ascii=False), encoding="utf-8"
        )
    except OSError:
        pass


def extract_pdf(path: Path, *, use_sidecar: bool = True, write_sidecar: bool = False) -> StructuredDocument:
    import logging

    from pypdf import PdfReader

    logging.getLogger("pypdf").setLevel(logging.ERROR)
    reader = PdfReader(str(path))
    texts: list[str] = []
    for page in reader.pages:
        try:
            texts.append((page.extract_text() or "").strip())
        except Exception:
            texts.append("")
    page_count = len(texts)
    total_chars = sum(len(t) for t in texts)

    # PDF entièrement scanné : OCR de tout le document (ou fichier déjà produit).
    if total_chars < MIN_TEXT_CHARS:
        sidecar = _read_ocr_sidecar(path) if use_sidecar else None
        if sidecar is None:
            sidecar = ocr_pages(path, range(page_count))
            if sidecar is not None and write_sidecar:
                _write_ocr_sidecar(path, sidecar)
        if sidecar is None:
            quality = summarize_quality(
                [page_quality(i + 1, t, "texte") for i, t in enumerate(texts)], "texte"
            )
            quality["reasons"].insert(0, "PDF scanné et OCR indisponible (Tesseract absent)")
            quality["status"] = "inexploitable"
            return StructuredDocument(str(path), blocks_from_pages(texts), page_count, quality)
        if len(sidecar) == 1 and sidecar[0].get("page") is None:
            text = sidecar[0]["text"]
            quality = summarize_quality(
                [page_quality(0, text, "ocr_ancien_format")], "ocr"
            )
            quality["page_count"] = page_count
            quality["reasons"].append(
                "texte OCR ancien format : numéros de page non disponibles "
                "(supprimer le fichier .ocr.txt pour relancer l'OCR)"
            )
            for p in quality["pages"]:
                p["page"] = None
            return StructuredDocument(str(path), blocks_from_pages([text], with_pages=False),
                                      page_count, quality)
        pages = sorted(sidecar, key=lambda p: p["page"])
        quality = summarize_quality(
            [page_quality(p["page"], p["text"], "ocr", p.get("confidence")) for p in pages], "ocr"
        )
        return StructuredDocument(str(path), blocks_from_pages([p["text"] for p in pages]),
                                  page_count, quality)

    # PDF avec couche texte : les pages sans texte sont lues par OCR une à une.
    empty_pages = [i for i, t in enumerate(texts) if len(t) < EMPTY_PAGE_CHARS]
    ocr_results = {}
    if empty_pages and len(empty_pages) < page_count:
        recovered = ocr_pages(path, empty_pages) or []
        ocr_results = {p["page"] - 1: p for p in recovered}
    page_reports = []
    for index, text in enumerate(texts):
        if index in ocr_results and len(ocr_results[index]["text"].strip()) > len(text):
            texts[index] = ocr_results[index]["text"]
            page_reports.append(page_quality(index + 1, texts[index], "ocr",
                                             ocr_results[index].get("confidence")))
        else:
            page_reports.append(page_quality(index + 1, text, "texte"))
    method = "mixte" if ocr_results else "texte"
    return StructuredDocument(str(path), blocks_from_pages(texts), page_count,
                              summarize_quality(page_reports, method))


def ocr_pages(path: Path, indexes) -> list[dict] | None:
    """OCR des pages demandées (index à partir de 0) ; None si Tesseract est indisponible."""
    from src.extraction.ocr import ocr_pdf_pages, ocr_unavailable_reason

    if ocr_unavailable_reason() is not None:
        return None
    return ocr_pdf_pages(path, list(indexes))


# ---------------------------------------------------------------------------
# DOCX
# ---------------------------------------------------------------------------
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _docx_heading_level(paragraph, text: str) -> int:
    style = fold(getattr(paragraph.style, "name", "") or "")
    match = re.search(r"(?:heading|titre)\s*(\d)", style)
    if match:
        return max(1, min(4, int(match.group(1))))
    if style in {"title", "titre"}:
        return 1
    ppr = paragraph._p.pPr
    if ppr is not None:
        outline = ppr.find(f"{_W}outlineLvl")
        if outline is not None:
            try:
                return max(1, min(4, int(outline.get(f"{_W}val")) + 1))
            except (TypeError, ValueError):
                pass
    level = heading_level(text)
    if level:
        return level
    runs = [r for r in paragraph.runs if r.text.strip()]
    if runs and all(r.bold for r in runs) and len(text) <= 120 and not text.endswith("."):
        return 2
    return 0


def _docx_is_list(paragraph) -> bool:
    style = fold(getattr(paragraph.style, "name", "") or "")
    if "list" in style or "liste" in style or "puce" in style:
        return True
    ppr = paragraph._p.pPr
    return ppr is not None and ppr.find(f"{_W}numPr") is not None


def _page_breaks(element, rendered: bool) -> int:
    """Sauts de page d'un élément.

    Word enregistre les sauts calculés à l'affichage (lastRenderedPageBreak),
    y compris après un saut manuel : on utilise ceux-là s'ils existent dans le
    document, sinon les sauts de page manuels (pour ne pas compter deux fois).
    """
    if rendered:
        return sum(1 for node in element.iter(f"{_W}lastRenderedPageBreak"))
    return sum(1 for node in element.iter(f"{_W}br") if node.get(f"{_W}type") == "page")


def extract_docx(path: Path) -> StructuredDocument:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    document = Document(str(path))
    body = document.element.body
    rendered = next(body.iter(f"{_W}lastRenderedPageBreak"), None) is not None
    has_breaks = _page_breaks(body, rendered) > 0
    page = 1
    blocks: list[Block] = []
    for child in body.iterchildren():
        if child.tag == f"{_W}p":
            paragraph = Paragraph(child, document)
            text = paragraph.text.strip()
            current_page = page if has_breaks else None
            page += _page_breaks(child, rendered)
            if not text:
                continue
            level = _docx_heading_level(paragraph, text)
            if level:
                blocks.append(Block(" ".join(text.split()), "heading", current_page, level))
            elif _TOC_RE.search(text) or fold(getattr(paragraph.style, "name", "")).startswith(("toc", "tm ")):
                blocks.append(Block(text, "toc", current_page))
            elif _docx_is_list(paragraph):
                blocks.append(Block(text, "list", current_page))
            else:
                blocks.append(Block(text, "paragraph", current_page))
        elif child.tag == f"{_W}tbl":
            table = Table(child, document)
            current_page = page if has_breaks else None
            page += _page_breaks(child, rendered)
            seen = set()
            for row in table.rows:
                cells = []
                for cell in row.cells:
                    value = cell.text.strip()
                    if value and (not cells or cells[-1] != value):  # cellules fusionnées
                        cells.append(value)
                line = " | ".join(cells)
                if line and line not in seen:
                    seen.add(line)
                    blocks.append(Block(line, "table", current_page))

    # En-têtes et pieds de page : regroupés à la fin dans une section dédiée.
    extra = []
    for section in document.sections:
        for container in (section.header, section.footer):
            for paragraph in container.paragraphs:
                text = paragraph.text.strip()
                if text and text not in extra:
                    extra.append(text)
    if extra:
        blocks.append(Block("En-têtes et pieds de page", "heading", None, 1))
        blocks.extend(Block(text, "paragraph", None) for text in extra)

    page_count = page if has_breaks else None
    chars = sum(len(b.text) for b in blocks)
    quality = {
        "status": "ok" if chars >= MIN_TEXT_CHARS else "inexploitable",
        "method": "docx",
        "page_count": page_count,
        "chars": chars,
        "empty_pages": [],
        "doubtful_pages": [],
        "mean_ocr_confidence": None,
        "reasons": [] if has_breaks else ["numéros de page non disponibles dans ce fichier Word"],
        "pages": [],
    }
    if chars < MIN_TEXT_CHARS:
        quality["reasons"].insert(0, "document presque vide")
    return StructuredDocument(str(path), blocks, page_count, quality)


def extract_structured(path: Path, *, write_sidecar: bool = False) -> StructuredDocument:
    """Point d'entrée unique : PDF ou DOCX → document structuré."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return extract_pdf(path, write_sidecar=write_sidecar)
    if suffix == ".docx":
        return extract_docx(path)
    raise ValueError("Format non pris en charge. Utilisez un fichier DOCX ou PDF.")


__all__ = [
    "Block", "Section", "StructuredDocument", "extract_structured", "extract_pdf",
    "extract_docx", "structured_from_text", "build_sections", "heading_level",
    "page_label", "valid_word_ratio", "summarize_quality", "page_quality", "fold",
]
