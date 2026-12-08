"""Thèmes des sections et nature des documents (TDR, rapport final, autre).

Thèmes comparés section par section : contexte, justification, objectifs
(général et spécifiques), activités, méthodologie, zone d'intervention,
bénéficiaires, résultats attendus, livrables, calendrier. Les sections qui
ne relèvent d'aucun thème sont classées « autre » mais restent comparées.
"""
from __future__ import annotations

import re
import unicodedata

THEMES = (
    "contexte", "justification", "objectifs", "activites", "methodologie",
    "zone", "beneficiaires", "resultats", "livrables", "calendrier",
)
THEME_LABELS = {
    "contexte": "Contexte",
    "justification": "Justification",
    "objectifs": "Objectifs général et spécifiques",
    "activites": "Activités",
    "methodologie": "Méthodologie",
    "zone": "Zone d'intervention",
    "beneficiaires": "Bénéficiaires",
    "resultats": "Résultats attendus",
    "livrables": "Livrables",
    "calendrier": "Calendrier",
    "synthese": "Synthèse, conclusions, recommandations",
    "autre": "Autre",
}
# Thèmes qui portent l'objet métier d'une étude : un rapprochement limité au
# contexte ou à des généralités ne suffit pas à conclure à une correspondance.
CORE_THEMES = {"objectifs", "activites", "methodologie", "zone", "beneficiaires",
               "resultats", "livrables"}

# Ordre important : le premier motif reconnu l'emporte.
_TITLE_PATTERNS: list[tuple[str, str]] = [
    ("livrables", r"livrable|rapports? (?:a produire|attendus?)|documents? a (?:produire|remettre)|produits? (?:attendus|a livrer|de l.etude)"),
    ("resultats", r"resultats? attendus?|effets? attendus|impacts? attendus|resultats? escomptes"),
    ("objectifs", r"objectif|finalite|but de l|objet de (?:l.etude|la mission|la consultation|la prestation)|^objet\b"),
    ("methodologie", r"methodolog|approche|demarche|methode|strategie d.intervention|collecte des donnees|echantillonnage"),
    ("activites", r"activites?|taches|mission(?:s)? du consultant|contenu de la mission|consistance|prestations|etendue|portee de|mandat|travaux a realiser|description des taches"),
    ("zone", r"zone|perimetre|localisation|champ geographique|couverture geographique|sites? (?:de|d.)|aire (?:de|d.)"),
    ("beneficiaires", r"beneficiaire|cibles?|population|groupes? vises|parties prenantes|acteurs concernes"),
    ("calendrier", r"calendrier|duree|chronogramme|delai|planning|echeancier|periode d.execution"),
    ("justification", r"justification|problematique|raison d.etre|enjeux|pertinence|motivation"),
    ("contexte", r"contexte|introduction|presentation|generalites|historique|rappel|preambule|situation actuelle|etat des lieux"),
    ("synthese", r"resume|synthese|conclusion|recommandation|constats?|enseignements"),
]
_TITLE_RES = [(theme, re.compile(pattern)) for theme, pattern in _TITLE_PATTERNS]

_CONTENT_HINTS = {
    "objectifs": ("objectif general", "objectifs specifiques", "l'objectif", "vise a"),
    "methodologie": ("methodologie", "approche methodologique", "collecte des donnees", "echantillon"),
    "livrables": ("livrable", "rapport provisoire", "rapport final", "version definitive"),
    "calendrier": ("duree de la mission", "jours calendaires", "chronogramme", "semaines"),
    "zone": ("zone d'intervention", "zone de l'etude", "regions de", "communes de"),
    "beneficiaires": ("beneficiaires", "population cible", "groupes cibles"),
    "resultats": ("resultats attendus", "a l'issue de l'etude", "au terme de la mission"),
    "activites": ("le consultant devra", "le consultant aura pour", "taches du consultant"),
    "contexte": ("contexte", "dans le cadre de"),
}


def fold(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", str(value or "")).casefold()
    normalized = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    return normalized.replace("’", "'")


def _strip_numbering(title: str) -> str:
    return re.sub(r"^\s*(?:[IVXLC]{1,6}|\d{1,2}(?:\.\d{1,2}){0,3}|[A-H])[\.\)\-–]?\s+", "", title)


def theme_from_title(title: str) -> str | None:
    folded = fold(_strip_numbering(title))
    for theme, pattern in _TITLE_RES:
        if pattern.search(folded):
            return theme
    return None


def assign_theme(title: str, text: str = "", path: list[str] | None = None) -> str:
    """Thème d'une section : titre, puis titres parents, puis indices dans le contenu."""
    theme = theme_from_title(title)
    if theme:
        return theme
    for parent in reversed((path or [])[:-1]):
        theme = theme_from_title(parent)
        if theme:
            return theme
    head = fold(text[:600])
    best, hits = None, 0
    for candidate, hints in _CONTENT_HINTS.items():
        count = sum(head.count(fold(h)) for h in hints)
        if count > hits:
            best, hits = candidate, count
    return best if hits >= 2 else "autre"


# ---------------------------------------------------------------------------
# Nature du document
# ---------------------------------------------------------------------------
DOCUMENT_KINDS = {
    "TDR": "Termes de référence",
    "RAPPORT_FINAL": "Rapport final / livrable d'étude",
    "AUTRE": "Autre document",
}

_TDR_SIGNALS = [
    (r"\btdr\b", 3, "nom ou texte : « TDR »"),
    (r"termes? de reference", 3, "« termes de référence »"),
    (r"profil (?:du|des) consultants?|qualifications? (?:du|des|requises)", 2, "profil du consultant"),
    (r"(?:dossier|offres?) de soumission|manifestation d.interet|criteres d.evaluation des offres", 2, "modalités de soumission"),
    (r"duree de la (?:mission|prestation|consultation)", 2, "durée de la mission"),
    (r"le consultant (?:devra|aura pour|sera charge)|missions? du consultant|mandat du consultant", 2, "obligations du consultant"),
    (r"livrables? attendus?|resultats? attendus", 1, "livrables ou résultats attendus"),
]
_REPORT_SIGNALS = [
    (r"rapport (?:final|definitif|provisoire|preliminaire|intermediaire|d.etape|de demarrage|d.etude|de diagnostic|d.evaluation)", 3, "« rapport final / d'étude »"),
    (r"\blivrable\b|\bproduit \d+\b", 2, "livrable numéroté"),
    (r"resume executif|executive summary|synthese du rapport", 2, "résumé exécutif"),
    (r"conclusions? et recommandations|recommandations? (?:finales|strategiques)", 2, "conclusions et recommandations"),
    (r"l.etude (?:a permis|a montre|revele)|il ressort (?:de|que)|les resultats (?:de l.enquete|obtenus)", 2, "résultats observés"),
    (r"liste des (?:sigles|acronymes|tableaux|figures)", 1, "listes de sigles ou de figures"),
]


def classify_document(title: str, text: str, sections=None) -> dict:
    """Classe un document : TDR, RAPPORT_FINAL ou AUTRE, avec les signaux observés.

    Règles explicites (pas de modèle appris) : le nom du fichier et le début
    du texte pèsent le plus, puis les titres de sections. Le résultat est
    conservé dans les métadonnées et affiché ; il reste révisable.
    """
    name = re.sub(r"[_\-.]+", " ", fold(title))  # « TDR_etude » → « tdr etude »
    head = fold((text or "")[:6000])
    titles = " | ".join(fold(s.title) for s in (sections or [])[:80])
    scores = {"TDR": 0.0, "RAPPORT_FINAL": 0.0}
    signals = {"TDR": [], "RAPPORT_FINAL": []}
    for kind, rules in (("TDR", _TDR_SIGNALS), ("RAPPORT_FINAL", _REPORT_SIGNALS)):
        for pattern, weight, label in rules:
            regex = re.compile(pattern)
            hit = False
            if regex.search(name):
                scores[kind] += weight * 1.5
                hit = True
            if regex.search(head) or regex.search(titles):
                scores[kind] += weight
                hit = True
            if hit:
                signals[kind].append(label)
    # Manuels, guides et procédures citent souvent des TDR sans en être.
    if re.search(r"\b(?:manuel|guide|procedures?|reglement|note de calcul|cctp)\b", name):
        scores["TDR"] -= 4
        signals["TDR"].append("nom de manuel, guide ou procédure (pénalité)")
    if len(text or "") > 60000:
        scores["RAPPORT_FINAL"] += 1
        signals["RAPPORT_FINAL"].append("document long")
    best = max(scores, key=scores.get)
    other = "RAPPORT_FINAL" if best == "TDR" else "TDR"
    margin = scores[best] - scores[other]
    if scores[best] < 3 or margin < 1.5:
        kind, confidence = "AUTRE", "faible"
    else:
        kind = best
        confidence = "élevée" if margin >= 5 else "moyenne"
    return {
        "kind": kind,
        "label": DOCUMENT_KINDS[kind],
        "confidence": confidence,
        "scores": {k: round(v, 1) for k, v in scores.items()},
        "signals": signals[kind] if kind != "AUTRE" else signals[best],
        "method": "règles explicites (non calibrées)",
    }


def comparison_rule(candidate_kind: str, reference_kind: str) -> str:
    """Consigne de comparaison adaptée à la nature des deux documents."""
    if reference_kind == "TDR":
        return ("TDR contre TDR : la même demande d'étude est-elle formulée deux fois ? "
                "Compare objet, objectifs, activités, zone, bénéficiaires, livrables et calendrier.")
    if reference_kind == "RAPPORT_FINAL":
        return ("TDR contre rapport : la question posée par le TDR a-t-elle déjà été traitée ? "
                "Compare les objectifs et activités demandés au contenu, à la méthode et aux "
                "résultats du rapport. Une « structure commune » n'a pas de sens entre un TDR et un rapport.")
    return ("Document de nature incertaine : compare le contenu métier (objet, objectifs, "
            "méthode, zone, bénéficiaires) et signale l'incertitude dans les limites.")
