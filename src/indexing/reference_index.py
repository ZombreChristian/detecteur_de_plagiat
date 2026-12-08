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

from src.extraction.structured import STRUCTURE_VERSION
from src.tdr_rag.sections import classify_document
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
    """Ancien texte OCR d'un PDF scanné, à côté du PDF : « <nom>.ocr.txt »."""
    return path.with_name(path.stem + ".ocr.txt")


def _ocr_sidecar_json(path: Path) -> Path:
    """Texte OCR page par page avec confiance : « <nom>.ocr.json »."""
    return path.with_name(path.stem + ".ocr.json")


def _signature(path: Path) -> str:
    stat = path.stat()
    signature = f"{stat.st_size}:{int(stat.st_mtime)}"
    for sidecar, label in ((_ocr_sidecar(path), "ocr"), (_ocr_sidecar_json(path), "ocrj")):
        if sidecar.is_file():
            signature += f":{label}{int(sidecar.stat().st_mtime)}"
    return signature


def extract_structured_document(path: Path):
    """Document structuré (sections, pages, qualité) ; l'OCR produit est conservé à côté du PDF."""
    from src.extraction.structured import extract_structured

    return extract_structured(path, write_sidecar=True)


def extract_document(path: Path) -> str:
    """Texte à plat d'un PDF ou d'un DOCX (compatibilité avec l'ancien code)."""
    return extract_structured_document(path).plain_text()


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
    degraded: list[str] = []

    for path in sources:
        file_path = _relative_path(path)
        signature = _signature(path)
        existing = StudyDocument.objects.filter(file_path=file_path).first()

        # Fichier inchangé et déjà indexé avec sa structure : aucune relecture du PDF.
        if (
            existing
            and existing.is_reference
            and existing.embedding
            and existing.source_signature == signature
            and existing.embedding_model == MODEL_NAME
            and (existing.structure or {}).get("version") == STRUCTURE_VERSION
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
            structured = extract_structured_document(path)
        except Exception as exc:
            print(f"[index] Lecture impossible, document ignoré : {path.name} ({exc})")
            continue
        # Signature recalculée : l'OCR vient peut-être d'écrire « <nom>.ocr.json ».
        signature = _signature(path)
        extracted = structured.plain_text()
        cleaned = clean_text(extracted)
        quality = structured.quality or {}
        if len(cleaned) < MIN_TEXT_CHARS:
            scanned += 1
            print(
                f"[index] Pas de texte exploitable, document ignoré : {path.name} "
                f"(PDF scanné : installer Tesseract pour l'OCR automatique). "
                f"{'; '.join(quality.get('reasons', []))}"
            )
            continue
        if quality.get("status") in {"degrade", "inexploitable"}:
            degraded.append(path.name)
            print(
                f"[index] Qualité d'extraction « {quality['status']} » : {path.name} — "
                f"{'; '.join(quality.get('reasons', []))}"
            )
        sections = structured.sections()
        kind = classify_document(path.stem, extracted, sections)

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
                "structure": structured.to_dict(),
                "kind": kind,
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
                document.structure = item["structure"]
                document.document_kind = item["kind"]["kind"]
                document.document_kind_details = item["kind"]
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
        "degraded": len(degraded),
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
