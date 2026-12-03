"""Similarité relative au corpus pour la détection de plagiat des rapports.

Problème résolu
---------------
Les rapports d'un même registre suivent souvent un même modèle (introduction,
méthodologie, recommandations types). Une similarité « brute » rapproche alors
n'importe quel rapport de tous les autres : tout dépasse un seuil de 10 %.

Principe
--------
Pour chaque passage du rapport contrôlé, on mesure sa proximité avec la
référence examinée, puis on retranche le « bruit de fond » : la proximité que
ce même passage obtient habituellement avec les autres documents du corpus
(80e centile). Seul l'excédent compte.

- Un passage de gabarit, proche de tous les rapports, n'apporte rien.
- Un passage propre à la référence (sujet, zone, chiffres) apporte beaucoup,
  même reformulé, car la comparaison est sémantique.

Le même raisonnement est appliqué au score TF-IDF du document. Le score
hybride reste 30 % lexical + 70 % sémantique, chacun entre 0 et 1.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

import numpy as np

BACKGROUND_QUANTILE = 0.80
# Un passage est retenu comme preuve s'il est proche de la référence ET
# nettement plus proche d'elle que du reste du corpus.
EVIDENCE_MIN_SIMILARITY = 0.60
EVIDENCE_MIN_GAIN = 0.05
# Le modèle d'embedding tronque au-delà de 128 jetons (~450 caractères).
PASSAGE_MAX_CHARS = 450


def split_passages(text: str, max_chars: int = PASSAGE_MAX_CHARS) -> list[str]:
    """Découpe par paragraphe, puis par groupes de phrases sous `max_chars`."""
    passages = []
    for paragraph in re.split(r"\n\s*\n+", text or ""):
        paragraph = re.sub(r"\s+", " ", paragraph).strip()
        if not paragraph:
            continue
        if len(paragraph) <= max_chars:
            passages.append(paragraph)
            continue
        current = ""
        for sentence in re.split(r"(?<=[.!?;])\s+", paragraph):
            if current and len(current) + len(sentence) + 1 > max_chars:
                passages.append(current)
                current = sentence
            else:
                current = f"{current} {sentence}".strip()
        if current:
            passages.append(current)
    return passages


def _background(values: np.ndarray, exclude: int) -> np.ndarray:
    """Bruit de fond : centile des colonnes autres que `exclude` (ligne par ligne)."""
    others = np.delete(values, exclude, axis=-1)
    if others.shape[-1] == 0:
        return np.zeros(values.shape[:-1], dtype=np.float32)
    return np.quantile(others, BACKGROUND_QUANTILE, axis=-1)


class RelativeIndex:
    """Index en mémoire des passages de toutes les références."""

    def __init__(self, texts: list[str], model, cache_dir: Path | None = None):
        self.passages: list[list[str]] = [split_passages(t) for t in texts]
        self.offsets = np.cumsum([0] + [len(doc) for doc in self.passages])
        # Cache disque par document : ajouter un document n'encode que lui.
        parts = [self._encode_with_cache(doc, model, cache_dir) for doc in self.passages]
        self.vectors = (
            np.concatenate(parts) if parts else np.zeros((0, 384), dtype=np.float32)
        )

    @staticmethod
    def _encode_with_cache(flat, model, cache_dir):
        digest = hashlib.sha256("\x00".join(flat).encode("utf-8")).hexdigest()[:16]
        cache_file = Path(cache_dir) / f"rel_doc_{digest}.npy" if cache_dir else None
        if cache_file is not None and cache_file.is_file():
            vectors = np.load(cache_file)
            if vectors.shape[0] == len(flat):
                return vectors
        if not flat:
            return np.zeros((0, 384), dtype=np.float32)
        vectors = np.asarray(
            model.encode(
                flat, batch_size=64, normalize_embeddings=True,
                show_progress_bar=False, convert_to_numpy=True,
            ),
            dtype=np.float32,
        )[: len(flat)]
        if cache_file is not None:
            try:
                cache_file.parent.mkdir(parents=True, exist_ok=True)
                np.save(cache_file, vectors)
            except OSError:
                pass
        return vectors

    def score(self, candidate_text: str, model, lexical_scores: np.ndarray,
              lexical_weight: float = 0.30, semantic_weight: float = 0.70) -> dict:
        """Scores relatifs de chaque référence + détail des passages pour l'affichage."""
        candidate_passages = split_passages(candidate_text)
        n_docs = len(self.passages)
        if not candidate_passages or n_docs == 0:
            return {"candidate_passages": candidate_passages, "documents": []}

        cand = np.asarray(
            model.encode(candidate_passages, batch_size=64, normalize_embeddings=True,
                         show_progress_bar=False, convert_to_numpy=True),
            dtype=np.float32,
        )
        sims = cand @ self.vectors.T  # (passages candidat, passages registre)

        best = np.zeros((len(candidate_passages), n_docs), dtype=np.float32)
        best_idx = np.zeros((len(candidate_passages), n_docs), dtype=np.int64)
        for d in range(n_docs):
            start, end = self.offsets[d], self.offsets[d + 1]
            if end > start:
                block = sims[:, start:end]
                best[:, d] = block.max(axis=1)
                best_idx[:, d] = block.argmax(axis=1)

        lexical_scores = np.asarray(lexical_scores, dtype=np.float32)
        documents = []
        for d in range(n_docs):
            background = _background(best, d)
            gain = np.clip(best[:, d] - background, 0.0, None)
            room = np.clip(1.0 - background, 1e-6, None)
            semantic = float(gain.sum() / room.sum())

            lex_bg = float(_background(lexical_scores[None, :], d)[0])
            lexical = max(0.0, (float(lexical_scores[d]) - lex_bg) / max(1e-6, 1.0 - lex_bg))

            evidence = [
                (float(gain[i]), i) for i in range(len(candidate_passages))
                if best[i, d] >= EVIDENCE_MIN_SIMILARITY and gain[i] >= EVIDENCE_MIN_GAIN
            ]
            evidence.sort(reverse=True)
            matches = []
            for g, i in evidence:
                j = int(best_idx[i, d])
                matches.append({
                    "candidate_passage": candidate_passages[i],
                    "source_passage": self.passages[d][j],
                    "semantic_score": round(float(best[i, d]), 4),
                    "distinctive_gain": round(g, 4),
                    "score": round(float(best[i, d]), 4),
                })
            documents.append({
                "index": d,
                "tfidf_score": round(float(np.clip(lexical, 0, 1)), 4),
                "raw_tfidf_score": round(float(lexical_scores[d]), 4),
                "semantic_score": round(float(np.clip(semantic, 0, 1)), 4),
                "hybrid_score": round(float(np.clip(
                    lexical_weight * lexical + semantic_weight * semantic, 0, 1)), 4),
                "coverage": round(len(evidence) / len(candidate_passages), 4),
                "matches": matches,
            })
        return {"candidate_passages": candidate_passages, "documents": documents}
