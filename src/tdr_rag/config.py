"""Configuration unique du moteur RAG des TDR.

Toutes les valeurs viennent des variables d'environnement (frontend/.env).
Les valeurs par défaut ci-dessous sont celles de frontend/.env.example :
c'est la seule source de vérité pour le moteur, l'API, les scripts et la
documentation. `effective_config()` renvoie la configuration réellement
chargée (sans la clé API) ; elle est affichée au démarrage de l'API.

Les seuils (similarité, preuves, fiabilité) ne sont PAS calibrés : ils
n'ont pas été ajustés sur un jeu de comparaisons annoté par des évaluateurs.
Ce sont des indicateurs, jamais des probabilités. Voir docs/EVALUATION.md.
"""
from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlparse

try:  # le .env est chargé ici pour que le moteur soit utilisable seul (scripts, tests)
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[2] / "frontend" / ".env")
except ImportError:  # pragma: no cover
    pass


def _str(name: str, default: str) -> str:
    return (os.getenv(name) or default).strip()


def _int(name: str, default: int, minimum: int | None = None, maximum: int | None = None) -> int:
    try:
        value = int(str(os.getenv(name, default)).strip())
    except ValueError:
        value = default
    if minimum is not None:
        value = max(minimum, value)
    if maximum is not None:
        value = min(maximum, value)
    return value


def _float(name: str, default: float) -> float:
    try:
        return float(str(os.getenv(name, default)).strip().replace(",", "."))
    except ValueError:
        return default


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() not in {"0", "false", "non", "no", "off"}


# ---------------------------------------------------------------------------
# Fournisseur LLM (Open WebUI d'Elite IT, compatible OpenAI)
# ---------------------------------------------------------------------------
DEFAULT_BASE_URL = "https://elite-it.taild986eb.ts.net/api"
DEFAULT_MODEL = "qwen3.8-27b"

LLM_PROVIDER = "openai_compatible"
LLM_BASE_URL = _str("TDR_LLM_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
LLM_API_KEY = _str("TDR_LLM_API_KEY", "")
LLM_MODEL = _str("TDR_LLM_MODEL", DEFAULT_MODEL)

# Délai d'une requête HTTP vers le fournisseur, et délai total accordé à
# l'ensemble des tentatives d'une analyse (Django attend au plus 30 min).
LLM_TIMEOUT_SECONDS = _int("TDR_LLM_TIMEOUT_SECONDS", 300, minimum=30)
LLM_TOTAL_DEADLINE_SECONDS = _int("TDR_LLM_TOTAL_DEADLINE_SECONDS", 1200, minimum=60)
# Nouvelles tentatives sur erreur réseau, 429 et 5xx (attente progressive).
LLM_MAX_RETRIES = _int("TDR_LLM_MAX_RETRIES", 3, minimum=0, maximum=8)
LLM_RETRY_BASE_SECONDS = _float("TDR_LLM_RETRY_BASE_SECONDS", 2.0)
LLM_RETRY_MAX_WAIT_SECONDS = _float("TDR_LLM_RETRY_MAX_WAIT_SECONDS", 60.0)
# Nouvelle tentative contrôlée si la réponse n'est pas un JSON conforme.
LLM_JSON_RETRIES = _int("TDR_LLM_JSON_RETRIES", 1, minimum=0, maximum=3)

# Mode « thinking » de Qwen : off (défaut) | on | default (aucun paramètre envoyé).
# Ancienne variable TDR_LLM_DISABLE_THINKING conservée pour compatibilité.
_thinking = _str("TDR_LLM_THINKING", "")
if not _thinking:
    _thinking = "off" if _bool("TDR_LLM_DISABLE_THINKING", True) else "default"
LLM_THINKING = _thinking.lower() if _thinking.lower() in {"off", "on", "default"} else "off"

LLM_OUTPUT_TOKENS = _int("TDR_LLM_OUTPUT_TOKENS", 4096, minimum=1024)
LLM_OUTPUT_TOKENS_MAX = _int("TDR_LLM_OUTPUT_TOKENS_MAX", 8192, minimum=LLM_OUTPUT_TOKENS)
LLM_CACHE_SIZE = _int("TDR_LLM_CACHE_SIZE", 256, minimum=0)
# Coût indicatif (monnaie au choix) par millier de jetons ; 0 = non renseigné.
LLM_PRICE_INPUT_PER_1K = _float("TDR_LLM_PRICE_INPUT_PER_1K", 0.0)
LLM_PRICE_OUTPUT_PER_1K = _float("TDR_LLM_PRICE_OUTPUT_PER_1K", 0.0)

# ---------------------------------------------------------------------------
# Recherche et contexte transmis au LLM
# ---------------------------------------------------------------------------
# Références classées par la recherche hybride, puis reclassées ; les
# RAG_TOP_K meilleures sont comparées par Qwen (5 à 10 recommandé).
RAG_RETRIEVE_K = _int("TDR_RAG_RETRIEVE_K", 20, minimum=1, maximum=200)
RAG_TOP_K = _int("TDR_RAG_TOP_K", 5, minimum=1, maximum=10)
# Pondérations du reclassement (voir docs/RAPPORT_DE_MESURE.md pour leur mesure).
RERANK_WEIGHT_HYBRID = _float("TDR_RERANK_WEIGHT_HYBRID", 0.4)
RERANK_WEIGHT_DISTINCT = _float("TDR_RERANK_WEIGHT_DISTINCT", 0.6)
RERANK_WEIGHT_SECTIONS = _float("TDR_RERANK_WEIGHT_SECTIONS", 0.0)
RERANK_WEIGHT_CROSS_ENCODER = _float("TDR_RERANK_WEIGHT_CROSS_ENCODER", 0.0)
# Reclassement cross-encoder multilingue, désactivé par défaut (non évalué
# sur les documents réels). Exemple : cross-encoder/mmarco-mMiniLMv2-L12-H384-v1
RERANKER_MODEL = _str("TDR_RERANKER_MODEL", "")
# Pondérations de la recherche hybride du 1er tour (inchangées).
LEXICAL_WEIGHT = _float("SIMILARITY_LEXICAL_WEIGHT", 0.30)
SEMANTIC_WEIGHT = _float("SIMILARITY_SEMANTIC_WEIGHT", 0.70)

# Le TDR candidat n'est jamais tronqué : ses sections sont réparties en lots
# d'au plus CANDIDATE_LOT_CHARS caractères, chaque lot est comparé aux
# références (un appel LLM par lot).
CANDIDATE_LOT_CHARS = _int("TDR_LLM_CANDIDATE_LOT_CHARS", 24000, minimum=4000)
# Taille totale des extraits de références par appel, répartie entre les
# RAG_TOP_K références.
REFERENCE_BUDGET_CHARS = _int("TDR_LLM_REFERENCE_BUDGET_CHARS", 30000, minimum=4000)

# ---------------------------------------------------------------------------
# Vérification des preuves (indicateurs NON calibrés)
# ---------------------------------------------------------------------------
EVIDENCE_IDENTICAL_RATIO = _float("TDR_EVIDENCE_IDENTICAL_RATIO", 0.85)
EVIDENCE_REFORMULATION_SEMANTIC = _float("TDR_EVIDENCE_REFORMULATION_SEMANTIC", 0.75)
EVIDENCE_IDEA_SEMANTIC = _float("TDR_EVIDENCE_IDEA_SEMANTIC", 0.60)
EVIDENCE_SUGGESTED_SEMANTIC = _float("TDR_EVIDENCE_SUGGESTED_SEMANTIC", 0.45)
# Une phrase présente (quasi à l'identique) dans au moins ce nombre de
# références est une formule courante : elle ne vaut pas preuve.
BOILERPLATE_MIN_DOCUMENTS = _int("TDR_BOILERPLATE_MIN_DOCUMENTS", 3, minimum=2)
# … et dans au moins cette part du registre : plusieurs versions d'une même
# étude (TDR, rapport provisoire, rapport final) ne transforment pas leurs
# phrases propres en « formules courantes ».
BOILERPLATE_MIN_SHARE = _float("TDR_BOILERPLATE_MIN_SHARE", 0.05)
# Couverture du TDR par la base (lecture « déjà présent / nouveau » par partie).
# Une phrase est « proche » d'un passage de la base au-delà de ce seuil de
# proximité sémantique ; les phrases plus courtes que COVERAGE_MIN_CHARS
# (numéros, titres isolés) ne sont pas comptées.
COVERAGE_CLOSE_SEMANTIC = _float("TDR_COVERAGE_CLOSE_SEMANTIC", 0.75)
COVERAGE_MIN_CHARS = _int("TDR_COVERAGE_MIN_CHARS", 25, minimum=5)
# Documents de la base dont des phrases sont reprises mot pour mot : ajoutés aux
# références examinées (au-delà de RAG_TOP_K) même si le document entier est
# peu proche, dans la limite de ce nombre.
VERBATIM_EXTRA_REFERENCES = _int("TDR_VERBATIM_EXTRA_REFERENCES", 3, minimum=0, maximum=5)
MIN_DEMONSTRATED_FOR_MATCH = _int("TDR_MIN_DEMONSTRATED", 2, minimum=1)
MIN_DEMONSTRATED_FOR_STRONG = _int("TDR_MIN_DEMONSTRATED_STRONG", 3, minimum=2)

# ---------------------------------------------------------------------------
# Extraction / OCR
# ---------------------------------------------------------------------------
OCR_MIN_CONFIDENCE = _float("OCR_MIN_CONFIDENCE", 60.0)
OCR_MIN_VALID_WORD_RATIO = _float("OCR_MIN_VALID_WORD_RATIO", 0.60)


def llm_host() -> str:
    return urlparse(LLM_BASE_URL).netloc or LLM_BASE_URL


def effective_config() -> dict:
    """Configuration réellement chargée, sans secret (journaux, /api/health, rapports)."""
    return {
        "llm": {
            "provider": LLM_PROVIDER,
            "base_url": LLM_BASE_URL,
            "model": LLM_MODEL,
            "api_key_configured": bool(LLM_API_KEY),
            "thinking": LLM_THINKING,
            "output_tokens": LLM_OUTPUT_TOKENS,
            "output_tokens_max": LLM_OUTPUT_TOKENS_MAX,
            "timeout_seconds": LLM_TIMEOUT_SECONDS,
            "total_deadline_seconds": LLM_TOTAL_DEADLINE_SECONDS,
            "max_retries": LLM_MAX_RETRIES,
            "json_retries": LLM_JSON_RETRIES,
        },
        "retrieval": {
            "retrieve_k": RAG_RETRIEVE_K,
            "top_k": RAG_TOP_K,
            "lexical_weight": LEXICAL_WEIGHT,
            "semantic_weight": SEMANTIC_WEIGHT,
            "rerank_weights": {
                "hybrid": RERANK_WEIGHT_HYBRID,
                "distinct": RERANK_WEIGHT_DISTINCT,
                "sections": RERANK_WEIGHT_SECTIONS,
                "cross_encoder": RERANK_WEIGHT_CROSS_ENCODER,
            },
            "reranker_model": RERANKER_MODEL or None,
            "candidate_lot_chars": CANDIDATE_LOT_CHARS,
            "reference_budget_chars": REFERENCE_BUDGET_CHARS,
        },
        "evidence": {
            "identical_ratio": EVIDENCE_IDENTICAL_RATIO,
            "reformulation_semantic": EVIDENCE_REFORMULATION_SEMANTIC,
            "idea_semantic": EVIDENCE_IDEA_SEMANTIC,
            "suggested_semantic": EVIDENCE_SUGGESTED_SEMANTIC,
            "boilerplate_min_documents": BOILERPLATE_MIN_DOCUMENTS,
            "boilerplate_min_share": BOILERPLATE_MIN_SHARE,
            "min_demonstrated": MIN_DEMONSTRATED_FOR_MATCH,
            "min_demonstrated_strong": MIN_DEMONSTRATED_FOR_STRONG,
            "coverage_close_semantic": COVERAGE_CLOSE_SEMANTIC,
            "coverage_min_chars": COVERAGE_MIN_CHARS,
            "calibrated": False,
        },
    }


def startup_summary() -> str:
    """Ligne lisible affichée au démarrage de l'API."""
    cfg = effective_config()
    llm = cfg["llm"]
    ret = cfg["retrieval"]
    key = "clé API présente" if llm["api_key_configured"] else "AUCUNE clé API (TDR_LLM_API_KEY vide)"
    return (
        f"modèle={llm['model']} | fournisseur={llm_host()} | thinking={llm['thinking']} | "
        f"jetons={llm['output_tokens']}→{llm['output_tokens_max']} | {key} | "
        f"références comparées={ret['top_k']} (sur {ret['retrieve_k']} présélectionnées) | "
        f"reclassement cross-encoder={'oui' if ret['reranker_model'] else 'non'}"
    )
