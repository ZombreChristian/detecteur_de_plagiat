"""Recherche des références : index par sections, recherche hybride, reclassement.

1. Index : chaque référence est découpée en sections, puis en phrases et en
   passages (≤ 450 caractères, limite du modèle d'embeddings) qui gardent
   leur section, leur titre et leur page. Les vecteurs sont mis en cache sur
   disque par document (modeles/.cache_passages/sec_doc_*.npy).
2. Premier tour (tout le registre) : score hybride inchangé,
   0,30 × TF-IDF + 0,70 × couverture sémantique (pour chaque passage du
   candidat, son meilleur équivalent dans la référence, puis la moyenne).
3. Reclassement des RAG_RETRIEVE_K premières références :
   - spécificité : ce qui rapproche le candidat de CETTE référence plus que
     du reste du registre (on retranche le 80e centile du passage sur
     l'ensemble des références : les gabarits administratifs ne comptent pas) ;
   - couverture des sections : part des sections thématiques du candidat
     qui ont un équivalent proche dans la référence ;
   - facultatif : score d'un cross-encoder multilingue (TDR_RERANKER_MODEL).
   Les RAG_TOP_K premières sont transmises à Qwen.
"""
from __future__ import annotations

import hashlib
import logging
import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from src.extraction.structured import Section, StructuredDocument, fold, structured_from_text
from src.tdr_rag import config
from src.tdr_rag.sections import THEMES

logger = logging.getLogger("tdr_rag.retrieval")

ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = ROOT / "modeles" / ".cache_passages"
PASSAGE_MAX_CHARS = 450
MIN_SENTENCE_CHARS = 3
SECTION_MATCH_THRESHOLD = 0.75
BACKGROUND_QUANTILE = 0.80

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?;])\s+(?=[«\"(\[A-ZÀ-Ý0-9•\-–])")


@dataclass
class Sentence:
    text: str
    section: int
    page: int | None
    kind: str


@dataclass
class IndexedDocument:
    """Un document découpé en sections, phrases et passages."""

    key: str
    title: str
    filename: str
    kind: str
    kind_label: str
    structured: StructuredDocument
    sections: list[Section]
    sentences: list[Sentence]
    passages: list[tuple[int, int]]  # [début, fin) dans `sentences`
    row: object = None
    quality: dict = field(default_factory=dict)

    def passage_text(self, index: int) -> str:
        start, end = self.passages[index]
        return " ".join(s.text for s in self.sentences[start:end])

    def passage_section(self, index: int) -> int:
        return self.sentences[self.passages[index][0]].section


def split_sentences(text: str) -> list[str]:
    """Phrases exactes (sous-chaînes du texte, espaces normalisés)."""
    text = " ".join(str(text or "").split())
    if not text:
        return []
    return [part.strip() for part in _SENTENCE_SPLIT.split(text) if len(part.strip()) >= MIN_SENTENCE_CHARS]


def index_document(structured: StructuredDocument, *, key: str, title: str, filename: str,
                   kind: str = "AUTRE", kind_label: str = "", row=None) -> IndexedDocument:
    sections = structured.sections()
    sentences: list[Sentence] = []
    passages: list[tuple[int, int]] = []
    for section in sections:
        for block in section.blocks:
            if block.kind == "toc":
                continue
            for text in split_sentences(block.text):
                sentences.append(Sentence(text, section.index, block.page, block.kind))
        # Passages : phrases consécutives de la section, ≤ PASSAGE_MAX_CHARS.
    start = 0
    while start < len(sentences):
        end = start + 1
        length = len(sentences[start].text)
        while (
            end < len(sentences)
            and sentences[end].section == sentences[start].section
            and length + 1 + len(sentences[end].text) <= PASSAGE_MAX_CHARS
        ):
            length += 1 + len(sentences[end].text)
            end += 1
        passages.append((start, end))
        start = end
    return IndexedDocument(key, title, filename, kind, kind_label, structured, sections,
                           sentences, passages, row, structured.quality or {})


def document_from_row(row) -> IndexedDocument:
    """Référence de la base → document indexé (structure enregistrée, sinon reconstruite)."""
    structured = StructuredDocument.from_dict(getattr(row, "structure", None) or {})
    if structured is None:
        structured = structured_from_text(row.extracted_text or row.cleaned_text or "", str(row.file_path))
    details = getattr(row, "document_kind_details", None) or {}
    kind = getattr(row, "document_kind", "") or details.get("kind") or "AUTRE"
    from src.tdr_rag.sections import DOCUMENT_KINDS

    return index_document(
        structured,
        key=str(row.pk),
        title=str(row.title or ""),
        filename=Path(str(row.file_path)).name,
        kind=kind,
        kind_label=DOCUMENT_KINDS.get(kind, kind),
        row=row,
    )


# ---------------------------------------------------------------------------
# Encodage avec cache disque par document
# ---------------------------------------------------------------------------
def encode(model, texts: list[str], batch_size: int = 64) -> np.ndarray:
    if not texts:
        return np.zeros((0, 384), dtype=np.float32)
    return np.asarray(model.encode(
        texts, batch_size=batch_size, normalize_embeddings=True,
        show_progress_bar=False, convert_to_numpy=True,
    ), dtype=np.float32)


def model_tag(model) -> str:
    """Identité du modèle d'embeddings, incluse dans la clé du cache disque."""
    tag = getattr(model, "cache_tag", None)
    if tag:
        return str(tag)
    try:
        from src.similarity.model_manager import MODEL_NAME

        return f"{MODEL_NAME}:{(getattr(model, 'get_embedding_dimension', None) or model.get_sentence_embedding_dimension)()}"
    except Exception:
        return type(model).__name__


def encode_cached(model, texts: list[str], prefix: str = "sec_doc") -> np.ndarray:
    digest = hashlib.sha256(
        (model_tag(model) + "\x01" + "\x00".join(texts)).encode("utf-8")
    ).hexdigest()[:24]
    cache_file = CACHE_DIR / f"{prefix}_{digest}.npy"
    if cache_file.is_file():
        try:
            vectors = np.load(cache_file)
            if vectors.shape[0] == len(texts):
                return vectors.astype(np.float32)
        except Exception:
            pass
    vectors = encode(model, texts)
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        np.save(cache_file, vectors)
    except OSError:
        pass
    return vectors


def sentence_key(text: str) -> str:
    """Forme normalisée d'une phrase (repérage des formules répétées dans le registre)."""
    key = re.sub(r"\d+", "#", fold(text))
    key = re.sub(r"[^\w#]+", " ", key)
    return " ".join(key.split())


# ---------------------------------------------------------------------------
# Index du registre
# ---------------------------------------------------------------------------
class ReferenceIndex:
    def __init__(self, documents: list[IndexedDocument], model):
        from sklearn.feature_extraction.text import TfidfVectorizer

        started = time.perf_counter()
        self.documents = documents
        texts = [d.structured.plain_text() or d.title for d in documents]
        self.vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
        try:
            self.tfidf = self.vectorizer.fit_transform(texts)
        except ValueError:
            self.vectorizer, self.tfidf = None, None
        vectors, owners, offsets = [], [], []
        total = 0
        for number, doc in enumerate(documents):
            texts_doc = [doc.passage_text(i) for i in range(len(doc.passages))] or [doc.title or " "]
            offsets.append(total)
            vectors.append(encode_cached(model, texts_doc))
            owners.extend([number] * len(texts_doc))
            total += len(texts_doc)
        self.vectors = np.concatenate(vectors) if vectors else np.zeros((0, 384), np.float32)
        self.owners = np.asarray(owners, dtype=np.int32)
        self.offsets = np.asarray(offsets, dtype=np.int64)
        # Fréquence des phrases dans le registre (formules administratives courantes).
        frequency: dict[str, int] = {}
        for doc in documents:
            for key in {sentence_key(s.text) for s in doc.sentences if len(s.text) >= 30}:
                frequency[key] = frequency.get(key, 0) + 1
        self.sentence_frequency = frequency
        if self.vectorizer is not None:
            idf = self.vectorizer.idf_
            self.idf_median = float(np.median(idf))
            self.vocabulary = self.vectorizer.vocabulary_
            self.idf = idf
        else:
            self.idf_median, self.vocabulary, self.idf = 0.0, {}, None
        self.build_ms = round((time.perf_counter() - started) * 1000)

    def doc_vectors(self, number: int) -> np.ndarray:
        start = self.offsets[number]
        end = self.offsets[number + 1] if number + 1 < len(self.offsets) else len(self.vectors)
        return self.vectors[start:end]

    def is_common_phrase(self, text: str) -> bool:
        """Phrase répétée dans de nombreux documents du registre (formule administrative)."""
        import math

        threshold = max(config.BOILERPLATE_MIN_DOCUMENTS,
                        math.ceil(config.BOILERPLATE_MIN_SHARE * len(self.documents)))
        return self.sentence_frequency.get(sentence_key(text), 0) >= threshold

    def informative_tokens(self, text: str) -> set[str]:
        """Mots du texte plus rares que la médiane du registre (idf élevé)."""
        tokens = set(re.findall(r"\w{3,}", str(text or "").lower()))
        if self.idf is None:
            return tokens
        return {
            t for t in tokens
            if t in self.vocabulary and self.idf[self.vocabulary[t]] > self.idf_median
        }


_INDEX: ReferenceIndex | None = None
_INDEX_KEY = None
_INDEX_LOCK = threading.RLock()


def _index_key(rows) -> tuple:
    return tuple(
        (row.pk, str(row.content_hash or ""), str(getattr(row, "embedding_model", "") or ""),
         int((getattr(row, "structure", None) or {}).get("version") or 0))
        for row in rows
    ) + (PASSAGE_MAX_CHARS,)


def get_reference_index(rows, model, metrics: dict | None = None) -> ReferenceIndex:
    """Index mémoire du registre ; reconstruit seulement si une référence change."""
    global _INDEX, _INDEX_KEY
    key = _index_key(rows) + (model_tag(model),)
    with _INDEX_LOCK:
        if _INDEX is not None and _INDEX_KEY == key:
            if metrics is not None:
                metrics["reference_index_build_ms"] = 0
                metrics["reference_index_cache_hit"] = True
            return _INDEX
        documents = [document_from_row(row) for row in rows]
        index = ReferenceIndex(documents, model)
        _INDEX, _INDEX_KEY = index, key
        if metrics is not None:
            metrics["reference_index_build_ms"] = index.build_ms
            metrics["reference_index_cache_hit"] = False
        return index


def reset_index_cache() -> None:
    global _INDEX, _INDEX_KEY
    with _INDEX_LOCK:
        _INDEX, _INDEX_KEY = None, None


# ---------------------------------------------------------------------------
# Classement
# ---------------------------------------------------------------------------
@dataclass
class RankedReference:
    number: int  # position dans l'index
    document: IndexedDocument
    lexical: float
    semantic: float
    hybrid: float
    distinct: float = 0.0
    section_coverage: float = 0.0
    cross_encoder: float | None = None
    rerank: float = 0.0
    first_round_rank: int = 0

    def scores(self) -> dict:
        return {
            "lexical_score": round(self.lexical, 4),
            "semantic_score": round(self.semantic, 4),
            "hybrid_score": round(self.hybrid, 4),
            "specificity_score": round(self.distinct, 4),
            "section_coverage": round(self.section_coverage, 4),
            "cross_encoder_score": None if self.cross_encoder is None else round(self.cross_encoder, 4),
            "rerank_score": round(self.rerank, 4),
            "first_round_rank": self.first_round_rank,
        }


@dataclass
class CandidateView:
    document: IndexedDocument
    passage_vectors: np.ndarray
    themed_sections: dict[int, list[int]]  # section → passages


def candidate_view(candidate: IndexedDocument, model) -> CandidateView:
    texts = [candidate.passage_text(i) for i in range(len(candidate.passages))]
    vectors = encode(model, texts, batch_size=32)
    themed: dict[int, list[int]] = {}
    for p in range(len(candidate.passages)):
        section = candidate.sections[candidate.passage_section(p)] if candidate.sections else None
        if section is not None and section.theme in THEMES:
            themed.setdefault(section.index, []).append(p)
    return CandidateView(candidate, vectors, themed)


def rank_references(view: CandidateView, index: ReferenceIndex, *, model=None,
                    weights: dict | None = None, retrieve_k: int | None = None,
                    metrics: dict | None = None) -> list[RankedReference]:
    """Classement complet : premier tour hybride, puis reclassement des meilleurs."""
    from sklearn.metrics.pairwise import cosine_similarity

    started = time.perf_counter()
    n_docs = len(index.documents)
    if n_docs == 0 or len(view.passage_vectors) == 0:
        return []
    if index.vectorizer is not None:
        lexical = cosine_similarity(
            index.vectorizer.transform([view.document.structured.plain_text()]), index.tfidf
        ).ravel()
    else:
        lexical = np.zeros(n_docs)
    similarity = view.passage_vectors @ index.vectors.T  # passages candidat × passages registre
    best = np.maximum.reduceat(similarity, index.offsets, axis=1)  # P × R
    semantic = np.clip(best.mean(axis=0), 0, 1)
    hybrid = config.LEXICAL_WEIGHT * np.clip(lexical, 0, 1) + config.SEMANTIC_WEIGHT * semantic
    order = np.argsort(-hybrid, kind="stable")
    first_round_ms = round((time.perf_counter() - started) * 1000)

    rerank_started = time.perf_counter()
    # Spécificité : excédent au-dessus du « bruit de fond » de chaque passage.
    background = np.quantile(best, BACKGROUND_QUANTILE, axis=1, keepdims=True) if n_docs > 1 else 0
    distinct = np.clip(best - background, 0, None).mean(axis=0)
    distinct_max = float(distinct.max()) or 1.0
    # Couverture des sections thématiques du candidat.
    section_rows = list(view.themed_sections.values())
    if section_rows:
        per_section = np.stack([best[rows].max(axis=0) for rows in section_rows])
        coverage = (per_section >= SECTION_MATCH_THRESHOLD).mean(axis=0)
    else:
        coverage = np.zeros(n_docs)
    w = {
        "hybrid": config.RERANK_WEIGHT_HYBRID,
        "distinct": config.RERANK_WEIGHT_DISTINCT,
        "sections": config.RERANK_WEIGHT_SECTIONS,
        "cross_encoder": config.RERANK_WEIGHT_CROSS_ENCODER if config.RERANKER_MODEL else 0.0,
    }
    if weights:
        w.update(weights)
    retrieve_k = retrieve_k or config.RAG_RETRIEVE_K
    ranked: list[RankedReference] = []
    for position, number in enumerate(order):
        number = int(number)
        ranked.append(RankedReference(
            number, index.documents[number], float(lexical[number]), float(semantic[number]),
            float(hybrid[number]), float(distinct[number] / distinct_max),
            float(coverage[number]), first_round_rank=position + 1,
        ))
    head, tail = ranked[:retrieve_k], ranked[retrieve_k:]
    if w["cross_encoder"] > 0:
        _apply_cross_encoder(view, index, head, best, metrics)
    for item in head:
        item.rerank = (
            w["hybrid"] * item.hybrid + w["distinct"] * item.distinct
            + w["sections"] * item.section_coverage
            + w["cross_encoder"] * (item.cross_encoder or 0.0)
        )
    head.sort(key=lambda r: r.rerank, reverse=True)
    for item in tail:
        item.rerank = item.hybrid * w["hybrid"]
    if metrics is not None:
        metrics["first_round_ms"] = first_round_ms
        metrics["rerank_ms"] = round((time.perf_counter() - rerank_started) * 1000)
        metrics["candidate_passages"] = int(len(view.passage_vectors))
        metrics["registry_passages"] = int(len(index.vectors))
    return head + tail


_CROSS_ENCODER = None


def _apply_cross_encoder(view, index, head, best, metrics) -> None:
    """Reclassement facultatif par cross-encoder (paires passage candidat / meilleur passage)."""
    global _CROSS_ENCODER
    started = time.perf_counter()
    try:
        if _CROSS_ENCODER is None:
            from sentence_transformers import CrossEncoder

            _CROSS_ENCODER = CrossEncoder(config.RERANKER_MODEL, max_length=512)
    except Exception as exc:  # modèle absent ou non téléchargeable
        logger.warning("Cross-encoder %s indisponible : %s", config.RERANKER_MODEL, exc)
        return
    candidate = view.document
    for item in head:
        vectors = index.doc_vectors(item.number)
        if not len(vectors):
            item.cross_encoder = 0.0
            continue
        sims = view.passage_vectors @ vectors.T
        top = np.argsort(-sims.max(axis=1))[:8]
        pairs = [
            (candidate.passage_text(int(p)), item.document.passage_text(int(sims[p].argmax())))
            for p in top
        ]
        scores = np.asarray(_CROSS_ENCODER.predict(pairs), dtype=np.float32)
        item.cross_encoder = float((1 / (1 + np.exp(-scores))).mean())
    if metrics is not None:
        metrics["cross_encoder_ms"] = round((time.perf_counter() - started) * 1000)
