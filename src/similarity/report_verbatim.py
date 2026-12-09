"""Phrases d'un rapport reprises mot pour mot d'autres rapports du registre.

Le score relatif (src/similarity/relative_similarity.py) compare des passages
d'environ 450 caractères : une phrase copiée au milieu d'un paragraphe y est
diluée et peut passer inaperçue. Ce module repère les reprises phrase par
phrase, dans TOUS les rapports du registre :

- chaque phrase est réduite à ses lettres et chiffres (casse, accents, espaces
  et ponctuation ignorés : robuste aux PDF mal extraits) ;
- recherche exacte dans l'index des phrases du registre, puis, à défaut
  (phrase découpée autrement), recherche du texte dans les rapports les plus
  proches ;
- une phrase présente dans de nombreux rapports (formule de gabarit) n'est pas
  une reprise.

Il fournit aussi la synthèse affichée au responsable : part du rapport copiée
mot pour mot, reformulée, originale, et sources.
"""
from __future__ import annotations

import math
import re
import unicodedata
from collections import defaultdict

MIN_CHARS = 30               # forme compacte minimale d'une phrase comptée comme reprise
BOILERPLATE_MIN_DOCUMENTS = 3
BOILERPLATE_MIN_SHARE = 0.05

_SPLIT = re.compile(r"(?<=[.!?;])\s+(?=[«\"(\[A-ZÀ-Ý0-9•\-–])|\n+")


def compact(text: str) -> str:
    """Lettres et chiffres seulement, sans accents ni casse."""
    folded = unicodedata.normalize("NFKD", str(text or "")).casefold()
    folded = "".join(ch for ch in folded if not unicodedata.combining(ch))
    return re.sub(r"[^0-9a-z]", "", folded)


def split_sentences(text: str) -> list[str]:
    sentences = []
    for part in _SPLIT.split(str(text or "")):
        part = " ".join(part.split())
        if part:
            sentences.append(part)
    return sentences


class SentenceIndex:
    """Index des phrases de tous les rapports du registre (construit une fois par registre)."""

    def __init__(self, texts: list[str]):
        self.sentences: list[list[str]] = [split_sentences(t) for t in texts]
        self.compact_texts = [compact(t) for t in texts]
        self.keys: dict[str, list[tuple[int, int]]] = defaultdict(list)
        for doc, sentences in enumerate(self.sentences):
            for position, sentence in enumerate(sentences):
                key = compact(sentence)
                if len(key) >= MIN_CHARS:
                    self.keys[key].append((doc, position))
        self.keys = dict(self.keys)
        self.common_threshold = max(BOILERPLATE_MIN_DOCUMENTS,
                                    math.ceil(BOILERPLATE_MIN_SHARE * len(texts)))

    def _locate(self, doc: int, key: str) -> str | None:
        for sentence in self.sentences[doc]:
            ref = compact(sentence)
            if len(ref) >= MIN_CHARS and (key in ref or ref in key):
                return sentence
        return None

    def common_positions(self, candidate_text: str) -> set[int]:
        """Phrases du rapport qui sont des formules de gabarit présentes dans de nombreux rapports."""
        positions = set()
        for position, sentence in enumerate(split_sentences(candidate_text)):
            key = compact(sentence)
            if len(key) >= MIN_CHARS and len({d for d, _ in self.keys.get(key, [])}) >= self.common_threshold:
                positions.add(position)
        return positions

    def find(self, candidate_text: str, nearest_docs: list[int] | None = None) -> list[dict]:
        """Reprises mot pour mot : [{candidate_sentence, position, doc, source_sentence}]."""
        matches = []
        for position, sentence in enumerate(split_sentences(candidate_text)):
            key = compact(sentence)
            if len(key) < MIN_CHARS:
                continue
            hits = {}
            for doc, ref_position in self.keys.get(key, []):
                hits.setdefault(doc, self.sentences[doc][ref_position])
            if not hits:
                for doc in nearest_docs or []:
                    if key in self.compact_texts[doc]:
                        hits[doc] = self._locate(doc, key) or sentence
            if not hits or len(hits) >= self.common_threshold:
                continue  # rien trouvé, ou formule de gabarit commune à de nombreux rapports
            for doc, source_sentence in hits.items():
                matches.append({"candidate_sentence": sentence, "position": position,
                                "doc": doc, "source_sentence": source_sentence})
        return matches


def _passage_has_copy(passage: str, copied_keys: set[str]) -> bool:
    """Un passage contenant une phrase copiée est attribué à la copie, pas à une reformulation."""
    return any(compact(s) in copied_keys for s in split_sentences(passage))


def summarize(candidate_text: str, verbatim: list[dict], evidence_groups: list[dict],
              common: set[int] | None = None) -> dict:
    """Part du rapport copiée mot pour mot, reformulée, commune au registre et originale."""
    sentences = split_sentences(candidate_text)
    weights = {i: len(s) for i, s in enumerate(sentences) if len(compact(s)) >= MIN_CHARS}
    total = sum(weights.values()) or 1
    copied = {m["position"] for m in verbatim}
    copied_keys = {compact(m["candidate_sentence"]) for m in verbatim}
    common = (common or set()) - copied

    # Phrases couvertes par un passage reformulé (preuve sémantique), hors copies.
    position_of = defaultdict(list)
    for i, sentence in enumerate(sentences):
        position_of[compact(sentence)].append(i)
    close = set()
    for group in evidence_groups:
        for match in group.get("matches", []):
            passage = match.get("candidate_passage", "")
            if _passage_has_copy(passage, copied_keys):
                continue
            for sentence in split_sentences(passage):
                for i in position_of.get(compact(sentence), []):
                    if i not in copied and i not in common:
                        close.add(i)

    def pct(positions):
        return round(100 * sum(weights.get(i, 0) for i in positions) / total)

    copied_pct = pct(copied)
    close_pct = min(100 - copied_pct, pct(close))
    common_pct = min(100 - copied_pct - close_pct, pct(common))
    return {
        "copied_pct": copied_pct,
        "reformulated_pct": close_pct,
        "common_pct": common_pct,
        "original_pct": max(0, 100 - copied_pct - close_pct - common_pct),
        "copied_sentences": len(copied),
        "sentences": len(weights),
    }


def sources_summary(verbatim: list[dict], evidence_groups: list[dict], rows, candidate_text: str) -> list[dict]:
    """Une ligne par rapport du registre d'où proviennent des reprises (copies ou reformulations)."""
    from pathlib import Path

    sentences = split_sentences(candidate_text)
    total = sum(len(s) for s in sentences if len(compact(s)) >= MIN_CHARS) or 1
    all_copied_keys = {compact(m["candidate_sentence"]) for m in verbatim}
    by_doc: dict[int, dict] = {}

    def entry(doc: int) -> dict:
        if doc not in by_doc:
            row = rows[doc]
            by_doc[doc] = {
                "doc": doc, "source_id": getattr(row, "id", None),
                "source": Path(getattr(row, "file_path", "") or "").name or getattr(row, "title", ""),
                "copied": [], "copied_positions": set(), "reformulated": [], "hybrid_score": 0.0,
                "contextual_verdict": None,
            }
        return by_doc[doc]

    for match in verbatim:
        item = entry(match["doc"])
        if match["position"] not in item["copied_positions"]:
            item["copied_positions"].add(match["position"])
            item["copied"].append({"candidate": match["candidate_sentence"], "source": match["source_sentence"]})
    for group in evidence_groups:
        doc = group.get("index")
        if doc is None or not group.get("matches"):
            continue
        item = entry(doc)
        item["hybrid_score"] = group.get("hybrid_score", 0.0)
        item["contextual_verdict"] = group.get("contextual_verdict")
        for match in group["matches"]:
            if _passage_has_copy(match.get("candidate_passage", ""), all_copied_keys):
                continue  # déjà montré comme copie mot pour mot
            item["reformulated"].append({"candidate": match["candidate_passage"],
                                         "source": match["source_passage"],
                                         "score": match.get("score")})

    result = []
    for item in by_doc.values():
        if not item["copied"] and not item["reformulated"]:
            continue
        copied_chars = sum(len(c["candidate"]) for c in item["copied"])
        item["copied_pct"] = round(100 * copied_chars / total)
        item["copied_count"] = len(item["copied"])
        item["reformulated_count"] = len(item["reformulated"])
        item["nature"] = ("copie et reformulation" if item["copied_count"] and item["reformulated_count"]
                          else "copie mot pour mot" if item["copied_count"] else "reformulation")
        item.pop("copied_positions")
        result.append(item)
    result.sort(key=lambda i: (-i["copied_pct"], -i["copied_count"], -i["reformulated_count"],
                               -i["hybrid_score"]))
    return result
