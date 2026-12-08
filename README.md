# TDRDOC-SCAN — Détecteur de plagiat et de doublon d'études

Outil interne de contrôle des études du PTBA :
- **Vérifier un TDR** avant de lancer une étude : recoupe-t-il une étude déjà réalisée ?
- **Contrôler un rapport** reçu : est-il copié ou reformulé à partir d'un document existant ?

> Branche de travail : `feature/chris_optimisation` (ne pas fusionner dans `main` sans validation).

---

## Ce qu'il faut avant de commencer

1. **Docker Desktop** : https://www.docker.com/products/docker-desktop/ (l'installer, puis le lancer).
2. **Git** : https://git-scm.com/download/win
3. **Le fichier `documents_TDRDOC-SCAN.zip`** : à demander à l'équipe projet (documents confidentiels, absents de GitHub).
4. **Une connexion Internet** (la première fois : environ 3 Go à télécharger).

Versions prises en charge : Windows 10 ou 11, Docker Desktop 4.x. L'image contient Python 3.12, PostgreSQL 16 et Tesseract 5 (OCR). Sans Docker : Python 3.12 et PostgreSQL 16 (voir le guide détaillé).

---

## Démarrer le projet (première fois)

Toutes les commandes se tapent dans **PowerShell**.

### 1. Récupérer le projet

```powershell
cd $HOME\Desktop
git clone -b feature/chris_optimisation https://github.com/ZombreChristian/detecteur_de_plagiat.git
cd detecteur_de_plagiat
```

Les commandes suivantes se lancent toutes depuis ce dossier `detecteur_de_plagiat`.

### 2. Ajouter les documents

Copier `documents_TDRDOC-SCAN.zip` dans le dossier `detecteur_de_plagiat`, puis :

```powershell
Expand-Archive documents_TDRDOC-SCAN.zip -DestinationPath donnees\ -Force
(Get-ChildItem donnees\documents\*.pdf).Count
```

Le résultat doit être **104**. Ne rien ajouter d'autre dans `donnees\documents\`.

### 3. Créer sa clé API pour le modèle Qwen

1. Ouvrir https://elite-it.taild986eb.ts.net/ et **s'inscrire** (puis se connecter).
2. Cliquer sur son nom (avatar) → **Paramètres** → **Compte** → **Clés API** → **Créer une nouvelle clé secrète**.
3. Copier la clé (elle commence par `sk-`). Elle est personnelle : ne pas la partager.

### 4. Configurer

```powershell
Copy-Item frontend\.env.example frontend\.env
notepad frontend\.env
```

Dans le Bloc-notes, compléter ces deux lignes, puis enregistrer (Ctrl+S) :

```dotenv
DJANGO_SECRET_KEY=une-longue-chaine-de-lettres-et-chiffres
TDR_LLM_API_KEY=sk-votre-cle
```

Ne rien changer d'autre.

### 5. Démarrer

Docker Desktop doit être ouvert.

```powershell
docker compose up -d --build
```

La première fois, la construction prend **10 à 15 minutes**.

### 6. Attendre que l'API soit prête

```powershell
docker compose logs -f api
```

La première fois (et après une mise à jour du moteur), l'API prépare les documents pendant **20 à 25 minutes**. Attendre la ligne :

```
INFO:     Application startup complete.
```

Puis appuyer sur **Ctrl+C** pour quitter l'affichage (l'application continue de tourner).

### 7. Créer son compte

1. Ouvrir **http://127.0.0.1:8001/inscription/** et créer un compte.
2. Le passer administrateur :

   ```powershell
   docker compose exec web python manage.py promote_user VOTRE_NOM_UTILISATEUR
   ```

3. Se connecter sur **http://127.0.0.1:8001/**

C'est prêt.

---

## Utilisation au quotidien

| Action | Commande |
|---|---|
| Démarrer (Docker Desktop ouvert) | `docker compose up -d`, puis ouvrir http://127.0.0.1:8001/ |
| Arrêter | `docker compose down` |
| Mettre à jour le projet | `git pull`, puis `docker compose up -d --build` |
| Voir ce qui se passe | `docker compose logs -f api` ou `docker compose logs -f web` |

Les démarrages suivants prennent moins d'une minute.

---

## Vérifier que tout fonctionne

```powershell
docker compose exec api python scripts/test_connexion_llm.py
docker compose exec api python -m pytest tests -q
```

Résultats attendus : `SUCCÈS : la connexion au LLM fonctionne.`, puis une ligne `… passed` sans `failed`.

Au démarrage, `docker compose logs api` affiche la configuration réellement chargée (`[tdr-rag] Configuration chargée : modèle=…`) et signale si le modèle Qwen configuré n'existe pas chez le fournisseur.

Pour mesurer la qualité des vérifications (précision, rappel, faux positifs) sur un jeu de TDR annoté : [docs/EVALUATION.md](docs/EVALUATION.md). Fonctionnement du moteur : [docs/MOTEUR_RAG.md](docs/MOTEUR_RAG.md).

---

## En cas de problème

| Problème | Solution |
|---|---|
| `docker` n'est pas reconnu, ou erreur « cannot connect to the Docker daemon » | Lancer Docker Desktop et attendre qu'il soit prêt |
| `port is already allocated` (8000 ou 8001) | Un autre programme utilise ce port : fermer les anciennes fenêtres `uvicorn` / `runserver`, puis relancer `docker compose up -d` |
| La page http://127.0.0.1:8001/ ne s'ouvre pas | Vérifier avec `docker compose ps` que les services `web` et `api` sont « running » ; sinon `docker compose logs web` |
| Les analyses échouent juste après le démarrage | L'API n'est pas encore prête : voir l'étape 6 |
| « Échec technique — aucune conclusion » | Qwen est injoignable ou a mal répondu : relancer ; si cela persiste, lancer le test de connexion ci-dessus. Ce n'est jamais une absence de correspondance |
| Le test de connexion au LLM échoue (erreur 401) | Clé API incorrecte : en créer une nouvelle (étape 3), la mettre dans `frontend\.env`, puis `docker compose up -d` |
| Le nombre de documents indexés n'est pas 104 (voir `docker compose logs api \| findstr "Base documentaire"`) | `donnees\documents\` contient des fichiers en trop ou en moins : comparer avec `donnees\LISTE_DOCUMENTS.md`, retirer le surplus, puis `docker compose restart api` |

Pour plus de détails (installation sans Docker, fonctionnement des analyses, configuration avancée, dépannage complet) : [docs/GUIDE_INSTALLATION_DETAILLE.md](docs/GUIDE_INSTALLATION_DETAILLE.md).
