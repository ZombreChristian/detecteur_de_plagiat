"""Lecture « déjà présent / nouveau » du TDR candidat, partie par partie.

Objectif : permettre à un responsable de lire en quelques secondes, pour
chaque partie du TDR (contexte, objectifs, activités, livrables…), quelle part
du contenu se retrouve déjà dans la base documentaire et ce qui est nouveau.

Méthode (déterministe, indépendante du modèle de langage) :
1. le TDR candidat est découpé en phrases ; chaque phrase est rattachée à une
   partie par ce qu'elle contient, car les documents n'ont pas tous le même
   format (TDR structurés, avis d'appel d'offres, notes sans titres…) :
   a. titre de sa section, quand il est explicite (« Objectifs », « Livrables ») ;
   b. sinon, partie du passage semblable retrouvé dans la base (une phrase
      reprise d'une section « Méthodologie » relève de la méthodologie) ;
   c. sinon, vocabulaire de la phrase (« délai d'exécution », « garantie de
      soumission », « le consultant devra »…) ;
   d. sinon, thème de la similitude démontrée qui la cite ;
   e. sinon, partie de la phrase précédente de la même section (un paragraphe
      reste dans sa partie) ;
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
GROUP_ORDER = THEMES + ("modalites", "synthese", "autre")
GROUP_LABELS = {
    **THEME_LABELS,
    "modalites": "Modalités de soumission et conditions administratives",
    "autre": "Autres éléments (en-têtes, mentions diverses)",
}
ORIGIN_LABELS = {
    "titre": "titre de la section",
    "base": "passage semblable de la base",
    "contenu": "vocabulaire de la phrase",
    "modele": "similitude citée par le modèle",
    "voisinage": "phrase précédente du même paragraphe",
}

# Vocabulaire caractéristique de chaque partie (texte sans accents, minuscules).
# Les motifs les plus spécifiques sont listés pour chaque partie ; la partie
# qui totalise le plus de motifs reconnus l'emporte.
_CONTENT_RULES: dict[str, list[str]] = {
    "objectifs": [r"\bobjectifs?\b", r"\bvise a\b", r"\bvisent a\b", r"a pour (?:objet|but|finalite)",
                  r"ayant pour objet", r"\bl.objet (?:du marche|de la (?:mission|consultation|prestation|presente)|de l.etude)",
                  r"\bfinalite\b"],
    "contexte": [r"\bcontexte\b", r"dans le cadre d", r"s.inscrit dans", r"suite a l.adoption",
                 r"plan (?:national|de passation|strategique|de developpement)", r"politique nationale",
                 r"strategie nationale", r"\ble gouvernement\b", r"\bdepuis (?:19|20)\d\d"],
    "justification": [r"justifi", r"problematique", r"\benjeux?\b", r"\bnecessite de\b", r"\bpertinence\b",
                      r"\bdifficultes?\b", r"\binsuffisances?\b"],
    "activites": [r"le consultant (?:devra|sera charge|aura|doit)", r"\btaches?\b", r"\bconsistera\b",
                  r"il s.agira de", r"realisation des travaux", r"\btravaux\b",
                  r"\b(?:installation|construction|rehabilitation|amenagement|fourniture|equipement)s?\b",
                  r"\bprestations?\b", r"\bmissions? du\b", r"\bactivites?\b", r"\blots?\b"],
    "methodologie": [r"methodolog", r"\bapproche\b", r"\bdemarche\b", r"collecte des donnees", r"echantillon",
                     r"\benquetes?\b", r"\bentretiens?\b", r"focus.group", r"revue documentaire",
                     r"\banalyse (?:des donnees|quantitative|qualitative)"],
    "zone": [r"zone d.(?:intervention|etude)", r"\bregions? (?:de|du|des)\b", r"\bcommunes? (?:de|du|des)\b",
             r"\bprovinces? (?:de|du|des)\b", r"\blocalites?\b", r"\bperimetre\b", r"couverture geographique"],
    "beneficiaires": [r"beneficiaires?", r"population cible", r"groupes? cibles?", r"\bmenages\b",
                      r"\bparties prenantes\b", r"\bacteurs concernes\b"],
    "resultats": [r"resultats? attendus?", r"a l.issue de", r"au terme de", r"\bpermettra de\b",
                  r"\beffets? attendus\b", r"\bimpacts? attendus\b"],
    "livrables": [r"\blivrables?\b", r"rapport (?:provisoire|final|de demarrage|definitif|d.etape|intermediaire)",
                  r"version (?:provisoire|definitive)", r"\bexemplaires?\b", r"\bseront? remis\b"],
    "calendrier": [r"\bdelai d.execution\b", r"\bduree (?:de|du|des|totale)\b", r"\bchronogramme\b",
                   r"\bcalendrier\b", r"\bplanning\b", r"\b\d+\)? ?(?:jours|mois|semaines)\b",
                   r"\b(?:jours|mois|semaines) calendaires\b"],
    "modalites": [r"\boffres?\b", r"\bsoumission(?:naire)?s?\b", r"dossier d.appel", r"\bgarantie\b",
                  r"date limite", r"\bcandidats?\b", r"\bagrement\b", r"eligib", r"\bretrait\b",
                  r"\bpaiement\b", r"ouverture des plis", r"\bguichet\b", r"\bmontant\b",
                  r"\bfcfa\b", r"\bcopies?\b", r"\bpieces? (?:a fournir|administratives)",
                  r"\binterdiction\b", r"\bregie\b", r"\bnon remboursable\b"],
}
_CONTENT_RES = {theme: [re.compile(p) for p in patterns] for theme, patterns in _CONTENT_RULES.items()}
# Formules qui désignent sans ambiguïté l'objet de l'étude ou du marché : elles
# l'emportent sur le vocabulaire des activités cité dans la même phrase.
_STRONG_RES = {
    "objectifs": [re.compile(p) for p in (
        r"a pour (?:objet|but|finalite)", r"ayant pour objet", r"objectif (?:general|global|principal)",
        r"objectifs specifiques", r"\bl.objet (?:du marche|de la (?:mission|consultation|prestation)|de l.etude)",
    )],
}


def theme_from_content(text: str) -> str | None:
    """Partie suggérée par le vocabulaire de la phrase (None si rien de caractéristique)."""
    folded = fold(text).replace("’", "'")
    scores = {theme: sum(1 for regex in regexes if regex.search(folded))
              for theme, regexes in _CONTENT_RES.items()}
    for theme, regexes in _STRONG_RES.items():
        scores[theme] += 2 * sum(1 for regex in regexes if regex.search(folded))
    best = max(scores, key=scores.get)
    return best if scores[best] else None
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
                     reference_label: str = "", verbatim: dict | None = None) -> dict:
    """Part du TDR déjà présente dans la base, globalement et par partie, et contenu nouveau.

    `verbatim` : résultat de src.tdr_rag.verbatim.find_verbatim (reprises mot pour
    mot dans toute la base et vecteurs des phrases, réutilisés ici).
    """
    verbatim = verbatim or {}
    verbatim_doc = {}
    for match in verbatim.get("matches", []):
        verbatim_doc.setdefault(match["sentence"], match["doc"])
    known_vectors = verbatim.get("vectors", {})
    cited_themes = _sentence_themes(candidate, similarities)
    rows = []  # (numéro, texte, forme compacte, thème du titre ou None)
    for number, sentence in enumerate(candidate.sentences):
        text = " ".join(str(sentence.text or "").split())
        key = compact(text)
        if len(key) < config.COVERAGE_MIN_CHARS:
            continue
        section = (candidate.sections[sentence.section]
                   if candidate.sections and 0 <= sentence.section < len(candidate.sections) else None)
        title_theme = section.theme if section is not None and section.theme in GROUP_ORDER[:-1] else None
        rows.append((number, text, key, title_theme))
    if not rows:
        return {}

    # Proximité sémantique de chaque phrase avec le passage le plus proche de toute la base.
    best_sim = np.zeros(len(rows), dtype=np.float32)
    best_passage = np.full(len(rows), -1, dtype=np.int64)
    vectors = None
    if model is not None and len(index.vectors):
        missing = [i for i, row in enumerate(rows) if row[0] not in known_vectors]
        fresh = encode(model, [rows[i][1] for i in missing]) if missing else None
        fresh_of = {i: k for k, i in enumerate(missing)}
        vectors = np.stack([known_vectors[row[0]] if row[0] in known_vectors else fresh[fresh_of[i]]
                            for i, row in enumerate(rows)]).astype(np.float32)
        for start in range(0, len(rows), _CHUNK):
            sims = vectors[start:start + _CHUNK] @ index.vectors.T
            arg = sims.argmax(axis=1)
            best_sim[start:start + _CHUNK] = sims[np.arange(len(arg)), arg]
            best_passage[start:start + _CHUNK] = arg
    best_owner = np.where(best_passage >= 0, index.owners[np.maximum(best_passage, 0)], -1) \
        if len(index.owners) else np.full(len(rows), -1)

    label_of = {item.number: label for label, item in labels.items()}
    matched_number = labels[reference_label].number if reference_label in labels else None
    examined = ([matched_number] if matched_number is not None else []) + [
        item.number for item in labels.values() if item.number != matched_number
    ]

    def base_theme(i: int, doc_number: int) -> str | None:
        """Partie du passage de la base le plus proche de la phrase, dans le document donné."""
        document = index.documents[doc_number]
        if not document.sections or not document.passages:
            return None
        passage = int(best_passage[i]) - int(index.offsets[doc_number]) if best_owner[i] == doc_number else -1
        if not 0 <= passage < len(document.passages):
            if vectors is None or not len(index.doc_vectors(doc_number)):
                return None
            passage = int((index.doc_vectors(doc_number) @ vectors[i]).argmax())
        section = document.sections[document.passage_section(passage)]
        return section.theme if section.theme in GROUP_ORDER[:-1] else None

    sentences = []
    previous = {}  # section → partie de la dernière phrase classée
    for i, (number, text, key, title_theme) in enumerate(rows):
        owner = int(best_owner[i])
        source, status = None, "nouveau"
        if number in verbatim_doc:
            source, status = verbatim_doc[number], "identique"
        candidates_docs = [] if source is not None else (
            examined + ([owner] if owner >= 0 and owner not in examined else []))
        for doc_number in candidates_docs:
            if key in _compact_text(index, doc_number):
                source, status = doc_number, "identique"
                break
        if status == "nouveau" and owner >= 0 and best_sim[i] >= config.COVERAGE_CLOSE_SEMANTIC:
            source, status = owner, "proche"
        sentence = candidate.sentences[number]

        theme, origin = title_theme, "titre"
        if theme is None and source is not None:
            theme, origin = base_theme(i, source), "base"
        if theme is None:
            theme, origin = theme_from_content(text), "contenu"
        if theme is None:
            theme, origin = cited_themes.get(number), "modele"
        if theme is None:
            theme, origin = previous.get(sentence.section), "voisinage"
        if theme is None:
            theme, origin = "autre", ""
        previous[sentence.section] = theme

        section = (candidate.sections[sentence.section]
                   if candidate.sections and 0 <= sentence.section < len(candidate.sections) else None)
        sentences.append({
            "number": number, "text": text, "chars": len(text), "theme": theme, "origin": origin,
            "status": status, "source": source, "proximity": round(float(best_sim[i]), 3),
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
    origin_chars = Counter()
    for item in sentences:
        origin_chars[item["origin"] or "aucune"] += item["chars"]
    total_chars = sum(origin_chars.values()) or 1
    classification = [
        {"origin": origin, "label": ORIGIN_LABELS[origin], "share": round(100 * origin_chars[origin] / total_chars)}
        for origin in ORIGIN_LABELS if origin_chars[origin]
    ]

    return {
        "overall": overall,
        "parts": parts,
        "summary": summary,
        "absent_parts": absent,
        "classification": classification,
        "references_searched": len(index.documents),
        "method": (
            "Chaque phrase du TDR est rattachée à une partie d'après son contenu (titre de section explicite, "
            "partie du passage semblable dans la base, ou vocabulaire de la phrase), quel que soit le format "
            "du document. Elle est ensuite comparée à l'ensemble des documents de la base "
            f"({len(index.documents)}). « Identique » : texte retrouvé tel quel (espaces, ponctuation et "
            "accents ignorés) ; « proche » : même contenu formulé autrement (proximité sémantique ≥ "
            f"{config.COVERAGE_CLOSE_SEMANTIC:.2f}) ; « nouveau » : rien d'équivalent trouvé. "
            "Pourcentages pondérés par la longueur du texte ; indicateurs non calibrés, "
            "ce n'est pas une probabilité de plagiat."
        ),
        "calibrated": False,
    }
