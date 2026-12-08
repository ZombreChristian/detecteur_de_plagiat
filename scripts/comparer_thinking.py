"""Comparer le mode « thinking » de Qwen activé et désactivé sur les mêmes TDR.

  python scripts/comparer_thinking.py donnees/evaluation/candidats/*.docx --repetitions 3

Pour chaque TDR et chaque mode (off, on), l'analyse complète est lancée
plusieurs fois, sans cache. Le rapport (resultats/evaluation/) indique :
- la compatibilité réelle des paramètres avec le fournisseur (acceptés ? un
  raisonnement est-il réellement produit ?) ;
- le verdict obtenu à chaque répétition et sa stabilité ;
- le temps de réponse, les jetons consommés, les échecs.
La qualité des conclusions se juge en comparant ces verdicts au jeu annoté
(--annotations) : le script ne suppose pas que le thinking soit meilleur.
"""
from __future__ import annotations

import argparse
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("fichiers", nargs="+", type=Path)
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--modes", default="off,on")
    parser.add_argument("--annotations", type=Path, help="jeu annoté pour juger la qualité des verdicts")
    parser.add_argument("--registre", default="base")
    parser.add_argument("--sortie", type=Path, default=ROOT / "resultats" / "evaluation")
    args = parser.parse_args(argv)

    from scripts.evaluer_rag import load_registry
    from src.evaluation.rag_benchmark import read_annotations, verdict_metrics, write_report
    from src.tdr_rag import config
    from src.tdr_rag.independent_engine import (
        IndependentTDRError, TechnicalFailure, analyze_tdr_independently, clear_verdict_cache,
        extract_tdr_structured,
    )

    expected = {}
    if args.annotations:
        expected = {a.candidate: a.expected_case for a in read_annotations(args.annotations)}
    rows = load_registry(args.registre)
    modes = [m.strip() for m in args.modes.split(",")]
    report = {"titre": "Comparaison thinking activé / désactivé", "configuration": config.effective_config(),
              "modes": {}}
    for mode in modes:
        runs = []
        for path in args.fichiers:
            doc = extract_tdr_structured(path)
            registry = [r for r in rows if Path(str(r.file_path)).name.casefold() != path.name.casefold()]
            for repetition in range(args.repetitions):
                clear_verdict_cache()
                started = time.perf_counter()
                entry = {"fichier": path.name, "repetition": repetition + 1}
                try:
                    rag = analyze_tdr_independently(candidate_doc=doc, candidate_name=path.name,
                                                    rows=registry, thinking=mode)["rag_analysis"]
                    audit = rag["model_audit"]
                    entry.update({
                        "verdict": rag["case_id"][:5], "reference": rag["matched_reference"],
                        "similitudes_demontrees": len(rag["similarities"]),
                        "llm_ms": rag["performance"]["llm_ms"],
                        "jetons_entree": audit["prompt_tokens"], "jetons_sortie": audit["completion_tokens"],
                        "raisonnement_caracteres": audit["reasoning_chars"],
                        "parametres_acceptes": audit["thinking_params_accepted"],
                        "raisonnement_observe": audit["thinking_observed"],
                        "tentatives": audit["attempts"],
                    })
                except (TechnicalFailure, IndependentTDRError) as exc:
                    entry.update({"verdict": None, "erreur": str(exc)[:200]})
                entry["duree_ms"] = round((time.perf_counter() - started) * 1000)
                runs.append(entry)
                print(f"[{mode}] {path.name} #{repetition + 1}: {entry.get('verdict') or 'ÉCHEC'} "
                      f"({entry['duree_ms']} ms, sortie {entry.get('jetons_sortie')} jetons)")
        by_file: dict[str, list] = {}
        for entry in runs:
            by_file.setdefault(entry["fichier"], []).append(entry.get("verdict"))
        stable = sum(1 for verdicts in by_file.values() if len(set(verdicts)) == 1)
        ok = [e for e in runs if e.get("verdict")]
        summary = {
            "analyses": len(runs),
            "echecs": len(runs) - len(ok),
            "stabilite_verdict": f"{stable}/{len(by_file)} TDR avec le même verdict à chaque répétition",
            "duree_mediane_ms": round(statistics.median([e["duree_ms"] for e in runs])) if runs else None,
            "jetons_sortie_median": round(statistics.median([e["jetons_sortie"] for e in ok])) if ok else None,
            "raisonnement_observe": any(e.get("raisonnement_observe") for e in ok),
            "parametres_refuses": any(e.get("parametres_acceptes") is False for e in ok),
            "verdicts": {f: dict(Counter(v)) for f, v in by_file.items()},
        }
        if expected:
            pairs = [(expected[e["fichier"]], e.get("verdict")) for e in runs if e["fichier"] in expected]
            summary["qualite"] = verdict_metrics(pairs)
        report["modes"][mode] = {"resume": summary, "analyses": runs}
        print(f"[{mode}] {summary}")
    json_path, md_path = write_report(args.sortie, "comparaison_thinking", report)
    print(f"Rapport : {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
