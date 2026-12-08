"""Évaluation du moteur RAG des TDR sur un jeu de comparaisons annoté.

Format du jeu annoté (CSV, séparateur « ; » ou « , », UTF-8) — voir
donnees/evaluation/annotations_modele.csv et docs/EVALUATION.md :

    candidat ; reference_attendue ; verdict_attendu ; categories ; evaluateur ; valide ; commentaire

- candidat : nom du fichier du TDR à vérifier (dans --candidats) ;
- reference_attendue : fichier du registre qui doit être retrouvé (vide si aucun) ;
  plusieurs fichiers possibles, séparés par « | » ;
- verdict_attendu : CAS_1, CAS_2 ou CAS_3 ;
- categories : catégories de similitude attendues (passage_identique|reformulation|…), facultatif ;
- evaluateur, valide (oui/non) : seules les lignes validées comptent pour la calibration.

Mesures :
- recherche : rappel@k, rang moyen réciproque (MRR) de la référence attendue ;
- verdict : précision, rappel, F1, taux de faux positifs (positif = CAS_1 ou CAS_2),
  matrice de confusion, échecs techniques et analyses incomplètes comptés à part ;
- preuves : part des similitudes démontrées parmi celles citées, part des
  verdicts positifs dont la référence est la bonne ;
- temps : extraction, recherche, reclassement, LLM, vérification, total.
"""
from __future__ import annotations

import csv
import json
import statistics
import time
from dataclasses import dataclass, field
from pathlib import Path

POSITIVE = {"CAS_1", "CAS_2"}
MIN_VALIDATED_FOR_CALIBRATION = 30  # par classe (positifs et négatifs)


@dataclass
class Annotation:
    candidate: str
    expected_references: list[str]
    expected_case: str
    categories: list[str] = field(default_factory=list)
    evaluator: str = ""
    validated: bool = False
    comment: str = ""

    @property
    def positive(self) -> bool:
        return self.expected_case in POSITIVE


def read_annotations(path: Path) -> list[Annotation]:
    text = Path(path).read_text(encoding="utf-8-sig")
    dialect = csv.Sniffer().sniff(text.splitlines()[0], delimiters=";,")
    rows = list(csv.DictReader(text.splitlines(), dialect=dialect))
    annotations = []
    for row in rows:
        row = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
        if not row.get("candidat") or row["candidat"].startswith("#"):
            continue
        case = row.get("verdict_attendu", "").upper().replace(" ", "_")[:5]
        if case not in {"CAS_1", "CAS_2", "CAS_3"}:
            raise ValueError(f"verdict_attendu invalide pour {row['candidat']} : {row.get('verdict_attendu')!r}")
        annotations.append(Annotation(
            candidate=row["candidat"],
            expected_references=[r.strip() for r in row.get("reference_attendue", "").split("|") if r.strip()],
            expected_case=case,
            categories=[c.strip() for c in row.get("categories", "").split("|") if c.strip()],
            evaluator=row.get("evaluateur", ""),
            validated=row.get("valide", "").lower() in {"oui", "yes", "1", "vrai", "true"},
            comment=row.get("commentaire", ""),
        ))
    return annotations


def calibration_status(annotations: list[Annotation]) -> dict:
    validated = [a for a in annotations if a.validated]
    positives = sum(a.positive for a in validated)
    negatives = len(validated) - positives
    ready = positives >= MIN_VALIDATED_FOR_CALIBRATION and negatives >= MIN_VALIDATED_FOR_CALIBRATION
    return {
        "annotations": len(annotations),
        "validated": len(validated),
        "validated_positives": positives,
        "validated_negatives": negatives,
        "evaluators": sorted({a.evaluator for a in validated if a.evaluator}),
        "calibration_possible": ready,
        "message": (
            "Jeu suffisant pour calibrer les seuils."
            if ready else
            f"Calibration impossible : il faut au moins {MIN_VALIDATED_FOR_CALIBRATION} cas positifs et "
            f"{MIN_VALIDATED_FOR_CALIBRATION} cas négatifs VALIDÉS par des évaluateurs "
            f"(actuellement {positives} et {negatives}). Les seuils restent non calibrés."
        ),
    }


# ---------------------------------------------------------------------------
# Recherche
# ---------------------------------------------------------------------------
def retrieval_metrics(ranks: list[int | None], ks=(1, 3, 5, 10)) -> dict:
    """ranks : rang (1 = premier) de la référence attendue, None si absente."""
    n = len(ranks)
    if not n:
        return {"n": 0}
    result = {"n": n}
    for k in ks:
        result[f"rappel@{k}"] = round(sum(1 for r in ranks if r is not None and r <= k) / n, 3)
    result["mrr"] = round(sum(1 / r for r in ranks if r) / n, 3)
    return result


# ---------------------------------------------------------------------------
# Verdicts
# ---------------------------------------------------------------------------
def verdict_metrics(pairs: list[tuple[str, str | None]]) -> dict:
    """pairs : (verdict attendu, verdict obtenu ; None = échec technique ou analyse incomplète)."""
    tp = fp = tn = fn = failures = 0
    confusion: dict[str, dict[str, int]] = {}
    for expected, obtained in pairs:
        confusion.setdefault(expected, {}).setdefault(obtained or "ECHEC", 0)
        confusion[expected][obtained or "ECHEC"] += 1
        if obtained is None:
            failures += 1
            continue
        if expected in POSITIVE and obtained in POSITIVE:
            tp += 1
        elif expected in POSITIVE:
            fn += 1
        elif obtained in POSITIVE:
            fp += 1
        else:
            tn += 1
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = (2 * precision * recall / (precision + recall)) if precision and recall else None
    fpr = fp / (fp + tn) if fp + tn else None
    exact = sum(1 for e, o in pairs if o == e)
    return {
        "n": len(pairs), "vrais_positifs": tp, "faux_positifs": fp, "vrais_negatifs": tn,
        "faux_negatifs": fn, "echecs_ou_incompletes": failures,
        "precision": _round(precision), "rappel": _round(recall), "f1": _round(f1),
        "taux_faux_positifs": _round(fpr),
        "exactitude_cas": _round(exact / len(pairs) if pairs else None),
        "matrice_confusion": confusion,
    }


def _round(value):
    return None if value is None else round(value, 3)


def threshold_sweep(scores: list[float], labels: list[bool], steps: int = 20) -> list[dict]:
    """Précision / rappel / faux positifs pour une série de seuils (aide à la calibration)."""
    if not scores:
        return []
    low, high = min(scores), max(scores)
    rows = []
    for i in range(steps + 1):
        threshold = low + (high - low) * i / steps
        predicted = [s >= threshold for s in scores]
        tp = sum(p and l for p, l in zip(predicted, labels))
        fp = sum(p and not l for p, l in zip(predicted, labels))
        fn = sum((not p) and l for p, l in zip(predicted, labels))
        tn = sum((not p) and (not l) for p, l in zip(predicted, labels))
        rows.append({
            "seuil": round(threshold, 4),
            "precision": _round(tp / (tp + fp) if tp + fp else None),
            "rappel": _round(tp / (tp + fn) if tp + fn else None),
            "taux_faux_positifs": _round(fp / (fp + tn) if fp + tn else None),
        })
    return rows


def auc(scores: list[float], labels: list[bool]) -> float | None:
    """Aire sous la courbe ROC (probabilité qu'un positif soit mieux classé qu'un négatif)."""
    positives = [s for s, l in zip(scores, labels) if l]
    negatives = [s for s, l in zip(scores, labels) if not l]
    if not positives or not negatives:
        return None
    wins = sum((p > n) + 0.5 * (p == n) for p in positives for n in negatives)
    return round(wins / (len(positives) * len(negatives)), 3)


def timing_summary(performances: list[dict]) -> dict:
    keys = ["document_extraction_ms", "reference_index_build_ms", "candidate_embedding_ms",
            "first_round_ms", "rerank_ms", "context_build_ms", "llm_ms", "verification_ms", "total_ms"]
    summary = {}
    for key in keys:
        values = [p[key] for p in performances if isinstance(p.get(key), (int, float))]
        if values:
            summary[key] = {
                "moyenne": round(statistics.mean(values)),
                "mediane": round(statistics.median(values)),
                "max": round(max(values)),
            }
    tokens = [p.get("prompt_tokens") for p in performances if p.get("prompt_tokens")]
    if tokens:
        summary["jetons_entree_moyens"] = round(statistics.mean(tokens))
    chars = [sum(p.get("prompt_chars") or [0]) for p in performances if p.get("prompt_chars")]
    if chars:
        summary["taille_requete_moyenne_caracteres"] = round(statistics.mean(chars))
    return summary


def write_report(output_dir: Path, name: str, payload: dict) -> tuple[Path, Path]:
    """Écrit le rapport en JSON et en Markdown lisible."""
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    json_path = output_dir / f"{name}_{stamp}.json"
    md_path = output_dir / f"{name}_{stamp}.md"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [f"# {payload.get('titre', name)}", ""]
    for key, value in payload.items():
        if key == "titre":
            continue
        lines.append(f"## {key}")
        lines.append("```json")
        lines.append(json.dumps(value, ensure_ascii=False, indent=2))
        lines.append("```")
        lines.append("")
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return json_path, md_path
