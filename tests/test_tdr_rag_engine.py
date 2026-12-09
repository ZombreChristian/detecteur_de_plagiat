"""Tests du moteur RAG des TDR (sans réseau : faux Qwen, faux modèle d'embeddings)."""
import json

try:
    import httpx
except ImportError:  # openai 3.x
    import httpx2 as httpx
import openai
import pytest

from src.extraction.structured import structured_from_text
from src.tdr_rag import config
from src.tdr_rag.independent_engine import (
    CASE_1, CASE_2, CASE_3, InsufficientEvidenceError, TechnicalFailure, analyze_tdr_independently,
)
from tests.rag_helpers import (
    FakeLLM, FakeModel, best_pairs, corpus, make_row, near_duplicate_of_mais, response, similarity,
    tdr_text, unrelated_tdr, verdict_json,
)

MODEL = FakeModel()


def registry():
    return [make_row(i + 1, name, text) for i, (name, text) in enumerate(corpus().items())]


def run(candidate_text, llm, **kwargs):
    return analyze_tdr_independently(
        candidate_doc=structured_from_text(candidate_text, "candidat.docx"),
        candidate_name="TDR_candidat.docx", rows=kwargs.pop("rows", None) or registry(),
        model=MODEL, llm_client=llm, **kwargs,
    )


def good_answer(case="CAS_1", reference="R1", theme="objectifs"):
    """Faux Qwen qui cite les phrases réellement proches des deux documents."""
    def answer(prompt, kwargs):
        pairs = best_pairs(prompt, reference, minimum=0.6, maximum=1.0, limit=6)
        if not pairs:  # lot sans rapport avec la référence
            return response(verdict_json("CAS_3", "", explanation="Rien de commun dans ce lot."))
        themes = ["objectifs", "methodologie", "livrables", "objectifs", "zone", "activites"]
        sims = [similarity(c, r, theme=themes[i % len(themes)], reference=reference,
                           category="passage_identique" if ratio > 0.97 else "reformulation")
                for i, (ratio, c, r) in enumerate(pairs)]
        return response(verdict_json(case, reference, sims,
                                     differences=[{"reference": reference, "theme": "zone",
                                                   "candidate": "Plateau-Central", "reference_value": "Centre-Est"}],
                                     limits=["Extraits partiels de la référence."]))
    return answer


# ---------------------------------------------------------------------------
# Documents similaires, reformulés, différents
# ---------------------------------------------------------------------------
def test_near_duplicate_is_found_and_justified_by_both_documents():
    llm = FakeLLM(good_answer())
    result = run(near_duplicate_of_mais(), llm)
    rag = result["rag_analysis"]
    assert rag["matched_reference"] == "TDR_mais.docx"
    assert rag["case_id"] in {CASE_1, CASE_2}
    assert rag["retrieval_candidates"][0]["filename"] == "TDR_mais.docx"
    assert len(rag["similarities"]) >= 2
    for item in rag["similarities"]:
        assert item["status"] == "demontree"
        assert item["candidate_quotes"] and item["reference_quotes"]
        assert item["candidate_quotes"][0]["text"] and item["reference_quotes"][0]["text"]
        assert item["reference_quotes"][0]["section"]
    # Les citations affichées sont des extraits exacts des documents.
    mais = corpus()["TDR_mais.docx"]
    for quote in rag["evidence_from_reference"]:
        assert " ".join(quote.split()) in " ".join(mais.split())
    assert rag["qualification"]["type"] in {"similarite_documentaire", "presomption_de_reprise"}
    assert "plagiat" in rag["qualification"]["note"]
    assert rag["confidence_note"].startswith("Indice ordinal non calibré")
    assert rag["differences_detailed"][0]["theme"] == "zone"
    assert any(row["status"] == "similitude démontrée" for row in rag["section_comparison"])


def test_unrelated_tdr_gives_case_3_without_reference():
    llm = FakeLLM(response(verdict_json("CAS_3", "", explanation="Aucun recoupement métier.")))
    rag = run(unrelated_tdr(), llm)["rag_analysis"]
    assert rag["case_id"] == CASE_3
    assert rag["matched_reference"] == ""
    assert rag["similarities"] == []
    assert rag["correspondence_level"] == "nulle"


def test_several_references_are_compared():
    llm = FakeLLM(good_answer())
    rag = run(near_duplicate_of_mais(), llm, top_k=5)["rag_analysis"]
    assert rag["references_examined"] == 5
    prompt = llm.requests[0]["messages"][1]["content"]
    for label in ("R1", "R2", "R3", "R4", "R5"):
        assert f"### {label} — fichier" in prompt
    assert "Règle de comparaison : TDR contre TDR" in prompt


def test_reranking_keeps_scores_explicit_and_uncalibrated():
    rag = run(near_duplicate_of_mais(), FakeLLM(good_answer()))["rag_analysis"]
    first = rag["retrieval_candidates"][0]
    for key in ("lexical_score", "semantic_score", "hybrid_score", "specificity_score",
                "section_coverage", "rerank_score", "first_round_rank"):
        assert key in first
    assert "non calibrés" in rag["scores_note"]


# ---------------------------------------------------------------------------
# Preuves : citations inventées, formules courantes, contradictions
# ---------------------------------------------------------------------------
def test_invented_sentence_ids_are_rejected_then_reported_as_technical_failure():
    invented = response(verdict_json("CAS_1", "R1", [similarity("C9999", "R1.9999"), similarity("C1", "R1.1")]))
    llm = FakeLLM(invented, invented)
    with pytest.raises(TechnicalFailure) as error:
        run(near_duplicate_of_mais(), llm)
    assert error.value.kind == "reponse_invalide"
    assert len(llm.requests) == 2  # une seule nouvelle tentative contrôlée
    assert "rejetée" in llm.requests[1]["messages"][1]["content"]


def test_invented_ids_corrected_on_retry_give_a_verdict():
    invented = response(verdict_json("CAS_1", "R1", [similarity("C9999", "R1.9999")]))
    llm = FakeLLM(invented, good_answer())
    rag = run(near_duplicate_of_mais(), llm)["rag_analysis"]
    assert rag["case_id"] in {CASE_1, CASE_2}
    assert rag["model_audit"]["format_retries"] == 1


def test_administrative_boilerplate_is_not_evidence():
    def boilerplate_only(prompt, kwargs):
        pairs = best_pairs(prompt, "R1", minimum=0.99, maximum=1.0, limit=10, contains="présents termes")
        pairs += best_pairs(prompt, "R1", minimum=0.99, maximum=1.0, limit=10, contains="confidentialité")
        sims = [similarity(c, r, theme="contexte", category="passage_identique") for _, c, r in pairs]
        return response(verdict_json("CAS_2", "R1", sims))
    with pytest.raises(InsufficientEvidenceError):
        run(unrelated_tdr(), FakeLLM(boilerplate_only))


def test_unrelated_quotes_are_not_accepted_as_evidence():
    def wrong_pairs(prompt, kwargs):
        from tests.rag_helpers import ids_in
        cands = [c for c, t in ids_in(prompt, "C").items() if "archives" in t]
        refs = [r for r, t in ids_in(prompt, "R1").items() if "maïs" in t]
        sims = [similarity(c, r) for c, r in zip(cands[:3], refs[:3])]
        return response(verdict_json("CAS_1", "R1", sims))
    with pytest.raises(InsufficientEvidenceError):
        run(unrelated_tdr(), FakeLLM(wrong_pairs))


def test_case_3_contradicted_by_demonstrated_similarities_needs_human_review():
    def contradictory(prompt, kwargs):
        pairs = best_pairs(prompt, "R1", minimum=0.9, maximum=1.0, limit=6, contains="maïs")
        sims = [similarity(c, r, theme="objectifs", category="passage_identique") for _, c, r in pairs]
        return response(verdict_json("CAS_3", "", sims))
    with pytest.raises(InsufficientEvidenceError):
        run(near_duplicate_of_mais(), FakeLLM(contradictory))


def test_schema_incoherence_is_never_turned_into_a_verdict():
    incoherent = response(json.dumps({"case_id": "CAS_1", "reference": "", "model_confidence": "élevée",
                                      "explanation": "Sans référence."}))
    with pytest.raises(TechnicalFailure) as error:
        run(near_duplicate_of_mais(), FakeLLM(incoherent, incoherent))
    assert error.value.kind == "reponse_invalide"


# ---------------------------------------------------------------------------
# Réponses incorrectes du fournisseur
# ---------------------------------------------------------------------------
def test_truncated_answer_is_retried_with_a_larger_budget():
    truncated = response('{"case_id": "CAS_1", "reference": "R1", "simil', finish_reason="length")
    llm = FakeLLM(truncated, good_answer())
    rag = run(near_duplicate_of_mais(), llm)["rag_analysis"]
    assert rag["case_id"] in {CASE_1, CASE_2}
    assert llm.requests[1]["max_tokens"] > llm.requests[0]["max_tokens"]


def test_non_json_answers_end_in_technical_failure():
    llm = FakeLLM(response("Voici mon analyse : le TDR ressemble beaucoup."),
                  response("Toujours pas de JSON."))
    with pytest.raises(TechnicalFailure) as error:
        run(near_duplicate_of_mais(), llm)
    assert error.value.kind == "reponse_invalide"


def test_empty_answer_after_thinking_is_a_technical_failure():
    llm = FakeLLM(response("", reasoning="je réfléchis…"), response("", reasoning="encore…"))
    with pytest.raises(TechnicalFailure) as error:
        run(near_duplicate_of_mais(), llm)
    assert error.value.kind == "reponse_vide"


# ---------------------------------------------------------------------------
# Indisponibilité du serveur
# ---------------------------------------------------------------------------
REQUEST = httpx.Request("POST", "https://llm.example.test/api/chat/completions")


def http_error(cls, status, headers=None):
    return cls("erreur", response=httpx.Response(status, headers=headers or {}, request=REQUEST), body=None)


def test_unreachable_server_is_retried_then_reported(monkeypatch):
    monkeypatch.setattr(config, "LLM_MAX_RETRIES", 2)
    llm = FakeLLM(openai.APIConnectionError(request=REQUEST))
    with pytest.raises(TechnicalFailure) as error:
        run(near_duplicate_of_mais(), llm)
    assert error.value.kind == "connexion"
    assert len(llm.requests) == 3  # 1 essai + 2 nouvelles tentatives
    assert "injoignable" in str(error.value)


def test_rate_limit_then_success(monkeypatch):
    waits = []
    monkeypatch.setattr("src.tdr_rag.llm_client.time.sleep", waits.append)
    llm = FakeLLM(http_error(openai.RateLimitError, 429, {"retry-after": "3"}), good_answer())
    rag = run(near_duplicate_of_mais(), llm)["rag_analysis"]
    assert rag["model_audit"]["network_retries"] == 1
    assert waits and waits[0] == pytest.approx(3.0)


def test_invalid_api_key_is_not_retried():
    llm = FakeLLM(http_error(openai.AuthenticationError, 401))
    with pytest.raises(TechnicalFailure) as error:
        run(near_duplicate_of_mais(), llm)
    assert error.value.kind == "authentification"
    assert len(llm.requests) == 1


def test_service_unavailable_is_retried(monkeypatch):
    monkeypatch.setattr(config, "LLM_MAX_RETRIES", 1)
    llm = FakeLLM(http_error(openai.InternalServerError, 503), good_answer())
    assert run(near_duplicate_of_mais(), llm)["rag_analysis"]["case_id"] in {CASE_1, CASE_2}


def test_thinking_parameters_refused_fall_back_without_them():
    llm = FakeLLM(http_error(openai.BadRequestError, 400), good_answer())
    rag = run(near_duplicate_of_mais(), llm, thinking="off")["rag_analysis"]
    assert "extra_body" in llm.requests[0] and "extra_body" not in llm.requests[1]
    assert rag["model_audit"]["thinking_params_accepted"] is False


def test_thinking_modes_send_the_expected_parameters():
    for mode, expected in (("off", False), ("on", True)):
        llm = FakeLLM(good_answer())
        run(near_duplicate_of_mais(), llm, thinking=mode)
        assert llm.requests[0]["extra_body"]["chat_template_kwargs"]["enable_thinking"] is expected
    llm = FakeLLM(good_answer())
    run(near_duplicate_of_mais(), llm, thinking="default")
    assert "extra_body" not in llm.requests[0]


def test_failures_are_not_cached():
    llm = FakeLLM(response("pas du json"), response("pas du json"))
    with pytest.raises(TechnicalFailure):
        run(near_duplicate_of_mais(), llm)
    rag = run(near_duplicate_of_mais(), FakeLLM(good_answer()))["rag_analysis"]
    assert rag["performance"]["llm_cache_hit"] is False


# ---------------------------------------------------------------------------
# Documents très longs : aucune troncature
# ---------------------------------------------------------------------------
def test_very_long_candidate_is_processed_entirely_in_lots(monkeypatch):
    monkeypatch.setattr(config, "CANDIDATE_LOT_CHARS", 4000)
    long_text = tdr_text(
        "la chaîne de valeur du maïs", "Plateau-Central",
        ["Analyser la production, le stockage et la commercialisation du maïs par les coopératives agricoles.",
         "Identifier les contraintes de transformation du maïs et proposer des actions prioritaires réalistes."],
        "Une enquête auprès de 400 producteurs de maïs et des entretiens avec les coopératives seront réalisés.",
        "Un rapport de diagnostic de la filière maïs et un plan d'actions chiffré seront remis.",
        extra_sections=6,
    )
    llm = FakeLLM(good_answer())
    rag = run(long_text, llm)["rag_analysis"]
    assert rag["performance"]["lots"] == len(llm.requests) > 1
    sent = "\n".join(r["messages"][1]["content"] for r in llm.requests)
    # Chaque phrase du candidat a été transmise (la dernière annexe comprise).
    assert "La sous-activité 6.24 porte sur le volet" in sent
    numbered = {line.split("]")[0] for line in sent.splitlines() if line.startswith("[C")}
    assert len(numbered) == rag["performance"]["candidate_sentences"]
    # Correspondance sur une partie seulement du TDR : verdict prudent, limite signalée.
    assert rag["case_id"] == CASE_2
    assert any("partie du TDR" in item for item in rag["limits"])


def test_too_little_text_is_refused():
    with pytest.raises(Exception):
        run("TDR vide.", FakeLLM(good_answer()))


def test_degraded_candidate_is_refused_as_technical_failure():
    doc = structured_from_text(near_duplicate_of_mais(), "scan.pdf")
    doc.quality = {"status": "inexploitable", "reasons": ["8 page(s) mal reconnue(s)"]}
    with pytest.raises(TechnicalFailure) as error:
        analyze_tdr_independently(candidate_doc=doc, rows=registry(), model=MODEL,
                                  llm_client=FakeLLM(good_answer()))
    assert error.value.kind == "extraction"


# ---------------------------------------------------------------------------
# Synthèse « déjà présent / nouveau » par partie
# ---------------------------------------------------------------------------
def _check_percentages(block):
    assert block["identical_pct"] + block["close_pct"] + block["new_pct"] == 100
    assert block["known_pct"] == block["identical_pct"] + block["close_pct"]


def test_coverage_shows_known_and_new_content_per_part():
    rag = run(near_duplicate_of_mais(), FakeLLM(good_answer()))["rag_analysis"]
    coverage = rag["coverage"]
    _check_percentages(coverage["overall"])
    assert coverage["overall"]["known_pct"] >= 70
    themes = {part["theme"]: part for part in coverage["parts"]}
    assert "objectifs" in themes and "livrables" in themes
    for part in coverage["parts"]:
        _check_percentages(part)
    assert themes["livrables"]["reading"]["level"] == "present"
    assert themes["livrables"]["main_source"]["filename"] == "TDR_mais.docx"
    assert "% du contenu de ce TDR se retrouve déjà dans la base" in coverage["summary"]
    assert coverage["calibrated"] is False


def test_coverage_highlights_new_content_of_unrelated_tdr():
    llm = FakeLLM(response(verdict_json("CAS_3", "", explanation="Aucun recoupement métier.")))
    coverage = run(unrelated_tdr(), llm)["rag_analysis"]["coverage"]
    assert coverage["overall"]["new_pct"] >= 50
    objectifs = next(p for p in coverage["parts"] if p["theme"] == "objectifs")
    assert objectifs["new_pct"] == 100 and objectifs["reading"]["level"] == "nouveau"
    assert objectifs["new_content"] and objectifs["new_content"][0]["text"]


def test_coverage_ignores_spacing_artefacts_of_pdf_extraction():
    from src.tdr_rag.coverage import compact

    assert compact("To ut Ca nd id at é lig ib le , int ér es s é") == compact("Tout candidat éligible, intéressé")


AVIS_AO = """MINISTERE DE L'ECONOMIE ET DES FINANCES

Travaux de construction de la seconde aile de l'Institut National de la Statistique et de la Démographie (INSD) à OUAGA 2000. Avis d'appel d'offres ouvert national N°2026/027MEF/SG/DMP du 13 avril 2026. Financement : Budget de l'État, exercice 2026.

Cet avis du dossier d'appel d'offres ouvert national fait suite à l'adoption du plan de passation des marchés publics exercice 2026, du Ministère de l'Économie et des Finances. Le Directeur des Marchés Publics lance un dossier d'appel d'offres ayant pour objet la réalisation des travaux de construction de la seconde aile de l'Institut National de la Statistique et de la Démographie (INSD) à OUAGA 2000.

La participation à la concurrence est ouverte à toutes les personnes physiques ou morales (copie légalisée de l'agrément pour l'exercice de la profession d'entrepreneur du bâtiment catégorie B4 en cours de validité) pour autant qu'elles ne soient pas sous le coup d'interdiction ou de suspension.

Les travaux sont repartis en lot unique. Le délai d'exécution ne devrait être supérieur à huit mois (08) soit 240 jours.

Les offres présentées en un original et trois (03) copies devront être accompagnées d'une garantie de soumission d'un montant de vingt-cinq millions (25 000 000) FCFA et parvenir avant le mardi 09 juin 2026 à 09 heures au Guichet de la Direction des Marchés Publics.
"""


def test_parts_are_found_from_content_when_document_has_no_thematic_titles():
    from tests.rag_helpers import corpus

    rows = registry() + [make_row(len(corpus()) + 1, "avis_insd.pdf", AVIS_AO)]
    llm = FakeLLM(response(verdict_json("CAS_3", "", explanation="Aucun recoupement métier.")))
    coverage = run(AVIS_AO, llm, rows=rows)["rag_analysis"]["coverage"]
    parts = {p["theme"]: p for p in coverage["parts"]}
    assert {"objectifs", "calendrier", "modalites"} <= set(parts)
    assert parts["calendrier"]["known_pct"] == 100
    autre = parts.get("autre", {"chars": 0})["chars"]
    assert autre < 0.3 * coverage["overall"]["chars"]
    assert coverage["classification"]


def test_theme_from_content_reads_the_vocabulary():
    from src.tdr_rag.coverage import theme_from_content

    assert theme_from_content("Le délai d'exécution ne devrait être supérieur à 240 jours.") == "calendrier"
    assert theme_from_content("Une garantie de soumission de 25 000 000 FCFA est exigée.") == "modalites"
    assert theme_from_content("Le consultant devra réaliser les tâches suivantes.") == "activites"
    assert theme_from_content("Bonjour") is None


def test_new_work_item_is_classified_as_activity():
    from src.tdr_rag.coverage import theme_from_content

    assert theme_from_content("Les travaux comprendront l'installation d'un système photovoltaïque.") == "activites"


# ---------------------------------------------------------------------------
# Phrases copiées de plusieurs documents de la base (détection mot pour mot)
# ---------------------------------------------------------------------------
COPIED_MAIS = "Une enquête auprès de 400 producteurs de maïs et des entretiens avec les coopératives seront réalisés."
COPIED_EAU = "Un rapport d'inventaire des points d'eau et un guide de gestion seront remis."


def _patchwork():
    """TDR sans rapport, dans lequel on a collé une phrase du TDR « maïs » et une du TDR « eau »."""
    return (unrelated_tdr()
            .replace("3. Méthodologie\n", "3. Méthodologie\n" + COPIED_MAIS + "\n")
            .replace("5. Livrables\n", "5. Livrables\n" + COPIED_EAU + "\n"))


def test_sentences_copied_from_two_documents_are_detected_even_if_the_model_misses_them():
    llm = FakeLLM(response(verdict_json("CAS_3", "", explanation="Aucun recoupement métier.")))
    rag = run(_patchwork(), llm, top_k=1)["rag_analysis"]  # 1 seule référence classée
    found = {(s["reference_file"], s["candidate_quotes"][0]["text"]) for s in rag["similarities"]}
    assert ("TDR_mais.docx", COPIED_MAIS) in found
    assert ("TDR_eau.docx", COPIED_EAU) in found
    for item in rag["similarities"]:
        assert item["origin"] == "verbatim" and item["category"] == "passage_identique"
        assert item["reference_quotes"][0]["text"]
    assert {v["filename"] for v in rag["verbatim_sources"]} == {"TDR_mais.docx", "TDR_eau.docx"}
    assert "mot pour mot" in rag["recommendation"]
    assert rag["case_id"] == CASE_3  # le TDR dans son ensemble reste différent


def test_copied_sentences_count_as_identical_in_the_coverage():
    llm = FakeLLM(response(verdict_json("CAS_3", "", explanation="Aucun recoupement métier.")))
    coverage = run(_patchwork(), llm, top_k=1)["rag_analysis"]["coverage"]
    method = next(p for p in coverage["parts"] if p["theme"] == "methodologie")
    assert method["identical_pct"] > 0
    assert method["main_source"]["filename"] == "TDR_mais.docx"


def test_common_administrative_formula_is_not_reported_as_a_copy():
    from tests.rag_helpers import BOILERPLATE

    llm = FakeLLM(response(verdict_json("CAS_3", "", explanation="Aucun recoupement métier.")))
    rag = run(unrelated_tdr(), llm)["rag_analysis"]
    quoted = " ".join(q["text"] for s in rag["similarities"] for q in s["candidate_quotes"])
    for sentence in BOILERPLATE.split("\n"):
        if len(sentence) > 40:
            assert sentence not in quoted
    assert rag["verbatim_sources"] == []
