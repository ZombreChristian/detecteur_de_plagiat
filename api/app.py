"""API FastAPI du moteur de détection de plagiat et de doublons."""

from contextlib import asynccontextmanager
from pathlib import Path
import html
import os
import re
import tempfile
import time

import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool
from docx import Document
from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / "frontend" / ".env")

from src.indexing.reference_index import (
    ensure_reference_index,
    load_reference_documents,
)
from src.passages.passage_engine import analyze_document_pair, adjusted_hybrid_score
from src.similarity.contextual_engine import analyze_context
from src.preprocessing.clean_text import clean_text
from src.similarity.model_manager import get_model, get_model_info
from src.similarity.relative_similarity import RelativeIndex
from src.similarity import report_verbatim


THRESHOLDS = {"plagiarism": 0.10}  # seuil indicatif du cahier des charges
LEXICAL_WEIGHT = float(os.getenv("SIMILARITY_LEXICAL_WEIGHT", "0.30"))
SEMANTIC_WEIGHT = float(os.getenv("SIMILARITY_SEMANTIC_WEIGHT", "0.70"))
TOP_SOURCES = int(os.getenv("SIMILARITY_REFERENCE_TOP_K", "10"))
TOP_PASSAGE_SOURCES = int(os.getenv("SIMILARITY_PASSAGE_TOP_K", "5"))

if abs((LEXICAL_WEIGHT + SEMANTIC_WEIGHT) - 1.0) > 1e-6:
    raise RuntimeError("SIMILARITY_LEXICAL_WEIGHT + SIMILARITY_SEMANTIC_WEIGHT doit être égal à 1.0")

_REFERENCE_CACHE = {}


def read_document(path: Path) -> str:
    try:
        if path.suffix.lower() == ".pdf":
            reader = PdfReader(str(path))
            pages_text = []
            for page in reader.pages:
                page_text = (page.extract_text() or "").strip()
                if page_text:
                    pages_text.append(page_text)
            text = "\n\n".join(pages_text)
            if len(text.strip()) < 500:
                # PDF scanné : OCR si Tesseract est disponible.
                from src.extraction.ocr import ocr_pdf, ocr_unavailable_reason

                if ocr_unavailable_reason() is None:
                    text = ocr_pdf(path)
            return text
        doc = Document(path)
    except Exception as exc:
        raise HTTPException(400, f"Document DOCX invalide : {exc}")

    parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            if any(cells):
                parts.append(" | ".join(cells))
    return "\n\n".join(parts)


def _build_reference_runtime_index(kind: str):
    cached = _REFERENCE_CACHE.get(kind)
    if cached is not None:
        return cached

    rows, embeddings = load_reference_documents(kind)
    texts = [row.cleaned_text for row in rows]

    vectorizer = TfidfVectorizer(
        ngram_range=(1, 2),
        sublinear_tf=True,
    )
    matrix = vectorizer.fit_transform(texts)

    cached = {
        "rows": rows,
        "embeddings": embeddings,
        "vectorizer": vectorizer,
        "tfidf_matrix": matrix,
    }
    if kind == "plagiarism":
        # Index des passages de tous les rapports pour la similarité relative
        # au corpus (vecteurs mis en cache disque : recalcul seulement si le
        # registre change).
        cached["relative"] = RelativeIndex(
            [row.extracted_text or row.cleaned_text for row in rows],
            get_model(),
            cache_dir=ROOT / "modeles" / ".cache_passages",
        )
        # Index des phrases : reprises mot pour mot, même isolées dans un paragraphe.
        cached["sentences"] = report_verbatim.SentenceIndex(
            [row.extracted_text or row.cleaned_text for row in rows]
        )
    _REFERENCE_CACHE[kind] = cached
    return cached


def _warm_reference_runtime_indexes() -> None:
    for kind in ("duplicate", "plagiarism"):
        try:
            _build_reference_runtime_index(kind)
        except Exception as exc:
            print(f"[similarity] Index {kind} non disponible : {exc}")


def _semantic_scores(candidate_embedding: np.ndarray, reference_embeddings: np.ndarray) -> np.ndarray:
    # Les embeddings sont normalisés : le produit scalaire est alors équivalent
    # à la similarité cosinus.
    scores = np.matmul(reference_embeddings, candidate_embedding)
    return np.clip(scores, 0.0, 1.0)


def score_documents(candidate_text: str, kind: str):
    if kind not in ("plagiarism", "duplicate"):
        raise HTTPException(404, "Mode inconnu. Utilisez plagiarism ou duplicate.")

    candidate = clean_text(candidate_text)
    if not candidate:
        return []

    index = _build_reference_runtime_index(kind)
    vectorizer = index["vectorizer"]
    reference_tfidf = index["tfidf_matrix"]
    reference_embeddings = index["embeddings"]
    rows = index["rows"]

    candidate_tfidf = vectorizer.transform([candidate])
    lexical = cosine_similarity(candidate_tfidf, reference_tfidf).ravel()

    candidate_embedding = get_model().encode(
        [candidate],
        normalize_embeddings=True,
        show_progress_bar=False,
        convert_to_numpy=True,
    )[0]
    semantic = _semantic_scores(candidate_embedding, reference_embeddings)

    hybrid = np.array(
        [
            adjusted_hybrid_score(
                candidate,
                rows[int(idx)].extracted_text or rows[int(idx)].cleaned_text,
                lexical[idx],
                semantic[idx],
                LEXICAL_WEIGHT,
                SEMANTIC_WEIGHT,
            )
            for idx in range(len(rows))
        ]
    )

    order = np.argsort(hybrid)[::-1]
    ranked = []

    for idx in order:
        row = rows[int(idx)]
        ranked.append(
            {
                "id": row.id,
                "source": Path(row.file_path).name or row.title,
                "title": row.title,
                "tfidf_score": round(float(lexical[idx]), 4),
                "semantic_score": round(float(semantic[idx]), 4),
                "hybrid_score": round(float(hybrid[idx]), 4),
                "_document": row,
            }
        )

    return ranked


def score_two_texts(candidate_text: str, source_text: str):
    candidate = clean_text(candidate_text)
    source = clean_text(source_text)
    if not candidate or not source:
        return None

    # TF-IDF documentaire indépendant : il ne sert pas à décider si deux
    # passages sont sémantiquement similaires.
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
    matrix = vectorizer.fit_transform([candidate, source])
    document_lexical = float(cosine_similarity(matrix[0:1], matrix[1:2])[0, 0])

    detail = analyze_document_pair(
        candidate,
        source,
        top_k=8,
        lexical_weight=LEXICAL_WEIGHT,
        semantic_weight=SEMANTIC_WEIGHT,
        document_lexical_score=document_lexical,
    )
    return {
        "tfidf_score": detail["tfidf_score"],
        "semantic_score": detail["semantic_score"],
        "hybrid_score": detail["hybrid_score"],
        "coverage": detail["coverage"],
        "passages_similaires": len(detail["matches"]),
    }

def decision(score, threshold):
    return "SIMILAIRE" if score >= threshold else "DIFFERENT"


def _contextual_explanation(contextual):
    """Produit une explication courte et lisible de l'identité de l'étude."""
    dimensions = contextual.get("dimensions", {})
    labels = {
        "objet": "objet",
        "secteur": "secteur",
        "activites": "activités",
        "zone": "zone géographique",
        "objectifs": "objectifs",
        "resultats": "résultats attendus",
    }
    similar = [
        labels[name]
        for name, data in dimensions.items()
        if name in labels and data.get("status") == "SIMILAIRE"
    ]
    different = [
        labels[name]
        for name, data in dimensions.items()
        if name in labels and data.get("status") == "DIFFERENT"
    ]

    if contextual.get("verdict") == "SIMILAIRE":
        if similar:
            return (
                "Les deux documents présentent une identité d'étude fortement "
                f"concordante sur {', '.join(similar)}. "
                "Les différences de formulation ou de structure ne suffisent pas "
                "à remettre en cause cette proximité."
            )
        return "L'analyse contextuelle indique une forte proximité de l'identité de l'étude."

    if contextual.get("verdict") == "DIFFERENT":
        if different:
            return (
                "L'analyse contextuelle relève une divergence importante sur "
                f"{', '.join(different)}. La similarité de structure ou de formulation "
                "ne suffit donc pas à considérer les deux études comme identiques."
            )
        return "L'analyse contextuelle ne confirme pas une identité commune d'étude."

    return (
        "Les documents présentent des éléments communs, mais l'identité de l'étude "
        "reste insuffisamment établie pour une décision automatique."
    )



def _structured_text(text: str) -> str:
    """Nettoie chaque paragraphe en conservant les séparations entre paragraphes."""
    paragraphs = [clean_text(p) for p in re.split(r"\n\s*\n+", text or "")]
    return "\n\n".join(p for p in paragraphs if p)


def run_detection(candidate_text: str, kind: str, threshold: float | None = None):
    candidate = clean_text(candidate_text)
    if not candidate:
        raise HTTPException(400, "Le document ne contient aucun texte exploitable.")

    ranked = score_documents(candidate, kind)
    if not ranked:
        if kind == "duplicate":
            raise HTTPException(
                409,
                "Aucune référence TDR n'est indexée dans la base. Impossible de comparer ce document.",
            )
        raise HTTPException(
            500,
            f"Aucun document de référence indexé pour le mode « {kind} ».",
        )

    best = ranked[0]

    # Parcours TDR : récupération lexicale/sémantique puis arbitrage distant indépendant.
    if kind == "duplicate":
        from src.tdr_rag.independent_engine import (
            analyze_tdr_independently,
            IndependentTDRError,
            InsufficientEvidenceError,
        )
        try:
            # Conserver les retours à la ligne du DOCX/PDF pour l'extraction
            # des sections et des passages pertinents dans le moteur RAG.
            result = analyze_tdr_independently(candidate_text)
        except IndependentTDRError as exc:
            raise _tdr_http_error(exc) from exc
        return result

    # Parcours rapports : seuil et moteur contextuel historiques conservés.

    if threshold is None:
        threshold = THRESHOLDS[kind]
    else:
        threshold = float(threshold)
        if threshold > 1.0:
            threshold /= 100.0
    if not 0.01 <= threshold <= 1.0:
        raise HTTPException(400, "Le seuil de décision doit être compris entre 1 % et 100 %.")

    # ------------------------------------------------------------------
    # Similarité relative au corpus : seul ce qui rapproche le rapport de
    # CETTE référence plus que des autres compte. Les passages de gabarit
    # communs à tous les rapports n'entrent plus dans le score.
    # ------------------------------------------------------------------
    index = _build_reference_runtime_index(kind)
    rows = index["rows"]
    lexical_all = cosine_similarity(
        index["vectorizer"].transform([candidate]), index["tfidf_matrix"]
    ).ravel()
    relative = index["relative"].score(
        _structured_text(candidate_text) or candidate,
        get_model(),
        lexical_all,
        lexical_weight=LEXICAL_WEIGHT,
        semantic_weight=SEMANTIC_WEIGHT,
    )
    scored = sorted(relative["documents"], key=lambda d: d["hybrid_score"], reverse=True)

    passage_groups = []
    for item in scored[:TOP_PASSAGE_SOURCES]:
        document = rows[item["index"]]
        source_text = document.extracted_text or document.cleaned_text
        matches = item["matches"][:8]
        for match in matches:
            pair = index["vectorizer"].transform(
                [match["candidate_passage"], match["source_passage"]]
            )
            match["tfidf_score"] = round(float(cosine_similarity(pair[0], pair[1])[0, 0]), 4)

        source_html = html.escape(source_text)
        candidate_html = html.escape(candidate)
        for passage in sorted({m["candidate_passage"] for m in matches}, key=len, reverse=True):
            escaped_passage = html.escape(passage)
            candidate_html = candidate_html.replace(
                escaped_passage, f'<mark class="docsec-evidence">{escaped_passage}</mark>'
            )
        for passage in sorted({m["source_passage"] for m in matches}, key=len, reverse=True):
            escaped_passage = html.escape(passage)
            source_html = source_html.replace(
                escaped_passage, f'<mark class="docsec-evidence">{escaped_passage}</mark>'
            )

        contextual = analyze_context(candidate, source_text)
        passage_groups.append(
            {
                "index": item["index"],
                "source_id": document.id,
                "source": Path(document.file_path).name or document.title,
                "document_score": item["hybrid_score"],
                "tfidf_score": item["tfidf_score"],
                "raw_tfidf_score": item["raw_tfidf_score"],
                "semantic_score": item["semantic_score"],
                "hybrid_score": item["hybrid_score"],
                "coverage": item["coverage"],
                "evidence_count": len(item["matches"]),
                "matches": matches,
                "contextual_analysis": contextual,
                "contextual_verdict": contextual["verdict"],
                "contextual_confidence": contextual["confidence"],
                "passages_candidate": len(relative["candidate_passages"]),
                "passages_source": len(index["relative"].passages[item["index"]]),
                "source_document": source_text,
                "source_document_html": source_html,
                "candidate_document_html": candidate_html,
            }
        )

    evidence_groups = [group for group in passage_groups if group.get("matches")]
    evidence_groups.sort(
        key=lambda group: (
            group.get("contextual_verdict") == "SIMILAIRE",
            group.get("hybrid_score", 0.0),
        ),
        reverse=True,
    )
    best_evidence = evidence_groups[0] if evidence_groups else None

    # Reprises mot pour mot dans TOUS les rapports du registre (phrase par phrase).
    sentence_index = index.get("sentences")
    verbatim = sentence_index.find(candidate_text, [d["index"] for d in scored[:10]]) if sentence_index else []
    common = sentence_index.common_positions(candidate_text) if sentence_index else set()
    summary = report_verbatim.summarize(candidate_text, verbatim, evidence_groups, common)
    source_lines = report_verbatim.sources_summary(verbatim, evidence_groups, rows, candidate_text)
    threshold_pct = round(threshold * 100)

    # Décision. Reprendre des passages d'un autre rapport est un plagiat même si le
    # sujet du rapport est différent : l'analyse contextuelle (même étude ?) nuance
    # la décision mais ne l'annule plus.
    best_score = best_evidence["hybrid_score"] if best_evidence is not None else 0.0
    context_verdict = best_evidence.get("contextual_verdict") if best_evidence is not None else None
    if summary["copied_pct"] >= threshold_pct and summary["copied_sentences"]:
        final_decision = "SIMILAIRE"
    elif best_evidence is not None and best_score >= threshold:
        final_decision = "SIMILAIRE" if context_verdict == "SIMILAIRE" else "À EXAMINER"
    elif summary["copied_sentences"]:
        final_decision = "À EXAMINER"
    else:
        final_decision = "DIFFERENT"

    lead = source_lines[0] if source_lines else None
    if lead is not None:
        group = next((g for g in passage_groups if g.get("index") == lead["doc"]), None)
        result_source, result_source_id = lead["source"], lead["source_id"]
        result_tfidf = group["tfidf_score"] if group else 0.0
        result_semantic = group["semantic_score"] if group else 0.0
        result_hybrid = group["hybrid_score"] if group else 0.0
        contextual_for_response = group.get("contextual_analysis") if group else None
    else:
        closest = passage_groups[0] if passage_groups else None
        result_tfidf = closest["tfidf_score"] if closest else 0.0
        result_semantic = closest["semantic_score"] if closest else 0.0
        result_hybrid = closest["hybrid_score"] if closest else 0.0
        result_source = closest["source"] if closest else best["source"]
        result_source_id = closest["source_id"] if closest else best["id"]
        contextual_for_response = None
    explanation_for_response = (
        _contextual_explanation(contextual_for_response) if contextual_for_response
        else "Aucune correspondance de passages exploitable n'a été trouvée."
    )

    # Le document affiché en premier est toujours celui retenu pour la décision.
    displayed_sources = sorted(
        passage_groups,
        key=lambda group: (group.get("source") == result_source, group.get("hybrid_score", 0.0)),
        reverse=True,
    )

    # Explication courte, cohérente avec les chiffres affichés.
    top_score_pct = round(max((g.get("hybrid_score", 0.0) for g in passage_groups), default=0.0) * 100)
    if final_decision == "DIFFERENT":
        if top_score_pct < threshold_pct:
            plagiarism_explanation = (
                "Aucune phrase ni aucun passage propre à un rapport du registre n'a été retrouvé "
                f"(score le plus élevé : {top_score_pct} % pour un seuil de {threshold_pct} %)."
            )
        else:
            plagiarism_explanation = (
                f"La ressemblance globale ({top_score_pct} %) ne repose sur aucune phrase ni aucun passage "
                "propre à un rapport du registre (contenus communs à de nombreux rapports)."
            )
    else:
        parts = []
        for line in source_lines[:4]:
            detail = []
            if line["copied_count"]:
                detail.append(f"{line['copied_count']} phrase(s) copiée(s) mot pour mot")
            if line["reformulated_count"]:
                detail.append(f"{line['reformulated_count']} passage(s) reformulé(s)")
            parts.append(f"« {Path(line['source']).stem} » ({', '.join(detail)})")
        shares = []
        if summary["copied_pct"]:
            shares.append(f"{summary['copied_pct']} % du rapport est copié mot pour mot")
        if summary["reformulated_pct"]:
            shares.append(f"{summary['reformulated_pct']} % est reformulé")
        if not shares:
            shares.append("des passages sont repris")
        plagiarism_explanation = (
            f"{'Plagiat probable' if final_decision == 'SIMILAIRE' else 'Reprises à vérifier'} : "
            + " et ".join(shares)
            + f" à partir de {len(source_lines)} rapport(s) du registre : " + " ; ".join(parts) + "."
        )
        if context_verdict == "DIFFERENT" or (lead and lead.get("contextual_verdict") == "DIFFERENT"):
            plagiarism_explanation += (
                " Le sujet du rapport diffère de celui des sources : il s'agit de passages repris, "
                "pas d'une même étude."
            )
        if final_decision != "SIMILAIRE":
            plagiarism_explanation += " Une vérification humaine est recommandée."

    plagiarism_summary = {
        **summary,
        "threshold_percent": threshold_pct,
        "sources": [
            {k: v for k, v in line.items() if k != "doc"} for line in source_lines[:TOP_SOURCES]
        ],
        "method": (
            "Copié mot pour mot : phrase retrouvée telle quelle dans un rapport du registre (casse, accents, "
            "espaces et ponctuation ignorés), dans tous les rapports du registre. Reformulé : passage dont le "
            "sens est nettement plus proche d'un rapport précis que du reste du registre. Formules communes : "
            "phrases de gabarit présentes dans de nombreux rapports, qui ne valent pas plagiat. "
            "Pourcentages pondérés par la longueur du texte."
        ),
    }
    verbatim_for_response = [
        {
            "candidate_sentence": m["candidate_sentence"],
            "source_sentence": m["source_sentence"],
            "source": Path(rows[m["doc"]].file_path).name or rows[m["doc"]].title,
            "source_id": rows[m["doc"]].id,
        }
        for m in verbatim
    ]
    return {
        "mode": kind,
        "decision": final_decision,
        "threshold": threshold,
        "threshold_percent": round(threshold * 100, 2),
        "decision_provider": "contextual_engine",
        "rag_analysis": None,
        "lexical_weight": LEXICAL_WEIGHT,
        "semantic_weight": SEMANTIC_WEIGHT,
        "best_source": result_source,
        "best_source_id": result_source_id,
        "candidate_document_html": (
            best_evidence["candidate_document_html"]
            if best_evidence is not None
            else (passage_groups[0]["candidate_document_html"] if passage_groups else html.escape(candidate))
        ),
        "tfidf_score": result_tfidf,
        "semantic_score": result_semantic,
        "hybrid_score": result_hybrid,
        "novelty_score": round(summary["original_pct"] / 100, 4),
        "contextual_analysis": contextual_for_response,
        "contextual_explanation": explanation_for_response,
        "plagiarism_explanation": plagiarism_explanation,
        "plagiarism_summary": plagiarism_summary,
        "verbatim_matches": verbatim_for_response,
        "sources": displayed_sources[:TOP_SOURCES],
        "matches": passage_groups,
    }


def _check_llm_model_in_background() -> None:
    """Vérifie (sans bloquer le démarrage) que le modèle configuré existe chez le fournisseur."""
    import threading

    def check():
        from src.tdr_rag import config as rag_config

        if os.getenv("TDR_LLM_CHECK_AT_STARTUP", "1").strip().lower() in {"0", "false", "non", "no", "off"}:
            return
        if not rag_config.LLM_API_KEY:
            print("[tdr-rag] ATTENTION : TDR_LLM_API_KEY est vide ; la vérification des TDR échouera.")
            return
        try:
            from openai import OpenAI

            client = OpenAI(base_url=rag_config.LLM_BASE_URL, api_key=rag_config.LLM_API_KEY,
                            timeout=15, max_retries=0)
            names = [m.id for m in client.models.list().data]
            if rag_config.LLM_MODEL in names:
                print(f"[tdr-rag] Modèle « {rag_config.LLM_MODEL} » disponible chez le fournisseur.")
            else:
                print(
                    f"[tdr-rag] ATTENTION : le modèle « {rag_config.LLM_MODEL} » n'est pas proposé par "
                    f"{rag_config.llm_host()}. Modèles disponibles : {', '.join(names[:15]) or 'aucun'}. "
                    "Corrigez TDR_LLM_MODEL dans frontend/.env."
                )
        except Exception as exc:
            print(f"[tdr-rag] Vérification du fournisseur impossible ({type(exc).__name__}) : {str(exc)[:200]}")

    threading.Thread(target=check, name="llm-startup-check", daemon=True).start()


def _tdr_http_error(exc) -> HTTPException:
    """Traduit une erreur du moteur TDR en réponse HTTP qui distingue les situations.

    - 503 TDR_TECHNICAL_FAILURE : panne, délai, réponse invalide, document illisible ;
    - 422 TDR_ANALYSIS_INSUFFICIENT : preuves insuffisantes, aucune conclusion ;
    - 503 TDR_RAG_UNAVAILABLE : registre vide ou moteur non prêt.
    Dans aucun de ces cas un verdict n'est produit.
    """
    from src.tdr_rag.llm_client import InsufficientEvidenceError, TechnicalFailure

    if isinstance(exc, TechnicalFailure):
        return HTTPException(status_code=503, detail=exc.to_dict())
    if isinstance(exc, InsufficientEvidenceError):
        return HTTPException(status_code=422, detail={
            "error": "TDR_ANALYSIS_INSUFFICIENT", "category": "insuffisante", "message": str(exc),
        })
    return HTTPException(status_code=503, detail={
        "error": "TDR_RAG_UNAVAILABLE", "category": "indisponible", "message": str(exc),
        "hint": "Vérifiez la base documentaire et la configuration du fournisseur Qwen dans frontend/.env.",
    })


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Première exécution : charge/télécharge le modèle localement, applique les
    # migrations puis indexe le corpus dans PostgreSQL. Ensuite, les données
    # existantes sont réutilisées et aucun embedding du corpus n'est recalculé.
    model_info = get_model_info()
    print(f"[similarity] Modèle : {model_info['name']}")
    from src.tdr_rag import config as rag_config

    print(f"[tdr-rag] Configuration chargée : {rag_config.startup_summary()}")
    _check_llm_model_in_background()
    get_model()

    def initialize_reference_data():
        # Django ORM et call_command('migrate') sont synchrones. Le lifespan
        # FastAPI est asynchrone : exécuter toute l'initialisation DB dans un
        # thread évite l'erreur SynchronousOnlyOperation.
        stats = ensure_reference_index()
        _warm_reference_runtime_indexes()
        try:
            from src.tdr_rag.independent_engine import warm_reference_cache

            warm = warm_reference_cache()
            print(
                f"[tdr-rag] Cache de recherche prêt : {warm.get('references', 0)} document(s), "
                f"{warm.get('reference_cache_build_ms', 0)} ms."
            )
        except Exception as exc:
            print(f"[tdr-rag] Préchauffage du cache impossible : {exc}")
        return stats

    try:
        stats = await run_in_threadpool(initialize_reference_data)
        print(
            "[similarity] Base documentaire : "
            f"{stats.get('indexed', 0)} document(s) indexé(s) "
            f"({stats['created_or_updated']} nouveau(x) ou modifié(s), {stats['skipped']} inchangé(s)), "
            f"{stats.get('scanned', 0)} scanné(s) sans texte et {stats.get('duplicates', 0)} doublon(s) écarté(s)"
            + (f", {stats['degraded']} de qualité d'extraction dégradée (voir ci-dessus)." if stats.get("degraded") else ".")
        )
    except Exception as exc:
        print(f"[similarity] Initialisation PostgreSQL/index impossible : {exc}")

    yield


app = FastAPI(
    title="TDRDOC-SCAN - Détection documentaire",
    version="2.0.0",
    lifespan=lifespan,
)


@app.get("/")
def root():
    return {
        "service": "tdrdoc-scan",
        "status": "ok",
        "version": "2.0.0",
    }


@app.get("/api/health")
def health():
    from src.tdr_rag.config import effective_config

    result = {
        "status": "ok",
        "model": get_model_info(),
        "tdr_rag_config": effective_config(),
        "reference_counts": {},
        "cache_ready": list(_REFERENCE_CACHE.keys()),
    }
    for kind in ("duplicate", "plagiarism"):
        try:
            result["reference_counts"][kind] = len(
                load_reference_documents(kind)[0]
            )
        except Exception:
            result["reference_counts"][kind] = 0
    return result


@app.post("/api/detect/{kind}")
async def detect(kind: str, file: UploadFile = File(...), threshold: float | None = Form(None)):
    if kind not in ("plagiarism", "duplicate"):
        raise HTTPException(
            404,
            "Mode inconnu. Utilisez plagiarism ou duplicate.",
        )
    if not file.filename or Path(file.filename).suffix.lower() not in {".docx", ".pdf"}:
        raise HTTPException(400, "Formats acceptés : DOCX et PDF.")

    start = time.perf_counter()
    safe_name = re.sub(r"[^\w.\- ]", "_", file.filename)

    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / safe_name
        path.write_bytes(await file.read())
        candidate_text = read_document(path)
        # run_detection utilise le Django ORM de façon synchrone.
        # On l'exécute dans un thread pour éviter SynchronousOnlyOperation
        # lorsque cet endpoint FastAPI est appelé depuis le contexte async.
        result = await run_in_threadpool(run_detection, candidate_text, kind, threshold)

    result["duration_ms"] = round((time.perf_counter() - start) * 1000)
    return result


@app.post("/api/compare")
async def compare(file_a: UploadFile = File(...), file_b: UploadFile = File(...)):
    with tempfile.TemporaryDirectory() as directory:
        a = Path(directory) / ("a" + Path(file_a.filename or "a.docx").suffix.lower())
        b = Path(directory) / ("b" + Path(file_b.filename or "b.docx").suffix.lower())
        a.write_bytes(await file_a.read())
        b.write_bytes(await file_b.read())
        result = score_two_texts(read_document(a), read_document(b))

    if result is None:
        raise HTTPException(400, "Les deux documents doivent contenir du texte.")
    return result


@app.post("/api/tdr-rag/analyze")
async def analyze_tdr_rag_independent(file: UploadFile = File(...)):
    """Point d'entrée dédié au moteur RAG des TDR."""
    request_started = time.perf_counter()
    if not file.filename or Path(file.filename).suffix.lower() not in {".docx", ".pdf"}:
        raise HTTPException(400, "Formats acceptés : DOCX et PDF.")
    from src.tdr_rag.independent_engine import (
        analyze_tdr_independently,
        extract_tdr_structured,
        IndependentTDRError,
    )
    try:
        with tempfile.TemporaryDirectory() as directory:
            safe_name = re.sub(r"[^\w.\- ]", "_", file.filename)
            path = Path(directory) / safe_name
            upload_started = time.perf_counter()
            file_content = await file.read()
            file_read_ms = round((time.perf_counter() - upload_started) * 1000)
            path.write_bytes(file_content)

            extraction_started = time.perf_counter()
            candidate_doc = await run_in_threadpool(extract_tdr_structured, path)
            extraction_ms = round((time.perf_counter() - extraction_started) * 1000)

        engine_started = time.perf_counter()
        result = await run_in_threadpool(
            lambda: analyze_tdr_independently(candidate_doc=candidate_doc, candidate_name=file.filename)
        )
        engine_ms = round((time.perf_counter() - engine_started) * 1000)

        rag_analysis = result.get("rag_analysis")
        if isinstance(rag_analysis, dict):
            performance = rag_analysis.setdefault("performance", {})
            performance.update({
                "upload_read_ms": file_read_ms,
                "document_extraction_ms": extraction_ms,
                "engine_wall_ms": engine_ms,
                "request_total_ms": round((time.perf_counter() - request_started) * 1000),
                "uploaded_bytes": len(file_content),
                "extracted_chars": len(candidate_doc.plain_text()),
            })
        return result
    except IndependentTDRError as exc:
        raise _tdr_http_error(exc) from exc
