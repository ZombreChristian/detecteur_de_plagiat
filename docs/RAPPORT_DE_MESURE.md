# Rapport de mesure — moteur de vérification des TDR (v2)

Date : 8 décembre 2026. Branche : `feature/chris_optimisation`.

## 0. Conditions et limites de ces mesures

- **Le serveur Qwen n'était pas joignable** depuis l'environnement de développement : `elite-it.taild986eb.ts.net` passe par le réseau Tailscale. Aucune mesure ne porte donc sur les verdicts de Qwen : précision, rappel, F1, faux positifs, temps de génération, effet du thinking.
- **Aucun jeu annoté par des évaluateurs n'existe.** Les seuils restent non calibrés (voir [EVALUATION.md](EVALUATION.md)).
- Les mesures ci-dessous portent sur trois jeux :
  - **R6** : 6 TDR réels de la base et le rapport dont ils sont issus, appariés d'après leur nom de fichier. Ces paires n'ont **pas été validées** par des évaluateurs.
  - **S264** : le corpus **synthétique** du projet (`donnees/_archive_synthetique`) : 120 documents et 264 paires étiquetées, dont 55 positives (copie littérale, paraphrase, quasi-doublon) et 209 négatives (différents ou négatifs difficiles). Ces documents sont fictifs et très gabaritisés : les chiffres **ne se transposent pas** aux documents réels.
  - **P10** : 10 PDF réels scannés de la base, pour l'extraction et l'OCR.
- Les traitements ont tourné sur un processeur, sans carte graphique, avec plusieurs mesures en parallèle : les temps sont des ordres de grandeur.

## 1. Tests automatisés

`python -m pytest tests -q` : **46 tests réussis**. Aucun appel réseau : Qwen est simulé par un faux client, les embeddings par un modèle « sac de mots ».

| Domaine | Ce qui est vérifié |
|---|---|
| Documents similaires | Le quasi-doublon est retrouvé en 1re position ; verdict CAS_1 ou CAS_2 étayé par des citations exactes des deux documents |
| Documents différents | CAS_3, sans référence ni similitude |
| Références multiples | 5 références dans la requête, chacune avec sa règle de comparaison |
| Documents très longs | Le TDR est réparti en plusieurs lots : chaque phrase est transmise, aucune troncature ; un verdict fort sur une seule partie est ramené à CAS_2 |
| Documents scannés | OCR réel (Tesseract) : pages numérotées, page blanche détectée, confiance mesurée, OCR conservé ; bruit OCR classé « inexploitable » ; TDR inexploitable refusé |
| Réponses Qwen incorrectes | Identifiants inventés, réponse non JSON, tronquée, vide, schéma incohérent : nouvelle tentative contrôlée, puis échec technique, jamais un verdict |
| Preuves | Formules administratives, citations sans rapport entre elles, CAS_3 contredit : aucune conclusion de correspondance |
| Serveur indisponible | Connexion impossible (3 essais), HTTP 429 avec `Retry-After`, 503 puis succès, clé refusée (401, pas de nouvel essai), paramètres thinking refusés (400, repli) |
| Interface et API | Affichage des citations des deux documents, mentions « non calibré » ; échec technique, analyse incomplète et service indisponible distingués ; codes HTTP 503 et 422 |
| Évaluation | Lecture du jeu annoté, métriques, refus de calibrer avec un jeu insuffisant |

## 2. Recherche et reclassement

### R6 — documents réels (paires non validées)

| Configuration | Rang du rapport source (6 TDR) | MRR |
|---|---|---|
| Ancien moteur (`2870427`) | 1, 1, 1, 1, 1, 1 | 1,0 |
| Nouveau, premier tour seul | 1, 1, 1, 1, 1, 1 | 1,0 |
| Nouveau, reclassement (les 24 pondérations testées) | 1, 1, 1, 1, 1, 1 | 1,0 |

Le nouveau moteur ne régresse pas, mais ce jeu est trop facile pour départager les pondérations : il y a un effet plafond.

### S264 — corpus synthétique, candidat retiré de la base pendant sa propre évaluation

AUC = capacité du score à placer une paire positive au-dessus d'une paire négative (1 = parfait, 0,5 = hasard).

| Score de classement | AUC | Rappel@1 des positives | Rappel@3 |
|---|---|---|---|
| Hybride seul (ancien classement) | 0,931 | 0,727 | 1,0 |
| Spécificité seule | **0,963** | 0,709 | 1,0 |
| Couverture des sections seule | 0,584 | — | — |
| **Retenu : 0,4 hybride + 0,6 spécificité** | **0,953** | 0,709 | 1,0 |
| Proposé initialement : 0,4 / 0,4 / 0,2 (sections) | 0,952 | 0,709 | 1,0 |

**Choix des pondérations, fondé sur ces mesures :**

- La **spécificité** sépare mieux les vraies correspondances des négatifs difficiles : AUC de 0,931 à 0,953. Elle est donc pondérée à 0,6.
- L'hybride est gardé à 0,4 pour ne pas dépendre d'un score seulement relatif.
- La **couverture des sections** n'apporte rien sur ce corpus (AUC 0,584) : tous les documents synthétiques ont la même structure. Son poids est fixé à **0** ; elle reste calculée, affichée et réglable (`TDR_RERANK_WEIGHT_SECTIONS`).
- Coût mesuré : une paire positive passe de la 1re à la 2e place (rappel@1 : 0,727 → 0,709). Sans conséquence ici : 5 références sont transmises à Qwen et le rappel@3 vaut 1,0.
- Les paraphrases arrivent toujours en 2e position (rappel@1 = 0), derrière la copie littérale de leur source, présente elle aussi dans la base. C'est un artefact du corpus synthétique.

**À refaire** sur un jeu réel annoté : `python scripts/evaluer_rag.py recherche --grille`.

**Cross-encoder** : intégré (`TDR_RERANKER_MODEL`), mais **non évalué**. Le téléchargement du modèle n'était pas possible ici. Il est désactivé par défaut.

### Temps de la recherche (corpus réel, 94 documents, 25 869 passages)

| Étape | Ancien moteur | Nouveau moteur |
|---|---|---|
| Construction de l'index à froid (encodage de tout le corpus) | — (≈ 22 min selon les mesures antérieures) | ≈ 23 min (machine partagée), une seule fois |
| Index relu depuis le cache disque | — | 4,2 s |
| Encodage du TDR candidat | inclus ci-dessous | 0,2 à 1,2 s |
| Classement de tout le registre | 3 à 5 s par TDR | ≈ 30 ms |
| Reclassement | — | ≈ 1 ms |

Après la mise à jour, le premier démarrage ré-encode le corpus : la structure des passages a changé.

## 3. Vérification des preuves (S264)

Pour chaque paire, les 3 passages les plus spécifiques du candidat et leur meilleur équivalent dans l'autre document sont soumis au vérificateur. Cela simule les citations d'un modèle. Résultat : part des paires obtenant au moins 2 similitudes démontrées, ce qui est le minimum pour un verdict de correspondance.

| Règle « formule courante » | Positives démontrées | Négatives démontrées (faux positifs du vérificateur seul) |
|---|---|---|
| Phrase présente dans au moins 3 documents | 11/55 (20 %) | 1/209 (0,5 %) |
| **Retenue : au moins 3 documents ET au moins 5 % de la base** | **38/55 (69 %)** | **24/209 (11,5 %)** |

- Avec la première règle, les phrases propres à une étude devenaient des « formules courantes » dès que trois versions de l'étude coexistaient dans la base (TDR, rapport provisoire, rapport final). La seconde règle corrige ce défaut.
- Les négatifs synthétiques partagent beaucoup de phrases réellement identiques : 547 citations « passage identique » mesurées. Le vérificateur les démontre à juste titre, car le texte est le même ; c'est l'avis de Qwen sur l'objet de l'étude et la règle « au moins un thème métier » qui doivent les écarter. Ce taux de 11,5 % mesure le vérificateur **seul**, pas le verdict final.
- Le choix entre ces deux règles est un compromis entre rappel et faux positifs : il fait partie de la calibration à mener sur un jeu réel (`TDR_BOILERPLATE_MIN_SHARE`, `TDR_BOILERPLATE_MIN_DOCUMENTS`).

## 4. Extraction et OCR (P10, OCR refait sur chaque document)

| Document | Pages | Confiance OCR moyenne | Pages vides | Pages douteuses | Sections | Statut | Durée |
|---|---|---|---|---|---|---|---|
| Guide d'élaboration SDSI | 11 | 87,7 | 0 | 0 | 36 | ok | 8,9 s |
| Guide pratique et Templates SDSI | 41 | 85,6 | 0 | 1 | 101 | ok | 27,8 s |
| Plan de renforcement de capacités | 25 | 87,6 | 0 | 0 | 59 | ok | 14,0 s |
| Plan d'actions SNDEN 2018-2020 | 42 | 87,0 | 3 | 0 | 59 | ok | 34,5 s |
| Référentiel Urbanisation SI | 71 | 87,6 | 0 | 0 | 149 | ok | 53,7 s |
| SNPLL 2021-2025 (scanné) | 50 | 88,2 | 1 | 1 | 69 | ok | 43,0 s |
| SNPLL PA 2021-2023 (scanné) | 40 | 84,3 | 1 | 0 | 80 | ok | 32,8 s |
| Stratégie nationale SNDEN | 57 | 88,9 | 0 | 1 | 94 | ok | 48,3 s |
| Stratégie de communication ANPTIC | 109 | 77,8 | 0 | **29** | 200 | **dégradé** | 82,6 s |
| TDR Étude PICP secteur postal | 9 | 86,1 | 0 | 0 | 15 | ok | 5,4 s |

Un document sur dix est signalé comme dégradé : 29 pages douteuses, confiance de 77,8. Ce signalement apparaît au démarrage et dans les limites de toute analyse qui le retient. Les seuils de qualité (60/100 de confiance, 60 % de mots plausibles) ne sont pas calibrés.

## 5. Nature des documents

- **S264** : 60 TDR sur 60 et 60 rapports sur 60 correctement classés.
- **Base réelle, 94 textes** : 7 TDR, 32 rapports ou livrables, 55 autres (manuels, guides, plans, notes de calcul).
  - Les **6 fichiers nommés « TDR »** sont reconnus.
  - Un manuel de procédures est classé TDR à tort.
  - Le reste n'a pas été vérifié par un évaluateur.

## 6. Taille des requêtes envoyées à Qwen (6 TDR réels)

| Références comparées (`TDR_RAG_TOP_K`) | 3 | **5 (défaut)** | 8 | 10 |
|---|---|---|---|---|
| Taille de la requête (caractères) | 25 000 – 60 000 | 37 000 – 61 000 | 45 000 – 64 000 | 47 000 – 65 000 |
| Jetons estimés (≈ caractères / 3,6) | 7 000 – 16 500 | 10 400 – 17 100 | 12 400 – 17 800 | 13 000 – 18 100 |

- L'ancien moteur envoyait au plus ≈ 39 000 caractères : 20 000 pour le TDR tronqué, 14 000 pour une seule référence, plus la consigne.
- Le nouveau moteur envoie davantage, car il compare 5 références et le TDR n'est plus tronqué. Le budget des références (30 000 caractères) est réparti entre elles : passer de 5 à 10 références n'ajoute que ≈ 4 000 caractères.
- **Effet sur le temps de réponse de Qwen : non mesuré.** À mesurer avec `scripts/mesurer_performances.py`, et à comparer en qualité avec `evaluer_rag.py complet --top-k 3 / 5 / 8`.

## 7. Ce qui n'a pas pu être mesuré

| Point de la revue | Statut | Comment le mesurer |
|---|---|---|
| Précision, rappel, F1, faux positifs des verdicts | **Non mesuré** : pas de jeu annoté, Qwen injoignable | `evaluer_rag.py complet` sur le jeu annoté |
| Calibration des seuils | **Non faite** : il faut au moins 30 positifs et 30 négatifs validés | [EVALUATION.md](EVALUATION.md), section 3 |
| Thinking activé ou désactivé (qualité, temps, jetons, stabilité, compatibilité) | **Non mesuré** : Qwen injoignable | `test_connexion_llm.py --thinking`, puis `comparer_thinking.py` |
| Cross-encoder multilingue | **Non évalué** : modèle non téléchargeable ici | `TDR_RERANKER_MODEL=…`, puis `evaluer_rag.py recherche` |
| Temps de Qwen, coût, analyses simultanées | **Non mesuré** | `mesurer_performances.py --simultanees 1,2,4` ; renseigner `TDR_LLM_PRICE_*` pour le coût |
| Effet d'un contexte réduit sur la qualité | Mesuré seulement pour la recherche (rappel@3 = 1,0) ; **non mesuré** pour les verdicts | `evaluer_rag.py complet --top-k 3` puis `--top-k 8` |
| Construction de l'image Docker | Non testée ici (Docker Hub inaccessible) | `docker compose up -d --build` |
