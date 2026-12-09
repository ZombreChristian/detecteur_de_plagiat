"""Balise de template : surligne les passages repris entre les deux extraits d'une similitude.

Usage : {% load evidence_highlight %}{% highlight_similarity s as hl %}
puis {{ hl.candidate }}, {{ hl.reference }}, {{ hl.candidate_share }}.

Les deux extraits sont comparés mot à mot (casse, accents et ponctuation
ignorés). Seules les suites d'au moins `min_words` mots identiques et dans le
même ordre sont surlignées : un mot isolé (« de », « la », « projet ») n'est
pas une reprise. Calculé à l'affichage : fonctionne aussi pour les analyses
déjà enregistrées. Module autonome (l'interface n'importe pas le dossier src/).
"""
from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from html import escape

from django import template
from django.utils.safestring import mark_safe

register = template.Library()


def fold(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", str(value or "")).casefold()
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))

_TOKEN = re.compile(r"\S+")


def _tokens(text: str) -> list[tuple[str, str]]:
    """(mot tel qu'écrit, forme normalisée) ; la ponctuation seule a une forme vide."""
    return [(raw, re.sub(r"[^0-9a-z]", "", fold(raw))) for raw in _TOKEN.findall(str(text or ""))]


def _render(tokens: list[tuple[str, str]], marked: list[bool], css_class: str) -> str:
    parts, open_ = [], False
    for (raw, _), flag in zip(tokens, marked):
        if flag and not open_:
            parts.append(f'<mark class="{css_class}">')
            open_ = True
        elif not flag and open_:
            parts.append("</mark>")
            open_ = False
        parts.append(escape(raw))
        parts.append(" ")
    if parts and parts[-1] == " ":
        parts.pop()
    if open_:
        parts.append("</mark>")
    # Pas d'espace souligné en fin de passage surligné.
    return "".join(parts).replace(" </mark>", "</mark> ")


def _share(tokens, marked) -> int:
    total = sum(len(norm) for _, norm in tokens)
    if not total:
        return 0
    return round(100 * sum(len(norm) for (_, norm), flag in zip(tokens, marked) if flag) / total)


def highlight_pair(candidate_text: str, reference_text: str, *, min_words: int = 3,
                   candidate_class: str = "hl-cand", reference_class: str = "hl-ref") -> dict:
    """HTML des deux extraits avec les passages communs surlignés, et part du texte reprise."""
    cand, ref = _tokens(candidate_text), _tokens(reference_text)
    # Comparaison sur les mots porteurs de lettres ou de chiffres seulement.
    cand_idx = [i for i, (_, norm) in enumerate(cand) if norm]
    ref_idx = [i for i, (_, norm) in enumerate(ref) if norm]
    cand_words = [cand[i][1] for i in cand_idx]
    ref_words = [ref[i][1] for i in ref_idx]
    minimum = min_words if min(len(cand_words), len(ref_words)) >= 2 * min_words else 2
    cand_marked = [False] * len(cand)
    ref_marked = [False] * len(ref)
    matcher = SequenceMatcher(None, cand_words, ref_words, autojunk=False)
    for a, b, size in matcher.get_matching_blocks():
        if size < minimum:
            continue
        # Toute la plage, ponctuation intermédiaire comprise.
        for i in range(cand_idx[a], cand_idx[a + size - 1] + 1):
            cand_marked[i] = True
        for j in range(ref_idx[b], ref_idx[b + size - 1] + 1):
            ref_marked[j] = True
    return {
        "candidate": _render(cand, cand_marked, candidate_class),
        "reference": _render(ref, ref_marked, reference_class),
        "candidate_share": _share(cand, cand_marked),
        "reference_share": _share(ref, ref_marked),
    }


def similarity_texts(similarity: dict) -> tuple[str, str]:
    candidate = " ".join(q.get("text", "") for q in similarity.get("candidate_quotes", []))
    reference = " ".join(q.get("text", "") for q in similarity.get("reference_quotes", []))
    return candidate, reference


@register.simple_tag
def highlight_similarity(similarity):
    """Citations du candidat et de la référence, passages communs surlignés."""
    try:
        result = highlight_pair(*similarity_texts(similarity or {}))
    except Exception:  # l'affichage ne doit jamais casser la page
        return {}
    result["candidate"] = mark_safe(result["candidate"])  # mots échappés dans _render
    result["reference"] = mark_safe(result["reference"])
    return result


@register.simple_tag
def highlight_texts(candidate, reference):
    """Deux textes libres (passage du document testé, passage de la source), parties communes surlignées."""
    try:
        result = highlight_pair(str(candidate or ""), str(reference or ""))
    except Exception:
        return {}
    result["candidate"] = mark_safe(result["candidate"])
    result["reference"] = mark_safe(result["reference"])
    return result
