"""Appel du fournisseur Qwen (API compatible OpenAI) : erreurs, tentatives, JSON strict.

Règles :
- une erreur réseau, un délai dépassé, une limitation de débit (HTTP 429) ou
  une indisponibilité (HTTP 5xx) donnent lieu à de nouvelles tentatives
  espacées progressivement (en respectant l'en-tête Retry-After) ;
- une erreur d'authentification, une adresse ou un modèle inconnu, une
  requête refusée ne sont pas retentées : le message indique quoi corriger ;
- une réponse vide, tronquée (finish_reason = "length"), non JSON ou non
  conforme au schéma donne lieu à UNE nouvelle tentative contrôlée (par
  défaut), puis à un échec technique. Elle ne devient JAMAIS un verdict.

Toutes ces situations lèvent `TechnicalFailure`, distincte d'une absence de
similitude : l'interface affiche « échec technique — aucune conclusion ».
"""
from __future__ import annotations

import json
import logging
import random
import re
import threading
import time
from typing import Callable

from src.tdr_rag import config

logger = logging.getLogger("tdr_rag.llm")


class IndependentTDRError(RuntimeError):
    """Erreur du moteur RAG (classe de base, conservée pour compatibilité)."""


class InsufficientEvidenceError(IndependentTDRError):
    """Analyse incomplète : les preuves vérifiées ne permettent pas de conclure."""


class TechnicalFailure(IndependentTDRError):
    """Échec technique : aucune conclusion ne peut être tirée de cette analyse."""

    KIND_LABELS = {
        "configuration": "configuration du fournisseur incomplète",
        "connexion": "serveur du modèle injoignable",
        "delai": "délai de réponse dépassé",
        "limitation_debit": "trop de requêtes (limitation de débit)",
        "indisponible": "service du modèle indisponible",
        "authentification": "clé API refusée",
        "introuvable": "adresse ou modèle introuvable",
        "requete_refusee": "requête refusée par le fournisseur",
        "trop_volumineux": "requête trop volumineuse pour le modèle",
        "reponse_vide": "réponse vide du modèle",
        "reponse_tronquee": "réponse tronquée (budget de jetons épuisé)",
        "reponse_invalide": "réponse non conforme au format attendu",
        "extraction": "document illisible",
    }

    def __init__(self, kind: str, message: str, *, http_status: int | None = None,
                 attempts: int = 0, details: dict | None = None):
        super().__init__(message)
        self.kind = kind
        self.http_status = http_status
        self.attempts = attempts
        self.details = details or {}

    @property
    def label(self) -> str:
        return self.KIND_LABELS.get(self.kind, self.kind)

    def to_dict(self) -> dict:
        return {
            "error": "TDR_TECHNICAL_FAILURE",
            "category": "technique",
            "kind": self.kind,
            "label": self.label,
            "message": str(self),
            "http_status": self.http_status,
            "attempts": self.attempts,
        }


_RETRYABLE_STATUS = {408, 409, 425, 429, 500, 502, 503, 504, 520, 521, 522, 523}

_CLIENT = None
_CLIENT_LOCK = threading.Lock()


def get_client():
    """Client OpenAI unique (réutilise la connexion TLS entre analyses)."""
    global _CLIENT
    with _CLIENT_LOCK:
        if _CLIENT is None:
            from openai import OpenAI

            _CLIENT = OpenAI(
                base_url=config.LLM_BASE_URL,
                api_key=config.LLM_API_KEY or "not-needed",
                timeout=config.LLM_TIMEOUT_SECONDS,
                max_retries=0,  # les tentatives sont gérées ici, avec journalisation
            )
        return _CLIENT


def _status_of(exc) -> int | None:
    status = getattr(exc, "status_code", None)
    if status is None:
        response = getattr(exc, "response", None)
        status = getattr(response, "status_code", None)
    if status is None:
        match = re.search(r"Error code: (\d{3})", str(exc))
        status = int(match.group(1)) if match else None
    return status


def _retry_after(exc) -> float | None:
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None) or {}
    try:
        value = headers.get("retry-after") or headers.get("Retry-After")
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def is_provider_error(exc) -> bool:
    """Erreur venant du client HTTP / OpenAI (et non d'un bogue local)."""
    module = type(exc).__module__ or ""
    return module.startswith(("openai", "httpx", "httpcore", "requests", "urllib3")) or isinstance(
        exc, (TimeoutError, ConnectionError)
    ) or getattr(exc, "status_code", None) is not None


def classify_exception(exc) -> tuple[str, int | None, bool]:
    """(nature, code HTTP, réessayable) pour une exception du client OpenAI."""
    name = type(exc).__name__
    status = _status_of(exc)
    if name in {"APITimeoutError", "Timeout", "ReadTimeout", "TimeoutError"}:
        return "delai", status, True
    if name in {"APIConnectionError", "ConnectError", "ConnectionError", "RemoteProtocolError"}:
        return "connexion", status, True
    if status is None:
        return "connexion", None, True
    if status in {401, 403}:
        return "authentification", status, False
    if status == 404:
        return "introuvable", status, False
    if status == 413:
        return "trop_volumineux", status, False
    if status == 429:
        return "limitation_debit", status, True
    if status == 524:
        # Proxy Cloudflare : la génération a dépassé ~120 s ; relancer tout
        # de suite reproduirait le même dépassement.
        return "delai", status, False
    if status in _RETRYABLE_STATUS or status >= 500:
        return "indisponible", status, True
    return "requete_refusee", status, False


def _failure_message(kind: str, status: int | None, exc) -> str:
    base = {
        "authentification": "La clé API (TDR_LLM_API_KEY) est refusée par le serveur du modèle. "
                            "Créez une nouvelle clé dans Open WebUI et mettez à jour frontend/.env.",
        "introuvable": f"L'adresse {config.LLM_BASE_URL} ou le modèle « {config.LLM_MODEL} » est "
                       "introuvable. Vérifiez TDR_LLM_BASE_URL et TDR_LLM_MODEL "
                       "(scripts/test_connexion_llm.py liste les modèles disponibles).",
        "trop_volumineux": "La requête dépasse la taille acceptée par le modèle. Réduisez "
                           "TDR_RAG_TOP_K ou TDR_LLM_REFERENCE_BUDGET_CHARS.",
        "limitation_debit": "Le serveur du modèle limite le nombre de requêtes (HTTP 429). "
                            "Réessayez dans quelques minutes.",
        "delai": "Le serveur du modèle n'a pas répondu dans le délai imparti"
                 + (" (HTTP 524 : délai du proxy dépassé)" if status == 524 else "")
                 + ". Réessayez plus tard ; si le problème persiste, prévenez l'administrateur du serveur.",
        "connexion": f"Le serveur du modèle ({config.llm_host()}) est injoignable. Vérifiez la "
                     "connexion Internet / Tailscale et l'adresse TDR_LLM_BASE_URL.",
        "indisponible": f"Le service du modèle est indisponible (HTTP {status}). Réessayez plus tard.",
        "requete_refusee": f"Le fournisseur a refusé la requête (HTTP {status}).",
    }.get(kind, "Erreur du fournisseur du modèle.")
    detail = re.sub(r"\s+", " ", str(exc))[:300]
    return f"{base} Détail technique : {detail}"


def thinking_extra_body(mode: str) -> dict | None:
    """Paramètres envoyés pour le mode thinking (vLLM/SGLang et Ollama/Open WebUI)."""
    if mode == "off":
        return {"chat_template_kwargs": {"enable_thinking": False}, "think": False}
    if mode == "on":
        return {"chat_template_kwargs": {"enable_thinking": True}, "think": True}
    return None


_THINK_RE = re.compile(r"^\s*<think>.*?</think>\s*", re.S)
_FENCE_RE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.S | re.I)


def parse_json_object(content: str) -> dict:
    """JSON strict : un unique objet, éventuellement dans un bloc ```json``` (rien autour)."""
    content = _THINK_RE.sub("", content or "").strip()
    fenced = _FENCE_RE.match(content)
    if fenced:
        content = fenced.group(1)
    parsed = json.loads(content)
    if not isinstance(parsed, dict):
        raise ValueError("la réponse JSON n'est pas un objet")
    return parsed


def request_json(
    system_prompt: str,
    user_prompt: str,
    validator: Callable[[dict], object],
    *,
    client=None,
    thinking: str | None = None,
    tokens: int | None = None,
    deadline: float | None = None,
    sleep: Callable[[float], None] | None = None,
) -> tuple[object, dict]:
    """Envoie la requête et renvoie (réponse validée, audit).

    `validator` reçoit l'objet JSON et renvoie la version validée, ou lève
    une exception dont le message est renvoyé au modèle lors de la tentative
    de correction. Lève TechnicalFailure si aucune réponse conforme n'est obtenue.
    """
    if not config.LLM_BASE_URL or not config.LLM_MODEL:
        raise TechnicalFailure("configuration", "TDR_LLM_BASE_URL et TDR_LLM_MODEL sont obligatoires.")
    client = client or get_client()
    sleep = sleep or time.sleep
    thinking = thinking or config.LLM_THINKING
    tokens = tokens or config.LLM_OUTPUT_TOKENS
    deadline = deadline or (time.monotonic() + config.LLM_TOTAL_DEADLINE_SECONDS)
    audit = {
        "provider": config.LLM_PROVIDER,
        "requested_model": config.LLM_MODEL,
        "reported_model": None,
        "thinking_requested": thinking,
        "thinking_params_accepted": None,
        "thinking_observed": False,
        "reasoning_chars": 0,
        "attempts": 0,
        "network_retries": 0,
        "format_retries": 0,
        "errors": [],
        "call_ms": [],
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "finish_reason": None,
        "request_id": None,
    }
    extra_body = thinking_extra_body(thinking)
    correction = ""
    budget = tokens
    format_attempts = 0
    network_failures = 0

    while True:
        if time.monotonic() > deadline:
            raise TechnicalFailure(
                "delai", "Délai total de l'analyse dépassé avant d'obtenir une réponse conforme.",
                attempts=audit["attempts"], details={"audit": audit},
            )
        request = {
            "model": config.LLM_MODEL,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt + correction},
            ],
            "temperature": 0,
            "max_tokens": budget,
            "response_format": {"type": "json_object"},
        }
        if extra_body:
            request["extra_body"] = extra_body
        audit["attempts"] += 1
        started = time.perf_counter()
        try:
            response = client.chat.completions.create(**request)
        except Exception as exc:  # erreurs du fournisseur
            if not is_provider_error(exc):
                raise  # erreur de programmation : ne pas la déguiser en panne réseau
            kind, status, retryable = classify_exception(exc)
            audit["call_ms"].append(round((time.perf_counter() - started) * 1000))
            audit["errors"].append({"kind": kind, "http_status": status, "message": str(exc)[:200]})
            # Paramètres thinking refusés (HTTP 400) : même requête sans eux, une fois.
            if status == 400 and extra_body and audit["thinking_params_accepted"] is None:
                logger.warning("Paramètres thinking refusés par le fournisseur (%s) ; nouvel essai sans eux.", exc)
                extra_body = None
                audit["thinking_params_accepted"] = False
                continue
            if retryable and network_failures < config.LLM_MAX_RETRIES:
                network_failures += 1
                audit["network_retries"] = network_failures
                wait = _retry_after(exc)
                if wait is None:
                    wait = config.LLM_RETRY_BASE_SECONDS * (2 ** (network_failures - 1))
                    wait += random.uniform(0, config.LLM_RETRY_BASE_SECONDS)
                wait = min(wait, config.LLM_RETRY_MAX_WAIT_SECONDS,
                           max(0.0, deadline - time.monotonic()))
                logger.warning("LLM : %s (HTTP %s), nouvelle tentative %d/%d dans %.1f s.",
                               kind, status, network_failures, config.LLM_MAX_RETRIES, wait)
                sleep(wait)
                continue
            logger.error("LLM : échec %s (HTTP %s) après %d tentative(s) : %s",
                         kind, status, audit["attempts"], exc)
            raise TechnicalFailure(kind, _failure_message(kind, status, exc), http_status=status,
                                   attempts=audit["attempts"], details={"audit": audit}) from exc

        audit["call_ms"].append(round((time.perf_counter() - started) * 1000))
        if extra_body and audit["thinking_params_accepted"] is None:
            audit["thinking_params_accepted"] = True
        audit["reported_model"] = getattr(response, "model", None)
        audit["request_id"] = getattr(response, "id", None)
        usage = getattr(response, "usage", None)
        if usage is not None:
            for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
                audit[key] += int(getattr(usage, key, 0) or 0)

        problem_kind, problem = None, None
        validated = None
        if not getattr(response, "choices", None):
            problem_kind, problem = "reponse_vide", "aucun choix renvoyé par le serveur"
        else:
            choice = response.choices[0]
            message = choice.message
            content = (getattr(message, "content", None) or "")
            reasoning = (getattr(message, "reasoning_content", None)
                         or getattr(message, "reasoning", None) or "")
            think_tag = re.match(r"^\s*<think>(.*?)</think>", content, re.S)
            reasoning_chars = len(reasoning) + (len(think_tag.group(1)) if think_tag else 0)
            audit["reasoning_chars"] += reasoning_chars
            audit["thinking_observed"] = audit["thinking_observed"] or reasoning_chars > 0
            finish = getattr(choice, "finish_reason", None)
            audit["finish_reason"] = finish
            if finish == "length":
                problem_kind = "reponse_tronquee"
                problem = f"réponse interrompue : budget de {budget} jetons épuisé"
            elif not _THINK_RE.sub("", content).strip():
                problem_kind, problem = "reponse_vide", "contenu vide" + (
                    " (le modèle a seulement « réfléchi »)" if reasoning_chars else "")
            else:
                try:
                    validated = validator(parse_json_object(content))
                except Exception as exc:
                    problem_kind = "reponse_invalide"
                    problem = re.sub(r"\s+", " ", str(exc))[:900]
                    audit["last_content_preview"] = re.sub(r"\s+", " ", content)[:300]

        if problem_kind is None:
            return validated, audit

        audit["errors"].append({"kind": problem_kind, "message": problem})
        if format_attempts >= config.LLM_JSON_RETRIES:
            raise TechnicalFailure(
                problem_kind,
                f"Le modèle {config.LLM_MODEL} n'a pas produit de réponse conforme après "
                f"{format_attempts + 1} essai(s) : {problem}. Aucune conclusion n'a été enregistrée.",
                attempts=audit["attempts"], details={"audit": audit},
            )
        format_attempts += 1
        audit["format_retries"] = format_attempts
        if problem_kind == "reponse_tronquee":
            budget = min(config.LLM_OUTPUT_TOKENS_MAX, int(budget * 1.5))
        correction = (
            "\n\nIMPORTANT — ta réponse précédente a été rejetée : " + problem
            + ". Renvoie UNIQUEMENT un objet JSON complet et conforme au schéma demandé, "
            "sans texte autour. Sois plus concis si nécessaire."
        )
        logger.warning("LLM : réponse rejetée (%s : %s) ; nouvelle tentative contrôlée.",
                       problem_kind, problem)


def estimate_cost(audit: dict) -> float | None:
    if not (config.LLM_PRICE_INPUT_PER_1K or config.LLM_PRICE_OUTPUT_PER_1K):
        return None
    return round(
        audit.get("prompt_tokens", 0) / 1000 * config.LLM_PRICE_INPUT_PER_1K
        + audit.get("completion_tokens", 0) / 1000 * config.LLM_PRICE_OUTPUT_PER_1K, 6
    )
