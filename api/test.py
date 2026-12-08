"""Test de connexion à un endpoint compatible avec l'API OpenAI.

Configuration par variables d'environnement :
  MODEL_API_BASE_URL (facultatif)
  MODEL_API_KEY (obligatoire)
  MODEL_NAME (facultatif)
"""
import os
import sys
from pathlib import Path

from openai import OpenAI

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.tdr_rag import config  # noqa: E402  (valeurs par défaut uniques : frontend/.env)

BASE_URL = os.getenv("MODEL_API_BASE_URL", config.LLM_BASE_URL)
API_KEY = os.getenv("MODEL_API_KEY") or os.getenv("OPENAI_API_KEY") or config.LLM_API_KEY
MODEL_NAME = os.getenv("MODEL_NAME", config.LLM_MODEL)

if not API_KEY:
    sys.exit(
        "Clé API manquante. Définis MODEL_API_KEY (ou OPENAI_API_KEY) "
        "dans l'environnement avant de lancer ce script."
    )

client = OpenAI(base_url=BASE_URL, api_key=API_KEY)

try:
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[{"role": "user", "content": "Bonjour ! Réponds brièvement en français."}],
    )
    print(response.choices[0].message.content or "(Réponse vide)")
except Exception as exc:
    sys.exit(f"Échec de l'appel à l'API ({type(exc).__name__}) : {exc}")
