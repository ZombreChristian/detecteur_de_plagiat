# TDRDOC-SCAN — Détecteur de plagiat et de doublon d'études

TDRDOC-SCAN est un outil interne de contrôle documentaire adossé au registre des études (PTBA). Il a deux fonctions :

1. **Avant de lancer une étude** : vérifier si un TDR recoupe une étude déjà réalisée ou déjà commandée, pour éviter de payer deux fois la même étude.
2. **À la réception d'un livrable** : mesurer la similarité du rapport avec les documents déjà enregistrés (seuil indicatif : 10 %).

L'application s'appuie sur une interface Django, une API FastAPI, PostgreSQL, une recherche lexicale et sémantique (embeddings) et un arbitrage par un LLM Qwen accessible via un serveur distant compatible avec l'API OpenAI.

> **Branche de développement suivie :** `feature/ollama-optimization-admin-testv1`.
> Les modifications décrites dans cette branche ne doivent pas être fusionnées dans `main` sans autorisation explicite.

## Base documentaire

Depuis cette version, l'outil travaille sur des **documents réels** réunis dans une **base unique** : il n'y a plus de séparation entre TDR et rapports. TDR, rapports d'étude et livrables d'études sont rangés ensemble et servent de référence aux deux contrôles.

- **Emplacement :** `donnees/documents/` (PDF ou DOCX).
- **PDF scannés :** un PDF sans couche texte est lu à partir d'un fichier de texte OCR déposé à côté de lui, nommé `<nom du PDF>.ocr.txt`. Sans ce fichier, il est ignoré (message `Pas de texte exploitable` au démarrage).
- **Doublons exacts :** deux fichiers au texte identique ne sont indexés qu'une fois.
- **Documents confidentiels :** `donnees/documents/` est exclu de Git (`.gitignore`). Après un `git clone`, il faut y déposer les documents soi-même.
- **Ancien corpus synthétique :** les TDR et rapports générés pour les premiers tests sont conservés dans `donnees/_archive_synthetique/`. Ils ne sont plus indexés.

À chaque démarrage de l'API, l'index est vérifié : les nouveaux fichiers ou les fichiers modifiés sont indexés, et toute référence absente du dossier (fichier supprimé, ancien corpus synthétique) est désactivée dans PostgreSQL, sans être effacée. Un document soumis à l'analyse n'est jamais ajouté automatiquement à la base.

## Fonctionnalités

### Vérification des TDR (mode « Doublon »)

1. Le texte du TDR (DOCX ou PDF) est extrait.
2. Le moteur classe tous les documents de la base : TF-IDF sur les documents complets (30 %) et similarité sémantique sur des segments de 450 caractères (70 %), mesurée comme la part du TDR retrouvée dans chaque document.
3. Le document le mieux classé est transmis au LLM. S'il est long (rapport de plusieurs dizaines de pages), seuls son début et ses passages les plus proches du TDR sont envoyés (environ 14 000 caractères).
4. Le LLM compare le contenu métier : objet, objectifs, activités, zone, population cible, période, méthodologie et livrables.
5. Une correspondance forte ou partielle n'est acceptée que si au moins deux phrases du document de référence sont citées et vérifiées dans le texte source. Le LLM cite les phrases par leur numéro ([S1], [S2]…), le serveur retrouve le texte exact.
6. Si les preuves sont insuffisantes, l'analyse est signalée comme insuffisante (HTTP 422) ; si le LLM est indisponible, une erreur de service est renvoyée (HTTP 503). Aucun verdict n'est fabriqué à partir des seuls scores.

Niveaux de conclusion :
- **Correspondance forte** : même étude ou étude quasi identique.
- **Correspondance partielle** : des dimensions métier importantes se recoupent, avec des différences significatives.
- **Aucune correspondance** : affichage volontairement court. L'interface propose alors de vérifier le rapport d'étude associé.

**Niveau de confiance** (correspondances forte et partielle) : calculé par le serveur sur 5 à partir de l'avis du modèle, du nombre d'extraits vérifiés, de la cohérence entre le verdict et la proximité sémantique, et de l'écart avec le deuxième document le plus proche. Le détail est consultable sous « Sur quoi repose ce niveau de confiance ? ».

**Performance** : le raisonnement (« thinking ») de Qwen est désactivé par défaut et la sortie JSON est volontairement compacte. Un verdict déjà obtenu pour le même TDR et la même référence est réutilisé (cache mémoire). Le volet « Détail du temps d'analyse » de la page de résultat indique la durée de recherche, la durée du LLM et le débit en jetons par seconde.

### Analyse des rapports (mode « Plagiat »)

Les rapports d'un même registre partagent souvent des formulations types (introduction, méthodologie, recommandations). Une similarité brute les rapproche tous les uns des autres. Le moteur utilise donc une **similarité relative au corpus** (`src/similarity/relative_similarity.py`) :

- pour chaque passage du rapport, on mesure sa proximité avec le document de référence, puis on retranche le « bruit de fond », c'est-à-dire la proximité habituelle de ce passage avec les autres documents de la base ;
- seul l'excédent compte : les formulations communes à tous les documents ne pèsent plus, tandis qu'un contenu propre à la référence (sujet, zone, chiffres) est détecté même reformulé ;
- le même principe est appliqué au score TF-IDF ; le score hybride reste 30 % lexical + 70 % sémantique.

Le seuil par défaut est de **10 %**. La page de résultat présente **un seul document similaire**, les passages repris et une explication courte : copie quasi littérale ou reformulation (paraphrase), nombre de passages, score et seuil. Sans plagiat, elle indique simplement le score le plus élevé obtenu.

## Architecture technique

- **Interface web :** Django, dans `frontend/` (application `frontend/detector/`).
- **API :** FastAPI, dans `api/app.py`.
- **Indexation de la base documentaire :** `src/indexing/reference_index.py`.
- **Contrôle des TDR (RAG) :** `src/tdr_rag/independent_engine.py`.
- **Plagiat des rapports :** `src/similarity/relative_similarity.py`.
- **Base de données :** PostgreSQL.
- **Modèle d'embeddings :** `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, stocké localement dans `modeles/`. Ce modèle tronque les textes au-delà de 128 jetons : les documents sont donc découpés en segments d'environ 450 caractères.
- **Caches :** les vecteurs des segments sont enregistrés **par document** dans `modeles/.cache_passages/`. Ajouter ou modifier un document ne recalcule que ce document.
- **LLM :** fournisseur distant compatible OpenAI, configuré dans `frontend/.env`.

## Prérequis

- Python 3.10 ou version compatible avec les dépendances du projet ;
- PostgreSQL ;
- Git ;
- un accès réseau au serveur LLM distant compatible avec l'API OpenAI, avec un modèle Qwen disponible.

## Installation sous Windows

Depuis PowerShell, à la racine du dépôt :

```powershell
cd C:\Users\Leslie\Desktop\Plagiat\detecteur_de_plagiat
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item frontend/.env.example frontend/.env
```

Adapter ensuite `frontend/.env` (PostgreSQL, Django, LLM). **Ne jamais committer ni publier le vrai fichier `.env`.**

### Paramètres du LLM

```dotenv
TDR_LLM_PROVIDER=openai_compatible
TDR_LLM_BASE_URL=https://<serveur>/api
TDR_LLM_MODEL=<nom du modèle Qwen>
TDR_LLM_API_KEY=<clé si le serveur l'exige>
```

Paramètres facultatifs (valeurs par défaut indiquées) :

```dotenv
TDR_LLM_DISABLE_THINKING=1          # 0 pour réactiver le raisonnement de Qwen (plus lent)
TDR_LLM_OUTPUT_TOKENS=4096          # budget maximal de la réponse
TDR_LLM_TIMEOUT_SECONDS=300
TDR_LLM_REFERENCE_MAX_CHARS=14000   # texte de référence envoyé au LLM
TDR_LLM_CANDIDATE_MAX_CHARS=20000   # texte du TDR candidat envoyé au LLM
TDR_LLM_CACHE_SIZE=256              # nombre de verdicts gardés en mémoire
```

### Paramètres de recherche

```dotenv
SIMILARITY_LEXICAL_WEIGHT=0.30
SIMILARITY_SEMANTIC_WEIGHT=0.70
SIMILARITY_REFERENCE_TOP_K=10
SIMILARITY_PASSAGE_TOP_K=5
```

## Préparer la base documentaire

1. Déposer les documents (PDF ou DOCX) dans `donnees/documents/`.
2. Pour chaque PDF scanné, déposer son texte OCR à côté : `<nom du PDF>.ocr.txt` (OCR en français, par exemple avec Tesseract `-l fra`).
3. Appliquer les migrations :

```powershell
cd frontend
python manage.py migrate
```

L'indexation se fait automatiquement au démarrage de l'API. Elle peut aussi être lancée à la main :

```powershell
python manage.py prepare_reference_index
python manage.py prepare_reference_index --force   # réindexation complète, uniquement si nécessaire
```

**Premier démarrage :** la lecture des PDF et le calcul des segments prennent environ 20 à 25 minutes sur CPU pour une centaine de documents. Les démarrages suivants prennent quelques secondes. Pour ce premier lancement, démarrer uvicorn **sans `--reload`** et ne modifier aucun fichier avant le message `Application startup complete`.

Messages attendus au démarrage :

```
[tdr-rag] Cache de recherche prêt : 104 document(s), … ms.
[similarity] Base documentaire : 104 document(s) indexé(s) (… nouveau(x) ou modifié(s), … inchangé(s)), 0 scanné(s) sans texte et 0 doublon(s) écarté(s).
INFO:     Application startup complete.
```

## Démarrer les services

Dans deux terminaux PowerShell distincts, environnement virtuel activé.

**Terminal 1 — API FastAPI (port 8000)**, depuis la racine du dépôt :

```powershell
uvicorn api.app:app --reload --port 8000
```

**Terminal 2 — Interface Django (port 8001)** :

```powershell
cd frontend
python manage.py runserver 127.0.0.1:8001
```

Adresses locales :
- Interface : http://127.0.0.1:8001/
- Santé de l'API : http://127.0.0.1:8000/api/health
- Documentation FastAPI : http://127.0.0.1:8000/docs

## Parcours dans l'interface

- **Vérifier un TDR** : seule l'étape 1 (TDR) est affichée. Si le TDR ne correspond à aucune étude existante, un bouton « Vérifier le rapport associé » fait apparaître l'étape 2 (contrôle du rapport).
- **Nouvelle analyse** : contrôle libre d'un TDR ou d'un rapport.
- **Tableau de bord** : nombre de documents dans la base et historique des vérifications.

## Commandes utiles

Supprimer les plus anciennes analyses (par défaut une simulation, rien n'est supprimé sans `--confirm`) :

```powershell
cd frontend
python manage.py purge_analyses 170 --user leslie            # simulation
python manage.py purge_analyses 170 --user leslie --confirm  # suppression définitive
```

Tests des garde-fous du contrôle TDR, depuis la racine du dépôt :

```powershell
python -m pytest tests/test_tdr_rag_guards.py -q
```

## Dépannage

**« Le service d'analyse a renvoyé une erreur HTTP 404 » et la réponse contient une page Django**
Un serveur Django occupe le port 8000 à la place de l'API. Vérifier avec `netstat -ano | findstr :8000`, arrêter ce processus (`taskkill /PID <pid> /F`), puis relancer uvicorn sur le port 8000. Django doit tourner sur le port 8001.

**`File is not a zip file` au démarrage**
Un fichier verrou de Word (`~$…docx`) se trouvait dans le dossier des documents. Ces fichiers sont désormais ignorés ; fermer Word et relancer l'API si le message persiste.

**Le démarrage de l'API est très long**
C'est normal au premier démarrage ou après l'ajout de nombreux documents (calcul des segments). Ne pas modifier de fichier pendant ce temps si uvicorn est lancé avec `--reload`, sinon il redémarre. Les documents déjà calculés restent en cache.

**Un PDF est ignoré (« Pas de texte exploitable »)**
Le PDF est scanné. Déposer son texte OCR à côté de lui sous le nom `<nom du PDF>.ocr.txt`, puis redémarrer l'API.

**L'analyse d'un TDR est lente**
Consulter « Détail du temps d'analyse » sur la page de résultat. Si « Raisonnement caché du modèle » est élevé, le serveur ignore la désactivation du raisonnement : la couper dans la configuration du modèle côté serveur. Un modèle de type MoE (par exemple « A3B ») génère nettement plus vite qu'un modèle dense.

**Le fournisseur LLM ne répond pas**
Vérifier l'accès réseau au serveur `TDR_LLM_BASE_URL`, le nom du modèle (`TDR_LLM_MODEL`) et la clé (`TDR_LLM_API_KEY`).

**Pylance ne trouve pas `detector.models`**
Ouvrir la racine du dépôt dans VS Code, sélectionner l'interpréteur du `venv`, puis exécuter **Python: Restart Language Server**.

## Sécurité

- Ne jamais committer `frontend/.env`, les mots de passe, clés API ou jetons d'accès. Si un secret a été publié dans Git, le révoquer ou le renouveler : le retirer dans un nouveau commit ne l'efface pas de l'historique.
- Ne pas publier les documents réels de `donnees/documents/` (certains sont marqués confidentiels).
- Utiliser une valeur sécurisée pour `DJANGO_SECRET_KEY` hors environnement de développement.
- Conserver uniquement des valeurs fictives dans `.env.example`.

## Branche de développement

La branche de travail suivie pour cette évolution est `feature/ollama-optimization-admin-testv1`. Ne pas pousser les changements sur `main` ni fusionner vers une autre branche sans validation explicite.
