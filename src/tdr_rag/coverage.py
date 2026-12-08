"""Lecture « déjà présent / nouveau » du TDR candidat, partie par partie.

Objectif : permettre à un responsable de lire en quelques secondes, pour
chaque partie du TDR (contexte, objectifs, activités, livrables…), quelle part
du contenu se retrouve déjà dans la base documentaire et ce qui est nouveau.

Méthode (déterministe, indépendante du modèle de langage) :
1. le TDR candidat est découpé en phrases ; chaque phrase est rattachée à une
   partie (thème de sa section, ou à défaut thème de la similitude démontrée
   qui la cite) ;
2. chaque phrase est comparée à TOUS les passages de la base (proximité
   sémantique) et recherchée textuellement dans les références examinées et
   dans le document le plus proche (comparaison insensible aux espaces, à la
   ponctuation, à la casse et aux accents, donc robuste aux PDF mal extraits) ;
3. statut de la phrase :
   - « identique » : le texte figure tel quel dans un document de la base ;
   - « proche »    : un passage de la base dit la même chose autrement
                     (proximité ≥ COVERAGE_CLOSE_SEMANTIC) ;
   - « nouveau »   : rien d'équivalent n'a été trouvé dans la base ;
4. les pourcentages sont pondérés par la longueur du texte (en caractères).

Ces taux sont des indicateurs de couverture NON calibrés : ils décrivent la
part du texte retrouvée dans la base, pas une probabilité de plagiat.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict

import numpy as np

from src.extraction.structured import fold, page_label
from src.tdr_rag import config
from src.tdr_rag.retrieval import encode
from src.tdr_rag.sections import THEME_LABELS, THEMES

STATUSES = ("identique", "proche", "nouveau")
GROUP_ORDER = THEMES + ("synthese", "autre")
GROUP_LABELS = {**THEME_LABELS, "autre": "Autres éléments (en-têtes, modalités administratives…)"}
NEW_ITEMS_PER_PART = 8
_CHUNK = 256


def compact(text: str) -> str:
    """Lettres et chiffres seulement : « To ut Ca nd id at » == « Tout candidat »."""
    return re.sub(r"[^0-9a-z]", "", fold(text))


def _percentages(values: dict[str, int]) -> dict[str, int]:
    """Pourcentages entiers dont la somme fait exactement 100 (plus forts restes)."""
    total = sum(values.values())
    if not total:
        return {key: 0 for key in values}
    raw = {key: 100 * value / total for key, value in values.items()}
    result = {key: int(value) for key, value in raw.items()}
    for key in sorted(raw, key=lambda k: raw[k] - result[k], reverse=True)[: 100 - sum(result.values())]:
        result[key] += 1
    return result


def _reading(known: int) -> dict:
    if known >= 80:
        return {"level": "present", "label": "Déjà présent dans la base"}
    if known >= 30:
        return {"level": "partiel", "label": "En partie nouveau"}
    return {"level": "nouveau", "label": "Essentiellement nouveau"}


def _sentence_themes(candidate, similarities) -> dict[int, str]:
    """Thème des phrases citées dans une similitude démontrée (repli quand la section est « autre »)."""
    themes: dict[int, str] = {}
    for item in similarities:
        if item.get("status") != "demontree":
            continue
        for quote in item.get("candidate_quotes", []):
            match = re.fullmatch(r"C(\d+)", str(quote.get("id", "")))
            if match and item.get("theme") in THEMES:
                themes.setdefault(int(match.group(1)) - 1, item["theme"])
    return themes


def _compact_text(index, number: int) -> str:
    cache = index.__dict__.setdefault("_coverage_compact", {})
    if number not in cache:
        cache[number] = compact(index.documents[number].structured.plain_text())
    return cache[number]


def compute_coverage(candidate, index, model, labels: dict, similarities: list[dict],
                     reference_label: str = "") -> dict:
    """Part du TDR déjà présente dans la base, globalement et par partie, et contenu nouveau."""
    cited_themes = _sentence_themes(candidate, similarities)
    rows = []  # (numéro, texte, forme compacte, thème)
    for number, sentence in enumerate(candidate.sentences):
        text = " ".join(str(sentence.text or "").split())
        key = compact(text)
        if len(key) < config.COVERAGE_MIN_CHARS:
            continue
        section = (candidate.sections[sentence.section]
                   if candidate.sections and 0 <= sentence.section < len(candidate.sections) else None)
        theme = section.theme if section is not None and section.theme in GROUP_ORDER else "autre"
        if theme == "autre":
            theme = cited_themes.get(number, "autre")
        rows.append((number, text, key, theme))
    if not rows:
        return {}

    # Proximité sémantique de chaque phrase avec le passage le plus proche de toute la base.
    best_sim = np.zeros(len(rows), dtype=np.float32)
    best_owner = np.full(len(rows), -1, dtype=np.int64)
    if model is not None and len(index.vectors):
        vectors = encode(model, [text for _, text, _, _ in rows])
        for start in range(0, len(rows), _CHUNK):
            sims = vectors[start:start + _CHUNK] @ index.vectors.T
            arg = sims.argmax(axis=1)
            best_sim[start:start + _CHUNK] = sims[np.arange(len(arg)), arg]
            best_owner[start:start + _CHUNK] = index.owners[arg]

    label_of = {item.number: label for label, item in labels.items()}
    matched_number = labels[reference_label].number if reference_label in labels else None
    examined = ([matched_number] if matched_number is not None else []) + [
        item.number for item in labels.values() if item.number != matched_number
    ]

    sentences = []
    for i, (number, text, key, theme) in enumerate(rows):
        owner = int(best_owner[i])
        source, status = None, "nouveau"
        for doc_number in examined + ([owner] if owner >= 0 and owner not in examined else []):
            if key in _compact_text(index, doc_number):
                source, status = doc_number, "identique"
                break
        if status == "nouveau" and owner >= 0 and best_sim[i] >= config.COVERAGE_CLOSE_SEMANTIC:
            source, status = owner, "proche"
        sentence = candidate.sentences[number]
        section = (candidate.sections[sentence.section]
                   if candidate.sections and 0 <= sentence.section < len(candidate.sections) else None)
        sentences.append({
            "number": number, "text": text, "chars": len(text), "theme": theme, "status": status,
            "source": source, "proximity": round(float(best_sim[i]), 3),
            "section": section.title if section is not None else "", "page": sentence.page,
        })

    def source_info(number: int, share: int) -> dict:
        document = index.documents[number]
        return {
            "label": label_of.get(number, ""),
            "filename": document.filename,
            "source_id": getattr(document.row, "pk", None),
            "share": share,
        }

    def summarize(items: list[dict]) -> dict:
        chars = {status: sum(s["chars"] for s in items if s["status"] == status) for status in STATUSES}
        pct = _percentages(chars)
        known = pct["identique"] + pct["proche"]
        total = sum(chars.values())
        by_source = Counter()
        for s in items:
            if s["source"] is not None:
                by_source[s["source"]] += s["chars"]
        sources = [source_info(number, round(100 * value / total)) for number, value in by_source.most_common(3)]
        new_items = [s for s in items if s["status"] == "nouveau"]
        return {
            "identical_pct": pct["identique"],
            "close_pct": pct["proche"],
            "known_pct": known,
            "new_pct": pct["nouveau"],
            "chars": total,
            "sentences": len(items),
            "new_sentences": len(new_items),
            "reading": _reading(known),
            "sources": sources,
            "main_source": sources[0] if sources else None,
            "new_content": [
                {"text": s["text"], "section": s["section"], "page": s["page"],
                 "page_label": page_label(s["page"])}
                for s in new_items[:NEW_ITEMS_PER_PART]
            ],
        }

    grouped: dict[str, list[dict]] = defaultdict(list)
    for s in sentences:
        grouped[s["theme"]].append(s)
    parts = []
    for theme in GROUP_ORDER:
        if theme in grouped:
            parts.append({"theme": theme, "theme_label": GROUP_LABELS.get(theme, theme),
                          **summarize(grouped[theme])})

    overall = summarize(sentences)
    business = [p for p in parts if p["theme"] != "autre"]
    most_known = sorted([p for p in business if p["known_pct"] >= 50], key=lambda p: -p["known_pct"])[:3]
    most_new = sorted([p for p in business if p["new_pct"] >= 50], key=lambda p: -p["new_pct"])[:3]

    summary = (f"{overall['known_pct']} % du contenu de ce TDR se retrouve déjà dans la base "
               f"({overall['identical_pct']} % à l'identique, {overall['close_pct']} % sous une forme proche) ; "
               f"{overall['new_pct']} % est nouveau.")
    if most_known:
        summary += " Parties les plus reprises : " + ", ".join(
            f"{p['theme_label']} ({p['known_pct']} %)" for p in most_known) + "."
    if most_new:
        summary += " Parties les plus nouvelles : " + ", ".join(
            f"{p['theme_label']} ({p['new_pct']} % nouveau)" for p in most_new) + "."
    absent = [THEME_LABELS[t] for t in THEMES if t not in grouped]

    return {
        "overall": overall,
        "parts": parts,
        "summary": summary,
        "absent_parts": absent,
        "references_searched": len(index.documents),
        "method": (
            "Chaque phrase du TDR est comparée à l'ensemble des documents de la base "
            f"({len(index.documents)}). « Identique » : texte retrouvé tel quel (espaces, ponctuation et "
            "accents ignorés) ; « proche » : même contenu formulé autrement (proximité sémantique ≥ "
            f"{config.COVERAGE_CLOSE_SEMANTIC:.2f}) ; « nouveau » : rien d'équivalent trouvé. "
            "Pourcentages pondérés par la longueur du texte ; indicateurs non calibrés, "
            "ce n'est pas une probabilité de plagiat."
        ),
        "calibrated": False,
    }
