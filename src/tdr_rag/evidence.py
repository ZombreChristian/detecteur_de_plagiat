"""Vérification des similitudes citées par le modèle.

Chaque similitude doit citer des phrases des DEUX documents. Le serveur :
1. remplace les identifiants par le texte exact, avec section et page ;
2. vérifie que les textes sont bien présents dans les documents ;
3. mesure la relation entre l'extrait du candidat et celui de la référence
   (ressemblance des caractères, mots rares partagés, proximité sémantique) ;
4. vérifie que la catégorie annoncée est cohérente avec ces mesures ;
5. écarte les formules administratives courantes (présentes dans plusieurs
   documents du registre) : elles ne valent pas preuve de copie.

Résultat pour chaque similitude :
- « démontrée » : la relation est vérifiée et la catégorie est cohérente ;
- « suggérée » : rapprochement plausible mais non démontré (seuil non atteint,
  formule courante, catégorie non cohérente) — affiché, jamais compté ;
- « rejetée » : citations sans rapport entre elles.

Les seuils sont des indicateurs NON calibrés (voir docs/EVALUATION.md).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher

import numpy as np

from src.extraction.structured import fold, page_label
from src.tdr_rag import config
from src.tdr_rag.schema import CATEGORY_LABELS, DIMENSION_LABELS
from src.tdr_rag.sections import CORE_THEMES, THEME_LABELS

STATUS_LABELS = {
    "demontree": "Similitude démontrée",
    "suggeree": "Rapprochement suggéré (non démontré)",
    "rejetee": "Citation rejetée",
}


@dataclass
class Quote:
    sid: str
    text: str
    section_title: str
    section_theme: str
    page: int | None

    def to_dict(self) -> dict:
        return {
            "id": self.sid,
            "text": self.text,
            "section": self.section_title,
            "theme": self.section_theme,
            "page": self.page,
            "page_label": page_label(self.page),
        }


@dataclass
class CheckedSimilarity:
    reference: str
    theme: str
    category_claimed: str
    category: str
    dimension: str
    candidate_quotes: list[Quote]
    reference_quotes: list[Quote]
    explanation: str
    status: str
    char_ratio: float
    semantic: float
    shared_rare_words: list[str]
    common_phrase: bool
    reasons: list[str] = field(default_factory=list)
    origin: str = "modele"

    def to_dict(self) -> dict:
        return {
            "reference": self.reference,
            "theme": self.theme,
            "theme_label": THEME_LABELS.get(self.theme, self.theme),
            "category": self.category,
            "category_label": CATEGORY_LABELS.get(self.category, self.category),
            "category_claimed": self.category_claimed,
            "dimension": self.dimension,
            "dimension_label": DIMENSION_LABELS.get(self.dimension, self.dimension),
            "candidate_quotes": [q.to_dict() for q in self.candidate_quotes],
            "reference_quotes": [q.to_dict() for q in self.reference_quotes],
            "explanation": self.explanation,
            "status": self.status,
            "status_label": STATUS_LABELS[self.status],
            "measures": {
                "char_ratio": round(self.char_ratio, 3),
                "semantic": round(self.semantic, 3),
                "shared_rare_words": self.shared_rare_words[:12],
                "common_phrase": self.common_phrase,
                "calibrated": False,
            },
            "reasons": self.reasons,
            "origin": self.origin,
        }


def normalize(text: str) -> str:
    return " ".join(fold(text).split())


def char_ratio(a: str, b: str) -> float:
    """Ressemblance des caractères (1 = identique), robuste aux espaces et à la casse."""
    a, b = normalize(a), normalize(b)
    if not a or not b:
        return 0.0
    short, long_ = (a, b) if len(a) <= len(b) else (b, a)
    if short in long_:
        return 1.0 if len(short) >= 40 else len(short) / max(40, len(short))
    matcher = SequenceMatcher(None, short, long_, autojunk=False)
    matched = sum(block.size for block in matcher.get_matching_blocks())
    return matched / len(short)


def verify_present(quote: str, document_text: str) -> bool:
    """Le texte cité figure-t-il réellement dans le document (espaces et casse normalisés) ?"""
    return normalize(quote) in normalize(document_text)


def check_similarity(*, reference: str, theme: str, category: str, dimension: str,
                     candidate_quotes: list[Quote], reference_quotes: list[Quote],
                     explanation: str, candidate_text: str, reference_text: str,
                     candidate_kind: str, reference_kind: str, index, model,
                     origin: str = "modele") -> CheckedSimilarity:
    """Mesure la relation entre les deux extraits et attribue un statut."""
    reasons: list[str] = []
    cand = " ".join(q.text for q in candidate_quotes)
    ref = " ".join(q.text for q in reference_quotes)
    present = all(verify_present(q.text, candidate_text) for q in candidate_quotes)
    present_ref = all(verify_present(q.text, reference_text) for q in reference_quotes)
    ratio = char_ratio(cand, ref)
    if model is not None:
        vectors = np.asarray(model.encode([cand, ref], normalize_embeddings=True,
                                          show_progress_bar=False, convert_to_numpy=True))
        semantic = float(np.clip(vectors[0] @ vectors[1], 0, 1))
    else:
        semantic = ratio
    rare_c = index.informative_tokens(cand) if index is not None else set()
    rare_r = index.informative_tokens(ref) if index is not None else set()
    shared = sorted(rare_c & rare_r)
    common = bool(index is not None and any(index.is_common_phrase(q.text) for q in reference_quotes)
                  and any(index.is_common_phrase(q.text) for q in candidate_quotes))

    status = "demontree"
    measured = category
    if not present or not present_ref:
        status = "rejetee"
        reasons.append("texte cité introuvable dans le document")
    elif category == "passage_identique":
        if ratio >= config.EVIDENCE_IDENTICAL_RATIO:
            pass
        elif semantic >= config.EVIDENCE_REFORMULATION_SEMANTIC:
            measured = "reformulation"
            reasons.append("catégorie ajustée : les textes ne sont pas identiques mais reformulés")
        elif semantic >= config.EVIDENCE_IDEA_SEMANTIC:
            measured = "idee_similaire"
            reasons.append("catégorie ajustée : idée proche, formulation différente")
        else:
            status = "suggeree"
            reasons.append("ressemblance insuffisante pour un passage identique")
    elif category == "reformulation":
        if semantic < config.EVIDENCE_REFORMULATION_SEMANTIC:
            if semantic >= config.EVIDENCE_IDEA_SEMANTIC:
                measured = "idee_similaire"
                reasons.append("catégorie ajustée : proximité de sens modérée")
            else:
                status = "suggeree"
                reasons.append("proximité de sens insuffisante pour une reformulation")
        elif ratio >= config.EVIDENCE_IDENTICAL_RATIO:
            measured = "passage_identique"
            reasons.append("catégorie ajustée : texte quasi identique")
    elif category == "idee_similaire":
        if semantic < config.EVIDENCE_IDEA_SEMANTIC:
            status = "suggeree"
            reasons.append("proximité de sens insuffisante")
    elif category == "structure_commune":
        cand_themes = {q.section_theme for q in candidate_quotes}
        ref_themes = {q.section_theme for q in reference_quotes}
        if candidate_kind != reference_kind or reference_kind == "AUTRE":
            status = "suggeree"
            reasons.append("une structure commune n'a de sens qu'entre documents de même nature")
        elif not (cand_themes & ref_themes) or (cand_themes & ref_themes) == {"autre"}:
            status = "suggeree"
            reasons.append("les sections citées ne relèvent pas du même thème")
        elif semantic < config.EVIDENCE_SUGGESTED_SEMANTIC:
            status = "suggeree"
            reasons.append("contenus des sections trop éloignés")

    if status == "demontree" and measured != "structure_commune":
        if semantic < config.EVIDENCE_SUGGESTED_SEMANTIC and ratio < 0.5:
            status = "rejetee"
            reasons.append("les deux extraits n'ont pas de rapport mesurable")
        elif common:
            status = "suggeree"
            reasons.append("formule administrative courante dans le registre : ne vaut pas preuve")
        elif measured in {"passage_identique", "reformulation"} and len(shared) < 2 and ratio < 0.95:
            status = "suggeree"
            reasons.append("trop peu de termes spécifiques partagés (expression générique)")
    return CheckedSimilarity(
        reference, theme, category, measured, dimension, candidate_quotes, reference_quotes,
        explanation, status, ratio, semantic, shared, common, reasons, origin,
    )


def support_summary(items: list[CheckedSimilarity], reference: str) -> dict:
    demonstrated = [i for i in items if i.reference == reference and i.status == "demontree"]
    themes = {i.theme for i in demonstrated}
    return {
        "demonstrated": len(demonstrated),
        "themes": sorted(themes),
        "core_themes": sorted(themes & CORE_THEMES),
        "identical": sum(i.category == "passage_identique" for i in demonstrated),
        "reformulations": sum(i.category == "reformulation" for i in demonstrated),
    }


def qualification(items: list[CheckedSimilarity], reference: str | None) -> dict:
    """Similarité documentaire ≠ plagiat : la présomption de reprise exige davantage."""
    note = (
        "Une similarité documentaire n'établit pas un plagiat. Conclure à un plagiat exige des "
        "éléments que l'outil ne peut pas établir : antériorité, auteurs, absence de citation de "
        "la source, autorisation de reprise. Un examen humain est nécessaire."
    )
    if not reference:
        return {"type": "aucune", "label": "Aucune similarité démontrée", "note": note}
    summary = support_summary(items, reference)
    textual = summary["identical"] + summary["reformulations"]
    if summary["identical"] >= 3 or (textual >= 5 and len(summary["themes"]) >= 2):
        return {
            "type": "presomption_de_reprise",
            "label": "Présomption de reprise de texte (à confirmer par un examen humain)",
            "note": note,
        }
    return {"type": "similarite_documentaire", "label": "Similarité documentaire", "note": note}


_WORD = re.compile(r"\w{4,}")


def recover_pairs(candidate, reference, view_vectors, ref_vectors, *, themes_wanted=None,
                  limit: int = 2) -> list[tuple[int, int, float]]:
    """Paires (passage candidat, passage référence) les plus proches, pour compléter un CAS_2.

    Utilisé seulement quand le modèle a conclu à une correspondance partielle
    avec trop peu de citations ; chaque paire est ensuite vérifiée comme une
    citation du modèle et marquée « trouvée par le moteur ».
    """
    if not len(view_vectors) or not len(ref_vectors):
        return []
    sims = view_vectors @ ref_vectors.T
    pairs = []
    for p in np.argsort(-sims.max(axis=1))[: limit * 4]:
        q = int(sims[p].argmax())
        section = candidate.sections[candidate.passage_section(int(p))] if candidate.sections else None
        if themes_wanted and section is not None and section.theme not in themes_wanted:
            continue
        pairs.append((int(p), q, float(sims[p, q])))
        if len(pairs) >= limit:
            break
    return pairs
