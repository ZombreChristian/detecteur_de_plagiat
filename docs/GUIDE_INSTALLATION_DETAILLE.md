# TDRDOC-SCAN — Guide d'installation détaillé (sans Docker)

> **Installation recommandée : avec Docker**, en quelques commandes — voir le [README](../README.md).
> Ce guide décrit l'installation manuelle (Python, PostgreSQL et Tesseract installés sur Windows) et le fonctionnement détaillé de l'outil.

TDRDOC-SCAN est un outil interne de contrôle documentaire adossé au registre des études (PTBA). Il a deux fonctions :

1. **Avant de lancer une étude** : vérifier si un TDR (termes de référence) recoupe une étude déjà réalisée ou déjà commandée, pour éviter de payer deux fois la même étude.
2. **À la réception d'un livrable** : mesurer la similarité du rapport reçu avec les documents déjà enregistrés (seuil indicatif : 10 %).

L'application se compose d'une **interface web** (Django), d'une **API d'analyse** (FastAPI), d'une **base de données** (PostgreSQL), d'un **moteur de recherche lexicale et sémantique** (embeddings) et d'un **LLM Qwen** accessible via un serveur distant compatible avec l'API OpenAI.

> **Branche de développement suivie :** `feature/chris_optimisation`.
> Les modifications de cette branche ne doivent pas être fusionnées dans `main` sans autorisation explicite.

Ce guide s'adresse à une personne qui récupère le dépôt pour la première fois : il décrit **tout** ce qu'il faut faire, dans l'ordre, jusqu'aux tests.

---

## Sommaire

1. [Avant de commencer](#1-avant-de-commencer)
2. [Organisation des dossiers du projet](#2-organisation-des-dossiers-du-projet)
3. [Installation pas à pas](#3-installation-pas-à-pas)
4. [Utilisation au quotidien](#4-utilisation-au-quotidien)
5. [Tester l'application](#5-tester-lapplication)
6. [Gérer la base documentaire](#6-gérer-la-base-documentaire)
7. [Où sont stockées les données](#7-où-sont-stockées-les-données)
8. [Mettre à jour le projet](#8-mettre-à-jour-le-projet)
9. [Fonctionnement des analyses](#9-fonctionnement-des-analyses)
10. [Commandes utiles](#10-commandes-utiles)
11. [Dépannage](#11-dépannage)
12. [Sécurité](#12-sécurité)

---

## 1. Avant de commencer

Rassembler les éléments suivants **avant** de commencer l'installation :

| Élément | Détail | Où l'obtenir |
|---|---|---|
| Un PC sous Windows 10 ou 11 | 8 Go de mémoire vive conseillés, **6 Go d'espace disque libre** (environnement Python ≈ 4 Go, documents ≈ 350 Mo, modèle ≈ 500 Mo, caches ≈ 200 Mo) | — |
| Des droits d'installation | Pour installer Python, Git, PostgreSQL et Tesseract (OCR) | Service informatique si besoin |
| Une connexion Internet | Nécessaire à l'installation (bibliothèques Python) et au **premier démarrage** (téléchargement du modèle d'embeddings) | — |
| **Les documents** | Le fichier **`documents_TDRDOC-SCAN.zip`** (≈ 320 Mo) : 104 PDF + 10 fichiers `.ocr.txt`. À défaut, les 104 PDF seuls suffisent : l'application refait l'OCR des PDF scannés (étape 1.d). **Ils ne sont pas dans Git** car certains documents sont confidentiels. Liste complète : [`donnees/LISTE_DOCUMENTS.md`](../donnees/LISTE_DOCUMENTS.md) | L'équipe projet (clé USB, dossier partagé…) |
| **Un compte sur le serveur LLM** | Le serveur Qwen d'Elite IT (https://elite-it.taild986eb.ts.net). Chacun crée son compte et sa propre clé API : voir l'étape 5.b | Soi-même, en quelques minutes |

Sans le dossier des documents, on peut tout de même installer et tester l'application avec le **jeu de démonstration** fourni dans le dépôt (voir étape 6, option B).
Sans accès au LLM, le contrôle des rapports (plagiat) fonctionne, mais pas la vérification des TDR.

---

## 2. Organisation des dossiers du projet

Après l'installation complète, le dossier du projet ressemble à ceci. La colonne de droite indique d'où vient chaque élément :

```
detecteur_de_plagiat\                    ← racine du dépôt (créée par git clone)
│
├── api\
│   └── app.py                           ← API FastAPI (moteur d'analyse)            [Git]
├── frontend\                            ← interface web Django                      [Git]
│   ├── manage.py                        ← commandes Django (migrate, runserver…)    [Git]
│   ├── .env.example                     ← modèle de configuration                   [Git]
│   ├── .env                             ← VOTRE configuration (secrets)             [à créer, étape 5]
│   ├── frontend\settings.py             ← réglages Django                           [Git]
│   ├── detector\                        ← application : vues, modèles, commandes    [Git]
│   │   ├── migrations\                  ← structure de la base de données           [Git]
│   │   └── management\commands\         ← commandes promote_user, purge_analyses…  [Git]
│   ├── templates\  static\              ← pages HTML, styles, scripts               [Git]
│   └── media\documents\                 ← fichiers déposés dans l'interface         [créé automatiquement]
├── src\                                 ← moteurs d'analyse                          [Git]
│   ├── indexing\reference_index.py      ← indexation de la base documentaire
│   ├── extraction\ocr.py                ← OCR des PDF scannés (Tesseract)
│   ├── tdr_rag\independent_engine.py    ← vérification des TDR (LLM)
│   └── similarity\relative_similarity.py← détection de plagiat des rapports
├── donnees\
│   ├── documents\                       ← LA BASE DOCUMENTAIRE (104 PDF + 10 .ocr.txt) [à décompresser, étape 6]
│   ├── LISTE_DOCUMENTS.md               ← liste des fichiers attendus dans documents\  [Git]
│   └── _archive_synthetique\            ← ancien corpus généré = jeu de démonstration  [Git]
│       ├── TDR\                         ← 60 TDR fictifs (.docx)
│       └── Rapport d'etude\             ← 60 rapports fictifs (.docx)
├── modeles\
│   ├── paraphrase-multilingual-MiniLM-L12-v2\  ← modèle d'embeddings               [téléchargé au 1er démarrage]
│   └── .cache_passages\                 ← calculs mis en cache (1 fichier par document) [créé automatiquement]
├── scripts\test_connexion_llm.py       ← test de connexion au serveur LLM           [Git]
├── tests\                               ← tests automatiques                         [Git]
├── venv\                                ← environnement Python                       [à créer, étape 3]
├── docker-compose.yml                   ← PostgreSQL via Docker (option)             [Git]
├── requirements.txt                     ← bibliothèques Python à installer           [Git]
└── README.md                            ← ce guide                                   [Git]
```

Ne jamais déplacer ni renommer `api\`, `frontend\`, `src\`, `donnees\` ou `modeles\` : l'application les cherche à ces emplacements exacts, relativement à la racine du dépôt.

---

## 3. Installation pas à pas

Toutes les commandes sont à saisir dans **Windows PowerShell** (menu Démarrer → « PowerShell »). Chaque étape indique le résultat attendu ; ne passer à la suivante que s'il est obtenu.

Dans les exemples, le projet est installé sur le Bureau : `C:\Users\<votre nom>\Desktop\detecteur_de_plagiat`. Si vous l'installez ailleurs, adaptez les chemins.

### Étape 1 — Installer les logiciels nécessaires

**1.a — Python 3.12**
1. Télécharger Python 3.12 sur https://www.python.org/downloads/windows/ (« Windows installer (64-bit) »).
2. Lancer l'installateur et **cocher « Add python.exe to PATH »** en bas de la première fenêtre, puis « Install Now ».

**1.b — Git**
1. Télécharger Git sur https://git-scm.com/download/win.
2. Installer en gardant les options proposées par défaut.

**1.c — PostgreSQL 16** (choisir **une** des deux solutions)
- **Solution 1 : PostgreSQL installé sur Windows.** Télécharger l'installateur sur https://www.postgresql.org/download/windows/ (version 16). Pendant l'installation :
  - garder le port proposé : **5432** ;
  - choisir un **mot de passe** pour l'utilisateur `postgres` et **le noter** : il servira à l'étape 5 ;
  - à la fin, décocher « Stack Builder » (inutile).
- **Solution 2 : Docker Desktop.** Installer Docker Desktop depuis https://www.docker.com/products/docker-desktop/ et le lancer. La base sera créée à l'étape 4.

**1.d — Tesseract OCR (lecture des PDF scannés)**

Certains documents sont des PDF scannés : des images de pages, sans texte. Tesseract permet à l'application de lire leur texte (OCR). Il est **indispensable** si vous n'avez reçu que les PDF (sans les fichiers `.ocr.txt`), et pour analyser un TDR ou un rapport scanné déposé dans l'interface. Il est recommandé dans tous les cas.

1. Télécharger l'installateur Windows sur https://github.com/UB-Mannheim/tesseract/wiki (lien « tesseract-ocr-w64-setup-….exe »).
2. Pendant l'installation, à l'écran « Choose Components », déplier **Additional language data (download)** et cocher **French**. C'est indispensable : sans la langue française, l'OCR est refusé.
3. Garder le dossier proposé : `C:\Program Files\Tesseract-OCR`. L'application le trouve alors automatiquement (sinon, indiquer le chemin dans `TESSERACT_CMD`, étape 5).

**Vérification** : fermer puis rouvrir PowerShell, puis taper :

```powershell
python --version
git --version
```

```powershell
& "C:\Program Files\Tesseract-OCR\tesseract.exe" --list-langs
```

Résultat attendu : `Python 3.12.x`, `git version 2.x`, et une liste de langues contenant **`fra`**. Si `python` n'est pas reconnu, réinstaller Python en cochant bien « Add python.exe to PATH ». Si `fra` est absent, relancer l'installateur de Tesseract et cocher la langue French.

### Étape 2 — Télécharger le projet (dépôt Git)

```powershell
cd $HOME\Desktop
git clone -b feature/chris_optimisation https://github.com/ZombreChristian/detecteur_de_plagiat.git
cd detecteur_de_plagiat
```

Résultat attendu : un dossier `detecteur_de_plagiat` est créé sur le Bureau, et PowerShell est placé dedans. C'est la **racine du dépôt** : sauf indication contraire, toutes les commandes suivantes s'exécutent depuis ce dossier.

Vérifier la branche :

```powershell
git branch --show-current
```

Résultat attendu : `feature/chris_optimisation`.

### Étape 3 — Créer l'environnement Python et installer les bibliothèques

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

- La première commande crée le dossier `venv\` (environnement Python propre au projet).
- La deuxième l'**active** : `(venv)` apparaît au début de la ligne de commande.
- L'installation des bibliothèques prend **5 à 15 minutes** (PyTorch, Transformers, Django…).

Si PowerShell affiche « l'exécution de scripts est désactivée sur ce système », taper une seule fois :

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

puis relancer `.\venv\Scripts\Activate.ps1`.

**Important** : à chaque nouvelle fenêtre PowerShell, il faut se replacer dans le projet et réactiver l'environnement :

```powershell
cd $HOME\Desktop\detecteur_de_plagiat
.\venv\Scripts\Activate.ps1
```

### Étape 4 — Créer la base de données

**Si PostgreSQL est installé sur Windows (solution 1)** :

```powershell
& "C:\Program Files\PostgreSQL\16\bin\psql.exe" -U postgres -c "CREATE DATABASE detecteur_plagiat;"
```

Saisir le mot de passe choisi à l'étape 1.c (rien ne s'affiche pendant la frappe, c'est normal). Résultat attendu : `CREATE DATABASE`.

**Si vous utilisez Docker Desktop uniquement pour la base (solution 2)** — Docker Desktop doit être ouvert :

```powershell
docker compose up -d postgres
```

Résultat attendu : `Container detecteur_plagiat_postgres Started`. La base `detecteur_plagiat` est créée avec l'utilisateur `postgres` et le mot de passe `postgres`, accessible sur le **port 5433**. Dans `frontend\.env` (étape 5), mettre alors `POSTGRES_PASSWORD=postgres` et `POSTGRES_PORT=5433`.

### Étape 5 — Configurer l'application (`frontend\.env`)

Créer le fichier de configuration à partir du modèle, puis l'ouvrir :

```powershell
Copy-Item frontend\.env.example frontend\.env
notepad frontend\.env
```

Le fichier commence par **13 lignes obligatoires**. C'est exactement la configuration utilisée par l'équipe, secrets retirés : seules **3 valeurs** sont à compléter. Tout le reste du fichier (partie « FACULTATIF ») est en commentaire et peut être ignoré.

Après modification, la partie obligatoire doit ressembler à ceci :

```dotenv
# Django (interface web)
DJANGO_SECRET_KEY=une-longue-chaine-aleatoire        ← À COMPLÉTER
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost

# Base de données PostgreSQL (étape 4 du README)
POSTGRES_DB=detecteur_plagiat
POSTGRES_USER=postgres
POSTGRES_PASSWORD=mot-de-passe-postgresql             ← À COMPLÉTER
POSTGRES_HOST=127.0.0.1
POSTGRES_PORT=5432

# Adresse de l'API d'analyse (ne pas changer)
FASTAPI_URL=http://127.0.0.1:8000

# Modèle Qwen du serveur Elite IT (Open WebUI).
TDR_LLM_PROVIDER=openai_compatible
TDR_LLM_BASE_URL=https://elite-it.taild986eb.ts.net/api
TDR_LLM_MODEL=qwen3.8-27b
TDR_LLM_API_KEY=sk-votre-cle-personnelle             ← À COMPLÉTER (étape 5.b)
```

(Ne pas recopier les mentions « ← À COMPLÉTER » : elles indiquent seulement les lignes à modifier. Pas d'espace ni de guillemets autour des valeurs.)

| Variable | Valeur | Rôle |
|---|---|---|
| `DJANGO_SECRET_KEY` | **à compléter** : une chaîne aléatoire (lettres et chiffres, 30 caractères ou plus) | clé de sécurité de Django |
| `DJANGO_DEBUG` | `True` | mode développement (utilisation locale) |
| `DJANGO_ALLOWED_HOSTS` | `127.0.0.1,localhost` | adresses autorisées |
| `POSTGRES_DB` | `detecteur_plagiat` | nom de la base créée à l'étape 4 |
| `POSTGRES_USER` | `postgres` | utilisateur PostgreSQL |
| `POSTGRES_PASSWORD` | **à compléter** : le mot de passe choisi à l'étape 1.c (`postgres` avec Docker) | mot de passe PostgreSQL |
| `POSTGRES_HOST` / `POSTGRES_PORT` | `127.0.0.1` / `5432` | emplacement de PostgreSQL |
| `FASTAPI_URL` | `http://127.0.0.1:8000` | adresse de l'API (ne pas changer) |
| `TDR_LLM_PROVIDER` | `openai_compatible` | type de serveur LLM (ne pas changer) |
| `TDR_LLM_BASE_URL` | `https://elite-it.taild986eb.ts.net/api` | serveur Qwen d'Elite IT (ne pas changer) |
| `TDR_LLM_MODEL` | `qwen3.8-27b` | modèle utilisé (ne pas changer) |
| `TDR_LLM_API_KEY` | **à compléter** : votre clé personnelle, créée à l'étape 5.b (commence par `sk-`) | authentification au serveur LLM |

La clé API se crée à l'étape suivante (5.b) : on peut laisser `TDR_LLM_API_KEY` vide pour l'instant, enregistrer (Ctrl+S) et y revenir.

**Partie « FACULTATIF »** (en commentaire, avec un `#` au début de chaque ligne) : les valeurs indiquées sont celles utilisées par défaut. Pour en changer une, retirer le `#` et modifier la valeur. Les plus utiles :
- `EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend` : affiche les e-mails de réinitialisation de mot de passe dans la fenêtre de l'interface, au lieu de les envoyer (sans cette ligne, un serveur SMTP doit être configuré avec les variables `EMAIL_*`) ;
- `TESSERACT_CMD` : chemin de `tesseract.exe`, seulement si Tesseract n'est pas installé dans `C:\Program Files\Tesseract-OCR` ;
- `TDR_LLM_*`, `SIMILARITY_*`, `OCR_*` : réglages avancés du LLM, de la recherche et de l'OCR (voir [section 9](#9-fonctionnement-des-analyses)).

**Ce fichier contient des secrets : il est exclu de Git et ne doit jamais être envoyé, copié dans un e-mail ni publié.**

### Étape 5.b — Se connecter au modèle Qwen (serveur Elite IT) et créer sa clé API

La vérification des TDR utilise le modèle **Qwen** hébergé par Elite IT sur un serveur **Open WebUI**. Chaque personne utilise **son propre compte et sa propre clé API** : ne jamais partager sa clé.

**1. Créer son compte**
1. Ouvrir dans un navigateur : **https://elite-it.taild986eb.ts.net/**
2. Cliquer sur **« S'inscrire »** (ou « Sign up »), puis saisir son nom, son adresse e-mail et un mot de passe.
3. Se connecter. Si le message « compte en attente d'activation » s'affiche, l'administrateur du serveur doit d'abord valider le compte : le contacter, puis se reconnecter après validation.

**2. Vérifier que le modèle est disponible**
Dans la page de discussion, ouvrir la liste des modèles en haut de l'écran : **`qwen3.8-27b`** doit y figurer. On peut lui poser une question pour vérifier qu'il répond.

**3. Créer sa clé API**
1. Cliquer sur son **nom** ou son **avatar** (en bas à gauche, ou en haut à droite selon la version).
2. Ouvrir **Paramètres** (Settings), puis l'onglet **Compte** (Account).
3. Dans la partie **Clés API** (API Keys), cliquer sur **Afficher** puis sur **Créer une nouvelle clé secrète** (Create new secret key).
4. **Copier** la clé : elle commence par `sk-`.

Si la partie « Clés API » n'apparaît pas, la création de clés n'est pas activée pour votre compte : demander à l'administrateur du serveur de l'autoriser.

**4. Mettre la clé dans la configuration**
Ouvrir `frontend\.env` (`notepad frontend\.env`) et renseigner :

```dotenv
TDR_LLM_PROVIDER=openai_compatible
TDR_LLM_BASE_URL=https://elite-it.taild986eb.ts.net/api
TDR_LLM_MODEL=qwen3.8-27b
TDR_LLM_API_KEY=sk-...votre clé...
```

Attention : l'adresse se termine par **`/api`** (et non par `/` seul). Ne pas mettre d'espace ni de guillemets autour des valeurs.

**5. Tester la connexion**
Depuis la racine du dépôt, environnement activé :

```powershell
python scripts\test_connexion_llm.py
```

Résultat attendu :

```
Serveur : https://elite-it.taild986eb.ts.net/api
Modèle  : qwen3.8-27b
Clé     : sk-xx… (35 caractères)
Modèles disponibles : …, qwen3.8-27b, …
Réponse du modèle : 'Connexion réussie.' (… s)
SUCCÈS : la connexion au LLM fonctionne.
```

En cas d'échec, le script indique la cause :

| Message | Cause | Solution |
|---|---|---|
| `Error code: 401` | Clé API invalide ou mal copiée | Recréer une clé (point 3) et la recopier entièrement |
| `Error code: 403` | Compte en attente ou clés API non autorisées | Contacter l'administrateur du serveur |
| `Error code: 404` ou `Expecting value` | Adresse incorrecte | Vérifier que `TDR_LLM_BASE_URL` se termine par `/api` |
| `le modèle « … » n'existe pas sur ce serveur` | Nom de modèle incorrect | Recopier exactement un des noms affichés dans `TDR_LLM_MODEL` |
| `Connection error` / délai dépassé | Serveur inaccessible | Vérifier l'accès Internet ; ouvrir l'adresse du serveur dans un navigateur ; contacter l'administrateur si le site ne s'ouvre pas |

**Sécurité de la clé** : elle permet d'utiliser le serveur à votre nom. Elle ne doit figurer que dans `frontend\.env` (exclu de Git). Ne jamais la coller dans un e-mail, un message ou un fichier du projet. En cas de doute, la supprimer dans Open WebUI (Paramètres → Compte → Clés API) et en créer une nouvelle.

### Étape 6 — Mettre en place la base documentaire

La base documentaire est le dossier :

```
detecteur_de_plagiat\donnees\documents\
```

soit, avec l'installation sur le Bureau : `C:\Users\<votre nom>\Desktop\detecteur_de_plagiat\donnees\documents\`.

Tous les documents de référence (TDR, rapports d'étude et livrables) vont **ensemble, dans ce même dossier**. Il n'y a pas de sous-dossier « TDR » ou « Rapports » : l'application ne fait plus la distinction.

**Option A — avec les documents réels (utilisation normale)**

1. Récupérer auprès de l'équipe projet le fichier **`documents_TDRDOC-SCAN.zip`** et le copier à la racine du dépôt (dans `detecteur_de_plagiat\`).
2. Le décompresser dans `donnees\` :

   ```powershell
   Expand-Archive documents_TDRDOC-SCAN.zip -DestinationPath donnees\ -Force
   ```

   Le zip contient un dossier `documents\` : après décompression, les fichiers se trouvent directement dans `donnees\documents\` (et non dans `donnees\documents\documents\`). On peut aussi faire clic droit sur le zip → « Extraire tout… » → choisir le dossier `donnees`.

3. Vérifier le contenu :

   ```powershell
   (Get-ChildItem donnees\documents\*.pdf).Count        # attendu : 104
   (Get-ChildItem donnees\documents\*.ocr.txt).Count    # attendu : 10
   ```

   Si un nombre ne correspond pas, comparer avec [`donnees/LISTE_DOCUMENTS.md`](../donnees/LISTE_DOCUMENTS.md), qui liste chaque fichier attendu.

4. Le zip peut ensuite être supprimé (il est de toute façon exclu de Git).

**Si vous n'avez reçu que les PDF** (sans les 10 fichiers `.ocr.txt`) : copier les 104 PDF dans `donnees\documents\`. Au premier démarrage de l'API (étape 8), l'application repère les 10 PDF scannés, en fait l'OCR avec Tesseract (étape 1.d) et crée elle-même les fichiers `.ocr.txt` à côté des PDF. Compter environ **10 à 20 minutes de plus** au premier démarrage (≈ 450 pages scannées). Sans Tesseract, ces 10 documents sont ignorés et le message `OCR impossible` s'affiche.

Règles à respecter dans `donnees\documents\` :
- **Formats acceptés** : `.pdf` et `.docx`. Les autres fichiers sont ignorés.
- **Ne pas renommer les fichiers**, même ceux dont le nom contient des caractères étranges (`Ã©`…) : ce sont les noms d'origine.
- **Fichiers `.ocr.txt`** : chacun contient le texte d'un PDF scanné (un PDF qui n'est qu'une suite d'images). Il doit rester **dans le même dossier** que son PDF et porter **le même nom** suivi de `.ocr.txt`. Exemple : `SNPLL 2021-2025-Scanne_1.pdf` et `SNPLL 2021-2025-Scanne_1.ocr.txt`. S'il manque, l'application le crée automatiquement par OCR (si Tesseract est installé). Ne pas le modifier à la main.
- **Ne pas y déposer** les documents à contrôler : un TDR ou un rapport à vérifier se dépose dans l'interface, pas dans ce dossier.
- Fermer Word avant de démarrer l'API : un document ouvert crée un fichier temporaire `~$…`, qui est ignoré mais peut perturber la lecture.

**Option B — avec le jeu de démonstration (sans les documents réels)**

Le dépôt contient un corpus fictif dans `donnees\_archive_synthetique\`. Les commandes suivantes en copient une partie dans la base, en **mettant de côté** les documents qui serviront aux tests de la [section 5](#5-tester-lapplication) :

```powershell
New-Item -ItemType Directory -Force donnees\documents
Get-ChildItem donnees\_archive_synthetique\TDR\*.docx |
  Where-Object { $_.Name -notlike "TDR_002_*" } |
  Copy-Item -Destination donnees\documents\
Get-ChildItem "donnees\_archive_synthetique\Rapport d'etude\Rapport_0[01]*.docx", "donnees\_archive_synthetique\Rapport d'etude\Rapport_020_*.docx" |
  Copy-Item -Destination donnees\documents\
(Get-ChildItem donnees\documents\*.docx).Count       # attendu : 79
```

La base contient alors 59 TDR fictifs et les 20 rapports originaux (`Rapport_001` à `Rapport_020`).

Ne pas mélanger les deux options : pour passer de l'une à l'autre, vider d'abord `donnees\documents\`, puis redémarrer l'API (les anciennes références sont alors désactivées automatiquement).

### Étape 7 — Créer les tables de la base de données

```powershell
cd frontend
python manage.py migrate
cd ..
```

Résultat attendu : une série de lignes `Applying … OK`, puis le retour à l'invite. En cas d'erreur de connexion, vérifier l'étape 4 et les variables `POSTGRES_*` de l'étape 5.

### Étape 8 — Démarrer l'API d'analyse (fenêtre PowerShell n° 1)

Depuis la racine du dépôt, environnement activé :

```powershell
uvicorn api.app:app --port 8000
```

Au **premier démarrage**, l'API :
1. télécharge le modèle d'embeddings (≈ 500 Mo) dans `modeles\paraphrase-multilingual-MiniLM-L12-v2\` ;
2. lit tous les documents de `donnees\documents\` et les enregistre dans PostgreSQL ; pour un PDF scanné sans `.ocr.txt`, elle fait l'OCR (message `PDF scanné, OCR en cours (une seule fois)`) ;
3. découpe chaque document en segments et calcule leurs vecteurs, mis en cache dans `modeles\.cache_passages\`.

Avec les 104 documents réels, cela prend **20 à 25 minutes** (quelques minutes avec le jeu de démonstration). **Ne pas fermer la fenêtre** et attendre ces lignes :

```
[tdr-rag] Cache de recherche prêt : 104 document(s), … ms.
[similarity] Base documentaire : 104 document(s) indexé(s) (104 nouveau(x) ou modifié(s), 0 inchangé(s)), 0 scanné(s) sans texte et 0 doublon(s) écarté(s).
INFO:     Application startup complete.
```

(Avec le jeu de démonstration : `79 document(s)`.)

**Vérification** : ouvrir http://127.0.0.1:8000/api/health dans un navigateur. Résultat attendu : un texte JSON contenant `"status": "ok"`.

Les démarrages suivants ne prennent que quelques secondes, car les calculs sont réutilisés.

### Étape 9 — Démarrer l'interface web (fenêtre PowerShell n° 2)

Laisser la fenêtre n° 1 ouverte et ouvrir une **deuxième** fenêtre PowerShell :

```powershell
cd $HOME\Desktop\detecteur_de_plagiat
.\venv\Scripts\Activate.ps1
cd frontend
python manage.py runserver 127.0.0.1:8001
```

Résultat attendu : `Starting development server at http://127.0.0.1:8001/`.

> **Attention aux ports** : l'API utilise le port **8000**, l'interface le port **8001**. Lancer `runserver` sans préciser `127.0.0.1:8001` démarre l'interface sur le port 8000, à la place de l'API, et les analyses échouent (voir [Dépannage](#11-dépannage)).

### Étape 10 — Créer son compte et devenir administrateur

1. Ouvrir http://127.0.0.1:8001/inscription/ et créer un compte (nom d'utilisateur, e-mail, mot de passe).
2. Dans une **troisième** fenêtre PowerShell, donner le rôle Administrateur à ce compte :

   ```powershell
   cd $HOME\Desktop\detecteur_de_plagiat
   .\venv\Scripts\Activate.ps1
   cd frontend
   python manage.py promote_user <votre_nom_utilisateur>
   ```

   Résultat attendu : `Le compte « … » est maintenant Administrateur et actif.`
3. Se connecter sur http://127.0.0.1:8001/.

L'installation est terminée. Le menu **Administration** permet ensuite de créer d'autres comptes, de les activer ou désactiver et de leur attribuer les rôles « Utilisateur » ou « Administrateur ».

---

## 4. Utilisation au quotidien

**Démarrer** (toujours dans cet ordre) :
1. Vérifier que PostgreSQL tourne (service Windows démarré automatiquement, ou Docker Desktop ouvert).
2. Fenêtre n° 1 : `cd $HOME\Desktop\detecteur_de_plagiat`, `.\venv\Scripts\Activate.ps1`, `uvicorn api.app:app --port 8000`, puis attendre `Application startup complete`.
3. Fenêtre n° 2 : `cd $HOME\Desktop\detecteur_de_plagiat`, `.\venv\Scripts\Activate.ps1`, `cd frontend`, `python manage.py runserver 127.0.0.1:8001`.
4. Ouvrir http://127.0.0.1:8001/.

**Arrêter** : dans chaque fenêtre PowerShell, appuyer sur **Ctrl+C**.

**Adresses** :

| Adresse | Contenu |
|---|---|
| http://127.0.0.1:8001/ | Interface (tableau de bord) |
| http://127.0.0.1:8000/api/health | État de l'API |
| http://127.0.0.1:8000/docs | Documentation technique de l'API |

**Pages de l'interface** :

| Menu | Rôle |
|---|---|
| Tableau de bord | Nombre de documents dans la base, vérifications récentes |
| Vérifier un TDR | Étape 1 : contrôle d'un TDR. Si aucune étude existante ne correspond, un bouton « Vérifier le rapport associé » affiche l'étape 2 (contrôle du rapport) |
| Nouvelle analyse | Contrôle libre d'un TDR (« Doublon ») ou d'un rapport (« Plagiat », avec choix du seuil) |
| Historique | Toutes les analyses, avec export Excel et PDF |
| Administration | Comptes et droits (administrateurs uniquement) |

Formats acceptés pour les documents à contrôler : **.docx** et **.pdf**. Un PDF scanné est lu par OCR si Tesseract est installé (l'analyse prend alors quelques secondes de plus par page).

---

## 5. Tester l'application

### 5.1 Tests automatiques

Depuis la racine du dépôt, environnement activé (l'API et l'interface n'ont pas besoin de tourner) :

```powershell
python -m pytest tests -q
```

Résultat attendu : `5 passed`. Ces tests vérifient le découpage des documents, la sélection d'extraits et le rejet des citations inventées par le LLM.

### 5.2 Tests fonctionnels avec le jeu de démonstration

Prérequis : base préparée avec l'option B de l'étape 6, API et interface démarrées, compte connecté. Les fichiers à déposer se trouvent dans `donnees\_archive_synthetique\` (ils ont été volontairement laissés hors de la base).

| N° | Où | Fichier à déposer | Résultat attendu |
|---|---|---|---|
| 1 | Vérifier un TDR | `TDR\TDR_002_Diagnostic_des_cha_nes_de_valeur_du_ma_s_dans_les_commu.docx` | **Correspondance forte** avec `TDR_001` (même étude, reformulée) |
| 2 | Vérifier un TDR | un TDR rédigé sur un tout autre sujet (ex. sécurité routière) | **Aucune correspondance**, puis le bouton « Vérifier le rapport associé » |
| 3 | Nouvelle analyse › Plagiat, seuil 10 % | `Rapport d'etude\Rapport_021_COPIE_LITTERALE_001.docx` | **SIMILAIRE**, document similaire `Rapport_001`, « copie quasi littérale » |
| 4 | Nouvelle analyse › Plagiat, seuil 10 % | `Rapport d'etude\Rapport_041_PARAPHRASE_001.docx` | **SIMILAIRE**, document similaire `Rapport_001` |
| 5 | Nouvelle analyse › Plagiat, seuil 10 % | `Rapport d'etude\Rapport_056_CAS_DIFFICILE_01.docx` | Cas limite (passages récurrents et proximité thématique) : score intermédiaire |

Les tests 1 et 2 nécessitent l'accès au serveur LLM ; les tests 3 à 5 non.

### 5.3 Tests avec les documents réels

Prérequis : base préparée avec l'option A de l'étape 6.

| N° | Où | Fichier à déposer | Résultat attendu |
|---|---|---|---|
| 1 | Vérifier un TDR | `donnees\documents\TDR_Etude_faisabilite_PNA_adressage.pdf` | **Correspondance forte** avec ce TDR ou avec le rapport dont il provient, `Etude de faisabilité PNA.pdf` |
| 2 | Vérifier un TDR | `donnees\documents\TDR_Etude_PICP_secteur_postal.pdf` (PDF scanné) | **Correspondance forte** avec ce TDR ou avec `Etude PICP.pdf`. Ce test vérifie aussi l'OCR du document déposé : il nécessite Tesseract (étape 1.d) |
| 3 | Nouvelle analyse › Plagiat | `donnees\documents\Rapport REC-REM VF.pdf` | **SIMILAIRE** à 100 % avec lui-même (le rapport est dans la base) : confirme que la chaîne fonctionne |
| 4 | Nouvelle analyse › Plagiat | un nouveau rapport **absent** de la base | Vrai contrôle de plagiat |

Sur chaque page de résultat, le volet **« Détail du temps d'analyse »** indique la durée de la recherche et celle du LLM.

---

## 6. Gérer la base documentaire

Toutes les modifications se font dans `donnees\documents\`, **API arrêtée**, puis on redémarre l'API pour qu'elles soient prises en compte.

| Action | Procédure | Ce que fait l'API au redémarrage |
|---|---|---|
| **Ajouter un document** | Copier le PDF ou le DOCX dans `donnees\documents\` | Indexe uniquement ce document (quelques secondes à quelques minutes) |
| **Retirer un document** | Supprimer le fichier du dossier | Le désactive dans la base (il n'est plus utilisé, l'historique est conservé) |
| **Remplacer un document** | Remplacer le fichier (même nom) | Le réindexe |
| **Ajouter un PDF scanné** | Copier le PDF (Tesseract doit être installé) | Fait l'OCR, crée `<nom du PDF>.ocr.txt`, puis indexe le texte |

Messages au démarrage :
- `PDF scanné, OCR en cours (une seule fois) : …` : l'OCR du document est en cours ; il ne sera pas refait aux démarrages suivants.
- `OCR impossible pour … : …` : le PDF est scanné mais l'OCR n'a pas pu être lancé ; la raison est indiquée (Tesseract absent, langue française manquante…).
- `Pas de texte exploitable, document ignoré` : le document n'a pas de texte et aucun OCR n'a été possible.
- `Doublon exact de A, ignoré : B` : B a le même texte que A ; il n'est pas indexé (on peut le supprimer).

**Refaire l'OCR d'un document** (par exemple après avoir remplacé le PDF) : supprimer son fichier `<nom du PDF>.ocr.txt`, puis redémarrer l'API.

**Transmettre les documents à une autre personne** : depuis la racine du dépôt, créer le zip qui contient les PDF et les textes OCR (ce qui lui évite l'OCR) :

```powershell
Compress-Archive -Path donnees\documents -DestinationPath documents_TDRDOC-SCAN.zip -Force
```

**Repartir de zéro** (rarement utile) : arrêter l'API, supprimer le dossier `modeles\.cache_passages\`, puis lancer `python manage.py prepare_reference_index --force` depuis `frontend\` et redémarrer l'API (compter à nouveau 20 à 25 minutes).

---

## 7. Où sont stockées les données

| Donnée | Emplacement | Dans Git ? |
|---|---|---|
| Documents de référence | `donnees\documents\` | Non (transmis à part, zip `documents_TDRDOC-SCAN.zip`) |
| Textes OCR des PDF scannés | `donnees\documents\<nom du PDF>.ocr.txt` | Non (fournis dans le zip ou créés automatiquement) |
| Liste des documents attendus | `donnees\LISTE_DOCUMENTS.md` | Oui |
| Jeu de démonstration | `donnees\_archive_synthetique\` | Oui |
| Texte extrait des documents, comptes, analyses et résultats | Base PostgreSQL `detecteur_plagiat` | Non |
| Fichiers déposés dans l'interface | `frontend\media\documents\` | Non |
| Modèle d'embeddings | `modeles\paraphrase-multilingual-MiniLM-L12-v2\` | Non (téléchargé) |
| Calculs en cache (1 fichier par document) | `modeles\.cache_passages\` | Non |
| Configuration et secrets | `frontend\.env` | Non |

**Installer sans Internet** : copier depuis un poste déjà installé le dossier `modeles\paraphrase-multilingual-MiniLM-L12-v2\` (et éventuellement `modeles\.cache_passages\` pour éviter les 20 minutes de calcul), au même emplacement. L'installation des bibliothèques (étape 3) nécessite tout de même Internet.

---

## 8. Mettre à jour le projet

Quand une nouvelle version est publiée sur la branche :

```powershell
cd $HOME\Desktop\detecteur_de_plagiat
.\venv\Scripts\Activate.ps1
git pull
pip install -r requirements.txt
cd frontend
python manage.py migrate
cd ..
```

Puis redémarrer l'API et l'interface (section 4). Les fichiers `frontend\.env` et `donnees\documents\` ne sont jamais modifiés par `git pull`.

---

## 9. Fonctionnement des analyses

### Vérification des TDR (mode « Doublon »)

1. Le moteur classe tous les documents de la base : TF-IDF sur les documents (30 %) et similarité sémantique sur des segments de 450 caractères (70 %).
2. Le document le mieux classé est transmis au LLM ; pour un long rapport, seuls son début et ses passages les plus proches du TDR sont envoyés (≈ 14 000 caractères, réglable par `TDR_LLM_REFERENCE_MAX_CHARS`).
3. Le LLM compare l'objet, les objectifs, les activités, la zone, la population cible, la période, la méthodologie et les livrables.
4. Une correspondance n'est retenue que si au moins deux phrases du document de référence sont citées et vérifiées mot pour mot. Sinon, l'analyse est déclarée insuffisante (HTTP 422). Si le LLM est indisponible : HTTP 503.

Résultats possibles : **correspondance forte**, **correspondance partielle**, **aucune correspondance**. Pour les deux premiers, un **niveau de confiance sur 5** est calculé à partir de l'avis du modèle, des extraits vérifiés, de la proximité sémantique et de l'écart avec le deuxième document.

Le raisonnement (« thinking ») de Qwen est désactivé par défaut (`TDR_LLM_DISABLE_THINKING=1`) pour accélérer l'analyse, et un verdict déjà obtenu pour le même TDR est réutilisé.

### Analyse des rapports (mode « Plagiat »)

Les rapports d'un même registre partagent des formulations types : une similarité brute les rapprocherait tous. Le moteur utilise une **similarité relative au corpus** : pour chaque passage du rapport, seule la proximité avec la référence **au-delà** de sa proximité habituelle avec le reste de la base est comptée. Les formulations communes ne pèsent plus ; un contenu propre à la référence est détecté même reformulé. Score hybride : 30 % lexical + 70 % sémantique.

Seuil par défaut : **10 %**. La page de résultat présente un seul document similaire, les passages repris et une explication courte (copie quasi littérale ou paraphrase).

---

## 10. Commandes utiles

Depuis le dossier `frontend\`, environnement activé :

| Commande | Rôle |
|---|---|
| `python manage.py migrate` | Créer ou mettre à jour les tables |
| `python manage.py promote_user <nom>` | Donner le rôle Administrateur à un compte |
| `python manage.py prepare_reference_index` | Indexer la base documentaire sans démarrer l'API (`--force` pour tout recalculer) |
| `python manage.py purge_analyses 170 --user <nom>` | Simuler la suppression des 170 analyses les plus anciennes de ce compte |
| `python manage.py purge_analyses 170 --user <nom> --confirm` | Les supprimer réellement (définitif) |

Depuis la racine du dépôt :

| Commande | Rôle |
|---|---|
| `uvicorn api.app:app --port 8000` | Démarrer l'API |
| `uvicorn api.app:app --reload --port 8000` | Démarrer l'API en mode développement (redémarre à chaque modification de code) |
| `python scripts\test_connexion_llm.py` | Tester la connexion au serveur LLM (clé, adresse, modèle) |
| `python -m pytest tests -q` | Lancer les tests automatiques |
| `docker compose up -d` / `docker compose down` | Démarrer / arrêter PostgreSQL (solution Docker) |

---

## 11. Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| `python` n'est pas reconnu | Python absent du PATH | Réinstaller Python en cochant « Add python.exe to PATH », rouvrir PowerShell |
| « L'exécution de scripts est désactivée » | Politique PowerShell | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `could not connect to server` / `password authentication failed` | PostgreSQL arrêté ou mauvais paramètres | Démarrer PostgreSQL (ou Docker Desktop) ; vérifier `POSTGRES_*` dans `frontend\.env` |
| `database "detecteur_plagiat" does not exist` | Base non créée | Refaire l'étape 4 |
| `Le service d'analyse a renvoyé une erreur HTTP 404` avec une page Django | L'interface tourne sur le port 8000 à la place de l'API | `netstat -ano \| findstr :8000` pour trouver le processus, `taskkill /PID <numéro> /F`, puis relancer l'API sur 8000 et l'interface sur 8001 |
| Erreur de connexion à `127.0.0.1:8000` lors d'une analyse | L'API n'est pas démarrée ou pas encore prête | Démarrer l'API et attendre `Application startup complete` |
| Démarrage de l'API très long | Premier démarrage ou nombreux documents ajoutés | Normal (20 à 25 min pour 104 documents) ; ne pas fermer la fenêtre |
| L'API redémarre seule pendant le calcul | Lancée avec `--reload` et un fichier a été modifié | Lancer sans `--reload` pour un premier démarrage ; les documents déjà calculés restent en cache |
| `OCR impossible … Tesseract n'est pas installé` | Tesseract absent ou installé ailleurs | Installer Tesseract (étape 1.d) ou renseigner `TESSERACT_CMD` dans `frontend\.env` |
| `OCR impossible … la langue « fra » n'est pas installée` | Tesseract installé sans le français | Relancer l'installateur de Tesseract et cocher **French** |
| `OCR impossible … bibliothèques OCR absentes` | Bibliothèques Python manquantes | `pip install -r requirements.txt` |
| `Pas de texte exploitable, document ignoré` | Document sans texte et OCR impossible | Voir les lignes ci-dessus |
| `File is not a zip file` | Fichier temporaire Word `~$…` dans `donnees\documents\` | Fermer Word, supprimer le fichier `~$…`, relancer |
| Nombre de documents indexés inférieur à 104 | Fichiers manquants, ou PDF scannés non lus (OCR impossible) | Comparer `donnees\documents\` avec `donnees\LISTE_DOCUMENTS.md` ; vérifier les messages `OCR impossible` |
| Fichiers dans `donnees\documents\documents\` | Zip décompressé dans le mauvais dossier | Déplacer les fichiers d'un niveau vers le haut, dans `donnees\documents\` |
| Vérification de TDR en erreur 503 | Serveur LLM inaccessible ou mauvaise configuration | Lancer `python scripts\test_connexion_llm.py` : il indique la cause (clé, adresse, modèle). Voir l'étape 5.b |
| Vérification de TDR lente | Génération du LLM | Consulter « Détail du temps d'analyse » ; un « raisonnement caché » élevé signifie que le serveur ignore la désactivation du raisonnement. Un modèle MoE (« A3B ») est plus rapide qu'un modèle dense |
| Téléchargement du modèle refusé | Accès à Hugging Face bloqué | Renseigner `HF_TOKEN`, ou copier le dossier du modèle depuis un autre poste (section 7) |
| L'e-mail de réinitialisation n'arrive pas | Pas de serveur SMTP configuré | En local, utiliser `EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend` : le lien s'affiche dans la fenêtre de l'interface |
| Pylance (VS Code) ne trouve pas `detector.models` | Mauvais interpréteur | Ouvrir la racine du dépôt, choisir l'interpréteur du `venv`, puis « Python: Restart Language Server » |

---

## 12. Sécurité

- Ne jamais committer ni partager `frontend\.env` (mots de passe, clés API). Si un secret a été publié, le révoquer : le retirer dans un commit ne l'efface pas de l'historique Git.
- Les documents de `donnees\documents\` sont exclus de Git (certains sont marqués confidentiels) : les transmettre uniquement par un canal interne.
- Hors utilisation locale : `DJANGO_DEBUG=False`, une `DJANGO_SECRET_KEY` longue et secrète, et des `DJANGO_ALLOWED_HOSTS` adaptés.
- Ne laisser que des valeurs fictives dans `.env.example`.

## Branche de développement

La branche de travail est `feature/chris_optimisation`. Ne pas pousser sur `main` ni fusionner vers une autre branche sans validation explicite.
