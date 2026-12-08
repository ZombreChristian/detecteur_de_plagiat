"""Configuration commune des tests : aucun appel réseau, caches isolés."""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "frontend.settings")


@pytest.fixture(autouse=True)
def isolated_rag(monkeypatch, tmp_path):
    """Caches du moteur vidés et cache disque redirigé ; pas d'attente entre tentatives."""
    from src.tdr_rag import config, independent_engine, retrieval

    monkeypatch.setattr(retrieval, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(config, "LLM_RETRY_BASE_SECONDS", 0.0)
    monkeypatch.setattr(config, "LLM_BASE_URL", "https://llm.example.test/api")
    monkeypatch.setattr(config, "LLM_MODEL", "qwen-test")
    retrieval.reset_index_cache()
    independent_engine.clear_verdict_cache()
    yield
    retrieval.reset_index_cache()
    independent_engine.clear_verdict_cache()
