"""Moteur RAG de vérification des TDR.

Déroulement d'une analyse :
1. Le TDR candidat est structuré (sections, titres, pages, qualité d'extraction) ;
   il n'est jamais tronqué.
2. Recherche hybride sur tout le registre, puis reclassement des meilleures
   références (spécificité, couverture des sections, cross-encoder facultatif) ;
   les RAG_TOP_K premières (5 par défaut) sont comparées.
3. Les sections du candidat sont réparties en lots ; pour chaque lot, Qwen
   reçoit les sections du candidat et, pour chaque référence, les passages les
   plus proches trouvés dans TOUTES ses sections (titres, pages conservés).
4. Qwen renvoie un JSON strict : verdict, similitudes catégorisées citant des
   phrases des deux documents (identifiants), différences, limites.
5. Le serveur valide le schéma, résout les citations, vérifie la relation entre
   les deux extraits et n'accepte un verdict de correspondance que s'il repose
   sur des similitudes démontrées. Une réponse invalide ou une panne est un
   ÉCHEC TECHNIQUE, jamais une absence de similitude.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import sys
import threading
import time
from pathlib import Path

import numpy as np

from src.extraction.structured import StructuredDocument, page_label, structured_from_text
from src.tdr_rag import config
from src.tdr_rag.coverage import compute_coverage, theme_from_content
from src.tdr_rag.verbatim import documents_by_share, find_verbatim, group_runs
from src.tdr_rag.evidence import (
    CheckedSimilarity,
    Quote,
    check_similarity,
    qualification,
    recover_pairs,
    support_summary,
)
from src.tdr_rag.llm_client import (
    IndependentTDRError,
    InsufficientEvidenceError,
    TechnicalFailure,
    estimate_cost,
    request_json,
)
from src.tdr_rag.retrieval import (
    CandidateView,
    IndexedDocument,
    RankedReference,
    candidate_view,
    get_reference_index,
    index_document,
    rank_references,
)
from src.tdr_rag.schema import SCHEMA_TEXT, Verdict, make_validator
from src.tdr_rag.sections import (
    CORE_THEMES,
    DOCUMENT_KINDS,
    THEME_LABELS,
    THEMES,
    classify_document,
    comparison_rule,
)

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = ROOT / "frontend"
if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0, str(FRONTEND_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "frontend.settings")

__all__ = [
    "IndependentTDRError", "InsufficientEvidenceError", "TechnicalFailure",
    "analyze_tdr_independently", "extract_tdr_document", "extract_tdr_structured",
    "warm_reference_cache", "CASE_1", "CASE_2", "CASE_3",
]

# Compatibilité : anciens noms de configuration.
TDR_LLM_PROVIDER = config.LLM_PROVIDER
TDR_LLM_BASE_URL = config.LLM_BASE_URL
TDR_LLM_REMOTE_MODEL = config.LLM_MODEL
ACTIVE_MODEL = config.LLM_MODEL
OUTPUT_TOKENS = config.LLM_OUTPUT_TOKENS

# ---------------------------------------------------------------------------
# Identifiants de cas : UNE SEULE source de vérité (prompt + code + interface)
# ---------------------------------------------------------------------------
CASE_1 = "CAS_1_correspondance forte à une étude existante"
CASE_2 = "CAS_2_Correspondance partielle avec une étude existante"
CASE_3 = "CAS_3_Aucune correspondance à une étude existante"
CASES = {CASE_1, CASE_2, CASE_3}
CASE_BY_SHORT = {"CAS_1": CASE_1, "CAS_2": CASE_2, "CAS_3": CASE_3}
CASE_TITLES = {
    CASE_1: "Correspondance forte",
    CASE_2: "Correspondance partielle",
    CASE_3: "Aucune correspondance",
}

SYSTEM_PROMPT = f"""Tu es l'analyste chargé de vérifier si un TDR (termes de référence) candidat reprend, reformule ou recoupe une étude déjà présente dans un registre documentaire (TDR, rapports finaux et livrables d'études réels).

# DONNÉES FOURNIES
- Le TDR candidat, découpé en sections (titre, thème, pages). Chaque phrase porte un identifiant [C<n>].
- Plusieurs références du registre (R1, R2…), classées par un moteur de recherche. Le rang et les scores de recherche ne sont PAS des preuves. Pour chaque référence : sa nature (TDR, rapport final…), une règle de comparaison adaptée, puis les passages les plus proches trouvés dans toutes ses sections (titre, thème, pages). Chaque phrase porte un identifiant [R<k>.<n>]. « […] » signale des passages omis.
- Si le TDR candidat est traité en plusieurs lots, tu ne vois qu'une partie de ses sections : ne conclus que sur ce que tu vois et signale-le dans « limits ».

# MÉTHODE (analyse structurée, section par section)
1. Pour chaque section du candidat, cherche dans CHAQUE référence le contenu équivalent, quel que soit le titre de la section de la référence. Thèmes à couvrir : contexte, justification, objectifs (général et spécifiques), activités, méthodologie, zone d'intervention, bénéficiaires, résultats attendus, livrables, calendrier.
2. Qualifie chaque ressemblance par une catégorie :
   - passage_identique : même texte, au mot près ou presque ;
   - reformulation : même contenu précis, dit autrement (synonymes, ordre changé) ;
   - idee_similaire : même idée ou même objectif, formulation et détails différents ;
   - structure_commune : même organisation des sections ou du raisonnement (seulement entre documents de même nature).
   et par une dimension : lexicale (mots), semantique (sens), methodologique (démarche, outils, échantillonnage), structurelle (organisation).
3. Chaque ressemblance cite au moins une phrase du candidat ET au moins une phrase de la même référence, par leurs identifiants exacts. N'invente aucun identifiant, aucune citation, aucune référence. Une phrase non fournie ne peut pas être citée.
4. Relève les différences concrètes (zone, population, période, méthode, livrables…), avec la valeur de chaque côté.
5. Indique les limites de ton analyse : extraits partiels, texte issu d'un OCR, nature de document incertaine, lot partiel.

# CE QUI NE PROUVE RIEN
- Les formules administratives courantes (« les présents termes de référence… », « le consultant devra… », « sous la supervision de… », mentions de procédure, de confidentialité, de soumission) ne prouvent aucune reprise.
- Des mots génériques (« évaluation », « diagnostic », « développement », « renforcement des capacités ») ne suffisent pas.
- Une similarité documentaire n'est pas un plagiat : ne parle jamais de plagiat.

# GRILLE DE DÉCISION
- CAS_1 : même étude ou quasi identique : objet et objectifs essentiels coïncident (malgré une reformulation), avec au moins trois similitudes portant sur l'objet métier (objectifs, activités, méthodologie, zone, bénéficiaires, résultats, livrables).
- CAS_2 : recoupement significatif mais partiel avec UNE référence : au moins deux similitudes sur l'objet métier, même si la zone, la méthode ou les livrables diffèrent.
- CAS_3 : aucune référence fournie ne présente de recoupement métier significatif. Dans ce cas « reference » vaut "" ; tu peux lister des rapprochements faibles dans « similarities » si tu les cites précisément.
En cas de doute entre deux cas, choisis le plus prudent et explique pourquoi dans « limits ». Pour CAS_1/CAS_2, « reference » désigne la référence qui correspond le mieux ; les similitudes avec d'autres références peuvent aussi être listées.

# SORTIE
Réponds uniquement par un objet JSON valide, sans Markdown ni texte autour, conforme à ce schéma :
{SCHEMA_TEXT}
Au plus 12 similitudes et 8 différences ; explications courtes. Termine toujours le JSON."""


# ---------------------------------------------------------------------------
# Extraction du candidat
# ---------------------------------------------------------------------------
def extract_tdr_structured(path: Path) -> StructuredDocument:
    """TDR candidat → document structuré (sections, pages, qualité d'extraction)."""
    from src.extraction.structured import extract_structured

    try:
        return extract_structured(Path(path))
    except ValueError as exc:
        raise IndependentTDRError(str(exc)) from exc
    except Exception as exc:
        raise TechnicalFailure("extraction", f"Le document n'a pas pu être lu : {exc}") from exc


def extract_tdr_document(path: Path) -> str:
    """Texte à plat du TDR (compatibilité)."""
    return extract_tdr_structured(path).plain_text()


# ---------------------------------------------------------------------------
# Registre
# ---------------------------------------------------------------------------
def _load_all_indexed_references():
    import django

    django.setup()
    from django.db.models import Q
    from detector.models import StudyDocument

    return list(
        StudyDocument.objects.filter(is_reference=True)
        .filter(Q(cleaned_text__gt="") | Q(extracted_text__gt=""))
        .exclude(embedding=[])
        .only(
            "id", "title", "file_path", "document_type", "extracted_text", "cleaned_text",
            "content_hash", "embedding_model", "structure", "document_kind",
            "document_kind_details",
        )
        .order_by("id")
    )


def _get_model():
    from src.similarity.model_manager import get_model

    return get_model()


def warm_reference_cache() -> dict:
    """Prépare au démarrage l'index des références (sinon payé par la 1re analyse)."""
    metrics: dict = {}
    rows = _load_all_indexed_references()
    if rows:
        get_reference_index(rows, _get_model(), metrics=metrics)
    metrics["references"] = len(rows)
    metrics["reference_cache_build_ms"] = metrics.get("reference_index_build_ms", 0)
    return metrics


# ---------------------------------------------------------------------------
# Construction du contexte (lots du candidat, extraits des références)
# ---------------------------------------------------------------------------
def _candidate_lots(candidate: IndexedDocument, budget: int) -> list[list[int]]:
    """Répartit les phrases du candidat en lots, section par section, sans rien omettre."""
    lots: list[list[int]] = []
    current: list[int] = []
    size = 0
    by_section: dict[int, list[int]] = {}
    for number, sentence in enumerate(candidate.sentences):
        by_section.setdefault(sentence.section, []).append(number)
    for section_index in sorted(by_section):
        sentences = by_section[section_index]
        section_size = sum(len(candidate.sentences[i].text) + 8 for i in sentences) + 120
        if current and size + section_size > budget:
            lots.append(current)
            current, size = [], 0
        if section_size > budget:  # section très longue : découpée en parties
            for number in sentences:
                length = len(candidate.sentences[number].text) + 8
                if current and size + length > budget:
                    lots.append(current)
                    current, size = [], 0
                current.append(number)
                size += length
            continue
        current.extend(sentences)
        size += section_size
    if current:
        lots.append(current)
    return lots


def _section_header(prefix: str, document: IndexedDocument, section_index: int, pages: list) -> str:
    section = document.sections[section_index] if document.sections else None
    title = section.title if section else "Section"
    theme = section.theme if section else "autre"
    known = [p for p in pages if p is not None]
    label = page_label(min(known), max(known)) if known else "page non disponible"
    return f"{prefix} §{section_index + 1} « {title} » — thème : {theme} — {label}"


def _render_candidate(candidate: IndexedDocument, sentence_ids: list[int]) -> tuple[str, dict]:
    lines, mapping = [], {}
    previous_section = None
    for number in sentence_ids:
        sentence = candidate.sentences[number]
        if sentence.section != previous_section:
            pages = [candidate.sentences[i].page for i in sentence_ids
                     if candidate.sentences[i].section == sentence.section]
            lines.append("")
            lines.append(_section_header("##", candidate, sentence.section, pages))
            previous_section = sentence.section
        sid = f"C{number + 1}"
        mapping[sid] = number
        lines.append(f"[{sid}] {sentence.text}")
    return "\n".join(lines).strip(), mapping


def _select_reference_passages(view: CandidateView, lot_passages: list[int], index, ranked: RankedReference,
                               budget: int) -> list[int]:
    """Passages de la référence les plus proches des passages du lot, dans toutes ses sections."""
    document = ranked.document
    vectors = index.doc_vectors(ranked.number)
    total_chars = sum(len(document.passage_text(i)) for i in range(len(document.passages)))
    if total_chars <= budget:
        return list(range(len(document.passages)))  # référence courte : intégrale
    if not lot_passages or not len(vectors):
        return list(range(min(2, len(document.passages))))
    sims = view.passage_vectors[lot_passages] @ vectors.T
    scores: dict[int, float] = {}
    candidate = view.document
    ref_themes = np.asarray([
        document.sections[document.passage_section(q)].theme if document.sections else "autre"
        for q in range(len(document.passages))
    ])
    for row, p in enumerate(lot_passages):
        for q in np.argsort(-sims[row])[:2]:  # deux meilleurs passages, toutes sections confondues
            scores[int(q)] = max(scores.get(int(q), 0.0), float(sims[row, q]))
        theme = candidate.sections[candidate.passage_section(p)].theme if candidate.sections else "autre"
        if theme in THEMES:  # meilleur passage dans une section de même thème
            same = np.flatnonzero(ref_themes == theme)
            if same.size:
                q = int(same[np.argmax(sims[row, same])])
                scores[q] = max(scores.get(q, 0.0), float(sims[row, q]) + 0.02)
    chosen, used = [], 0
    for q, _ in sorted(scores.items(), key=lambda kv: -kv[1]):
        size = len(document.passage_text(q)) + 20
        if used + size > budget:
            continue
        chosen.append(q)
        used += size
    return sorted(chosen)


def _render_reference(label: str, ranked: RankedReference, passages: list[int],
                      candidate_kind: str) -> tuple[str, dict]:
    document = ranked.document
    quality = document.quality or {}
    quality_text = quality.get("status", "non mesurée")
    if quality.get("reasons"):
        quality_text += " (" + "; ".join(quality["reasons"][:2]) + ")"
    details = getattr(document.row, "document_kind_details", None) or {}
    lines = [
        f"### {label} — fichier « {document.filename} » — nature : {document.kind_label or document.kind}"
        f" (confiance {details.get('confidence', 'non évaluée')}) — qualité d'extraction : {quality_text}",
        f"Règle de comparaison : {comparison_rule(candidate_kind, document.kind)}",
    ]
    mapping: dict[str, int] = {}
    counter = 0
    previous_passage, previous_section = None, None
    for q in passages:
        start, end = document.passages[q]
        section = document.sentences[start].section
        if previous_passage is not None and q != previous_passage + 1:
            lines.append("[…]")
        if section != previous_section:
            pages = [document.sentences[i].page for i in range(start, end)]
            lines.append(_section_header("####", document, section, pages))
            previous_section = section
        for number in range(start, end):
            counter += 1
            sid = f"{label}.{counter}"
            mapping[sid] = number
            lines.append(f"[{sid}] {document.sentences[number].text}")
        previous_passage = q
    return "\n".join(lines), mapping


# ---------------------------------------------------------------------------
# Cache des verdicts
# ---------------------------------------------------------------------------
_LLM_VERDICT_CACHE: dict[str, tuple[dict, dict]] = {}
_LLM_VERDICT_CACHE_LOCK = threading.Lock()


def _cached_request(system_prompt: str, user_prompt: str, validator, *, client, thinking, deadline):
    key = hashlib.sha256("\x00".join(
        [config.LLM_MODEL, thinking or config.LLM_THINKING, system_prompt, user_prompt]
    ).encode("utf-8")).hexdigest()
    with _LLM_VERDICT_CACHE_LOCK:
        cached = _LLM_VERDICT_CACHE.get(key)
    if cached is not None:
        payload, audit = cached
        audit = dict(audit, cache_hit=True)
        return validator(json.loads(json.dumps(payload))), audit
    verdict, audit = request_json(system_prompt, user_prompt, validator, client=client,
                                  thinking=thinking, deadline=deadline)
    audit["cache_hit"] = False
    if config.LLM_CACHE_SIZE:
        with _LLM_VERDICT_CACHE_LOCK:
            if len(_LLM_VERDICT_CACHE) >= config.LLM_CACHE_SIZE:
                _LLM_VERDICT_CACHE.pop(next(iter(_LLM_VERDICT_CACHE)))
            _LLM_VERDICT_CACHE[key] = (verdict.model_dump(), audit)
    return verdict, audit


def clear_verdict_cache() -> None:
    with _LLM_VERDICT_CACHE_LOCK:
        _LLM_VERDICT_CACHE.clear()


# ---------------------------------------------------------------------------
# Fiabilité (indice ordinal non calibré)
# ---------------------------------------------------------------------------
def _assess_confidence(*, case_id: str, model_confidence, demonstrated: int, semantic: float,
                       rerank_gap: float | None, candidate_quality: str,
                       reference_quality: str | None) -> dict:
    """Indice de fiabilité sur 5, ordinal et NON calibré (ce n'est pas une probabilité)."""
    reasons: list[str] = []
    level_points = {"élevée": 2, "moyenne": 1, "faible": 0}
    score = level_points.get(model_confidence, 1)
    reasons.append(f"Avis du modèle : {model_confidence or 'non exprimé'}")
    if case_id in {CASE_1, CASE_2}:
        if demonstrated >= 4:
            score += 1
            reasons.append(f"{demonstrated} similitudes démontrées (citations vérifiées des deux côtés)")
        else:
            reasons.append(f"{demonstrated} similitudes démontrées (minimum requis atteint)")
        if rerank_gap is not None and rerank_gap >= 0.05:
            score += 1
            reasons.append("Référence nettement détachée des autres études du registre")
        if semantic >= 0.75:
            score += 1
            reasons.append(f"Proximité sémantique globale élevée (indicateur {semantic:.2f})")
    else:
        if semantic < 0.60:
            score += 2
            reasons.append(f"Référence la plus proche peu similaire (indicateur {semantic:.2f})")
        elif semantic >= 0.75:
            score -= 1
            reasons.append(f"Référence la plus proche assez similaire (indicateur {semantic:.2f}) : vérification conseillée")
        else:
            score += 1
            reasons.append(f"Proximité sémantique intermédiaire (indicateur {semantic:.2f})")
    for label, quality in (("TDR candidat", candidate_quality), ("référence", reference_quality)):
        if quality in {"degrade", "inexploitable"}:
            score -= 1
            reasons.append(f"Qualité d'extraction {quality} du {label} (OCR)")
    score = max(0, min(5, score))
    level = "élevée" if score >= 4 else "moyenne" if score >= 2 else "faible"
    return {"level": level, "score": score, "reasons": reasons, "model_level": model_confidence,
            "calibrated": False,
            "note": "Indice ordinal non calibré sur un jeu annoté : ce n'est pas une probabilité."}


def _peak_memory_mb() -> float | None:
    try:
        import resource

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return round(peak / 1024, 1) if sys.platform != "darwin" else round(peak / 1024 / 1024, 1)
    except Exception:
        try:
            import psutil

            return round(psutil.Process().memory_info().peak_wset / 1024 / 1024, 1)
        except Exception:
            return None


# ---------------------------------------------------------------------------
# Analyse principale
# ---------------------------------------------------------------------------
def analyze_tdr_independently(candidate_text: str | None = None, *,
                              candidate_doc: StructuredDocument | None = None,
                              candidate_name: str = "TDR candidat",
                              rows=None, model=None, llm_client=None,
                              thinking: str | None = None, top_k: int | None = None,
                              weights: dict | None = None) -> dict:
    """Compare un TDR au registre et renvoie un verdict étayé par des preuves vérifiées.

    Lève TechnicalFailure (panne, réponse invalide, document illisible),
    InsufficientEvidenceError (preuves insuffisantes : aucune conclusion) ou
    IndependentTDRError (registre vide, TDR vide).
    """
    started = time.perf_counter()
    perf: dict = {}
    deadline = time.monotonic() + config.LLM_TOTAL_DEADLINE_SECONDS

    # 1. Candidat structuré
    step = time.perf_counter()
    if candidate_doc is None:
        candidate_doc = structured_from_text(candidate_text or "", candidate_name)
    plain = candidate_doc.plain_text()
    if len(plain.strip()) < 80:
        raise IndependentTDRError("Le TDR contient trop peu de texte exploitable.")
    candidate_quality = candidate_doc.quality or {}
    if candidate_quality.get("status") == "inexploitable":
        raise TechnicalFailure(
            "extraction",
            "Le TDR candidat est trop dégradé pour une analyse fiable : "
            + "; ".join(candidate_quality.get("reasons", [])) + ". Fournissez une version de meilleure qualité.",
        )
    candidate_sections = candidate_doc.sections()
    candidate_kind = classify_document(candidate_name, plain, candidate_sections)
    candidate = index_document(candidate_doc, key="candidate", title=candidate_name,
                               filename=candidate_name, kind=candidate_kind["kind"],
                               kind_label=candidate_kind["label"])
    perf["candidate_structuring_ms"] = round((time.perf_counter() - step) * 1000)

    # 2. Registre et classement
    step = time.perf_counter()
    if rows is None:
        rows = _load_all_indexed_references()
    perf["reference_load_ms"] = round((time.perf_counter() - step) * 1000)
    if not rows:
        raise IndependentTDRError(
            "Aucun document n'est présent dans la base documentaire (index PostgreSQL). "
            "Préparez l'index avant de lancer l'analyse."
        )
    model = model or _get_model()
    index = get_reference_index(rows, model, metrics=perf)
    step = time.perf_counter()
    view = candidate_view(candidate, model)
    perf["candidate_embedding_ms"] = round((time.perf_counter() - step) * 1000)
    step = time.perf_counter()
    ranked = rank_references(view, index, model=model, weights=weights, metrics=perf)
    perf["retrieval_ms"] = round((time.perf_counter() - step) * 1000)
    if not ranked:
        raise IndependentTDRError("Aucun document exploitable n'a été trouvé dans la base documentaire.")
    top_k = max(1, min(10, top_k or config.RAG_TOP_K))
    selected = ranked[:top_k]
    # Reprises mot pour mot dans toute la base : leurs documents sources sont
    # examinés même si le document entier est peu proche du TDR.
    step = time.perf_counter()
    verbatim = find_verbatim(candidate, index, model)
    selected_numbers = {item.number for item in selected}
    by_number = {item.number: item for item in ranked}
    extra = [doc for doc in documents_by_share(verbatim["matches"]) if doc not in selected_numbers]
    for doc in extra[: config.VERBATIM_EXTRA_REFERENCES]:
        selected.append(by_number.get(doc) or RankedReference(
            number=doc, document=index.documents[doc], lexical=0.0, semantic=0.0, hybrid=0.0))
    labels = {f"R{i}": item for i, item in enumerate(selected, start=1)}
    perf["verbatim_ms"] = round((time.perf_counter() - step) * 1000)
    perf["verbatim_sentences"] = len({m["sentence"] for m in verbatim["matches"]})

    # 3. Lots du candidat et contexte
    step = time.perf_counter()
    lots = _candidate_lots(candidate, config.CANDIDATE_LOT_CHARS)
    sentence_to_passage = {}
    for p, (s0, s1) in enumerate(candidate.passages):
        for s in range(s0, s1):
            sentence_to_passage[s] = p
    budget = max(1500, config.REFERENCE_BUDGET_CHARS // len(selected))
    prompts = []
    for number, lot in enumerate(lots, start=1):
        candidate_block, candidate_map = _render_candidate(candidate, lot)
        lot_passages = sorted({sentence_to_passage[s] for s in lot})
        reference_blocks, reference_maps = [], {}
        for label, item in labels.items():
            passages = _select_reference_passages(view, lot_passages, index, item, budget)
            block, mapping = _render_reference(label, item, passages, candidate.kind)
            reference_blocks.append(block)
            reference_maps[label] = mapping
        header = (
            f"LOT {number}/{len(lots)} du TDR candidat"
            + (f" : tu vois les sections de ce lot seulement ; les autres sont analysées séparément."
               if len(lots) > 1 else " : le TDR candidat est fourni en entier.")
            + f"\nNATURE DU CANDIDAT : {candidate_kind['label']} (confiance {candidate_kind['confidence']})"
            + f"\nQUALITÉ D'EXTRACTION DU CANDIDAT : {candidate_quality.get('status', 'non mesurée')}"
            + (" — " + "; ".join(candidate_quality.get("reasons", [])[:2]) if candidate_quality.get("reasons") else "")
        )
        user_prompt = (
            header + "\n\n=== TDR CANDIDAT ===\n" + candidate_block
            + f"\n\n=== RÉFÉRENCES DU REGISTRE ({len(labels)}) ===\n"
            + "\n\n".join(reference_blocks)
        )
        prompts.append((user_prompt, candidate_map, reference_maps))
    perf["context_build_ms"] = round((time.perf_counter() - step) * 1000)
    perf["lots"] = len(lots)
    perf["prompt_chars"] = [len(SYSTEM_PROMPT) + len(p[0]) for p in prompts]

    # 4. Appels LLM (un par lot)
    step = time.perf_counter()
    lot_results = []
    audits = []
    for user_prompt, candidate_map, reference_maps in prompts:
        validator = make_validator(set(candidate_map), {k: set(v) for k, v in reference_maps.items()})
        verdict, audit = _cached_request(SYSTEM_PROMPT, user_prompt, validator,
                                         client=llm_client, thinking=thinking, deadline=deadline)
        lot_results.append((verdict, candidate_map, reference_maps))
        audits.append(audit)
    perf["llm_ms"] = round((time.perf_counter() - step) * 1000)

    # 5. Vérification des preuves
    step = time.perf_counter()
    candidate_full = candidate.structured.plain_text()
    checked: list[CheckedSimilarity] = []
    differences, limits = [], []
    lot_verdicts = []
    for verdict, candidate_map, reference_maps in lot_results:
        lot_verdicts.append(verdict)
        for item in verdict.similarities:
            ranked_ref = labels[item.reference]
            checked.append(_check_item(item, ranked_ref, candidate, candidate_map,
                                       reference_maps[item.reference], candidate_full, index, model))
        for diff in verdict.differences:
            differences.append({
                "reference": diff.reference,
                "theme": diff.theme,
                "theme_label": THEME_LABELS.get(diff.theme, diff.theme),
                "candidate": diff.candidate,
                "reference_value": diff.reference_value,
            })
        limits.extend(verdict.limits)

    case_id, reference_label, notes = _aggregate(lot_verdicts, checked)
    checked.extend(_verbatim_evidence(verbatim["matches"], labels, checked, candidate, candidate_full,
                                      index, model))
    limits.extend(notes)
    if candidate_quality.get("status") == "degrade":
        limits.append("Qualité d'extraction dégradée du TDR candidat : "
                      + "; ".join(candidate_quality.get("reasons", [])[:2]))
    if reference_label:
        ref_quality = labels[reference_label].document.quality or {}
        if ref_quality.get("status") in {"degrade", "inexploitable"}:
            limits.append(f"Qualité d'extraction {ref_quality['status']} de la référence retenue : "
                          + "; ".join(ref_quality.get("reasons", [])[:2]))

    # CAS_2 avec trop peu de citations : paires proches trouvées par le moteur, vérifiées pareil.
    if case_id == CASE_2 and support_summary(checked, reference_label)["demonstrated"] < config.MIN_DEMONSTRATED_FOR_MATCH:
        item = labels[reference_label]
        for p, q, _ in recover_pairs(candidate, item.document, view.passage_vectors,
                                     index.doc_vectors(item.number), themes_wanted=CORE_THEMES):
            checked.append(_check_pair(p, q, reference_label, item, candidate, candidate_full, index, model))

    summary = support_summary(checked, reference_label) if reference_label else None
    if case_id in {CASE_1, CASE_2}:
        if summary["demonstrated"] < config.MIN_DEMONSTRATED_FOR_MATCH or not summary["core_themes"]:
            raise InsufficientEvidenceError(
                "Analyse insuffisante : le modèle signale une correspondance, mais les similitudes "
                "citées n'ont pas pu être démontrées (citations des deux documents vérifiées, "
                f"relation mesurée) : {summary['demonstrated']} démontrée(s), "
                f"thèmes métier : {', '.join(summary['core_themes']) or 'aucun'}. "
                "Aucun verdict n'a été enregistré ; un examen humain est nécessaire."
            )
        if case_id == CASE_1 and (summary["demonstrated"] < config.MIN_DEMONSTRATED_FOR_STRONG
                                  or len(summary["themes"]) < 2):
            case_id = CASE_2
            limits.append("Correspondance forte proposée par le modèle, mais les preuves démontrées ne "
                          "justifient qu'une correspondance partielle.")
    else:
        strong = [i for i in checked if i.status == "demontree" and i.origin != "verbatim"
                  and i.category in {"passage_identique", "reformulation"} and i.theme in CORE_THEMES]
        if len(strong) >= config.MIN_DEMONSTRATED_FOR_MATCH:
            raise InsufficientEvidenceError(
                "Analyse insuffisante : le verdict « aucune correspondance » contredit "
                f"{len(strong)} similitudes démontrées sur l'objet de l'étude. "
                "Vérification humaine requise."
            )
    perf["verification_ms"] = round((time.perf_counter() - step) * 1000)

    result = _build_result(
        case_id=case_id, reference_label=reference_label, labels=labels, ranked=ranked,
        checked=checked, differences=differences, limits=limits, lot_verdicts=lot_verdicts,
        audits=audits, candidate=candidate, candidate_kind=candidate_kind,
        candidate_quality=candidate_quality, index=index, view=view, perf=perf, started=started,
        thinking=thinking or config.LLM_THINKING, model=model, verbatim=verbatim,
    )
    return result


def _quote(document: IndexedDocument, number: int, sid: str) -> Quote:
    sentence = document.sentences[number]
    section = document.sections[sentence.section] if document.sections else None
    return Quote(sid, sentence.text, section.title if section else "", section.theme if section else "autre",
                 sentence.page)


def _check_item(item, ranked_ref: RankedReference, candidate, candidate_map, reference_map,
                candidate_full, index, model) -> CheckedSimilarity:
    reference = ranked_ref.document
    return check_similarity(
        reference=item.reference, theme=item.theme, category=item.category, dimension=item.dimension,
        candidate_quotes=[_quote(candidate, candidate_map[s], s) for s in item.candidate_sentences],
        reference_quotes=[_quote(reference, reference_map[s], s) for s in item.reference_sentences],
        explanation=item.explanation, candidate_text=candidate_full,
        reference_text=reference.structured.plain_text(), candidate_kind=candidate.kind,
        reference_kind=reference.kind, index=index, model=model,
    )


def _check_pair(p, q, label, ranked_ref, candidate, candidate_full, index, model) -> CheckedSimilarity:
    reference = ranked_ref.document
    c0, c1 = candidate.passages[p]
    r0, r1 = reference.passages[q]
    section = candidate.sections[candidate.sentences[c0].section] if candidate.sections else None
    return check_similarity(
        reference=label, theme=section.theme if section else "autre", category="reformulation",
        dimension="semantique",
        candidate_quotes=[_quote(candidate, n, f"C{n + 1}") for n in range(c0, c1)],
        reference_quotes=[_quote(reference, n, f"{label}·{n + 1}") for n in range(r0, r1)],
        explanation="Passages proches trouvés par le moteur de recherche (non cités par le modèle).",
        candidate_text=candidate_full, reference_text=reference.structured.plain_text(),
        candidate_kind=candidate.kind, reference_kind=reference.kind, index=index, model=model,
        origin="moteur",
    )


def _aggregate(verdicts: list[Verdict], checked: list[CheckedSimilarity]) -> tuple[str, str, list[str]]:
    """Verdict global à partir des verdicts des lots (règle explicite et prudente)."""
    notes: list[str] = []
    order = {"CAS_1": 2, "CAS_2": 1, "CAS_3": 0}
    best = max(verdicts, key=lambda v: order[v.case_id])
    if best.case_id == "CAS_3":
        return CASE_3, "", notes
    references = {v.reference for v in verdicts if v.case_id != "CAS_3"}
    reference = best.reference
    if len(references) > 1:
        reference = max(references, key=lambda r: support_summary(checked, r)["demonstrated"])
        notes.append("Les lots du TDR désignent des références différentes ; la référence la mieux "
                     "étayée par des similitudes démontrées a été retenue.")
    case = best.case_id
    if len(verdicts) > 1 and case == "CAS_1" and any(v.case_id == "CAS_3" for v in verdicts):
        case = "CAS_2"
        notes.append("Correspondance forte sur une partie du TDR seulement : verdict ramené à "
                     "une correspondance partielle.")
    return CASE_BY_SHORT[case], reference, notes


def _build_result(*, case_id, reference_label, labels, ranked, checked, differences, limits,
                  lot_verdicts, audits, candidate, candidate_kind, candidate_quality, index, view,
                  perf, started, thinking, model=None, verbatim=None) -> dict:
    matched = labels.get(reference_label) if reference_label else None
    matched_doc = matched.document if matched else None
    matched_row = matched_doc.row if matched_doc else None
    name_of = {label: item.document.filename for label, item in labels.items()}

    similarities = []
    for item in checked:
        data = item.to_dict()
        data["reference_file"] = name_of.get(item.reference, item.reference)
        ref_item = labels.get(item.reference)
        data["reference_id"] = getattr(ref_item.document.row, "pk", None) if ref_item else None
        similarities.append(data)
    demonstrated = [s for s in similarities if s["status"] == "demontree"]
    suggested = [s for s in similarities if s["status"] == "suggeree"]
    for diff in differences:
        diff["reference_file"] = name_of.get(diff["reference"], diff["reference"])

    explanation = " ".join(v.explanation for v in lot_verdicts if v.explanation).strip()
    model_conf = min((v.model_confidence for v in lot_verdicts),
                     key=lambda c: {"faible": 0, "moyenne": 1, "élevée": 2}[c])
    top = matched or ranked[0]
    others = [r for r in ranked[: len(labels)] if r is not top]
    gap = (top.rerank - max(r.rerank for r in others)) if others else None
    confidence = _assess_confidence(
        case_id=case_id, model_confidence=model_conf,
        demonstrated=len([s for s in demonstrated if s["reference"] == reference_label]),
        semantic=top.semantic, rerank_gap=gap,
        candidate_quality=candidate_quality.get("status", ""),
        reference_quality=(top.document.quality or {}).get("status"),
    )

    reference_name = matched_doc.filename if matched_doc else ""
    label = Path(reference_name).stem if reference_name else ""
    if case_id == CASE_1:
        recommendation = (f"Considérer le TDR candidat comme un doublon ou une reformulation de la "
                          f"référence « {label} » du registre, après vérification humaine des preuves.")
    elif case_id == CASE_2:
        recommendation = (f"Faire vérifier les éléments communs avec la référence « {label} » avant "
                          "toute validation ou programmation de l'étude.")
    else:
        recommendation = ("Aucune étude similaire démontrée dans le registre : le TDR peut poursuivre "
                          "le circuit normal de validation.")
    verbatim_sources = _verbatim_sources(demonstrated, labels)
    if case_id == CASE_3 and verbatim_sources:
        names = ", ".join(f"« {Path(v['filename']).stem} »" for v in verbatim_sources[:3])
        recommendation = (
            "Le TDR dans son ensemble ne correspond à aucune étude du registre, mais "
            f"{sum(v['sentences'] for v in verbatim_sources)} phrase(s) sont reprises mot pour mot de "
            f"{len(verbatim_sources)} document(s) de la base ({names}) : faire vérifier ces reprises "
            "avant toute validation."
        )

    section_table = _section_comparison(candidate, matched, similarities, differences, reference_label, view, index)
    step = time.perf_counter()
    try:
        coverage = compute_coverage(candidate, index, model, labels, similarities, reference_label or "",
                                    verbatim=verbatim)
    except Exception:  # la synthèse ne doit jamais faire échouer l'analyse
        logger.exception("[TDR RAG] calcul de la couverture par partie impossible")
        coverage = {}
    perf["coverage_ms"] = round((time.perf_counter() - step) * 1000)

    def legacy_point(s):
        return f"{s['theme_label']} — {s['category_label']} : {s['explanation']}"

    matched_demo = [s for s in demonstrated if s["reference"] == reference_label]
    per_reference = []
    if matched_doc is not None:
        per_reference.append({
            "source_id": getattr(matched_row, "pk", None),
            "source": reference_name,
            "title": matched_doc.title,
            "document_type": matched_doc.kind_label,
            "document_kind": matched_doc.kind,
            "level": "forte" if case_id == CASE_1 else "partielle",
            "explanation": explanation[:1200],
            "common_points": [legacy_point(s) for s in matched_demo][:8],
            "differences": [f"{d['theme_label']} : candidat « {d['candidate']} » / référence « {d['reference_value']} »"
                            for d in differences if d["reference"] == reference_label][:8],
            "source_evidence": [q["text"] for s in matched_demo for q in s["reference_quotes"]],
        })

    total_audit = {
        "provider": config.LLM_PROVIDER,
        "requested_model": config.LLM_MODEL,
        "reported_model": next((a.get("reported_model") for a in audits if a.get("reported_model")), None),
        "thinking_requested": thinking,
        "thinking_params_accepted": next((a.get("thinking_params_accepted") for a in audits
                                          if a.get("thinking_params_accepted") is not None), None),
        "thinking_observed": any(a.get("thinking_observed") for a in audits),
        "calls": len(audits),
        "attempts": sum(a.get("attempts", 0) for a in audits),
        "network_retries": sum(a.get("network_retries", 0) for a in audits),
        "format_retries": sum(a.get("format_retries", 0) for a in audits),
        "prompt_tokens": sum(a.get("prompt_tokens", 0) or 0 for a in audits),
        "completion_tokens": sum(a.get("completion_tokens", 0) or 0 for a in audits),
        "reasoning_chars": sum(a.get("reasoning_chars", 0) or 0 for a in audits),
        "cache_hit": all(a.get("cache_hit") for a in audits),
        "errors": [e for a in audits for e in a.get("errors", [])][:10],
    }
    perf.update({
        "llm_calls": len(audits),
        "llm_attempts": total_audit["attempts"],
        "llm_cache_hit": total_audit["cache_hit"],
        "prompt_tokens": total_audit["prompt_tokens"],
        "completion_tokens": total_audit["completion_tokens"],
        "reasoning_chars": total_audit["reasoning_chars"],
        "estimated_cost": estimate_cost(total_audit),
        "references_compared": len(labels),
        "candidate_chars": len(candidate.structured.plain_text()),
        "candidate_sentences": len(candidate.sentences),
        "peak_memory_mb": _peak_memory_mb(),
        "total_ms": round((time.perf_counter() - started) * 1000),
    })
    if perf.get("completion_tokens") and perf.get("llm_ms") and not perf["llm_cache_hit"]:
        perf["tokens_per_second"] = round(perf["completion_tokens"] / (perf["llm_ms"] / 1000), 1)
    logger.warning(
        "[TDR RAG] total=%sms recherche=%sms (reclassement=%sms) llm=%sms (%s appel(s), cache=%s, "
        "tentatives=%s, jetons entrée=%s sortie=%s, raisonnement=%s car.) vérification=%sms",
        perf.get("total_ms"), perf.get("retrieval_ms"), perf.get("rerank_ms"), perf.get("llm_ms"),
        perf.get("llm_calls"), perf.get("llm_cache_hit"), perf.get("llm_attempts"),
        perf.get("prompt_tokens"), perf.get("completion_tokens"), perf.get("reasoning_chars"),
        perf.get("verification_ms"),
    )

    return {
        "mode": "tdr_rag_independent",
        "decision_provider": "independent_rag",
        "decision": case_id,
        "rag_analysis": {
            "engine_version": 2,
            "case_id": case_id,
            "case_title": CASE_TITLES[case_id],
            "model": total_audit["reported_model"] or config.LLM_MODEL,
            "model_audit": total_audit,
            "decision": CASE_TITLES[case_id],
            "explanation": "" if case_id == CASE_3 else explanation[:2500],
            "matched_reference": reference_name,
            "matched_references": per_reference,
            "confidence": confidence["level"],
            "confidence_score": confidence["score"],
            "confidence_reasons": confidence["reasons"],
            "confidence_note": confidence["note"],
            "model_confidence": confidence["model_level"],
            "common_points": [] if case_id == CASE_3 else [legacy_point(s) for s in matched_demo][:10],
            "differences": [] if case_id == CASE_3 else [
                f"{d['theme_label']} : candidat « {d['candidate']} » / référence « {d['reference_value']} »"
                for d in differences if d["reference"] == reference_label][:10],
            "recommendation": recommendation,
            "correspondence_level": {CASE_1: "forte", CASE_2: "moyenne", CASE_3: "nulle"}[case_id],
            "evidence_from_reference": [] if case_id == CASE_3 else
                [q["text"] for s in matched_demo for q in s["reference_quotes"]],
            "similarities": demonstrated,
            "suggested_similarities": suggested,
            "rejected_count": len([s for s in similarities if s["status"] == "rejetee"]),
            "differences_detailed": differences,
            "limits": list(dict.fromkeys(limits))[:10],
            "qualification": qualification(checked, reference_label or None),
            "section_comparison": section_table,
            "coverage": coverage,
            "verbatim_sources": verbatim_sources,
            "candidate_document": {
                "kind": candidate_kind,
                "quality": {k: v for k, v in candidate_quality.items() if k != "pages"},
                "sections": [
                    {"index": s.index + 1, "title": s.title, "theme": s.theme,
                     "theme_label": THEME_LABELS.get(s.theme, s.theme), "pages": s.page_label()}
                    for s in candidate.sections
                ],
            },
            "references_examined": len(labels),
            "retrieval_candidates": [
                {
                    "rank": rank,
                    "label": label_,
                    "source_id": getattr(item.document.row, "pk", None),
                    "title": item.document.title,
                    "filename": item.document.filename,
                    "document_type": item.document.kind_label,
                    "document_kind": item.document.kind,
                    "extraction_quality": (item.document.quality or {}).get("status"),
                    **item.scores(),
                }
                for rank, (label_, item) in enumerate(labels.items(), start=1)
            ],
            "scores_note": "Scores de recherche : indicateurs de classement non calibrés, pas des probabilités.",
            "corpus_references_ranked": len(ranked),
            "batches_examined": len(lot_verdicts),
            "evidence": [
                {"source": s["reference_file"], "point": q["text"],
                 "justification": f"{s['category_label']} vérifiée ({q['page_label']})"}
                for s in matched_demo for q in s["reference_quotes"]
            ],
            "batch_findings": [],
            "settings": {
                "model": config.LLM_MODEL, "thinking": thinking, "top_k": len(labels),
                "retrieve_k": config.RAG_RETRIEVE_K,
            },
            "performance": dict(perf),
        },
        "best_source_id": getattr(matched_row, "pk", None) if matched_row is not None else None,
        "best_source": reference_name or None,
        "sources": [
            {"source_id": i["source_id"], "source": i["source"], "title": i["title"],
             "document_type": i["document_type"], "level": i["level"]}
            for i in per_reference
        ],
        "tfidf_score": None,
        "semantic_score": None,
        "hybrid_score": None,
        "novelty_score": None,
    }


def _verbatim_evidence(matches, labels, checked, candidate, candidate_full, index, model) -> list:
    """Similitudes « passage identique » issues de la détection mot pour mot (sans le modèle).

    Une phrase déjà citée par une similitude démontrée du modèle pour la même
    référence n'est pas répétée.
    """
    label_of = {item.number: label for label, item in labels.items()}
    cited = {(item.reference, q.sid) for item in checked if item.status == "demontree"
             for q in item.candidate_quotes}
    items = []
    for doc in documents_by_share(matches):
        label = label_of.get(doc)
        if label is None:
            continue
        reference = labels[label].document
        for run in group_runs(matches, doc):
            run = [m for m in run if (label, f"C{m['sentence'] + 1}") not in cited]
            if not run:
                continue
            first = candidate.sentences[run[0]["sentence"]]
            section = candidate.sections[first.section] if candidate.sections else None
            theme = section.theme if section is not None and section.theme in THEMES else None
            if theme is None:
                guessed = theme_from_content(" ".join(candidate.sentences[m["sentence"]].text for m in run))
                theme = guessed if guessed in THEMES else "autre"
            ref_positions = list(dict.fromkeys(m["ref_sentence"] for m in run))
            items.append(check_similarity(
                reference=label, theme=theme, category="passage_identique", dimension="lexicale",
                candidate_quotes=[_quote(candidate, m["sentence"], f"C{m['sentence'] + 1}") for m in run],
                reference_quotes=[_quote(reference, p, f"{label}.{p + 1}") for p in ref_positions],
                explanation="Phrase(s) reprise(s) mot pour mot d'un document de la base "
                            "(détection automatique, indépendante du modèle).",
                candidate_text=candidate_full, reference_text=reference.structured.plain_text(),
                candidate_kind=candidate.kind, reference_kind=reference.kind, index=index, model=model,
                origin="verbatim",
            ))
    return items


def _verbatim_sources(demonstrated: list[dict], labels: dict) -> list[dict]:
    """Documents de la base d'où proviennent des phrases reprises mot pour mot (démontrées)."""
    sources: dict[str, dict] = {}
    for item in demonstrated:
        if item.get("origin") != "verbatim":
            continue
        entry = sources.setdefault(item["reference"], {
            "label": item["reference"], "filename": item.get("reference_file", item["reference"]),
            "source_id": item.get("reference_id"), "sentences": 0,
        })
        entry["sentences"] += len(item.get("candidate_quotes", []))
    return sorted(sources.values(), key=lambda e: -e["sentences"])


def _section_comparison(candidate, matched, similarities, differences, reference_label, view, index) -> list[dict]:
    """Tableau thème par thème : présence de chaque côté, similitudes, différences, proximité mesurée."""
    rows = []
    reference_doc = matched.document if matched else None
    ref_vectors = index.doc_vectors(matched.number) if matched else None
    for theme in THEMES:
        cand_sections = [s for s in candidate.sections if s.theme == theme]
        ref_sections = [s for s in reference_doc.sections if s.theme == theme] if reference_doc else []
        demo = [s for s in similarities if s["reference"] == reference_label and s["theme"] == theme
                and s["status"] == "demontree"]
        sugg = [s for s in similarities if s["reference"] == reference_label and s["theme"] == theme
                and s["status"] == "suggeree"]
        diffs = [d for d in differences if d["reference"] == reference_label and d["theme"] == theme]
        proximity = None
        if cand_sections and ref_vectors is not None and len(ref_vectors):
            passages = [p for p in range(len(candidate.passages))
                        if candidate.sections[candidate.passage_section(p)].theme == theme]
            if passages:
                proximity = round(float((view.passage_vectors[passages] @ ref_vectors.T).max(axis=1).mean()), 3)
        if demo:
            status = "similitude démontrée"
        elif sugg:
            status = "rapprochement suggéré"
        elif diffs:
            status = "différence relevée"
        elif not cand_sections:
            status = "absent du TDR candidat"
        elif reference_doc is None:
            status = "aucune référence retenue"
        else:
            status = "aucune similitude démontrée"
        rows.append({
            "theme": theme,
            "theme_label": THEME_LABELS[theme],
            "candidate_sections": [f"{s.title} ({s.page_label()})" for s in cand_sections][:4],
            "reference_sections": [f"{s.title} ({s.page_label()})" for s in ref_sections][:4],
            "demonstrated": len(demo),
            "suggested": len(sugg),
            "differences": len(diffs),
            "proximity": proximity,
            "status": status,
        })
    return rows


# ---------------------------------------------------------------------------
# Aides conservées (tests et compatibilité)
# ---------------------------------------------------------------------------
def _semantic_chunks(text: str, size: int = 1200, overlap: int = 150) -> list[str]:
    normalized = " ".join(str(text or "").split())
    chunks, start = [], 0
    while start < len(normalized):
        end = min(start + size, len(normalized))
        if end < len(normalized):
            boundary = normalized.rfind(" ", start + size // 2, end)
            if boundary > start:
                end = boundary
        chunk = normalized[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(normalized):
            break
        start = max(start + 1, end - overlap)
    return chunks


def _excerpt(text: str, limit: int) -> str:
    text = re.sub(r"\n{3,}", "\n\n", (text or "")).strip()
    if len(text) <= limit:
        return text
    paragraphs = [p.strip() for p in re.split(r"\n+", text) if p.strip()]
    priority = ("objet", "contexte", "objectif", "résultat", "zone", "population",
                "méthodologie", "activité", "livrable", "période", "justification")
    ranked = sorted(enumerate(paragraphs),
                    key=lambda item: sum(word in item[1].casefold() for word in priority), reverse=True)
    selected, used = {}, 0
    for idx, paragraph in ranked:
        remaining = limit - used
        if remaining <= 0:
            break
        piece = paragraph[:remaining]
        if piece:
            selected[idx] = piece
            used += len(piece) + 2
    return "\n\n".join(selected[i] for i in sorted(selected))


def _normalize_evidence(value: str) -> str:
    import unicodedata

    normalized = unicodedata.normalize("NFKC", str(value or "")).casefold()
    return re.sub(r"\s+", " ", normalized).strip()


def _verified_evidence(values, source_text: str) -> list[str]:
    """Citations exactes et assez longues du document source (les autres sont rejetées)."""
    if not isinstance(values, list):
        return []
    source = _normalize_evidence(source_text)
    verified = []
    for value in values[:8]:
        quote = str(value).strip()[:700]
        if len(_normalize_evidence(quote)) >= 35 and _normalize_evidence(quote) in source and quote not in verified:
            verified.append(quote)
    return verified


def _recover_case2_evidence(source_text: str, candidate_text: str, common_points,
                            existing_evidence: list[str]) -> list[str]:
    """Phrases exactes de la référence partageant plusieurs termes métier avec le candidat."""
    import unicodedata

    stopwords = {"avec", "dans", "pour", "entre", "ainsi", "leur", "leurs", "cette", "sont",
                 "être", "avoir", "plus", "moins", "tout", "tous", "elle", "elles", "nous",
                 "vous", "comme", "notamment", "également", "afin", "cadre"}

    def terms(value: str) -> set[str]:
        normalized = unicodedata.normalize("NFKD", str(value or "").casefold())
        normalized = "".join(ch for ch in normalized if not unicodedata.combining(ch))
        return {t for t in re.findall(r"[a-z0-9]{4,}", normalized) if t not in stopwords}

    points = " ".join(str(i) for i in common_points) if isinstance(common_points, list) else ""
    query = terms(points + " " + candidate_text)
    recovered = list(existing_evidence[:2])
    if len(query) < 3:
        return recovered
    seen = {_normalize_evidence(i) for i in recovered}
    ranked = []
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", source_text or ""):
        quote = sentence.strip()
        sentence_terms = terms(quote)
        if len(quote) < 55 or len(sentence_terms) < 5 or _normalize_evidence(quote) in seen:
            continue
        overlap = sentence_terms & query
        coverage = len(overlap) / max(1, len(sentence_terms))
        if len(overlap) >= 3 and coverage >= 0.25:
            ranked.append((len(overlap), coverage, quote))
    ranked.sort(key=lambda item: (item[0], item[1]), reverse=True)
    for _, _, quote in ranked:
        if len(recovered) >= 2:
            break
        recovered.append(quote)
    return recovered
