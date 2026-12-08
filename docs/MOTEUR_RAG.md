# Moteur de vérification des TDR (RAG)

Ce document décrit comment un TDR candidat est comparé à la base documentaire, et les règles qui empêchent de présenter une conclusion non prouvée. Code : `src/tdr_rag/`.

## Vue d'ensemble

| Étape | Module | Ce qui se passe |
|---|---|---|
| 1. Extraction | `src/extraction/structured.py` | Le PDF ou le DOCX devient une suite de blocs (titres, paragraphes, listes, lignes de tableau, sommaire) avec leur page. Les blocs sont regroupés en sections (titre, niveau, titres parents, pages). |
| 2. Qualité | même module | Chaque page est contrôlée : page vide, confiance OCR de Tesseract, proportion de mots plausibles. Statut du document : `ok`, `degrade` ou `inexploitable`. |
| 3. Nature | `src/tdr_rag/sections.py` | Classement par règles explicites : `TDR`, `RAPPORT_FINAL` (rapport ou livrable d'étude) ou `AUTRE`. Les signaux observés sont enregistrés. |
| 4. Recherche | `src/tdr_rag/retrieval.py` | Recherche hybride sur toute la base, puis reclassement des 20 meilleurs documents. |
| 5. Contexte | `src/tdr_rag/independent_engine.py` | Le TDR est réparti en lots de sections. Pour chaque référence, on garde les passages les plus proches, pris dans toutes ses sections. |
| 6. Qwen | `src/tdr_rag/llm_client.py`, `schema.py` | Le JSON renvoyé est validé strictement. Les erreurs du fournisseur sont gérées. |
| 7. Preuves | `src/tdr_rag/evidence.py` | Les citations sont résolues et leur relation mesurée. Seules les similitudes démontrées comptent pour le verdict. |

## 1. Extraction structurée

- **PDF texte** : extraction page par page. Une page sans texte, par exemple une page scannée insérée, est lue par OCR (Tesseract). Les en-têtes et pieds de page répétés sont retirés. Les numéros de page isolés et les lignes de sommaire sont écartés de la comparaison.
- **PDF scanné** : OCR page par page, avec la confiance moyenne de Tesseract. Le résultat est conservé à côté du PDF dans `<nom>.ocr.json` (pages et confiances).
  - Les anciens fichiers `<nom>.ocr.txt` restent lus, mais sans numéros de page.
  - Supprimer un `.ocr.txt` relance l'OCR au démarrage suivant.
- **DOCX** : le corps est lu dans l'ordre, paragraphes et tableaux mêlés.
  - Titres : styles « Titre n » ou « Heading n », niveau de plan, numérotation (`1.`, `2.1`, `II.`), lignes en gras.
  - Listes : styles de liste ou numérotation automatique.
  - Pages : estimées à partir des sauts enregistrés par Word. S'il n'y en a aucun, la page est indiquée comme « page non disponible ».
- **Thèmes des sections** : contexte, justification, objectifs, activités, méthodologie, zone, bénéficiaires, résultats attendus, livrables, calendrier. Les autres sections sont classées en « synthèse » ou « autre ». Le thème vient du titre, puis des titres parents, puis du contenu.
- **Qualité** :
  - une page est **vide** sous 20 caractères ;
  - une page est **douteuse** si la confiance OCR est inférieure à 60/100 ou si moins de 60 % des mots sont plausibles ;
  - un document est **inexploitable** si au moins la moitié des pages sont vides ou douteuses, ou s'il contient moins de 500 caractères ;
  - un document est **dégradé** à partir de 20 % de pages vides ou douteuses.

  Un TDR candidat inexploitable est refusé : c'est un échec technique (`extraction`), pas un verdict. Une référence dégradée est signalée dans le journal de démarrage et dans les limites de l'analyse.

## 2. Recherche et reclassement

1. **Premier tour**, sur toute la base, avec la formule de la version précédente :
   - score hybride = 0,30 × TF-IDF du document + 0,70 × couverture sémantique ;
   - couverture sémantique : pour chaque passage du TDR (au plus 450 caractères, limite du modèle `paraphrase-multilingual-MiniLM-L12-v2`), on prend son meilleur équivalent dans la référence, puis la moyenne.
2. **Reclassement** des `TDR_RAG_RETRIEVE_K` meilleurs documents (20 par défaut) :
   - **spécificité** : pour chaque passage, on retient l'excédent de proximité au-dessus du « bruit de fond », c'est-à-dire le 80e centile de ce passage sur toute la base. Les passages de gabarit, proches de tous les documents, ne comptent plus ;
   - **couverture des sections** : part des sections thématiques du TDR qui ont un équivalent proche (au moins 0,75) dans la référence ;
   - **cross-encoder** multilingue : facultatif, désactivé par défaut (`TDR_RERANKER_MODEL`), parce qu'il n'a pas été évalué sur les documents réels.
   - Score final = 0,4 × hybride + 0,6 × spécificité. La couverture des sections est pondérée à 0, car elle n'apporte rien sur les données mesurées ; elle reste calculée et affichée. Les pondérations sont justifiées dans [RAPPORT_DE_MESURE.md](RAPPORT_DE_MESURE.md) et se réévaluent avec `scripts/evaluer_rag.py recherche --grille`.
3. Les `TDR_RAG_TOP_K` premières références (5 par défaut, de 1 à 10) sont comparées par Qwen.

Ces scores servent à classer les documents. Ce ne sont pas des probabilités, et ils ne décident jamais du verdict.

## 3. Contexte transmis à Qwen

- **Le TDR candidat n'est jamais tronqué.** Ses sections sont réparties en lots d'au plus `TDR_LLM_CANDIDATE_LOT_CHARS` caractères (24 000 par défaut). Une section trop longue est découpée en parties.
  - Un appel est fait par lot ; la plupart des TDR tiennent en un seul lot.
  - Chaque phrase porte un identifiant `[C<n>]` et chaque section un en-tête (titre, thème, pages).
- **Pour chaque référence** :
  - elle est transmise entière si elle est courte ;
  - sinon, on prend pour chaque passage du lot les deux passages les plus proches dans toute la référence, plus le meilleur passage d'une section de même thème. Le total est limité par `TDR_LLM_REFERENCE_BUDGET_CHARS` (30 000 caractères au total) ;
  - les extraits sont remis dans l'ordre du document, sous leurs titres de section et avec leurs pages, séparés par `[…]` ;
  - chaque phrase porte un identifiant `[R<k>.<n>]` ;
  - la référence est précédée de sa nature, de sa qualité d'extraction et d'une **règle de comparaison** adaptée (TDR contre TDR, ou TDR contre rapport).

## 4. Consigne et réponse de Qwen

La consigne (`SYSTEM_PROMPT`) impose une analyse section par section et distingue :

- **catégories** : `passage_identique`, `reformulation`, `idee_similaire`, `structure_commune` (seulement entre documents de même nature) ;
- **dimensions** : lexicale, sémantique, méthodologique, structurelle.

Pour chaque similitude, Qwen doit donner les **identifiants des phrases des deux documents**, le thème et une explication. Il doit aussi lister les différences (valeur de chaque côté) et les **limites** de l'analyse. Il lui est interdit d'inventer des preuves ou des références. Les formules administratives courantes et les mots génériques ne prouvent rien, et Qwen ne doit jamais parler de plagiat.

Le schéma (`src/tdr_rag/schema.py`, validé avec pydantic) rend obligatoires `case_id`, `reference`, `model_confidence`, `similarities`, `differences`, `limits` et `explanation`, et vérifie leur cohérence :

- CAS_1 et CAS_2 exigent une référence citée dans au moins une similitude ;
- CAS_3 n'a pas de référence ;
- tout identifiant de phrase absent du texte fourni est une **citation inventée** : la réponse est rejetée.

## 5. Vérification des preuves

Pour chaque similitude, le serveur :

1. remplace les identifiants par le **texte exact**, avec section et page, et vérifie sa présence dans les deux documents ;
2. mesure la **relation entre les deux extraits** : ressemblance des caractères, proximité sémantique (embeddings), mots rares partagés (idf supérieur à la médiane de la base) ;
3. contrôle la **catégorie annoncée** (seuils non calibrés, réglables dans `.env`) :
   - passage identique : ressemblance des caractères d'au moins 0,85 ;
   - reformulation : proximité sémantique d'au moins 0,75 ;
   - idée similaire : au moins 0,60 ;
   - structure commune : même thème de section et même nature de document.

   Une catégorie surestimée est corrigée et la raison est affichée ;
4. écarte les **formules courantes** : une phrase présente quasi à l'identique dans au moins 3 documents **et** dans au moins 5 % de la base, ou une reformulation qui partage moins de 2 mots rares.

Chaque similitude reçoit l'un de ces statuts :

| Statut | Signification | Compte pour le verdict |
|---|---|---|
| **démontrée** | relation vérifiée | oui |
| **suggérée** | rapprochement plausible non démontré | non (affichée à part) |
| **rejetée** | citations sans rapport | non |

**Règles du verdict :**

- **CAS_1 et CAS_2** : au moins 2 similitudes démontrées avec la référence retenue, dont au moins une sur l'objet de l'étude (objectifs, activités, méthodologie, zone, bénéficiaires, résultats, livrables). Sinon, l'analyse est **incomplète** (HTTP 422) et aucun verdict n'est enregistré.
- **CAS_1** exige en plus au moins 3 similitudes démontrées sur au moins 2 thèmes. Sinon, le verdict devient CAS_2 et la raison figure dans les limites.
- **CAS_3** contredit par au moins 2 passages identiques ou reformulations démontrés sur l'objet de l'étude : analyse **incomplète**, vérification humaine.
- **Plusieurs lots** : le verdict le plus fort l'emporte. Si un lot conclut CAS_1 et un autre CAS_3, le verdict est ramené à CAS_2.
- **Similarité ≠ plagiat** : le résultat est qualifié de « similarité documentaire ». La mention « présomption de reprise de texte » n'apparaît qu'avec au moins 3 passages identiques démontrés, ou au moins 5 passages identiques ou reformulés sur au moins 2 thèmes. Elle est toujours accompagnée d'un rappel : conclure à un plagiat exige l'antériorité, les auteurs, l'absence de citation et l'autorisation de reprise, que l'outil ne peut pas établir.

**Fiabilité** : un indice ordinal sur 5 combine l'avis du modèle, le nombre de similitudes démontrées, l'écart avec la deuxième référence, la proximité globale et la qualité d'extraction. Il **n'est pas calibré** et ce n'est pas une probabilité ; l'interface l'indique.

## 6. Erreurs du fournisseur et échecs techniques

| Situation | Traitement | Résultat |
|---|---|---|
| Serveur injoignable, délai dépassé, HTTP 429 ou 5xx | Jusqu'à `TDR_LLM_MAX_RETRIES` nouvelles tentatives (3), espacées progressivement (2 s, 4 s, 8 s…, en respectant `Retry-After`), dans la limite de `TDR_LLM_TOTAL_DEADLINE_SECONDS` | Échec technique si toutes échouent |
| HTTP 524 (délai du proxy) | Pas de nouvelle tentative immédiate | Échec technique `delai` |
| HTTP 401/403, 404, 413 | Pas de nouvelle tentative ; le message dit quoi corriger (clé, modèle ou adresse, taille) | Échec technique |
| HTTP 400 sur les paramètres thinking | Même requête sans ces paramètres, une fois | — |
| Réponse vide, tronquée (`finish_reason=length`), non JSON, schéma non respecté, citation inventée | **Une** nouvelle tentative contrôlée (`TDR_LLM_JSON_RETRIES`). Le modèle reçoit la raison du rejet ; pour une réponse tronquée, le budget de jetons est multiplié par 1,5 | Échec technique `reponse_*` |

- Un échec technique renvoie HTTP 503 `TDR_TECHNICAL_FAILURE`, avec sa nature. Une analyse incomplète renvoie HTTP 422 `TDR_ANALYSIS_INSUFFICIENT`.
- Django enregistre l'échec et sa catégorie dans l'analyse, sans effacer les analyses précédentes. L'interface affiche « Échec technique — aucune conclusion » ou « Analyse incomplète — aucune conclusion », et rappelle que ce n'est **pas** une absence de correspondance.
- Les échecs ne sont jamais mis en cache.
- Chaque tentative est journalisée : nature, code HTTP, attente. L'audit de l'analyse contient les tentatives, les jetons, le raisonnement observé et les erreurs.

## 7. Configuration et mesures

- Toutes les valeurs par défaut sont dans `src/tdr_rag/config.py`, identiques à `frontend/.env.example`.
- La configuration réellement chargée est affichée au démarrage (`[tdr-rag] Configuration chargée : …`) et renvoyée par `GET /api/health` (sans la clé).
- Au démarrage, l'API vérifie aussi que le modèle configuré existe chez le fournisseur.
- Chaque analyse enregistre ses temps (extraction, index, encodage, premier tour, reclassement, contexte, LLM, vérification), la taille des requêtes, les jetons, le coût estimé (si `TDR_LLM_PRICE_*` est renseigné) et la mémoire maximale.
- Scripts : `scripts/evaluer_rag.py` (qualité), `scripts/comparer_thinking.py` (thinking activé ou non), `scripts/mesurer_performances.py` (temps et analyses simultanées). Voir [EVALUATION.md](EVALUATION.md).
