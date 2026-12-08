"""Schéma strict de la réponse de Qwen et validation.

Le modèle ne recopie aucun texte : il cite des identifiants de phrases
(« C12 » pour le TDR candidat, « R2.45 » pour la 45e phrase de la référence
R2). Le serveur remplace ces identifiants par le texte exact, avec section et
page. Un identifiant inconnu est une citation inventée : la réponse est
rejetée et le modèle doit la corriger (une seule fois par défaut).
"""
from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from src.tdr_rag.sections import THEMES

CaseId = Literal["CAS_1", "CAS_2", "CAS_3"]
Category = Literal["passage_identique", "reformulation", "idee_similaire", "structure_commune"]
Dimension = Literal["lexicale", "semantique", "methodologique", "structurelle"]
Theme = Literal[THEMES + ("synthese", "autre")]  # type: ignore[valid-type]
Level = Literal["élevée", "moyenne", "faible"]

CATEGORY_LABELS = {
    "passage_identique": "Passage identique",
    "reformulation": "Reformulation",
    "idee_similaire": "Idée similaire",
    "structure_commune": "Structure commune",
}
DIMENSION_LABELS = {
    "lexicale": "lexicale",
    "semantique": "sémantique",
    "methodologique": "méthodologique",
    "structurelle": "structurelle",
}


class _Strict(BaseModel):
    # Champs inconnus ignorés ; champs obligatoires et valeurs contrôlés.
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)


class Similarity(_Strict):
    reference: str = Field(pattern=r"^R\d{1,2}$")
    theme: Theme
    category: Category
    dimension: Dimension
    candidate_sentences: list[str] = Field(min_length=1, max_length=4)
    reference_sentences: list[str] = Field(min_length=1, max_length=4)
    explanation: str = Field(min_length=3, max_length=500)

    @field_validator("candidate_sentences")
    @classmethod
    def _candidate_ids(cls, values):
        for value in values:
            if not re.fullmatch(r"C\d{1,5}", value):
                raise ValueError(f"identifiant de phrase du TDR candidat invalide : {value!r} (attendu C<n>)")
        return values

    @field_validator("reference_sentences")
    @classmethod
    def _reference_ids(cls, values):
        for value in values:
            if not re.fullmatch(r"R\d{1,2}\.\d{1,5}", value):
                raise ValueError(f"identifiant de phrase de référence invalide : {value!r} (attendu R<k>.<n>)")
        return values


class Difference(_Strict):
    reference: str = Field(pattern=r"^R\d{1,2}$")
    theme: Theme
    candidate: str = Field(max_length=300)
    reference_value: str = Field(max_length=300)


class Verdict(_Strict):
    case_id: CaseId
    reference: str = Field(default="", pattern=r"^(R\d{1,2})?$")
    model_confidence: Level
    similarities: list[Similarity] = Field(default_factory=list, max_length=14)
    differences: list[Difference] = Field(default_factory=list, max_length=8)
    limits: list[str] = Field(default_factory=list, max_length=6)
    explanation: str = Field(min_length=3, max_length=1500)

    @model_validator(mode="after")
    def _coherence(self):
        if self.case_id in {"CAS_1", "CAS_2"} and not self.reference:
            raise ValueError("CAS_1 et CAS_2 exigent la référence retenue (champ reference)")
        if self.case_id == "CAS_3" and self.reference:
            raise ValueError("CAS_3 (aucune correspondance) ne doit pas désigner de référence")
        if self.case_id in {"CAS_1", "CAS_2"} and not any(
            s.reference == self.reference for s in self.similarities
        ):
            raise ValueError("aucune similitude citée pour la référence retenue")
        return self


def make_validator(candidate_ids: set[str], reference_ids: dict[str, set[str]]):
    """Validateur passé au client LLM : schéma + identifiants réellement fournis."""

    def validate(payload: dict) -> Verdict:
        try:
            verdict = Verdict.model_validate(payload)
        except ValidationError as exc:
            errors = "; ".join(
                f"{'.'.join(str(p) for p in err['loc']) or 'réponse'} : {err['msg']}"
                for err in exc.errors()[:8]
            )
            raise ValueError(f"schéma non respecté — {errors}") from None
        problems = []
        known_refs = set(reference_ids)
        if verdict.reference and verdict.reference not in known_refs:
            problems.append(f"référence inconnue {verdict.reference}")
        for index, item in enumerate(verdict.similarities):
            if item.reference not in known_refs:
                problems.append(f"similarities[{index}] : référence inconnue {item.reference}")
                continue
            for sid in item.candidate_sentences:
                if sid not in candidate_ids:
                    problems.append(f"similarities[{index}] : phrase {sid} absente du TDR candidat fourni")
            for sid in item.reference_sentences:
                if not sid.startswith(item.reference + "."):
                    problems.append(f"similarities[{index}] : phrase {sid} n'appartient pas à {item.reference}")
                elif sid not in reference_ids[item.reference]:
                    problems.append(f"similarities[{index}] : phrase {sid} absente de {item.reference}")
        for index, item in enumerate(verdict.differences):
            if item.reference not in known_refs:
                problems.append(f"differences[{index}] : référence inconnue {item.reference}")
        if problems:
            raise ValueError("citations invalides (identifiants inventés) — " + "; ".join(problems[:8]))
        return verdict

    return validate


SCHEMA_TEXT = """{
  "case_id": "CAS_1 | CAS_2 | CAS_3",
  "reference": "R<k> de la référence retenue pour CAS_1/CAS_2, \\"\\" pour CAS_3",
  "model_confidence": "élevée | moyenne | faible",
  "similarities": [
    {
      "reference": "R<k>",
      "theme": "contexte | justification | objectifs | activites | methodologie | zone | beneficiaires | resultats | livrables | calendrier | synthese | autre",
      "category": "passage_identique | reformulation | idee_similaire | structure_commune",
      "dimension": "lexicale | semantique | methodologique | structurelle",
      "candidate_sentences": ["C<n>", "… 1 à 4 identifiants du TDR candidat"],
      "reference_sentences": ["R<k>.<n>", "… 1 à 4 identifiants de la même référence"],
      "explanation": "ce qui est commun, en une phrase (≤ 40 mots)"
    }
  ],
  "differences": [
    {"reference": "R<k>", "theme": "…", "candidate": "valeur côté TDR candidat", "reference_value": "valeur côté référence"}
  ],
  "limits": ["limite de l'analyse (extraits partiels, OCR, nature incertaine…)"],
  "explanation": "justification globale en 2 à 4 phrases"
}"""
