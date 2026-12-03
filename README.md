# TDRDOC-SCAN — Détecteur de plagiat et de doublon d'études

TDRDOC-SCAN est un outil interne de contrôle documentaire adossé au registre des études (PTBA). Il a deux fonctions :

1. **Avant de lancer une étude** : vérifier si un TDR recoupe une étude déjà réalisée ou déjà commandée, pour éviter de payer deux fois la même étude.
2. **À la réception d'un livrable** : mesurer la similarité du rapport avec les documents déjà enregistrés (seuil indicatif : 10 %).

L'application s'appuie sur une interface Django, une API FastAPI, PostgreSQL, une recherche lexicale et sémantique (embeddings) et un arbitrage par un LLM Qwen accessible via un serveur distant compatible avec l'API OpenAI.

> **Branche de développement suivie :** `feature/ollama-optimization-admin-testv1`.
> Les modifications de cette branche ne doivent pas être fusionnées dans `main` sans autorisation explicite.

---

## Sommaire

1. [Installation pas à pas](#installation-pas-à-pas-windows)
2. [Tester l'application](#tester-lapplication)
3. [Fonctionnement](#fonctionnement)
4. [Configuration](#configuration)
5. [Commandes utiles](#commandes-utiles)
6. [Dépannage](#dépannage)
7. [Sécurité](#sécurité)

---

## Installation pas à pas (Windows)

Les commandes sont à saisir dans **PowerShell**. Compter environ 30 minutes, hors premier démarrage de l'API (voir étape 8).

### Étape 1 — Installer les prérequis

| Outil | Version | Remarque |
|---|---|---|
| [Python](https://www.python.org/downloads/) | 3.12 (3.10 minimum) | Cocher « Add python.exe to PATH » à l'installation |
| [Git](https://git-scm.com/download/win) | récente | |
| PostgreSQL | 16 | Soit [PostgreSQL](https://www.postgresql.org/download/windows/) installé directement, soit [Docker Desktop](https://www.docker.com/products/docker-desktop/) (voir étape 4) |

Il faut aussi :
- un **accès Internet** au premier démarrage, pour télécharger les bibliothèques Python et le modèle d'embeddings (environ 500 Mo) ;
- un **accès au serveur LLM** (Qwen, compatible OpenAI) et sa clé, à demander à l'équipe. Sans LLM, le contrôle des rapports fonctionne, mais pas la vérification des TDR.

Vérifier les installations :

```powershell
python --version
git --version
```

### Étape 2 — Récupérer le dépôt

```powershell
cd $HOME\Desktop
git clone -b feature/ollama-optimization-admin-testv1 https://github.com/ZombreChristian/detecteur_de_plagiat.git
cd detecteur_de_plagiat
```

Toutes les commandes suivantes partent de ce dossier, la **racine du dépôt**, sauf indication contraire.

### Étape 3 — Créer l'environnement Python

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

L'installation prend plusieurs minutes (PyTorch est volumineux). `(venv)` doit apparaître au début de la ligne de commande.

> Si PowerShell refuse d'activer l'environnement (« l'exécution de scripts est désactivée »), lancer une fois :
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, puis recommencer.

À chaque nouvelle fenêtre PowerShell, se replacer dans le dossier et réactiver l'environnement : `.\venv\Scripts\Activate.ps1`.

### Étape 4 — Préparer la base PostgreSQL

**Option A — avec Docker Desktop (le plus simple).** Docker Desktop doit être lancé :

```powershell
docker compose up -d
```

Une base `detecteur_plagiat` est créée (utilisateur `postgres`, mot de passe `postgres`, port 5432).

**Option B — avec PostgreSQL installé sur Windows.** Créer la base (le mot de passe demandé est celui choisi à l'installation de PostgreSQL) :

```powershell
& "C:\Program Files\PostgreSQL\16\bin\psql.exe" -U postgres -c "CREATE DATABASE detecteur_plagiat;"
```

### Étape 5 — Configurer l'application

```powershell
Copy-Item frontend\.env.example frontend\.env
notepad frontend\.env
```

Renseigner au minimum :

```dotenv
DJANGO_SECRET_KEY=une-longue-chaine-aleatoire
DJANGO_DEBUG=True

POSTGRES_DB=detecteur_plagiat
POSTGRES_USER=postgres
POSTGRES_PASSWORD=<mot de passe PostgreSQL>
POSTGRES_HOST=127.0.0.1
POSTGRES_PORT=5432

FASTAPI_URL=http://127.0.0.1:8000

TDR_LLM_PROVIDER=openai_compatible
TDR_LLM_BASE_URL=https://<adresse du serveur LLM>/api
TDR_LLM_MODEL=<nom du modèle Qwen>
TDR_LLM_API_KEY=<clé fournie par l'équipe>
```

Les autres lignes peuvent garder leur valeur. **Ce fichier contient des secrets : il est exclu de Git et ne doit jamais être publié.**

### Étape 6 — Mettre en place la base documentaire

Les documents de référence sont placés dans `donnees/documents/`. **Ils ne sont pas dans Git** (documents réels, certains confidentiels). Deux possibilités :

**Option A — documents réels (utilisation normale).** Récupérer auprès de l'équipe projet le dossier des documents (104 PDF et 10 fichiers `.ocr.txt`), puis le copier :

```powershell
New-Item -ItemType Directory -Force donnees\documents
Copy-Item "<chemin du dossier reçu>\*" donnees\documents\
```

Les fichiers `<nom>.ocr.txt` sont le texte des PDF scannés : ils doivent rester à côté du PDF du même nom.

**Option B — jeu de démonstration (sans les documents réels).** Le dépôt contient un corpus synthétique dans `donnees/_archive_synthetique/`. La commande suivante en copie une partie dans la base, en mettant volontairement de côté les documents qui serviront aux tests de l'étape « Tester l'application » :

```powershell
New-Item -ItemType Directory -Force donnees\documents
Get-ChildItem donnees\_archive_synthetique\TDR\*.docx |
  Where-Object { $_.Name -notlike "TDR_002_*" } |
  Copy-Item -Destination donnees\documents\
Get-ChildItem "donnees\_archive_synthetique\Rapport d'etude\Rapport_0[01]*.docx", "donnees\_archive_synthetique\Rapport d'etude\Rapport_020_*.docx" |
  Copy-Item -Destination donnees\documents\
```

La base contient alors 59 TDR et les 20 rapports originaux (`Rapport_001` à `Rapport_020`).

### Étape 7 — Créer les tables

```powershell
cd frontend
python manage.py migrate
cd ..
```

### Étape 8 — Démarrer l'API (terminal 1)

Depuis la racine du dépôt, environnement activé :

```powershell
uvicorn api.app:app --port 8000
```

Au **premier démarrage**, l'API télécharge le modèle d'embeddings, lit tous les documents et calcule leurs segments. Avec les 104 documents réels, compter **20 à 25 minutes** (quelques minutes avec le jeu de démonstration). Ne pas fermer la fenêtre avant d'obtenir :

```
[tdr-rag] Cache de recherche prêt : 104 document(s), … ms.
[similarity] Base documentaire : 104 document(s) indexé(s) (…), 0 scanné(s) sans texte et 0 doublon(s) écarté(s).
INFO:     Application startup complete.
```

Les calculs sont conservés dans `modeles/.cache_passages/` : les démarrages suivants prennent quelques secondes. Ensuite, on peut démarrer avec `--reload` pendant le développement (`uvicorn api.app:app --reload --port 8000`).

Vérifier dans un navigateur : http://127.0.0.1:8000/api/health doit afficher un JSON avec `"status": "ok"`.

### Étape 9 — Démarrer l'interface (terminal 2)

Ouvrir une **deuxième** fenêtre PowerShell :

```powershell
cd $HOME\Desktop\detecteur_de_plagiat
.\venv\Scripts\Activate.ps1
cd frontend
python manage.py runserver 127.0.0.1:8001
```

L'interface est disponible sur **http://127.0.0.1:8001/**. Attention : l'interface est sur le port **8001**, l'API sur le port **8000**.

### Étape 10 — Créer son compte

1. Ouvrir http://127.0.0.1:8001/inscription/ et créer un compte.
2. Donner à ce compte le rôle Administrateur (dans un troisième terminal, environnement activé) :

```powershell
cd frontend
python manage.py promote_user <nom_utilisateur>
```

3. Se connecter sur http://127.0.0.1:8001/. Le menu **Administration** permet ensuite de gérer les autres comptes et leurs droits.

---

## Tester l'application

### 1. Tests automatiques

Depuis la racine du dépôt, environnement activé (l'API n'a pas besoin de tourner) :

```powershell
python -m pytest tests -q
```

Résultat attendu : `5 passed`. Ces tests vérifient le découpage des documents, la sélection d'extraits et le rejet des citations inventées par le LLM.

### 2. Tests fonctionnels avec le jeu de démonstration

Base préparée avec l'option B de l'étape 6, API et interface démarrées, seuil de 10 %.

| N° | Menu | Fichier à déposer | Résultat attendu |
|---|---|---|---|
| 1 | Vérifier un TDR | `donnees\_archive_synthetique\TDR\TDR_002_…docx` | **Correspondance forte** avec `TDR_001` (même étude, reformulée) |
| 2 | Vérifier un TDR | un TDR inventé sur un tout autre sujet (ex. un TDR sur la sécurité routière) | **Aucune correspondance**, puis le bouton « Vérifier le rapport associé » |
| 3 | Nouvelle analyse › Plagiat | `donnees\_archive_synthetique\Rapport d'etude\Rapport_021_COPIE_LITTERALE_001.docx` | **SIMILAIRE** avec `Rapport_001`, « copie quasi littérale » |
| 4 | Nouvelle analyse › Plagiat | `…\Rapport_041_PARAPHRASE_001.docx` | **SIMILAIRE** avec `Rapport_001` |
| 5 | Nouvelle analyse › Plagiat | `…\Rapport_056_CAS_DIFFICILE_01.docx` | Cas limite : passages récurrents et proximité thématique, score intermédiaire |

Les tests 1 et 2 nécessitent l'accès au serveur LLM ; les tests 3 à 5 n'en ont pas besoin.

### 3. Tests avec les documents réels

Base préparée avec l'option A de l'étape 6.

- **Vérifier un TDR** avec un des TDR de la base, par exemple `donnees\documents\TDR_Etude_faisabilite_PNA_adressage.pdf` : résultat attendu, **correspondance forte**. Les TDR réels sont extraits des annexes des rapports : la référence retenue est le TDR lui-même ou le rapport dont il provient (`Etude de faisabilité PNA.pdf`).
- **Nouvelle analyse › Plagiat** avec un rapport de la base, par exemple `Rapport REC-REM VF.pdf` : le rapport est retrouvé à 100 % (il est dans la base), ce qui confirme que la chaîne fonctionne. Pour un vrai test, utiliser un nouveau rapport qui n'est pas dans `donnees\documents\`.

Sur chaque page de résultat, le volet **« Détail du temps d'analyse »** indique la durée de la recherche et du LLM.

---

## Fonctionnement

### Base documentaire

- **Base unique** : TDR, rapports d'étude et livrables d'études sont rangés ensemble dans `donnees/documents/` (PDF ou DOCX) et servent de référence aux deux contrôles.
- **PDF scannés** : un PDF sans texte est lu à partir du fichier `<nom du PDF>.ocr.txt` déposé à côté de lui. Sans ce fichier, il est ignoré (message `Pas de texte exploitable` au démarrage).
- **Doublons exacts** : deux fichiers au texte identique ne sont indexés qu'une fois.
- **Mise à jour** : à chaque démarrage de l'API, les fichiers nouveaux ou modifiés sont indexés et les références absentes du dossier sont désactivées dans PostgreSQL, sans être effacées. Un document soumis à l'analyse n'est jamais ajouté à la base.
- **Ancien corpus synthétique** : les documents générés pour les premiers tests sont conservés dans `donnees/_archive_synthetique/` (jeu de démonstration).

### Vérification des TDR (mode « Doublon »)

1. Le moteur classe tous les documents de la base : TF-IDF sur les documents (30 %) et similarité sémantique sur des segments de 450 caractères (70 %).
2. Le document le mieux classé est transmis au LLM ; pour un long rapport, seuls son début et ses passages les plus proches du TDR sont envoyés (environ 14 000 caractères).
3. Le LLM compare l'objet, les objectifs, les activités, la zone, la population cible, la période, la méthodologie et les livrables.
4. Une correspondance n'est retenue que si au moins deux phrases du document de référence sont citées et vérifiées mot pour mot. Sinon, l'analyse est déclarée insuffisante (HTTP 422). Si le LLM est indisponible : HTTP 503.

Résultats possibles : **correspondance forte**, **correspondance partielle** ou **aucune correspondance**. Pour les deux premiers, un **niveau de confiance sur 5** est calculé à partir de l'avis du modèle, des extraits vérifiés, de la proximité sémantique et de l'écart avec le deuxième document.

### Analyse des rapports (mode « Plagiat »)

Les rapports d'un même registre partagent des formulations types : une similarité brute les rapprocherait tous. Le moteur utilise une **similarité relative au corpus** (`src/similarity/relative_similarity.py`) : pour chaque passage du rapport, seule la proximité avec la référence **au-delà** de sa proximité habituelle avec le reste de la base est comptée. Les formulations communes ne pèsent plus ; un contenu propre à la référence est détecté même reformulé.

Seuil par défaut : **10 %**. La page de résultat présente un seul document similaire, les passages repris et une explication courte (copie quasi littérale ou paraphrase).

### Architecture

| Élément | Emplacement |
|---|---|
| Interface web (Django) | `frontend/`, application `frontend/detector/` |
| API (FastAPI) | `api/app.py` |
| Indexation de la base documentaire | `src/indexing/reference_index.py` |
| Vérification des TDR (RAG) | `src/tdr_rag/independent_engine.py` |
| Plagiat des rapports | `src/similarity/relative_similarity.py` |
| Modèle d'embeddings | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, téléchargé dans `modeles/` |
| Caches des segments (par document) | `modeles/.cache_passages/` |
| Base de données | PostgreSQL |

---

## Configuration

Tous les paramètres sont dans `frontend/.env` (modèle : `frontend/.env.example`).

Paramètres facultatifs du LLM (valeurs par défaut) :

```dotenv
TDR_LLM_DISABLE_THINKING=1          # 0 pour réactiver le raisonnement de Qwen (plus lent)
TDR_LLM_OUTPUT_TOKENS=4096          # taille maximale de la réponse
TDR_LLM_TIMEOUT_SECONDS=300
TDR_LLM_REFERENCE_MAX_CHARS=14000   # texte de référence envoyé au LLM
TDR_LLM_CANDIDATE_MAX_CHARS=20000   # texte du TDR envoyé au LLM
TDR_LLM_CACHE_SIZE=256              # verdicts gardés en mémoire
```

Paramètres de recherche :

```dotenv
SIMILARITY_LEXICAL_WEIGHT=0.30
SIMILARITY_SEMANTIC_WEIGHT=0.70
SIMILARITY_REFERENCE_TOP_K=10
SIMILARITY_PASSAGE_TOP_K=5
```

---

## Commandes utiles

Toutes depuis le dossier `frontend/`, environnement activé.

| Commande | Rôle |
|---|---|
| `python manage.py migrate` | Créer ou mettre à jour les tables |
| `python manage.py prepare_reference_index` | Indexer la base documentaire sans démarrer l'API (`--force` pour tout recalculer) |
| `python manage.py promote_user <nom>` | Donner le rôle Administrateur à un compte |
| `python manage.py purge_analyses 170 --user <nom>` | Simuler la suppression des 170 analyses les plus anciennes ; ajouter `--confirm` pour supprimer réellement |

**Ajouter un document à la base** : le copier dans `donnees/documents/`, puis redémarrer l'API. Seul ce document est calculé.

**Ajouter un PDF scanné** : produire son texte par OCR en français et l'enregistrer à côté du PDF sous `<nom du PDF>.ocr.txt`. Exemple avec [Tesseract](https://github.com/UB-Mannheim/tesseract/wiki) (langue française installée) et les outils [Poppler](https://github.com/oschwartz10612/poppler-windows) :

```powershell
pdftoppm -r 200 -gray -png "donnees\documents\Mon document.pdf" page
Get-ChildItem page-*.png | Sort-Object Name | ForEach-Object { tesseract $_.FullName - -l fra } | Out-File -Encoding utf8 "donnees\documents\Mon document.ocr.txt"
Remove-Item page-*.png
```

---

## Dépannage

**`Le service d'analyse a renvoyé une erreur HTTP 404`, avec une page Django dans la réponse**
Un serveur Django occupe le port 8000 à la place de l'API. `netstat -ano | findstr :8000` donne le numéro du processus ; l'arrêter avec `taskkill /PID <numéro> /F`, puis relancer uvicorn sur le port 8000. Django doit être sur le port 8001.

**`could not connect to server` / erreur de connexion PostgreSQL**
PostgreSQL n'est pas démarré (Docker Desktop fermé, ou service Windows arrêté), ou les paramètres `POSTGRES_*` de `frontend/.env` sont incorrects.

**Le démarrage de l'API est très long**
Normal au premier démarrage ou après l'ajout de nombreux documents. Avec `--reload`, ne modifier aucun fichier pendant ce temps, sinon l'API redémarre (les documents déjà calculés restent en cache).

**`Pas de texte exploitable (PDF scanné …)` au démarrage**
Le PDF n'a pas de texte : ajouter son fichier `.ocr.txt` (voir « Ajouter un PDF scanné »).

**`File is not a zip file` au démarrage**
Un fichier verrou de Word (`~$…`) traîne dans `donnees/documents/`. Fermer Word et relancer l'API.

**La vérification d'un TDR échoue (erreur 503) ou est lente**
Vérifier `TDR_LLM_BASE_URL`, `TDR_LLM_MODEL`, `TDR_LLM_API_KEY` et l'accès réseau au serveur. Si c'est lent, consulter « Détail du temps d'analyse » : un « raisonnement caché » élevé signifie que le serveur ignore la désactivation du raisonnement (à couper côté serveur). Un modèle de type MoE (« A3B ») est nettement plus rapide qu'un modèle dense.

**Pylance (VS Code) ne trouve pas `detector.models`**
Ouvrir la racine du dépôt, sélectionner l'interpréteur du `venv`, puis **Python: Restart Language Server**.

---

## Sécurité

- Ne jamais committer `frontend/.env`, les mots de passe, clés API ou jetons. Si un secret a été publié, le révoquer : le retirer dans un commit ne l'efface pas de l'historique Git.
- Les documents de `donnees/documents/` sont exclus de Git (certains sont marqués confidentiels) : ils se transmettent hors du dépôt.
- Utiliser une valeur sécurisée pour `DJANGO_SECRET_KEY` et `DJANGO_DEBUG=False` hors développement.
- Ne laisser que des valeurs fictives dans `.env.example`.

## Branche de développement

La branche de travail est `feature/ollama-optimization-admin-testv1`. Ne pas pousser sur `main` ni fusionner vers une autre branche sans validation explicite.
