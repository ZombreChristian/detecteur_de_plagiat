# Évaluer et calibrer le moteur de vérification des TDR

Les seuils du moteur (catégories de similitude, formules courantes, indice de fiabilité) **ne sont pas calibrés**. Aucun jeu de comparaisons annoté par des évaluateurs n'existe encore. Ce document décrit comment le constituer et comment mesurer la qualité. Tant que ce n'est pas fait, aucune valeur ne doit être présentée comme une probabilité ou un taux d'erreur.

## 1. Constituer le jeu de référence annoté

1. Rassembler des TDR candidats **hors de la base** dans `donnees/evaluation/candidats/`. Ce dossier est exclu de Git.
2. Copier `donnees/evaluation/annotations_modele.csv` en `donnees/evaluation/annotations.csv`. Remplir une ligne par TDR :

   | Colonne | Contenu |
   |---|---|
   | `candidat` | nom du fichier dans `candidats/` |
   | `reference_attendue` | fichier de la base qui doit être retrouvé (plusieurs : séparés par `\|`), vide si aucun |
   | `verdict_attendu` | `CAS_1` (même étude), `CAS_2` (recoupement partiel), `CAS_3` (aucune étude comparable) |
   | `categories` | catégories attendues : `passage_identique`, `reformulation`, `idee_similaire`, `structure_commune` |
   | `evaluateur` | nom de la personne qui a annoté |
   | `valide` | `oui` quand l'annotation a été relue par un second évaluateur |

3. **Couvrir tous les cas**, avec au moins 30 cas positifs (CAS_1 ou CAS_2) et 30 cas négatifs (CAS_3) **validés** :
   - doublons quasi identiques ;
   - reformulations (même étude réécrite) ;
   - recoupements partiels (mêmes objectifs, autre zone ou autre méthode) ;
   - TDR d'un même domaine mais d'objet différent (négatifs difficiles) ;
   - TDR sans rapport ;
   - TDR scannés ;
   - TDR très longs.
4. **Annoter à deux** : chaque cas est annoté par un évaluateur et relu par un second. Les désaccords sont tranchés et notés dans `commentaire`.

Pour vérifier l'état du jeu :

```powershell
python scripts/evaluer_rag.py etat --annotations donnees/evaluation/annotations.csv
```

## 2. Mesurer

Dans Docker, préfixer les commandes par `docker compose exec api`.

| Mesure | Commande | Résultat |
|---|---|---|
| Recherche (sans Qwen) | `python scripts/evaluer_rag.py recherche --annotations … --candidats …` | rappel@1, @3, @5, @10 et MRR de la référence attendue, avant et après reclassement |
| Pondérations du reclassement | ajouter `--grille` | les mêmes mesures pour une grille de poids : choisir les poids par la mesure |
| Chaîne complète | `python scripts/evaluer_rag.py complet --annotations … --candidats …` | précision, rappel, F1, taux de faux positifs (positif = CAS_1 ou CAS_2), matrice de confusion, échecs techniques et analyses incomplètes comptés à part, part des similitudes démontrées, bonne référence parmi les verdicts positifs, temps par étape |
| Thinking activé ou désactivé | `python scripts/comparer_thinking.py candidats\*.docx --repetitions 3 --annotations …` | paramètres acceptés ou non par le fournisseur, raisonnement réellement produit, verdicts et stabilité, durée, jetons |
| Moins de contexte | `complet --top-k 3`, puis `--top-k 5` et `--top-k 8` ; faire varier `TDR_LLM_REFERENCE_BUDGET_CHARS` | vérifier que la qualité ne baisse pas quand le contexte diminue |
| Performances et simultanéité | `python scripts/mesurer_performances.py candidat.docx --simultanees 1,2,4` (API démarrée) | durées, temps par étape, mémoire, échecs en cas d'analyses simultanées |

Les rapports sont écrits dans `resultats/evaluation/` (JSON et Markdown). Ils contiennent la configuration utilisée.

## 3. Calibrer les seuils

À faire seulement quand `etat` indique « Jeu suffisant pour calibrer les seuils » :

1. Lancer `complet` avec la configuration par défaut et noter précision, rappel et taux de faux positifs.
2. Ajuster un seuil à la fois dans `frontend/.env`, puis relancer `complet` :
   - `TDR_EVIDENCE_*` : catégories de similitude ;
   - `TDR_BOILERPLATE_MIN_DOCUMENTS` : formules courantes ;
   - `TDR_MIN_DEMONSTRATED*` : nombre de similitudes démontrées exigé.
3. Choisir les valeurs selon la priorité métier. Pour éviter de payer deux fois une étude, un faux négatif coûte plus cher qu'un faux positif, puisqu'un faux positif est revu par un humain. Consigner le choix et les mesures dans `docs/RAPPORT_DE_MESURE.md`.
4. Garder une partie du jeu (environ 30 %) **hors calibration** pour mesurer le résultat final. Sinon les chiffres sont optimistes.
5. Après calibration seulement, l'indice de fiabilité pourra être relié à des taux d'erreur observés. Il ne deviendra pas pour autant une probabilité.

## 4. Ce qui ne peut pas être mesuré sans données annotées

- la précision, le rappel, le F1 et les faux positifs des verdicts sur les documents réels ;
- le gain réel du reclassement et du cross-encoder sur les documents réels ;
- l'effet du thinking sur la qualité des conclusions ;
- le bon niveau des seuils.

Le rapport de mesure distingue ce qui a été mesuré (jeux synthétiques, 6 paires réelles non validées) de ce qui reste à mesurer.
