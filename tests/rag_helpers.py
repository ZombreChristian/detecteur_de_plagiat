"""Outils de test du moteur RAG : faux modèle d'embeddings, faux fournisseur Qwen, documents.

Aucun appel réseau : les tests tournent sans le serveur Qwen ni le modèle
sentence-transformers. Le faux modèle d'embeddings est un sac de mots haché
(deux textes qui partagent des mots sont proches) ; il suffit pour tester la
logique, pas la qualité sémantique (voir scripts/evaluer_rag.py pour cela).
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from src.extraction.structured import StructuredDocument, structured_from_text
from src.tdr_rag.sections import classify_document

DIM = 256


class FakeModel:
    cache_tag = "fake-bag-of-words"

    def encode(self, texts, batch_size=32, normalize_embeddings=True, show_progress_bar=False,
               convert_to_numpy=True):
        vectors = np.zeros((len(texts), DIM), dtype=np.float32)
        for row, text in enumerate(texts):
            for word in re.findall(r"\w{3,}", str(text).lower()):
                index = int(hashlib.md5(word.encode()).hexdigest(), 16) % DIM
                vectors[row, index] += 1.0
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        return vectors / np.maximum(norms, 1e-9)


def make_row(pk: int, name: str, text: str | None = None, structured: StructuredDocument | None = None):
    structured = structured or structured_from_text(text or "", name)
    plain = structured.plain_text()
    kind = classify_document(Path(name).stem, plain, structured.sections())
    return SimpleNamespace(
        pk=pk, id=pk, title=Path(name).stem, file_path=f"donnees/documents/{name}",
        extracted_text=plain, cleaned_text=plain, content_hash=hashlib.sha256(plain.encode()).hexdigest(),
        embedding_model="fake", structure=structured.to_dict(), document_kind=kind["kind"],
        document_kind_details=kind,
    )


def response(content: str, finish_reason: str = "stop", reasoning: str | None = None,
             prompt_tokens: int = 1000, completion_tokens: int = 200):
    message = SimpleNamespace(content=content, reasoning_content=reasoning, refusal=None)
    return SimpleNamespace(
        choices=[SimpleNamespace(message=message, finish_reason=finish_reason)],
        model="qwen-test", id="req-test",
        usage=SimpleNamespace(prompt_tokens=prompt_tokens, completion_tokens=completion_tokens,
                              total_tokens=prompt_tokens + completion_tokens),
    )


class FakeLLM:
    """Faux client OpenAI : chaque appel consomme le prochain élément du scénario.

    Un élément peut être : une exception (levée), une réponse (renvoyée), ou une
    fonction(prompt, kwargs) qui renvoie une réponse.
    """

    def __init__(self, *script):
        self.script = list(script)
        self.requests: list[dict] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.requests.append(kwargs)
        if not self.script:
            raise AssertionError("appel LLM inattendu")
        step = self.script.pop(0) if len(self.script) > 1 else self.script[0]
        if isinstance(step, BaseException):
            raise step
        if callable(step):
            return step(kwargs["messages"][1]["content"], kwargs)
        return step


def ids_in(prompt: str, prefix: str) -> dict[str, str]:
    """Identifiants et textes des phrases d'un prompt : prefix « C » ou « R1 »."""
    pattern = r"\[(C\d+)\] (.*)" if prefix == "C" else r"\[(" + re.escape(prefix) + r"\.\d+)\] (.*)"
    return dict(re.findall(pattern, prompt))


def best_pairs(prompt: str, reference: str = "R1", minimum: float = 0.3, maximum: float = 0.999,
               limit: int = 5, contains: str | None = None):
    """Paires (C, R) les plus ressemblantes du prompt — simule un modèle qui cite juste."""
    from difflib import SequenceMatcher

    candidates = ids_in(prompt, "C")
    references = ids_in(prompt, reference)
    pairs = []
    for cid, ctext in candidates.items():
        if contains and contains not in ctext.lower():
            continue
        if len(ctext) < 40 or not references:
            continue
        rid, rtext = max(references.items(), key=lambda kv: SequenceMatcher(None, ctext, kv[1]).ratio())
        ratio = SequenceMatcher(None, ctext, rtext).ratio()
        if minimum <= ratio <= maximum:
            pairs.append((ratio, cid, rid))
    pairs.sort(reverse=True)
    return pairs[:limit]


def verdict_json(case_id="CAS_1", reference="R1", similarities=None, differences=None, limits=None,
                 confidence="élevée", explanation="Même étude reformulée.") -> str:
    return json.dumps({
        "case_id": case_id,
        "reference": reference if case_id != "CAS_3" else "",
        "model_confidence": confidence,
        "similarities": similarities or [],
        "differences": differences or [],
        "limits": limits or [],
        "explanation": explanation,
    }, ensure_ascii=False)


def similarity(cid, rid, theme="objectifs", category="reformulation", dimension="semantique",
               reference="R1", explanation="Même contenu."):
    return {
        "reference": reference, "theme": theme, "category": category, "dimension": dimension,
        "candidate_sentences": [cid] if isinstance(cid, str) else cid,
        "reference_sentences": [rid] if isinstance(rid, str) else rid,
        "explanation": explanation,
    }


# ---------------------------------------------------------------------------
# Corpus de test (TDR fictifs)
# ---------------------------------------------------------------------------
BOILERPLATE = (
    "Les présents termes de référence précisent les conditions de réalisation de la mission. "
    "Le consultant devra respecter la confidentialité des données collectées.\n"
)


def tdr_text(subject: str, zone: str, objectives: list[str], method: str, deliverables: str,
             extra_sections: int = 0) -> str:
    parts = [
        f"TERMES DE RÉFÉRENCE\nÉtude sur {subject}\n",
        "1. Contexte et justification\n" + BOILERPLATE
        + f"Le ministère souhaite disposer d'une analyse approfondie de {subject} dans la région {zone}.\n",
        "2. Objectifs de l'étude\n" + "\n".join(f"- {o}" for o in objectives) + "\n",
        f"3. Méthodologie\n{method}\n",
        f"4. Zone d'intervention\nL'étude couvre la région {zone} et ses communes rurales.\n",
        f"5. Livrables\n{deliverables}\n",
        "6. Durée de la mission\nLa mission dure quarante-cinq jours calendaires à compter de la signature du contrat.\n",
    ]
    for number in range(extra_sections):
        parts.append(
            f"{7 + number}. Annexe technique {number + 1}\n"
            + " ".join(
                f"La sous-activité {number + 1}.{k} porte sur le volet {subject} numéro {k} "
                f"avec un suivi spécifique des indicateurs {k * 3} et {k * 7}."
                for k in range(1, 25)
            ) + "\n"
        )
    return "\n".join(parts)


def corpus():
    """Registre fictif : une étude « maïs », une étude « eau potable », une « santé », etc."""
    return {
        "TDR_mais.docx": tdr_text(
            "la chaîne de valeur du maïs", "Centre-Est",
            ["Analyser la production, le stockage et la commercialisation du maïs par les coopératives.",
             "Identifier les contraintes de transformation du maïs et proposer des actions prioritaires."],
            "Une enquête auprès de 400 producteurs de maïs et des entretiens avec les coopératives seront réalisés.",
            "Un rapport de diagnostic de la filière maïs et un plan d'actions chiffré seront remis.",
        ),
        "TDR_eau.docx": tdr_text(
            "l'accès durable à l'eau potable", "Nord",
            ["Évaluer le fonctionnement des forages et des adductions d'eau potable villageoises.",
             "Proposer un modèle de gestion durable des points d'eau par les usagers."],
            "Un inventaire des forages et une enquête auprès de 300 ménages usagers seront réalisés.",
            "Un rapport d'inventaire des points d'eau et un guide de gestion seront remis.",
        ),
        "TDR_sante.docx": tdr_text(
            "la qualité des soins de santé maternelle", "Boucle du Mouhoun",
            ["Mesurer la qualité des consultations prénatales dans les centres de santé.",
             "Analyser la disponibilité des sages-femmes et des médicaments essentiels."],
            "Des observations directes dans 40 centres de santé et des entretiens avec les patientes seront menés.",
            "Un rapport d'évaluation de la qualité des soins et des recommandations seront remis.",
        ),
        "TDR_ecoles.docx": tdr_text(
            "les conditions d'apprentissage dans les écoles primaires", "Sahel",
            ["Décrire l'état des salles de classe et des équipements scolaires.",
             "Analyser l'absentéisme des enseignants et des élèves."],
            "Une enquête dans 120 écoles et des groupes de discussion avec les parents seront organisés.",
            "Un rapport d'état des lieux des écoles et une cartographie seront remis.",
        ),
        "TDR_energie.docx": tdr_text(
            "les besoins énergétiques des infrastructures sociales", "Est",
            ["Estimer la demande d'électricité des centres de santé et des écoles.",
             "Dimensionner des solutions solaires adaptées aux infrastructures sociales."],
            "Des audits énergétiques de 60 bâtiments publics seront conduits.",
            "Un rapport d'audit énergétique et des fiches de dimensionnement seront remis.",
        ),
        "TDR_routes.docx": tdr_text(
            "l'entretien des pistes rurales", "Hauts-Bassins",
            ["Recenser l'état des pistes rurales et des ouvrages de franchissement.",
             "Proposer un programme pluriannuel d'entretien des pistes."],
            "Un relevé de terrain de 800 kilomètres de pistes sera réalisé.",
            "Un rapport d'inventaire routier et un programme d'entretien seront remis.",
        ),
    }


def near_duplicate_of_mais() -> str:
    """TDR « maïs » reformulé légèrement, zone différente."""
    return tdr_text(
        "la chaîne de valeur du maïs", "Plateau-Central",
        ["Analyser la production, le stockage et la commercialisation du maïs par les coopératives agricoles.",
         "Identifier les contraintes de transformation du maïs et proposer des actions prioritaires réalistes."],
        "Une enquête auprès de 400 producteurs de maïs et des entretiens avec les coopératives seront réalisés.",
        "Un rapport de diagnostic de la filière maïs et un plan d'actions chiffré seront remis.",
    )


def unrelated_tdr() -> str:
    return tdr_text(
        "la numérisation des archives judiciaires", "Centre",
        ["Inventorier les registres judiciaires papier des tribunaux de grande instance.",
         "Concevoir une chaîne de numérisation et d'indexation des décisions de justice."],
        "Des visites des greffes et un inventaire des volumes d'archives seront réalisés.",
        "Un schéma directeur de numérisation des archives judiciaires sera remis.",
    )
