"""Détection des phrases reprises mot pour mot, dans TOUTE la base, sans le modèle de langage.

Pourquoi : le classement des références se fait sur le document entier et le
modèle juge l'ensemble du TDR. Une phrase copiée d'un document, insérée dans un
TDR par ailleurs différent, peut donc échapper aux deux (le document source
n'est pas assez proche globalement, ou le modèle conclut « aucune
correspondance » sans la citer). Cette étape déterministe repère ces reprises :

1. chaque phrase de chaque document de la base est réduite à ses lettres et
   chiffres (casse, accents, espaces et ponctuation ignorés : robuste aux PDF
   mal extraits) et indexée ;
2. chaque phrase du TDR testé est cherchée dans cet index ; à défaut (phrase
   découpée autrement), on vérifie si elle figure dans le texte des documents
   dont un passage est sémantiquement le plus proche ;
3. une phrase présente dans de nombreux documents (formule administrative
   courante) n'est pas retenue comme reprise.
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np

from src.tdr_rag import config
from src.tdr_rag.coverage import compact
from src.tdr_rag.retrieval import encode

MIN_CHARS = 30          # forme compacte : en deçà, une phrase est trop courte pour valoir reprise
SEMANTIC_CANDIDATES = 3  # documents examinés par phrase quand la recherche exacte échoue
_CHUNK = 256


def _sentence_map(index) -> dict[str, list[tuple[int, int]]]:
    """Index (construit une fois par registre) : forme compacte d'une phrase → (document, phrase)."""
    cached = index.__dict__.get("_verbatim_map")
    if cached is None:
        cached = defaultdict(list)
        for number, document in enumerate(index.documents):
            for position, sentence in enumerate(document.sentences):
                key = compact(sentence.text)
                if len(key) >= MIN_CHARS:
                    cached[key].append((number, position))
        cached = dict(cached)
        index.__dict__["_verbatim_map"] = cached
    return cached


def _compact_text(index, number: int) -> str:
    cache = index.__dict__.setdefault("_coverage_compact", {})
    if number not in cache:
        cache[number] = compact(index.documents[number].structured.plain_text())
    return cache[number]


def _locate(document, key: str, passage: int | None) -> int | None:
    """Phrase de la référence qui contient la phrase reprise (ou y est contenue)."""
    ranges = []
    if passage is not None and 0 <= passage < len(document.passages):
        ranges.append(range(*document.passages[passage]))
    ranges.append(range(len(document.sentences)))
    for positions in ranges:
        for position in positions:
            ref_key = compact(document.sentences[position].text)
            if len(ref_key) >= MIN_CHARS and (key in ref_key or ref_key in key):
                return position
    return None


def find_verbatim(candidate, index, model=None) -> dict:
    """Phrases du TDR reprises mot pour mot de documents de la base.

    Renvoie {"matches": [{sentence, doc, ref_sentence, chars}], "vectors": {phrase: vecteur}}.
    Les vecteurs des phrases du candidat sont réutilisés par le calcul de couverture.
    """
    import math

    sentence_map = _sentence_map(index)
    common_threshold = max(config.BOILERPLATE_MIN_DOCUMENTS,
                           math.ceil(config.BOILERPLATE_MIN_SHARE * len(index.documents)))
    numbers, keys = [], []
    for number, sentence in enumerate(candidate.sentences):
        key = compact(sentence.text)
        if len(key) >= MIN_CHARS:
            numbers.append(number)
            keys.append(key)

    vectors = {}
    passages_by_sentence: dict[int, list[int]] = {}
    if model is not None and numbers and len(index.vectors):
        encoded = encode(model, [" ".join(candidate.sentences[n].text.split()) for n in numbers])
        for start in range(0, len(numbers), _CHUNK):
            sims = encoded[start:start + _CHUNK] @ index.vectors.T
            top = np.argsort(-sims, axis=1)[:, : SEMANTIC_CANDIDATES * 4]
            for row, number in enumerate(numbers[start:start + _CHUNK]):
                passages_by_sentence[number] = [int(p) for p in top[row]]
        vectors = {number: encoded[i] for i, number in enumerate(numbers)}

    matches = []
    for number, key in zip(numbers, keys):
        hits = sentence_map.get(key, [])
        docs = {doc for doc, _ in hits}
        if not hits:
            # Phrase découpée autrement dans la référence : recherche dans les documents les plus proches.
            seen = set()
            for passage in passages_by_sentence.get(number, []):
                doc = int(index.owners[passage])
                if doc in seen:
                    continue
                seen.add(doc)
                if key in _compact_text(index, doc):
                    local = passage - int(index.offsets[doc])
                    position = _locate(index.documents[doc], key, local)
                    if position is not None:
                        hits.append((doc, position))
                        docs.add(doc)
                if len(seen) >= SEMANTIC_CANDIDATES:
                    break
        if not hits or len(docs) >= common_threshold:
            continue  # rien trouvé, ou formule courante dans le registre
        seen_docs = set()
        for doc, position in hits:
            if doc in seen_docs:
                continue
            seen_docs.add(doc)
            matches.append({"sentence": number, "doc": doc, "ref_sentence": position,
                            "chars": len(candidate.sentences[number].text)})
    return {"matches": matches, "vectors": vectors}


def documents_by_share(matches: list[dict]) -> list[int]:
    """Documents de la base classés par quantité de texte repris (le plus repris d'abord)."""
    chars: dict[int, int] = defaultdict(int)
    for match in matches:
        chars[match["doc"]] += match["chars"]
    return sorted(chars, key=lambda doc: -chars[doc])


def group_runs(matches: list[dict], doc: int, max_sentences: int = 4) -> list[list[dict]]:
    """Phrases reprises d'un même document, regroupées par suites consécutives."""
    items = sorted((m for m in matches if m["doc"] == doc), key=lambda m: m["sentence"])
    runs: list[list[dict]] = []
    for item in items:
        last = runs[-1][-1] if runs else None
        if (last is not None and item["sentence"] == last["sentence"] + 1
                and len(runs[-1]) < max_sentences):
            runs[-1].append(item)
        else:
            runs.append([item])
    return runs
