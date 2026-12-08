"""Outils d'évaluation : lecture du jeu annoté, métriques, garde-fou de calibration."""
from pathlib import Path

from src.evaluation.rag_benchmark import (
    auc, calibration_status, read_annotations, retrieval_metrics, threshold_sweep, verdict_metrics,
)

ROOT = Path(__file__).resolve().parents[1]


def test_template_annotations_are_readable_and_not_enough_for_calibration():
    annotations = read_annotations(ROOT / "donnees" / "evaluation" / "annotations_modele.csv")
    assert [a.expected_case for a in annotations] == ["CAS_1", "CAS_2", "CAS_3"]
    assert annotations[0].expected_references == ["Rapport final etude X.pdf"]
    status = calibration_status(annotations)
    assert status["calibration_possible"] is False
    assert "non calibrés" in status["message"]


def test_verdict_metrics_count_failures_apart():
    pairs = [("CAS_1", "CAS_1"), ("CAS_2", "CAS_3"), ("CAS_3", "CAS_2"), ("CAS_3", "CAS_3"), ("CAS_1", None)]
    m = verdict_metrics(pairs)
    assert (m["vrais_positifs"], m["faux_negatifs"], m["faux_positifs"], m["vrais_negatifs"]) == (1, 1, 1, 1)
    assert m["echecs_ou_incompletes"] == 1
    assert m["precision"] == 0.5 and m["rappel"] == 0.5 and m["taux_faux_positifs"] == 0.5


def test_retrieval_and_ranking_metrics():
    m = retrieval_metrics([1, 2, None, 5])
    assert m["rappel@1"] == 0.25 and m["rappel@5"] == 0.75
    assert auc([0.9, 0.8, 0.1], [True, True, False]) == 1.0
    sweep = threshold_sweep([0.9, 0.8, 0.1], [True, True, False], steps=2)
    assert sweep[0]["rappel"] == 1.0
