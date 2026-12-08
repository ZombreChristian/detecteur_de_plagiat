"""Interface : affichage du résultat v2, des échecs, et codes HTTP de l'API."""
import django
import pytest

from src.extraction.structured import structured_from_text
from src.tdr_rag.independent_engine import analyze_tdr_independently
from src.tdr_rag.llm_client import InsufficientEvidenceError, TechnicalFailure
from tests.rag_helpers import FakeLLM, near_duplicate_of_mais
from tests.test_tdr_rag_engine import MODEL, good_answer, registry


@pytest.fixture(scope="module")
def django_ready():
    django.setup()


def _render(template, context):
    from django.template.loader import render_to_string

    return render_to_string(template, context)


def test_result_page_shows_both_quotes_pages_and_uncalibrated_notes(django_ready):
    result = analyze_tdr_independently(
        candidate_doc=structured_from_text(near_duplicate_of_mais(), "c.docx"), candidate_name="c.docx",
        rows=registry(), model=MODEL, llm_client=FakeLLM(good_answer()),
    )
    html = _render("_rag_result.html", {"rag": result["rag_analysis"], "result": result})
    assert "Similitudes démontrées" in html
    assert "TDR candidat —" in html and "TDR_mais.docx —" in html
    assert "page non disponible" in html or "p. " in html
    assert "non calibré" in html
    assert "Comparaison section par section" not in html  # retiré de la page à la demande
    assert "Une similarité documentaire n&#x27;établit pas un plagiat" in html


@pytest.mark.parametrize("category,expected", [
    ("technique", "Échec technique — aucune conclusion"),
    ("insuffisante", "Analyse incomplète — aucune conclusion"),
    ("indisponible", "Service d'analyse indisponible"),
])
def test_failure_panel_never_looks_like_a_result(django_ready, category, expected):
    class Analysis:
        error_message = "détail"
    html = _render("_analysis_failure.html", {"failure": {"category": category, "label": "délai"},
                                               "analysis": Analysis()})
    assert expected in html
    assert "aucune correspondance" in html  # rappelle que ce n'est PAS une absence de correspondance


def test_api_maps_errors_to_distinct_http_answers():
    from api.app import _tdr_http_error

    technical = _tdr_http_error(TechnicalFailure("connexion", "serveur injoignable"))
    assert technical.status_code == 503 and technical.detail["error"] == "TDR_TECHNICAL_FAILURE"
    assert technical.detail["category"] == "technique"
    insufficient = _tdr_http_error(InsufficientEvidenceError("preuves insuffisantes"))
    assert insufficient.status_code == 422 and insufficient.detail["category"] == "insuffisante"


def test_django_records_failure_category_from_api_answer(django_ready):
    from types import SimpleNamespace

    from detector.views import _failure_from_response

    answer = SimpleNamespace(
        status_code=503, ok=False, text="",
        json=lambda: {"detail": {"error": "TDR_TECHNICAL_FAILURE", "category": "technique",
                                 "kind": "delai", "label": "délai de réponse dépassé",
                                 "message": "Le serveur n'a pas répondu."}},
    )
    failure = _failure_from_response(answer)
    assert failure["category"] == "technique" and failure["kind"] == "delai"
    assert failure["message"] == "Le serveur n'a pas répondu."


def test_result_page_shows_decision_summary_per_part(django_ready):
    result = analyze_tdr_independently(
        candidate_doc=structured_from_text(near_duplicate_of_mais(), "c.docx"), candidate_name="c.docx",
        rows=registry(), model=MODEL, llm_client=FakeLLM(good_answer()),
    )
    rag = result["rag_analysis"]
    html = _render("_rag_result.html", {"rag": rag, "result": result})
    assert "Synthèse pour décision" in html
    assert f"{rag['coverage']['overall']['known_pct']} %" in html
    assert "Ce qui est nouveau dans ce TDR" in html
    assert "Objectifs général et spécifiques" in html


def test_result_page_still_renders_old_analyses_without_coverage(django_ready):
    result = analyze_tdr_independently(
        candidate_doc=structured_from_text(near_duplicate_of_mais(), "c.docx"), candidate_name="c.docx",
        rows=registry(), model=MODEL, llm_client=FakeLLM(good_answer()),
    )
    rag = dict(result["rag_analysis"])
    rag.pop("coverage")
    html = _render("_rag_result.html", {"rag": rag, "result": result})
    assert "Synthèse pour décision" not in html
    assert "Similitudes démontrées" in html


def test_highlight_marks_only_shared_word_runs(django_ready):
    from detector.templatetags.evidence_highlight import highlight_pair

    hl = highlight_pair("Le délai d'exécution est de huit mois, soit 240 jours.",
                        "Le délai d’exécution ne devrait être supérieur à huit mois soit 240 jours.")
    assert '<mark class="hl-cand">huit mois, soit 240 jours.</mark>' in hl["candidate"]
    assert '<mark class="hl-ref">huit mois soit 240 jours.</mark>' in hl["reference"]
    assert 0 < hl["candidate_share"] < 100
    identical = highlight_pair("Les travaux sont répartis en lot unique.", "Les travaux sont repartis en lot unique.")
    assert identical["candidate_share"] == 100 and identical["reference_share"] == 100
    escaped = highlight_pair("<script>alert(1)</script> texte commun ici", "texte commun ici")
    assert "<script>" not in escaped["candidate"]


def test_result_page_highlights_evidence_in_two_colours(django_ready):
    result = analyze_tdr_independently(
        candidate_doc=structured_from_text(near_duplicate_of_mais(), "c.docx"), candidate_name="c.docx",
        rows=registry(), model=MODEL, llm_client=FakeLLM(good_answer()),
    )
    html = _render("_rag_result.html", {"rag": result["rag_analysis"], "result": result})
    assert '<mark class="hl-cand">' in html and '<mark class="hl-ref">' in html
    assert "Document testé (TDR candidat)" in html and "Document de la base" in html
