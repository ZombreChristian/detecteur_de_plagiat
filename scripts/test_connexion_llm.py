"""Teste la connexion au serveur LLM (Qwen) avec les paramètres de frontend/.env.

Utilisation, depuis la racine du dépôt, environnement activé :
    python scripts/test_connexion_llm.py
    python scripts/test_connexion_llm.py --thinking   (vérifie aussi les paramètres thinking)

La clé API est lue dans frontend/.env : elle n'est jamais écrite dans ce script.
"""
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / "frontend" / ".env"


def main() -> int:
    # Hors Docker : lecture de frontend/.env. Avec Docker, les variables sont
    # fournies directement au conteneur (le fichier n'est pas copié dans l'image).
    if ENV_FILE.is_file():
        load_dotenv(ENV_FILE)
    elif not os.getenv("TDR_LLM_BASE_URL"):
        print(f"ÉCHEC : fichier de configuration introuvable : {ENV_FILE}")
        print("Créez-le avec : Copy-Item frontend\\.env.example frontend\\.env")
        return 1

    base_url = os.getenv("TDR_LLM_BASE_URL", "").strip().rstrip("/")
    model = os.getenv("TDR_LLM_MODEL", "").strip()
    api_key = os.getenv("TDR_LLM_API_KEY", "").strip()

    missing = [
        name for name, value in (
            ("TDR_LLM_BASE_URL", base_url),
            ("TDR_LLM_MODEL", model),
            ("TDR_LLM_API_KEY", api_key),
        ) if not value
    ]
    if missing:
        print("ÉCHEC : à renseigner dans frontend\\.env : " + ", ".join(missing))
        return 1

    print(f"Serveur : {base_url}")
    print(f"Modèle  : {model}")
    print(f"Clé     : {api_key[:5]}… ({len(api_key)} caractères)")

    from openai import OpenAI

    client = OpenAI(base_url=base_url, api_key=api_key, timeout=120, max_retries=0)

    try:
        available = [m.id for m in client.models.list().data]
    except Exception as exc:
        print(f"\nÉCHEC à la lecture de la liste des modèles : {exc}")
        print("→ Vérifiez l'adresse (elle doit se terminer par /api) et la clé API.")
        return 1
    print(f"Modèles disponibles : {', '.join(available) or 'aucun'}")
    if model not in available:
        print(f"\nÉCHEC : le modèle « {model} » n'existe pas sur ce serveur.")
        print("→ Recopiez exactement un des noms ci-dessus dans TDR_LLM_MODEL.")
        return 1

    started = time.perf_counter()
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "Réponds uniquement : Connexion réussie."}],
            temperature=0,
            max_tokens=50,
            extra_body={"chat_template_kwargs": {"enable_thinking": False}, "think": False},
        )
    except Exception as exc:
        print(f"\nÉCHEC lors de l'appel au modèle : {exc}")
        return 1
    answer = (response.choices[0].message.content or "").strip()
    print(f"\nRéponse du modèle : {answer!r} ({time.perf_counter() - started:.1f} s)")
    print("SUCCÈS : la connexion au LLM fonctionne." if answer else
          "ATTENTION : le modèle a répondu sans texte (raisonnement non désactivé côté serveur ?).")
    if "--thinking" in sys.argv:
        check_thinking(client, model)
    return 0


def check_thinking(client, model: str) -> None:
    """Compatibilité réelle des paramètres thinking avec le fournisseur (off / on / aucun)."""
    print("\nCompatibilité du mode thinking (même question, trois réglages) :")
    variants = {
        "off": {"chat_template_kwargs": {"enable_thinking": False}, "think": False},
        "on": {"chat_template_kwargs": {"enable_thinking": True}, "think": True},
        "default": None,
    }
    question = "Combien font 17 × 23 ? Réponds par le nombre seul."
    for name, extra in variants.items():
        kwargs = {"model": model, "messages": [{"role": "user", "content": question}],
                  "temperature": 0, "max_tokens": 1500}
        if extra:
            kwargs["extra_body"] = extra
        started = time.perf_counter()
        try:
            response = client.chat.completions.create(**kwargs)
        except Exception as exc:
            print(f"  {name:8} : paramètres REFUSÉS ({str(exc)[:120]})")
            continue
        message = response.choices[0].message
        content = message.content or ""
        reasoning = (getattr(message, "reasoning_content", None) or getattr(message, "reasoning", None) or "")
        if content.lstrip().startswith("<think>"):
            reasoning += content.split("</think>")[0]
        usage = getattr(response, "usage", None)
        print(f"  {name:8} : {time.perf_counter() - started:5.1f} s, jetons générés "
              f"{getattr(usage, 'completion_tokens', '?')}, raisonnement {len(reasoning)} caractères, "
              f"réponse {content.split('</think>')[-1].strip()[:20]!r}")
    print("Si « off » produit quand même du raisonnement, le serveur ignore le paramètre : "
          "voir docs/EVALUATION.md (comparer_thinking.py).")


if __name__ == "__main__":
    sys.exit(main())
