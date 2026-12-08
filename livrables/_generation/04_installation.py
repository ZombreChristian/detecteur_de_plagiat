"""Guide d'installation et d'exploitation — TDRDOC-SCAN."""
from pathlib import Path

from docx_kit import (add_cover, add_toc, bullets, callout, h1, h2, h3, lead,
                      new_document, numbered, p, save, src, table)

OUT = Path(__file__).resolve().parents[1] / "04_Guide_installation_et_exploitation.docx"


def build():
    doc = new_document("Installation et exploitation", "TDRDOC-SCAN")

    add_cover(
        doc,
        program="Programme ELITE IT — Administration publique burkinabè",
        project="TDRDOC-SCAN — Registre national des études du PTBA",
        title="Guide d'installation et d'exploitation",
        subtitle="Déploiement local, configuration, supervision et dépannage",
        version="1.0",
        date="Novembre 2026",
        classification="Document technique interne — diffusion restreinte",
        meta=[
            ("Public", "Administrateurs système et développeurs chargés du déploiement"),
            ("Objet", "Installer, configurer et exploiter l'application"),
            ("Environnement de référence", "Windows 10/11, Python 3.11, PostgreSQL 16"),
            ("Branche", "feature/ollama-optimization-admin-testv1"),
            ("Auteur", "Équipe projet TDRDOC-SCAN"),
            ("Documents liés", "Conception technique, manuel utilisateur, plan de recette"),
        ],
    )

    add_toc(doc)

    # ------------------------------------------------------------------
    h1(doc, "1. Objet et architecture de déploiement", new_page=True)
    p(
        doc,
        "Ce guide décrit l'installation d'un environnement de démonstration ou de recette. "
        "L'application se compose de deux processus et de deux dépendances externes.",
    )
    table(
        doc,
        ["Élément", "Rôle", "Adresse ou emplacement"],
        [
            ["Django", "Interface web et persistance", "http://127.0.0.1:8001"],
            ["FastAPI", "Moteurs de détection et orchestration", "http://127.0.0.1:8000"],
            ["PostgreSQL", "Registre, analyses, utilisateurs", "127.0.0.1:5432"],
            ["Modèle d'embedding", "Calcul sémantique local", "modeles/ (466 Mo)"],
            ["Fournisseur LLM", "Arbitrage des TDR", "URL compatible OpenAI, distante"],
        ],
        widths=[24, 42, 34],
        caption="Tableau 1 — Composants du déploiement",
        font_size=9.5,
        first_col_bold=True,
    )
    p(
        doc,
        "Le déploiement décrit reste monolithique et synchrone : aucun orchestrateur, aucune file "
        "de messages, aucun stockage objet. Il convient à une démonstration, à une recette ou à "
        "un pilote à faible charge. Une mise en production institutionnelle exige les "
        "renforcements décrits au chapitre 10.",
    )

    # ------------------------------------------------------------------
    h1(doc, "2. Prérequis")
    table(
        doc,
        ["Prérequis", "Version ou valeur", "Remarque"],
        [
            ["Système", "Windows 10/11, Linux ou macOS", "Les commandes sont données pour "
             "PowerShell"],
            ["Python", "3.10 ou 3.11", "Environnement virtuel obligatoire"],
            ["PostgreSQL", "16", "Extension pgvector non utilisée à ce stade"],
            ["Mémoire", "4 Go disponibles recommandés", "Le modèle et PyTorch consomment "
             "plusieurs centaines de Mo"],
            ["Disque", "2 Go minimum", "Dépendances, modèle, corpus et fichiers déposés"],
            ["Réseau", "Accès HTTPS au fournisseur LLM", "Nécessaire pour le verdict TDR"],
            ["Ports", "8000 et 8001 libres", "Vérifier avant le démarrage"],
        ],
        widths=[20, 34, 46],
        caption="Tableau 2 — Prérequis",
        font_size=9,
        first_col_bold=True,
    )
    callout(
        doc,
        "Modèle volumineux",
        "Le dossier modeles/paraphrase-multilingual-MiniLM-L12-v2 pèse environ 466 Mo. Il peut "
        "être livré avec l'application pour un fonctionnement hors ligne. Sans copie locale, le "
        "premier démarrage tente un téléchargement depuis Hugging Face et échoue si le réseau est "
        "filtré.",
        kind="warn",
    )

    # ------------------------------------------------------------------
    h1(doc, "3. Installation pas à pas")
    h2(doc, "3.1 Récupérer le dépôt et créer l'environnement")
    p(doc, "Depuis PowerShell, à la racine du dépôt :", space_after=2)
    src(doc, "python -m venv venv\n.\\venv\\Scripts\\Activate.ps1\npip install -r requirements.txt")
    p(
        doc,
        "Si l'exécution de scripts est bloquée, ajustez la politique d'exécution pour la session "
        "courante uniquement, puis réactivez l'environnement. Ne modifiez pas la politique de "
        "manière permanente sans validation de la DSI.",
    )

    h2(doc, "3.2 Démarrer PostgreSQL")
    p(
        doc,
        "Le dépôt fournit un fichier docker-compose.yml qui crée une base PostgreSQL 16 avec un "
        "volume persistant. Si Docker n'est pas disponible, installez PostgreSQL et créez une "
        "base nommée detecteur_plagiat.",
    )
    src(doc, "docker compose up -d\ndocker compose ps")
    p(
        doc,
        "La base est exposée sur le port 5432 avec les identifiants de développement définis dans "
        "le fichier compose. Ces identifiants doivent être changés hors développement.",
    )

    h2(doc, "3.3 Configurer l'environnement")
    p(
        doc,
        "Copiez le modèle de configuration, puis adaptez les valeurs. Le fichier .env ne doit "
        "jamais être versionné.",
    )
    src(doc, "Copy-Item frontend/.env.example frontend/.env")
    table(
        doc,
        ["Variable", "Valeur à renseigner"],
        [
            ["DJANGO_SECRET_KEY", "Clé aléatoire longue, propre à l'installation"],
            ["DJANGO_DEBUG", "False hors développement"],
            ["DJANGO_ALLOWED_HOSTS", "Noms de domaine et adresses autorisés, séparés par des virgules"],
            ["POSTGRES_*", "Base, utilisateur, mot de passe, hôte et port"],
            ["FASTAPI_URL", "Adresse de l'API vue par Django, par défaut http://127.0.0.1:8000"],
            ["PUBLIC_APP_URL", "URL publique de l'interface Django, par exemple "
             "https://tdrdoc.example.gov.bf"],
            ["SIMILARITY_MODEL_DIR", "Chemin du modèle local"],
            ["SIMILARITY_*_WEIGHT", "0,30 et 0,70 ; la somme doit valoir 1"],
            ["TDR_LLM_BASE_URL", "URL du serveur compatible OpenAI, sans slash final"],
            ["TDR_LLM_MODEL", "Nom exact du modèle disponible sur le serveur"],
            ["TDR_LLM_API_KEY", "Clé si le serveur l'exige, sinon vide"],
            ["TDR_LLM_TIMEOUT_SECONDS", "300 par défaut"],
            ["EMAIL_*", "Paramètres SMTP pour la réinitialisation des mots de passe"],
        ],
        widths=[34, 66],
        caption="Tableau 3 — Variables à renseigner",
        font_size=9,
        first_col_bold=True,
    )
    callout(
        doc,
        "Erreur fréquente",
        "PUBLIC_APP_URL doit pointer vers l'interface Django (port 8001 en local), et non vers "
        "l'API. Une valeur erronée produit des liens de réinitialisation inutilisables dans les "
        "e-mails.",
        kind="warn",
    )

    h2(doc, "3.4 Initialiser la base et l'index")
    p(
        doc,
        "Depuis le dossier frontend, appliquez les migrations puis préparez l'index documentaire. "
        "La commande extrait le texte des 120 documents, calcule les embeddings manquants et "
        "écrit les références dans PostgreSQL.",
    )
    src(doc,
        "cd frontend\npython manage.py migrate\npython manage.py prepare_reference_index")
    p(
        doc,
        "Le message attendu indique le nombre de documents créés ou mis à jour, le nombre de "
        "documents déjà indexés et le total détecté. La première exécution peut durer plusieurs "
        "minutes. Les suivantes sont rapides, car l'empreinte des documents inchangés est "
        "reconnue.",
    )
    p(
        doc,
        "Pour forcer un recalcul complet, ajoutez --force. Cette option est à réserver aux "
        "changements de modèle d'embedding ou de stratégie de nettoyage : elle recalcule tous les "
        "vecteurs et consomme du temps processeur.",
    )

    h2(doc, "3.5 Créer le premier administrateur")
    p(
        doc,
        "Créez un compte par la page d'inscription, puis accordez-lui le rôle Administrateur avec "
        "la commande prévue. Cette commande active le compte et le marque comme membre du "
        "personnel.",
    )
    src(doc, "python manage.py promote_user nom_utilisateur")
    p(
        doc,
        "Vérifiez ensuite que la connexion donne accès à l'entrée Administration. En production, "
        "la page de récupération d'accès doit rester désactivée : ALLOW_ADMIN_BOOTSTRAP=False et "
        "DEBUG=False.",
    )

    # ------------------------------------------------------------------
    h1(doc, "4. Démarrage des services")
    p(
        doc,
        "Ouvrez deux terminaux, activez l'environnement virtuel dans chacun, puis lancez les "
        "services depuis la racine du dépôt.",
    )
    table(
        doc,
        ["Terminal", "Commande", "Adresse"],
        [
            ["API", "uvicorn api.app:app --reload --port 8000", "http://127.0.0.1:8000"],
            ["Interface", "cd frontend ; python manage.py runserver 127.0.0.1:8001",
             "http://127.0.0.1:8001"],
        ],
        widths=[16, 58, 26],
        caption="Tableau 4 — Commandes de démarrage",
        font_size=9,
    )
    p(
        doc,
        "Le démarrage de l'API charge le modèle d'embedding, applique les migrations et vérifie "
        "l'index. Ce chargement prend plusieurs dizaines de secondes. Tant que la ligne de "
        "journal n'annonce pas le modèle et le nombre de références, l'API n'est pas prête.",
    )
    p(doc, "Vérifiez ensuite la santé du service :", space_after=2)
    src(doc, "Invoke-RestMethod http://127.0.0.1:8000/api/health")
    p(
        doc,
        "La réponse doit indiquer le statut ok, le modèle utilisé, le chemin local, le nombre de "
        "références par mode et les caches chargés. Un compteur à zéro signale un index absent ou "
        "une base inaccessible.",
    )

    # ------------------------------------------------------------------
    h1(doc, "5. Vérification de bon fonctionnement")
    table(
        doc,
        ["Contrôle", "Résultat attendu"],
        [
            ["Page de connexion", "Affichage correct, formulaire utilisable"],
            ["Connexion administrateur", "Accès au tableau de bord et au menu Administration"],
            ["Indicateurs du tableau de bord", "120 études, 60 TDR, 60 rapports"],
            ["Santé de l'API", "status ok, référence_counts à 60 pour chaque mode"],
            ["Analyse d'un rapport", "Résultat affiché en moins de quelques minutes"],
            ["Analyse d'un TDR", "Verdict avec référence, points communs et différences"],
            ["Historique", "Analyse présente, filtres et pagination fonctionnels"],
            ["Téléchargement annoté", "Fichier produit, passages en rouge"],
            ["Export PDF et Excel", "Fichiers téléchargés et lisibles"],
            ["Réinitialisation du mot de passe", "E-mail reçu, lien valide"],
        ],
        widths=[38, 62],
        caption="Tableau 5 — Contrôles après installation",
        font_size=9,
        first_col_bold=True,
    )
    p(
        doc,
        "Ces contrôles doivent être exécutés et consignés dans le procès-verbal de recette. Une "
        "installation dont l'API répond mais dont le corpus est vide ne peut pas détecter de "
        "doublon.",
    )

    # ------------------------------------------------------------------
    h1(doc, "6. Exploitation courante")
    h2(doc, "6.1 Journaux")
    p(
        doc,
        "Les deux services écrivent sur la sortie standard. En l'absence de superviseur, redirigez "
        "les sorties vers des fichiers datés et surveillez au minimum les erreurs 500, les "
        "réponses 503 du moteur TDR et les erreurs de connexion à PostgreSQL.",
    )
    h2(doc, "6.2 Réindexation")
    p(
        doc,
        "Une réindexation est nécessaire lorsqu'un document de référence est ajouté ou modifié, "
        "ou lorsque le modèle d'embedding change. La commande prepare_reference_index traite les "
        "nouveautés sans recalculer l'existant. Après une réindexation, redémarrez l'API pour "
        "reconstruire le cache d'exécution.",
    )
    h2(doc, "6.3 Sauvegarde et restauration")
    p(
        doc,
        "Deux ensembles doivent être sauvegardés : la base PostgreSQL et le dossier "
        "frontend/media/documents, qui contient les fichiers déposés. Le corpus de référence et "
        "le modèle sont versionnés ou livrés séparément.",
    )
    src(doc,
        "pg_dump -U postgres -Fc detecteur_plagiat > sauvegarde_$(date +%Y%m%d).dump\n"
        "pg_restore -U postgres -d detecteur_plagiat sauvegarde.dump")
    p(
        doc,
        "Testez la restauration sur une base vide au moins une fois avant la mise en service. Une "
        "sauvegarde non testée ne constitue pas une garantie de reprise.",
    )
    h2(doc, "6.4 Mise à jour")
    numbered(doc, [
        "Sauvegarder la base et le dossier média.",
        "Arrêter les deux services.",
        "Récupérer la nouvelle version et installer les dépendances.",
        "Appliquer les migrations.",
        "Relancer l'indexation si le corpus ou le modèle a changé.",
        "Redémarrer l'API puis l'interface, et exécuter les contrôles du chapitre 5.",
    ])

    # ------------------------------------------------------------------
    h1(doc, "7. Dépannage")
    table(
        doc,
        ["Symptôme", "Cause probable", "Action"],
        [
            ["L'API ne démarre pas et signale une somme de poids différente de 1",
             "SIMILARITY_LEXICAL_WEIGHT et SEMANTIC_WEIGHT incohérents",
             "Corriger les deux valeurs dans .env"],
            ["/api/health renvoie 0 référence", "Migrations non appliquées ou index absent",
             "Exécuter migrate puis prepare_reference_index"],
            ["« Aucun document de référence indexé »", "Base vide ou embeddings manquants",
             "Vérifier la base, relancer l'indexation"],
            ["Modèle introuvable au démarrage", "Dossier modeles absent ou incomplet",
             "Restaurer la copie locale ou autoriser le téléchargement"],
            ["Réponse 503 TDR_RAG_UNAVAILABLE", "Serveur LLM injoignable, clé ou modèle erroné",
             "Vérifier l'URL, la clé, le nom du modèle et le réseau"],
            ["Erreur HTTP 524", "Délai du proxy dépassé pendant la génération",
             "Attendre deux minutes, relancer, envisager un traitement asynchrone"],
            ["Le lien de réinitialisation est invalide", "PUBLIC_APP_URL incorrect",
             "Renseigner l'URL publique de Django"],
            ["Échec SMTP à l'envoi du mot de passe", "Configuration e-mail incomplète",
             "Renseigner EMAIL_HOST, utilisateur, mot de passe et expéditeur"],
            ["Le tableau de bord propose « Récupérer mon accès »",
             "Aucun administrateur actif", "Exécuter promote_user"],
            ["Pylance ne trouve pas detector.models", "Racine du dépôt non ouverte dans VS Code",
             "Ouvrir la racine et vérifier python.analysis.extraPaths"],
        ],
        widths=[32, 34, 34],
        caption="Tableau 6 — Dépannage",
        font_size=8.5,
    )

    # ------------------------------------------------------------------
    h1(doc, "8. Sécurité d'exploitation")
    p(
        doc,
        "Le prototype n'est pas sécurisé pour une exposition directe sur Internet. Avant toute "
        "mise en service, appliquez les mesures suivantes.",
    )
    bullets(doc, [
        ("Désactiver le mode développement. ", "DJANGO_DEBUG=False et ALLOWED_HOSTS limité aux "
         "noms réellement utilisés."),
        ("Placer l'application derrière un reverse proxy TLS. ", "Nginx ou Apache assure le "
         "chiffrement en transit, la limitation de débit et les en-têtes de sécurité."),
        ("Protéger les secrets. ", "Fichier .env lisible par le seul compte de service, droits "
         "restreints, rotation des clés."),
        ("Restreindre la base. ", "Compte PostgreSQL dédié, mot de passe fort, écoute limitée à "
         "l'hôte applicatif."),
        ("Limiter les fichiers. ", "Taille maximale d'upload, contrôle du type réel, analyse "
         "antivirus du dossier média."),
        ("Sauvegarder et tester. ", "Sauvegardes chiffrées, externalisées, restauration testée."),
        ("Surveiller. ", "Alertes sur les erreurs 5xx, l'espace disque et la disponibilité du "
         "fournisseur LLM."),
        ("Documenter les habilitations. ", "Revue régulière des comptes et des rôles."),
    ])
    callout(
        doc,
        "Point de souveraineté",
        "Le verdict TDR transmet des extraits de documents au fournisseur LLM distant. Tant que "
        "ce service n'est pas hébergé sur l'infrastructure nationale, l'usage doit être limité à "
        "des documents non sensibles et autorisé explicitement par la structure.",
        kind="danger",
    )

    # ------------------------------------------------------------------
    h1(doc, "9. Checklist de mise en service")
    table(
        doc,
        ["N°", "Point de contrôle", "État"],
        [
            ["1", "Base PostgreSQL dédiée et compte applicatif créé", "☐"],
            ["2", "Migrations appliquées", "☐"],
            ["3", "Index des 120 documents vérifié", "☐"],
            ["4", "Modèle d'embedding présent localement", "☐"],
            ["5", "Fournisseur LLM testé avec un document de référence", "☐"],
            ["6", "Comptes et rôles créés, administrateur initial désigné", "☐"],
            ["7", "SMTP configuré et testé", "☐"],
            ["8", "Reverse proxy TLS et en-têtes de sécurité", "☐"],
            ["9", "Sauvegarde et restauration testées", "☐"],
            ["10", "Contrôles fonctionnels du chapitre 5 consignés", "☐"],
            ["11", "Utilisateurs formés et manuel remis", "☐"],
            ["12", "Limites et conditions d'usage communiquées", "☐"],
        ],
        widths=[8, 82, 10],
        caption="Tableau 7 — Checklist de mise en service",
        font_size=9,
        align_center=[0, 2],
    )

    # ------------------------------------------------------------------
    h1(doc, "Annexe A — Arborescence du projet")
    table(
        doc,
        ["Élément", "Contenu"],
        [
            ["api/", "API FastAPI et script de test de connexion au modèle"],
            ["src/", "Extraction, nettoyage, indexation, similarité, passages, RAG"],
            ["frontend/", "Projet Django : modèles, vues, gabarits, médias, migrations"],
            ["donnees/", "Corpus de 120 documents et fichiers CSV de préparation"],
            ["modeles/", "Modèle d'embedding local"],
            ["docs/", "Fiches d'implémentation existantes"],
            ["livrables/", "Dossier de restitution, conception, manuel, installation, avancement, "
             "recette"],
            ["docker-compose.yml", "Service PostgreSQL de développement"],
            ["requirements.txt", "Dépendances Python"],
        ],
        widths=[24, 76],
        caption="Tableau 8 — Arborescence",
        font_size=9,
        first_col_bold=True,
    )

    h1(doc, "Annexe B — Commandes utiles")
    table(
        doc,
        ["Besoin", "Commande"],
        [
            ["Appliquer les migrations", "python manage.py migrate"],
            ["Préparer l'index", "python manage.py prepare_reference_index"],
            ["Forcer la réindexation", "python manage.py prepare_reference_index --force"],
            ["Promouvoir un administrateur", "python manage.py promote_user <nom>"],
            ["Lancer l'API", "uvicorn api.app:app --reload --port 8000"],
            ["Lancer l'interface", "python manage.py runserver 127.0.0.1:8001"],
            ["Vérifier la santé", "Invoke-RestMethod http://127.0.0.1:8000/api/health"],
            ["Sauvegarder la base", "pg_dump -U postgres -Fc detecteur_plagiat > sauvegarde.dump"],
        ],
        widths=[36, 64],
        caption="Tableau 9 — Commandes utiles",
        font_size=9,
    )
    p(doc, "Fin du guide d'installation et d'exploitation.", italic=True, align="center", size=9)

    return save(doc, OUT)


if __name__ == "__main__":
    print(build())
