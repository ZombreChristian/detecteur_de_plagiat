"""Construction et lecture de l'index documentaire PostgreSQL.

Le corpus de référence (donnees/documents) est indexé une fois :
PDF/DOCX -> extraction -> nettoyage -> embedding -> PostgreSQL.

Les fichiers envoyés par les utilisateurs restent des candidats temporaires et
ne sont jamais ajoutés automatiquement à la base de référence.
"""
from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path
from typing import Any

import numpy as np
from django.core.management import call_command
from django.db import transaction
from django.utils import timezone

ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = ROOT / "frontend"
if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0, str(FRONTEND_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "frontend.settings")

from src.extraction.extract_docx import extract_docx
from src.preprocessing.clean_text import clean_text
from src.similarity.model_manager import MODEL_NAME, get_model


# Base documentaire unique : tous les documents réels (TDR, rapports d'étude et
# livrables d'études) sont rangés dans un même dossier et un même registre.
# Le corpus synthétique d'origine est archivé dans donnees/_archive_synthetique.
DOCUMENTS_DIR = ROOT / "donnees" / "documents"
DOCUMENT_TYPE = "DOCUMENT"
SUPPORTED_SUFFIXES = {".pdf", ".docx"}
# En dessous de ce nombre de caractères, le PDF est considéré comme scanné
# (images sans couche texte) : il ne peut pas être comparé sans OCR.
MIN_TEXT_CHARS = 500

# Conservé pour compatibilité : les deux contrôles utilisent la même base.
CORPUS = {
    "duplicate": (DOCUMENTS_DIR, DOCUMENT_TYPE),
    "plagiarism": (DOCUMENTS_DIR, DOCUMENT_TYPE),
}


def setup_django() -> None:
    import django

    django.setup()


def ensure_database_schema() -> None:
    """Applique les migrations Django nécessaires pour le registre/index."""
    setup_django()
    call_command("migrate", interactive=False, verbosity=0)


def _source_documents() -> list[Path]:
    if not DOCUMENTS_DIR.exists():
        return []
    return [
        path for path in sorted(DOCUMENTS_DIR.rglob("*"))
        if path.is_file()
        and path.suffix.lower() in SUPPORTED_SUFFIXES
        # Fichiers verrous temporaires de Word (« ~$… ») : ce ne sont pas des documents.
        and not path.name.startswith("~$")
    ]


def _relative_path(path: Path) -> str:
    return path.resolve().relative_to(ROOT.resolve()).as_posix()


def _hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _ocr_sidecar(path: Path) -> Path:
    """Texte OCR d'un PDF scanné, déposé à côté du PDF : « <nom>.ocr.txt »."""
    return path.with_name(path.stem + ".ocr.txt")


def _signature(path: Path) -> str:
    stat = path.stat()
    signature = f"{stat.st_size}:{int(stat.st_mtime)}"
    sidecar = _ocr_sidecar(path)
    if sidecar.is_file():
        signature += f":ocr{int(sidecar.stat().st_mtime)}"
    return signature


def extract_document(path: Path) -> str:
    """Texte d'un PDF (page par page) ou d'un DOCX (paragraphes et tableaux)."""
    if path.suffix.lower() == ".docx":
        return extract_docx(path)
    import logging

    from pypdf import PdfReader

    logging.getLogger("pypdf").setLevel(logging.ERROR)
    pages = []
    for page in PdfReader(str(path)).pages:
        try:
            text = (page.extract_text() or "").strip()
        except Exception:
            text = ""
        if text:
            pages.append(text)
    text = "\n\n".join(pages)
    if len(text.strip()) >= MIN_TEXT_CHARS:
        return text
    # PDF scanné (pas de couche texte) : texte OCR déjà produit, sinon OCR
    # automatique avec Tesseract, enregistré à côté du PDF pour les fois suivantes.
    sidecar = _ocr_sidecar(path)
    if sidecar.is_file():
        return sidecar.read_text(encoding="utf-8", errors="replace")
    from src.extraction.ocr import ocr_pdf, ocr_unavailable_reason

    reason = ocr_unavailable_reason()
    if reason:
        print(f"[index] OCR impossible pour {path.name} : {reason}.")
        return text
    print(f"[index] PDF scanné, OCR en cours (une seule fois) : {path.name} …")
    text = ocr_pdf(path)
    if len(text.strip()) >= MIN_TEXT_CHARS:
        try:
            sidecar.write_text(text, encoding="utf-8")
        except OSError:
            pass
    return text


def index_reference_corpus(force: bool = False) -> dict[str, int]:
    """Indexe les documents de référence et évite tout recalcul inutile."""
    ensure_database_schema()

    from detector.models import StudyDocument

    sources = _source_documents()
    if not sources:
        raise RuntimeError(f"Aucun document PDF ou DOCX trouvé dans {DOCUMENTS_DIR}.")

    model = get_model()
    pending: list[dict[str, Any]] = []
    kept_paths: list[str] = []
    seen_hashes: dict[str, str] = {}
    skipped = scanned = duplicates = 0

    for path in sources:
        file_path = _relative_path(path)
        signature = _signature(path)
        existing = StudyDocument.objects.filter(file_path=file_path).first()

        # Fichier inchangé et déjà indexé : aucune relecture du PDF.
        if (
            existing
            and existing.is_reference
            and existing.embedding
            and existing.source_signature == signature
            and existing.embedding_model == MODEL_NAME
            and not force
        ):
            if existing.content_hash in seen_hashes:
                duplicates += 1
                continue
            seen_hashes[existing.content_hash] = file_path
            kept_paths.append(file_path)
            skipped += 1
            continue

        try:
            extracted = extract_document(path)
        except Exception as exc:
            print(f"[index] Lecture impossible, document ignoré : {path.name} ({exc})")
            continue
        cleaned = clean_text(extracted)
        if len(cleaned) < MIN_TEXT_CHARS:
            scanned += 1
            print(
                f"[index] Pas de texte exploitable, document ignoré : {path.name} "
                f"(PDF scanné : installer Tesseract pour l'OCR automatique, "
                f"ou déposer {_ocr_sidecar(path).name})"
            )
            continue

        content_hash = _hash_text(cleaned)
        if content_hash in seen_hashes:
            duplicates += 1
            print(f"[index] Doublon exact de {Path(seen_hashes[content_hash]).name}, ignoré : {path.name}")
            continue
        seen_hashes[content_hash] = file_path
        kept_paths.append(file_path)

        pending.append(
            {
                "file_path": file_path,
                "title": path.stem,
                "extracted_text": extracted,
                "cleaned_text": cleaned,
                "content_hash": content_hash,
                "signature": signature,
                "existing": existing,
            }
        )

    # Toute référence qui n'est pas un document actuel du dossier est désactivée :
    # cela retire du registre l'ancien corpus synthétique (TDR / rapports générés),
    # les fichiers supprimés, les PDF scannés et les doublons. Rien n'est effacé.
    stale_count = (
        StudyDocument.objects.filter(is_reference=True)
        .exclude(file_path__in=kept_paths)
        .update(is_reference=False, status="Hors de la base documentaire")
    )

    if pending:
        embeddings = model.encode(
            [item["cleaned_text"] for item in pending],
            batch_size=16,
            normalize_embeddings=True,
            show_progress_bar=False,
            convert_to_numpy=True,
        )
        with transaction.atomic():
            for item, vector in zip(pending, embeddings):
                document = item["existing"] or StudyDocument(file_path=item["file_path"])
                document.title = item["title"]
                document.document_type = DOCUMENT_TYPE
                document.file_path = item["file_path"]
                document.is_reference = True
                document.extracted_text = item["extracted_text"]
                document.cleaned_text = item["cleaned_text"]
                document.embedding = [float(v) for v in np.asarray(vector, dtype=np.float32)]
                document.embedding_model = MODEL_NAME
                document.content_hash = item["content_hash"]
                document.source_signature = item["signature"]
                document.indexed_at = timezone.now()
                document.status = "Référence indexée"
                document.save()

    return {
        "created_or_updated": len(pending),
        "skipped": skipped,
        "total": len(sources),
        "indexed": len(kept_paths),
        "scanned": scanned,
        "duplicates": duplicates,
        "deactivated": stale_count,
    }


def ensure_reference_index() -> dict[str, int]:
    """Vérifie systématiquement le corpus, ses empreintes et le modèle d'embedding."""
    return index_reference_corpus(force=False)


def load_reference_documents(kind: str):
    """Charge la base documentaire (identique pour le contrôle TDR et le contrôle rapport)."""
    setup_django()

    from detector.models import StudyDocument

    rows = list(StudyDocument.objects.filter(is_reference=True).order_by("id"))
    rows = [row for row in rows if row.cleaned_text and row.embedding]
    if not rows:
        raise RuntimeError("Aucun document indexé dans la base documentaire.")

    embeddings = np.asarray([row.embedding for row in rows], dtype=np.float32)
    embeddings /= np.maximum(np.linalg.norm(embeddings, axis=1, keepdims=True), 1e-12)
    return rows, embeddings
