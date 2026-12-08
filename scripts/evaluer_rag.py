"""Évaluer le moteur RAG des TDR sur un jeu de comparaisons annoté.

Exemples (depuis la racine du projet, environnement Python activé) :

  # 1. Recherche seule (sans Qwen) : la bonne référence est-elle retrouvée ?
  python scripts/evaluer_rag.py recherche --annotations donnees/evaluation/annotations.csv --candidats donnees/evaluation/candidats

  # 2. Comparer des pondérations du reclassement (justifier les poids par la mesure)
  python scripts/evaluer_rag.py recherche --annotations … --candidats … --grille

  # 3. Chaîne complète avec Qwen : précision, rappel, F1, faux positifs, temps, preuves
  python scripts/evaluer_rag.py complet --annotations … --candidats … [--top-k 5] [--thinking off]

Le registre est celui de la base PostgreSQL (par défaut) ou un dossier de
documents (--registre DOSSIER). Un candidat présent dans le registre en est
retiré pendant sa propre évaluation. Les rapports sont écrits dans
resultats/evaluation/ (JSON et Markdown).
"""
from __future__ import annotations

import argparse
import itertools
import sys
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.evaluation.rag_benchmark import (  # noqa: E402
    calibration_status, read_annotations, retrieval_metrics, timing_summary, verdict_metrics,
    write_report,
)


def rows_from_folder(folder: Path):
    """Registre en mémoire à partir d'un dossier de PDF/DOCX (sans base de données)."""
    import hashlib

    from src.extraction.structured import extract_structured
    from src.tdr_rag.sections import classify_document

    rows = []
    for number, path in enumerate(sorted(p for p in folder.rglob("*")
                                         if p.suffix.lower() in {".pdf", ".docx"}
                                         and not p.name.startswith("~$")), start=1):
        doc = extract_structured(path, write_sidecar=True)
        plain = doc.plain_text()
        if len(plain) < 500:
            print(f"  ignoré (pas de texte) : {path.name}")
            continue
        kind = classify_document(path.stem, plain, doc.sections())
        rows.append(SimpleNamespace(
            pk=number, id=number, title=path.stem, file_path=str(path), extracted_text=plain,
            cleaned_text=plain, content_hash=hashlib.sha256(plain.encode()).hexdigest(),
            embedding_model="local", structure=doc.to_dict(), document_kind=kind["kind"],
            document_kind_details=kind,
        ))
    return rows


def load_registry(arg: str):
    if arg == "base":
        from src.tdr_rag.independent_engine import _load_all_indexed_references

        return _load_all_indexed_references()
    return rows_from_folder(Path(arg))


def _name(row) -> str:
    return Path(str(row.file_path)).name


def _rank_of(ranked, expected: list[str]) -> int | None:
    expected = {e.casefold() for e in expected}
    for position, item in enumerate(ranked, start=1):
        if item.document.filename.casefold() in expected:
            return position
    return None


def run_retrieval(annotations, candidates_dir: Path, rows, weights_list, top_k: int):
    from src.extraction.structured import extract_structured
    from src.similarity.model_manager import get_model
    from src.tdr_rag.retrieval import candidate_view, get_reference_index, index_document, rank_references

    model = get_model()
    results = {}
    cache = {}
    for annotation in [a for a in annotations if a.expected_references]:
        path = candidates_dir / annotation.candidate
        if not path.is_file():
            print(f"  candidat introuvable : {path}")
            continue
        cache[annotation.candidate] = extract_structured(path)
    for weights in weights_list:
        label = "h={hybrid:.2f} d={distinct:.2f} s={sections:.2f}".format(**weights)
        ranks, first_round = [], []
        for annotation in annotations:
            if annotation.candidate not in cache:
                continue
            registry = [r for r in rows if _name(r).casefold() != annotation.candidate.casefold()]
            index = get_reference_index(registry, model)
            candidate = index_document(cache[annotation.candidate], key="c", title=annotation.candidate,
                                       filename=annotation.candidate)
            ranked = rank_references(candidate_view(candidate, model), index, weights=weights,
                                     retrieve_k=max(20, top_k))
            ranks.append(_rank_of(ranked, annotation.expected_references))
            first = sorted(ranked, key=lambda r: r.first_round_rank)
            first_round.append(_rank_of(first, annotation.expected_references))
        results[label] = {
            "poids": weights,
            "reclasse": retrieval_metrics(ranks),
            "premier_tour_seul": retrieval_metrics(first_round),
            "rangs": ranks,
        }
        print(f"  {label} : {results[label]['reclasse']}")
    return results


def run_full(annotations, candidates_dir: Path, rows, top_k: int, thinking: str | None):
    from src.tdr_rag.independent_engine import (
        IndependentTDRError, InsufficientEvidenceError, TechnicalFailure, analyze_tdr_independently,
        extract_tdr_structured,
    )
    pairs, performances, details = [], [], []
    claimed = demonstrated = right_reference = positives_obtained = 0
    failures = {"technique": 0, "insuffisante": 0}
    for annotation in annotations:
        path = candidates_dir / annotation.candidate
        if not path.is_file():
            print(f"  candidat introuvable : {path}")
            continue
        registry = [r for r in rows if _name(r).casefold() != annotation.candidate.casefold()]
        started = time.perf_counter()
        obtained, reference, note = None, "", ""
        try:
            doc = extract_tdr_structured(path)
            extraction_ms = round((time.perf_counter() - started) * 1000)
            result = analyze_tdr_independently(candidate_doc=doc, candidate_name=path.name, rows=registry,
                                               top_k=top_k, thinking=thinking)
            rag = result["rag_analysis"]
            obtained = rag["case_id"][:5]
            reference = rag["matched_reference"]
            perf = dict(rag["performance"], document_extraction_ms=extraction_ms)
            performances.append(perf)
            claimed += len(rag["similarities"]) + len(rag["suggested_similarities"]) + rag["rejected_count"]
            demonstrated += len(rag["similarities"])
            if obtained in {"CAS_1", "CAS_2"}:
                positives_obtained += 1
                right_reference += reference.casefold() in {e.casefold() for e in annotation.expected_references}
        except TechnicalFailure as exc:
            failures["technique"] += 1
            note = f"échec technique ({exc.kind}) : {exc}"
        except InsufficientEvidenceError as exc:
            failures["insuffisante"] += 1
            note = f"analyse incomplète : {exc}"
        except IndependentTDRError as exc:
            failures["technique"] += 1
            note = str(exc)
        pairs.append((annotation.expected_case, obtained))
        details.append({"candidat": annotation.candidate, "attendu": annotation.expected_case,
                        "obtenu": obtained or "ECHEC", "reference": reference,
                        "reference_attendue": annotation.expected_references, "note": note[:300]})
        print(f"  {annotation.candidate}: attendu {annotation.expected_case}, obtenu {obtained or 'ECHEC'} {reference}")
    return {
        "verdicts": verdict_metrics(pairs),
        "preuves": {
            "similitudes_citees": claimed,
            "similitudes_demontrees": demonstrated,
            "part_demontree": round(demonstrated / claimed, 3) if claimed else None,
            "verdicts_positifs": positives_obtained,
            "bonne_reference_parmi_positifs": round(right_reference / positives_obtained, 3)
            if positives_obtained else None,
        },
        "echecs": failures,
        "temps": timing_summary(performances),
        "details": details,
    }


def weight_grid():
    grid = []
    for h, d in itertools.product((1.0, 0.7, 0.5, 0.4, 0.3, 0.2), (0.0, 0.2, 0.3, 0.4, 0.5, 0.6)):
        s = round(1.0 - h - d, 2)
        if s < 0 or s > 0.4:
            continue
        grid.append({"hybrid": h, "distinct": d, "sections": s})
    return grid


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=["recherche", "complet", "etat"])
    parser.add_argument("--annotations", required=True, type=Path)
    parser.add_argument("--candidats", type=Path, default=ROOT / "donnees" / "evaluation" / "candidats")
    parser.add_argument("--registre", default="base", help="« base » (PostgreSQL) ou un dossier de documents")
    parser.add_argument("--top-k", type=int, default=None)
    parser.add_argument("--thinking", choices=["off", "on", "default"], default=None)
    parser.add_argument("--poids", help="hybride,spécificité,sections ex. 0.4,0.4,0.2")
    parser.add_argument("--grille", action="store_true", help="évaluer une grille de pondérations")
    parser.add_argument("--sortie", type=Path, default=ROOT / "resultats" / "evaluation")
    args = parser.parse_args(argv)

    from src.tdr_rag import config

    annotations = read_annotations(args.annotations)
    status = calibration_status(annotations)
    print(status["message"])
    if args.mode == "etat":
        return 0
    print("Chargement du registre…")
    rows = load_registry(args.registre)
    print(f"  {len(rows)} document(s)")
    top_k = args.top_k or config.RAG_TOP_K
    payload = {
        "titre": f"Évaluation du moteur RAG — {args.mode}",
        "configuration": config.effective_config(),
        "jeu_annote": status,
    }
    if args.mode == "recherche":
        if args.grille:
            weights_list = weight_grid()
        elif args.poids:
            h, d, s = (float(x) for x in args.poids.split(","))
            weights_list = [{"hybrid": h, "distinct": d, "sections": s}]
        else:
            weights_list = [
                {"hybrid": 1.0, "distinct": 0.0, "sections": 0.0},  # premier tour seul (ancien classement)
                {"hybrid": config.RERANK_WEIGHT_HYBRID, "distinct": config.RERANK_WEIGHT_DISTINCT,
                 "sections": config.RERANK_WEIGHT_SECTIONS},
            ]
        payload["recherche"] = run_retrieval(annotations, args.candidats, rows, weights_list, top_k)
    else:
        payload["complet"] = run_full(annotations, args.candidats, rows, top_k, args.thinking)
        print(payload["complet"]["verdicts"])
    json_path, md_path = write_report(args.sortie, f"evaluation_{args.mode}", payload)
    print(f"Rapport : {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
