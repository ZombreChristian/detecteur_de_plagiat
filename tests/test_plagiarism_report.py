"""Contrôle de plagiat des rapports : reprises mot pour mot, décision, explication, affichage.

Sans réseau ni PostgreSQL : faux modèle d'embeddings et registre en mémoire.
"""
import sys
import types
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

try:  # le vrai modèle n'est pas nécessaire : les tests utilisent un faux modèle
    import sentence_transformers  # noqa: F401
except ImportError:
    stub = types.ModuleType("sentence_transformers")
    stub.SentenceTransformer = object
    sys.modules["sentence_transformers"] = stub

from src.preprocessing.clean_text import clean_text
from src.similarity.report_verbatim import SentenceIndex, compact
from tests.rag_helpers import FakeModel

MODEL = FakeModel()
INTRO = ("Le présent rapport rend compte des travaux réalisés par le consultant conformément aux termes de "
         "référence. Il présente successivement le contexte, la méthodologie, les principaux résultats et "
         "les recommandations.")


def report(subject, zone, method, results, reco):
    return "\n\n".join([
        f"RAPPORT FINAL\n\nÉtude sur {subject}", "1. Introduction", INTRO,
        f"Le ministère a commandité cette étude afin de mieux comprendre {subject} dans la région {zone}.",
        "2. Méthodologie", method, "3. Résultats", results, "4. Recommandations", reco,
    ])


CORPUS = {
    "Rapport_mais.docx": report(
        "la chaîne de valeur du maïs", "Centre-Est",
        "Une enquête a été conduite auprès de 400 producteurs de maïs répartis dans 12 communes, complétée par des entretiens avec 25 coopératives.",
        "La production moyenne atteint 1,8 tonne par hectare. Les pertes après récolte représentent 22 % de la production faute de magasins de stockage adaptés.",
        "Construire des magasins de stockage communautaires et former les coopératives à la gestion des stocks de maïs."),
    "Rapport_eau.docx": report(
        "l'accès durable à l'eau potable", "Nord",
        "Un inventaire exhaustif de 312 forages a été réalisé et 300 ménages usagers ont été interrogés sur la qualité du service.",
        "Seuls 61 % des forages sont fonctionnels. Les comités de gestion des points d'eau ne collectent les cotisations que dans 30 % des villages.",
        "Professionnaliser la maintenance des forages par des artisans réparateurs agréés et instaurer un tarif au volume."),
    "Rapport_sante.docx": report(
        "la qualité des soins de santé maternelle", "Boucle du Mouhoun",
        "Des observations directes ont été menées dans 40 centres de santé et 520 femmes enceintes ont été interrogées à la sortie des consultations.",
        "Le délai moyen d'attente dépasse trois heures. Seuls 45 % des centres disposent en permanence de fer et d'acide folique.",
        "Renforcer l'approvisionnement en médicaments essentiels et recruter des sages-femmes supplémentaires."),
    "Rapport_routes.docx": report(
        "l'entretien des pistes rurales", "Hauts-Bassins",
        "Un relevé de terrain de 800 kilomètres de pistes a été réalisé avec un véhicule équipé d'un GPS.",
        "Quarante pour cent des ouvrages de franchissement sont dégradés. Les pistes deviennent impraticables pendant deux mois de saison des pluies.",
        "Mettre en place un fonds d'entretien routier alimenté par une redevance sur le carburant."),
    "Rapport_ecoles.docx": report(
        "les conditions d'apprentissage dans les écoles primaires", "Sahel",
        "Une enquête a été menée dans 120 écoles et des groupes de discussion ont été organisés avec les parents d'élèves.",
        "Le ratio moyen est de 78 élèves par classe. Un tiers des salles de classe sont des abris provisoires en paille.",
        "Remplacer les abris provisoires par des salles en dur et recruter des enseignants contractuels."),
}
ORIGINAL = report(
    "la numérisation des archives judiciaires", "Centre",
    "Des visites ont été réalisées dans 14 greffes et 2 300 registres ont été inventoriés.",
    "La moitié des registres antérieurs à 1990 sont endommagés par l'humidité.",
    "Créer un atelier central de numérisation équipé de scanners de production.")
COPIED_SANTE = "Le délai moyen d'attente dépasse trois heures."
COPIED_ROUTES = "Les pistes deviennent impraticables pendant deux mois de saison des pluies."


@pytest.fixture()
def engine(monkeypatch):
    import api.app as app
    import src.similarity.contextual_engine as contextual

    rows = []
    for i, (name, text) in enumerate(CORPUS.items(), start=1):
        cleaned = clean_text(text)
        rows.append(SimpleNamespace(id=i, pk=i, title=Path(name).stem, file_path=f"donnees/documents/{name}",
                                    extracted_text=text, cleaned_text=cleaned,
                                    embedding=MODEL.encode([cleaned])[0].tolist()))
    embeddings = np.asarray([r.embedding for r in rows], dtype=np.float32)
    monkeypatch.setattr(app, "get_model", lambda: MODEL)
    monkeypatch.setattr(contextual, "get_model", lambda: MODEL)
    monkeypatch.setattr(app, "load_reference_documents", lambda kind: (rows, embeddings))
    monkeypatch.setattr(app, "ROOT", Path("/nonexistent-cache-root"))
    app._REFERENCE_CACHE.clear()
    yield app
    app._REFERENCE_CACHE.clear()


def test_sentence_copied_inside_a_paragraph_is_found():
    index = SentenceIndex(list(CORPUS.values()))
    text = "Des visites ont eu lieu dans les greffes. " + COPIED_SANTE + " Les greffiers ont été interrogés."
    matches = index.find(text)
    assert [m["source_sentence"] for m in matches] == [COPIED_SANTE]
    assert index.common_positions(INTRO)  # la formule d'introduction est commune à tous les rapports
    assert not index.find(INTRO)          # … et n'est donc pas une reprise
    assert compact("To ut Ca nd id at") == compact("Tout candidat")


def test_copies_from_two_reports_are_all_reported_even_if_the_subject_differs(engine):
    text = ORIGINAL.replace(
        "2 300 registres ont été inventoriés.", "2 300 registres ont été inventoriés. " + COPIED_SANTE
    ).replace("endommagés par l'humidité.", "endommagés par l'humidité. " + COPIED_ROUTES)
    result = engine.run_detection(text, "plagiarism")
    assert result["decision"] != "DIFFERENT"
    sources = {s["source"] for s in result["plagiarism_summary"]["sources"]}
    assert sources == {"Rapport_sante.docx", "Rapport_routes.docx"}
    assert "Rapport_sante" in result["plagiarism_explanation"] and "Rapport_routes" in result["plagiarism_explanation"]
    assert result["plagiarism_summary"]["copied_pct"] > 0
    assert {m["candidate_sentence"] for m in result["verbatim_matches"]} == {COPIED_SANTE, COPIED_ROUTES}


def test_full_copy_is_plagiarism_and_nothing_is_original(engine):
    result = engine.run_detection(CORPUS["Rapport_eau.docx"], "plagiarism")
    summary = result["plagiarism_summary"]
    assert result["decision"] == "SIMILAIRE"
    assert result["best_source"] == "Rapport_eau.docx"
    assert summary["original_pct"] <= 5
    assert summary["copied_pct"] + summary["common_pct"] >= 95
    assert summary["copied_pct"] + summary["reformulated_pct"] + summary["common_pct"] + summary["original_pct"] == 100


def test_original_report_is_not_flagged_and_explanation_is_consistent(engine):
    result = engine.run_detection(ORIGINAL, "plagiarism")
    assert result["decision"] == "DIFFERENT"
    assert result["plagiarism_summary"]["sources"] == []
    assert result["plagiarism_summary"]["copied_pct"] == 0
    assert "Plagiat probable" not in result["plagiarism_explanation"]


def test_result_page_shows_summary_sources_and_highlighted_passages(engine):
    import django
    from django.template.loader import render_to_string

    django.setup()
    text = ORIGINAL.replace("endommagés par l'humidité.", "endommagés par l'humidité. " + COPIED_ROUTES)
    result = engine.run_detection(text, "plagiarism")
    html = render_to_string("_plagiarism_result.html", {"result": result})
    assert "Synthèse pour décision" in html
    assert "Rapport_routes.docx" in html
    assert '<mark class="hl-cand">' in html and '<mark class="hl-ref">' in html
    assert "copie mot pour mot" in html
