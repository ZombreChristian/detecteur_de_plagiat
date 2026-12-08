"""Mesurer les temps de chaque étape et la stabilité en cas d'analyses simultanées.

L'API doit tourner (uvicorn ou docker compose). Exemple :

  python scripts/mesurer_performances.py donnees/evaluation/candidats/TDR_x.docx --simultanees 1,2,4

Pour chaque niveau de simultanéité, le même TDR est envoyé N fois en parallèle
à /api/tdr-rag/analyze. Le rapport donne, pour chaque niveau : durées (médiane,
maximum), temps par étape (extraction, index, recherche, reclassement, LLM,
vérification), jetons et taille des requêtes, mémoire maximale du processus de
l'API, et les échecs par catégorie (technique / analyse incomplète).
Le cache des verdicts de l'API peut fausser la mesure : redémarrez l'API ou
utilisez TDR_LLM_CACHE_SIZE=0 pendant la mesure.
"""
from __future__ import annotations

import argparse
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def one_request(url: str, path: Path) -> dict:
    import requests

    started = time.perf_counter()
    with path.open("rb") as handle:
        try:
            response = requests.post(url, files={"file": (path.name, handle)}, timeout=1800)
        except requests.RequestException as exc:
            return {"ok": False, "categorie": "connexion", "duree_ms": round((time.perf_counter() - started) * 1000),
                    "message": str(exc)[:200]}
    duration = round((time.perf_counter() - started) * 1000)
    if response.ok:
        rag = response.json().get("rag_analysis", {})
        return {"ok": True, "duree_ms": duration, "verdict": rag.get("case_id", "")[:5],
                "performance": rag.get("performance", {})}
    try:
        detail = response.json().get("detail", {})
    except ValueError:
        detail = {}
    category = detail.get("category") if isinstance(detail, dict) else None
    return {"ok": False, "duree_ms": duration, "http": response.status_code,
            "categorie": category or "technique",
            "message": (detail.get("message") if isinstance(detail, dict) else str(detail))[:200]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("fichier", type=Path)
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    parser.add_argument("--simultanees", default="1,2,4")
    parser.add_argument("--sortie", type=Path, default=ROOT / "resultats" / "evaluation")
    args = parser.parse_args(argv)

    from src.evaluation.rag_benchmark import timing_summary, write_report

    url = args.api.rstrip("/") + "/api/tdr-rag/analyze"
    report = {"titre": "Mesure des performances du moteur TDR", "fichier": args.fichier.name, "niveaux": {}}
    for level in [int(x) for x in args.simultanees.split(",")]:
        with ThreadPoolExecutor(level) as pool:
            started = time.perf_counter()
            results = list(pool.map(lambda _: one_request(url, args.fichier), range(level)))
            wall = round((time.perf_counter() - started) * 1000)
        ok = [r for r in results if r["ok"]]
        failures: dict[str, int] = {}
        for r in results:
            if not r["ok"]:
                failures[r["categorie"]] = failures.get(r["categorie"], 0) + 1
        durations = [r["duree_ms"] for r in results]
        perfs = [r["performance"] for r in ok]
        report["niveaux"][str(level)] = {
            "analyses": level,
            "reussies": len(ok),
            "echecs_par_categorie": failures,
            "duree_totale_ms": wall,
            "duree_mediane_ms": round(statistics.median(durations)),
            "duree_max_ms": max(durations),
            "verdicts": sorted({r.get("verdict") for r in ok}),
            "etapes": timing_summary(perfs),
            "memoire_max_api_mo": max((p.get("peak_memory_mb") or 0 for p in perfs), default=None),
            "messages": [r.get("message") for r in results if not r["ok"]][:5],
        }
        print(f"{level} simultanée(s) : {report['niveaux'][str(level)]}")
    _, md_path = write_report(args.sortie, "performances", report)
    print(f"Rapport : {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
