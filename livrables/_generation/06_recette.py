"""Plan de recette — TDRDOC-SCAN."""
from pathlib import Path

from docx_kit import (add_cover, add_toc, bullets, callout, h1, h2, h3, lead,
                      new_document, numbered, p, save, table)

OUT = Path(__file__).resolve().parents[1] / "06_Plan_de_recette.docx"


def build():
    doc = new_document("Plan de recette", "TDRDOC-SCAN")

    add_cover(
        doc,
        program="Programme ELITE IT — Administration publique burkinabè",
        project="TDRDOC-SCAN — Registre national des études du PTBA",
        title="Plan de recette et de validation",
        subtitle="Stratégie, jeu de données, cas de tests et critères d'acceptation",
        version="1.0",
        date="Novembre 2026",
        classification="Document de recette — diffusion restreinte",
        meta=[
            ("Objet", "Organiser la validation fonctionnelle et technique"),
            ("Périmètre", "TDR, rapports, historique, exports, administration, API"),
            ("Référence", "Branche feature/ollama-optimization-admin-testv1, commit 01d8908"),
            ("Statut", "Plan rédigé ; campagne non exécutée"),
            ("Auteur", "Équipe projet TDRDOC-SCAN"),
            ("Documents liés", "Dossier de restitution, conception, manuel, installation"),
        ],
    )

    add_toc(doc)

    # ------------------------------------------------------------------
    h1(doc, "1. Objet et statut du document", new_page=True)
    p(
        doc,
        "Ce plan définit la manière de vérifier que TDRDOC-SCAN satisfait les exigences du cahier "
        "des charges. Il précise le jeu de données, les cas de tests, les critères d'acceptation "
        "et la procédure de prononcé de la réception.",
    )
    callout(
        doc,
        "Document de planification",
        "Aucune campagne de recette n'a été exécutée à la date de rédaction. Les cas ci-dessous "
        "sont donc à réaliser. Les constats de réalisation cités dans les autres livrables "
        "proviennent d'une revue de code, non de l'exécution de ces tests.",
        kind="warn",
    )
    p(
        doc,
        "Une recette réussie ne signifie pas que le système est parfait, mais que les risques "
        "résiduels sont connus, acceptés et documentés. La priorité est donnée à la détection des "
        "faux positifs, car une alerte infondée répétée compromet durablement la confiance des "
        "agents.",
    )

    # ------------------------------------------------------------------
    h1(doc, "2. Organisation et responsabilités")
    table(
        doc,
        ["Rôle", "Responsabilité"],
        [
            ["Maître d'ouvrage", "Valide les critères, prononce la réception, accepte les réserves"],
            ["Équipe projet", "Prépare l'environnement, corrige les anomalies, fournit les preuves"],
            ["Utilisateurs pilotes", "Exécutent les parcours métier et apprécient la lisibilité"],
            ["Administrateur technique", "Vérifie l'installation, la sécurité et les sauvegardes"],
            ["Observateur qualité", "Consigne les résultats et tient le registre des anomalies"],
        ],
        widths=[26, 74],
        caption="Tableau 1 — Rôles de recette",
        font_size=9.5,
        first_col_bold=True,
    )

    # ------------------------------------------------------------------
    h1(doc, "3. Stratégie de recette")
    h2(doc, "3.1 Niveaux de test")
    table(
        doc,
        ["Niveau", "Objet", "Responsable", "Livrable"],
        [
            ["Unitaire", "Fonctions de nettoyage, découpage, calcul de scores", "Équipe projet",
             "Rapport de tests"],
            ["Intégration", "API, base, index, appels Django à FastAPI", "Équipe projet",
             "Journal d'exécution"],
            ["Fonctionnel", "Parcours TDR, rapport, historique, exports, administration",
             "Utilisateurs pilotes", "Grille de recette signée"],
            ["Sécurité", "Authentification, permissions, isolation, chemins", "Administrateur",
             "Rapport de contrôle"],
            ["Performance", "Temps de réponse et stabilité sous charge", "Équipe projet",
             "Mesures horodatées"],
            ["Acceptation", "Conformité aux critères métier", "Maître d'ouvrage", "Procès-verbal"],
        ],
        widths=[16, 40, 22, 22],
        caption="Tableau 2 — Niveaux de test",
        font_size=8.5,
    )

    h2(doc, "3.2 Environnement de recette")
    p(
        doc,
        "La recette doit se dérouler sur un environnement dédié, avec une base PostgreSQL "
        "distincte de la production, un corpus de référence complet et un accès au fournisseur "
        "LLM. Les résultats doivent être horodatés et conservés avec la version du code testée.",
    )
    bullets(doc, [
        ("Version figée. ", "Commit, branche et empreinte des dépendances consignés."),
        ("Base dédiée. ", "Aucune donnée de production, aucun accès partagé avec le développement."),
        ("Corpus complet. ", "120 documents de référence indexés avant le premier cas."),
        ("Comptes de test. ", "Un administrateur, deux utilisateurs, un compte désactivé."),
        ("Jeux de fichiers. ", "TDR et rapports étiquetés, scans dégradés, formats invalides."),
        ("Traçabilité. ", "Chaque exécution produit une capture, un identifiant d'analyse et un "
         "horodatage."),
    ])

    h2(doc, "3.3 Outils")
    p(
        doc,
        "Les tests peuvent être exécutés manuellement pour les parcours, avec un tableur de suivi. "
        "Les tests d'API gagnent à être automatisés avec pytest et le client de test FastAPI. Les "
        "mesures de qualité nécessitent un script d'évaluation comparant les décisions du système "
        "aux étiquettes du corpus.",
    )

    # ------------------------------------------------------------------
    h1(doc, "4. Jeu de données de recette")
    p(
        doc,
        "Le corpus actuel comprend 120 documents DOCX : 60 TDR et 60 rapports. Il est décrit comme "
        "fictif et destiné aux tests. Les documents couvrent plusieurs secteurs, zones, années et "
        "structures, ainsi que des cas de copie, de paraphrase et de fausses ressemblances.",
    )
    table(
        doc,
        ["Catégorie", "Contenu attendu", "Usage en recette"],
        [
            ["Originaux", "Études sans équivalent dans le corpus", "Vérifier l'absence de fausse alerte"],
            ["Doublons proches", "Même objet, reformulé", "Vérifier la détection de similarité forte"],
            ["Quasi-doublons", "Objectifs proches, zone ou méthode différente",
             "Vérifier la correspondance partielle"],
            ["Copies littérales", "Passages repris mot pour mot", "Vérifier les passages signalés"],
            ["Paraphrases", "Contenu repris avec d'autres mots", "Vérifier la détection sémantique"],
            ["Faux positifs structurels", "Cadre légal, méthodologie standard", "Vérifier l'absence "
             "de signalement abusif"],
            ["Documents dégradés", "Scans, tableaux complexes, en-têtes", "Vérifier la robustesse "
             "et le statut non vérifiable"],
        ],
        widths=[24, 40, 36],
        caption="Tableau 3 — Catégories du jeu de données",
        font_size=8.5,
    )
    p(
        doc,
        "Le fichier dataset_metadata.csv doit servir de vérité terrain : chaque document doit "
        "porter son type, sa source éventuelle et la relation attendue. Sans étiquettes "
        "exploitables, la recette se limite à des vérifications de bon fonctionnement, sans "
        "mesure de qualité.",
    )
    callout(
        doc,
        "Limite du jeu actuel",
        "Le corpus est fictif et de taille réduite. Il permet de valider la mécanique, pas de "
        "généraliser les performances. Une recette probante exige un échantillon réel d'études "
        "administratives, anonymisées et étiquetées par des experts métier.",
        kind="warn",
    )

    # ------------------------------------------------------------------
    h1(doc, "5. Critères d'acceptation")
    p(
        doc,
        "Les cibles ci-dessous sont proposées pour la recette. Elles doivent être validées par le "
        "maître d'ouvrage avant exécution, car elles engagent la définition du succès.",
    )
    table(
        doc,
        ["Critère", "Cible proposée", "Mesure"],
        [
            ["Couverture des exigences essentielles", "100 % des EF-01 à EF-07 opérationnelles",
             "Grille de conformité"],
            ["Précision des alertes de plagiat", "≥ 0,85", "Vrais positifs / alertes émises"],
            ["Rappel des cas de plagiat connus", "≥ 0,80", "Cas détectés / cas réels"],
            ["Taux de faux positifs", "≤ 0,10", "Alertes infondées / documents sains"],
            ["Précision de la détection de doublon", "≥ 0,85", "Vérité terrain du corpus"],
            ["Temps de réponse d'un rapport", "≤ 2 minutes pour 100 pages", "Mesure sur 5 essais"],
            ["Temps de réponse d'un TDR", "≤ 90 secondes hors latence du modèle",
             "Mesure sur 5 essais"],
            ["Disponibilité de l'API", "≥ 99 % sur la période de recette", "Journal de supervision"],
            ["Isolation des données", "Aucun accès croisé entre comptes", "Tests d'intrusion simples"],
            ["Traçabilité", "Toute analyse retrouvée dans l'historique", "Contrôle exhaustif"],
        ],
        widths=[34, 40, 26],
        caption="Tableau 4 — Critères d'acceptation",
        font_size=8.5,
    )
    p(
        doc,
        "L'absence de métriques disponibles aujourd'hui interdit de préremplir la colonne des "
        "résultats. Elle interdit également de déclarer la recette réussie sur la seule base d'une "
        "démonstration.",
    )

    # ------------------------------------------------------------------
    h1(doc, "6. Cas de tests fonctionnels")
    tests = [
        ("FT-01", "Connexion valide", "Compte actif", "Saisir identifiants corrects",
         "Accès au tableau de bord"),
        ("FT-02", "Connexion invalide", "Compte actif", "Saisir un mauvais mot de passe",
         "Refus et message, pas d'accès"),
        ("FT-03", "Compte désactivé", "Compte inactif", "Tenter la connexion",
         "Refus explicite"),
        ("FT-04", "Création de compte", "—", "Remplir le formulaire d'inscription",
         "Compte créé, connexion possible"),
        ("FT-05", "Réinitialisation du mot de passe", "SMTP configuré",
         "Demander puis suivre le lien", "Mot de passe changé, ancien invalide"),
        ("FT-06", "Vérification d'un TDR original", "Corpus indexé",
         "Déposer un TDR sans équivalent", "Verdict « aucune correspondance »"),
        ("FT-07", "Vérification d'un TDR doublon", "Corpus indexé",
         "Déposer un TDR reformulé", "Verdict « forte correspondance » et référence"),
        ("FT-08", "TDR partiellement proche", "Corpus indexé",
         "Déposer un TDR sur une autre zone", "Verdict « correspondance partielle »"),
        ("FT-09", "Dépôt d'un PDF texte", "PDF natif", "Déposer le fichier",
         "Texte extrait et analyse produite"),
        ("FT-10", "Dépôt d'un PDF scanné", "PDF image", "Déposer le fichier",
         "Doit être signalé non vérifiable — actuellement non garanti"),
        ("FT-11", "Format invalide", "—", "Déposer un .txt", "Refus avec message"),
        ("FT-12", "Fichier vide", "—", "Déposer un fichier vide", "Refus avec message"),
        ("FT-13", "Analyse d'un rapport similaire", "Corpus indexé",
         "Déposer un rapport avec reprise", "Décision SIMILAIRE ou À EXAMINER, passages listés"),
        ("FT-14", "Analyse d'un rapport original", "Corpus indexé",
         "Déposer un rapport sans reprise", "Décision DIFFERENT, aucun passage"),
        ("FT-15", "Seuil bas", "—", "Régler 20 % et analyser un rapport proche",
         "Décision plus sensible, à documenter"),
        ("FT-16", "Seuil haut", "—", "Régler 90 % et analyser le même rapport",
         "Décision plus sélective"),
        ("FT-17", "Seuil invalide", "—", "Saisir 0 ou 150", "Refus avec message"),
        ("FT-18", "Historique", "Analyses existantes", "Ouvrir l'historique",
         "Liste paginée par dix, analyses personnelles seulement"),
        ("FT-19", "Filtres", "Analyses de décisions variées",
         "Filtrer par décision et par mode", "Résultats cohérents"),
        ("FT-20", "Détail d'une analyse", "Analyse existante", "Cliquer sur une ligne",
         "Scores, sources et passages affichés"),
        ("FT-21", "Téléchargement annoté", "Analyse avec passages", "Télécharger le document",
         "Passages en rouge, fichier lisible"),
        ("FT-22", "Export PDF", "Analyse existante", "Cliquer sur export PDF",
         "PDF téléchargé et complet"),
        ("FT-23", "Export Excel", "Analyse existante", "Cliquer sur export Excel",
         "Classeur téléchargé et lisible"),
        ("FT-24", "Suppression d'une analyse", "Analyse existante", "Confirmer la suppression",
         "Analyse et fichier supprimés"),
        ("FT-25", "Création d'un utilisateur", "Compte administrateur",
         "Créer un compte avec rôle", "Compte opérationnel avec les bons droits"),
        ("FT-26", "Attribution d'un rôle", "Deux rôles", "Changer le rôle d'un utilisateur",
         "Droits effectifs immédiatement"),
        ("FT-27", "Auto-désactivation interdite", "Compte administrateur",
         "Tenter de se désactiver", "Action refusée"),
        ("FT-28", "Association d'un rapport à un TDR", "TDR validé", "Téléverser un rapport",
         "Analyse liée au TDR dans le détail"),
    ]
    table(
        doc,
        ["ID", "Objet", "Précondition", "Étapes", "Résultat attendu", "Statut"],
        [[t[0], t[1], t[2], t[3], t[4], "À exécuter"] for t in tests],
        widths=[7, 24, 18, 26, 18, 7],
        caption="Tableau 5 — Cas de tests fonctionnels",
        font_size=7.5,
        align_center=[0, 5],
    )
    p(
        doc,
        "Le cas FT-10 est volontairement conservateur : l'absence d'OCR ne permet pas de garantir "
        "le statut « non vérifiable ». Il doit être marqué en réserve tant que cette fonction "
        "n'est pas implémentée.",
    )

    # ------------------------------------------------------------------
    h1(doc, "7. Cas de tests d'API")
    table(
        doc,
        ["ID", "Requête", "Résultat attendu"],
        [
            ["AP-01", "GET /", "Service tdrdoc-scan, statut ok, version 2.0.0"],
            ["AP-02", "GET /api/health", "Modèle, chemins, compteurs 60 / 60, cache renseigné"],
            ["AP-03", "POST /api/detect/plagiarism avec un DOCX", "JSON complet avec décision, "
             "scores, sources et passages"],
            ["AP-04", "POST /api/detect/duplicate", "Délégation au moteur RAG, verdict en trois cas"],
            ["AP-05", "POST /api/detect/inconnu", "404 avec message explicite"],
            ["AP-06", "POST /api/detect/plagiarism sans fichier", "422 de validation"],
            ["AP-07", "POST /api/compare avec deux fichiers", "Scores, couverture et nombre de "
             "passages"],
            ["AP-08", "POST /api/tdr-rag/analyze avec un PDF", "Verdict et références examinées"],
            ["AP-09", "POST /api/tdr-rag/analyze, LLM arrêté", "503 TDR_RAG_UNAVAILABLE, aucun "
             "verdict partiel"],
            ["AP-10", "Requête avec seuil hors bornes", "400 avec message"],
        ],
        widths=[8, 46, 46],
        caption="Tableau 6 — Cas de tests d'API",
        font_size=8.5,
        align_center=[0],
    )
    p(
        doc,
        "Les tests d'API doivent vérifier le code HTTP, la structure JSON et l'absence de fuite "
        "d'objets internes. Ils doivent également contrôler que le champ duration_ms est renseigné "
        "et que le résultat est bien persisté dans Analysis.",
    )

    # ------------------------------------------------------------------
    h1(doc, "8. Cas de tests de sécurité et de permissions")
    table(
        doc,
        ["ID", "Scénario", "Résultat attendu"],
        [
            ["SE-01", "Accès à / sans session", "Redirection vers la connexion"],
            ["SE-02", "Accès à l'historique sans permission", "Redirection et message"],
            ["SE-03", "Accès au détail d'une analyse d'autrui", "404, aucun contenu révélé"],
            ["SE-04", "Suppression d'une analyse d'autrui", "404, aucune suppression"],
            ["SE-05", "Téléchargement annoté d'autrui", "404"],
            ["SE-06", "Tentative de traversée de chemin sur un fichier de référence", "Refus, "
             "aucun fichier hors racine"],
            ["SE-07", "Accès à la console d'administration sans rôle", "Redirection, aucun accès"],
            ["SE-08", "Formulaire sans jeton CSRF", "Requête refusée"],
            ["SE-09", "Analyse d'un utilisateur A visible par B", "Invisible"],
            ["SE-10", "Désactivation du dernier administrateur", "Procédure de récupération ou "
             "refus, selon configuration"],
            ["SE-11", "Fichier au nom malveillant", "Nom assaini, écriture confinée"],
            ["SE-12", "Requête API directe sans passer par Django", "Acceptée si l'API est "
             "exposée : point de vigilance à traiter par le réseau"],
        ],
        widths=[8, 58, 34],
        caption="Tableau 7 — Cas de tests de sécurité",
        font_size=8.5,
        align_center=[0],
    )
    callout(
        doc,
        "Point de vigilance",
        "L'API FastAPI n'est pas authentifiée dans le code. Elle doit être rendue inaccessible "
        "depuis l'extérieur, soit par liaison à la boucle locale, soit par un reverse proxy "
        "appliquant une authentification et une liste d'adresses autorisées.",
        kind="danger",
    )

    # ------------------------------------------------------------------
    h1(doc, "9. Recette de performance")
    p(
        doc,
        "Aucune mesure n'a été réalisée. Le protocole suivant doit être appliqué pour produire des "
        "résultats comparables.",
    )
    numbered(doc, [
        "Constituer un échantillon de dix documents : cinq TDR et cinq rapports, de 10 à 200 pages.",
        "Exécuter chaque analyse trois fois et relever la durée complète, depuis l'envoi jusqu'à "
        "l'affichage.",
        "Relever séparément le temps d'extraction, de classement, d'analyse de passages et "
        "d'arbitrage LLM lorsque les journaux le permettent.",
        "Mesurer l'occupation mémoire de l'API au repos et après dix analyses.",
        "Tester deux analyses simultanées pour observer la dégradation.",
        "Consigner les erreurs, les délais dépassés et les réponses 503.",
    ])
    table(
        doc,
        ["Indicateur", "Unité", "Cible proposée"],
        [
            ["Durée médiane d'un rapport", "secondes", "≤ 120"],
            ["Durée médiane d'un TDR", "secondes", "≤ 90 hors latence LLM"],
            ["Durée du premier démarrage", "secondes", "≤ 120"],
            ["Mémoire de l'API après chargement", "Mo", "≤ 2 000"],
            ["Taux d'erreur sur 30 analyses", "%", "≤ 5"],
        ],
        widths=[40, 20, 40],
        caption="Tableau 8 — Indicateurs de performance",
        font_size=9,
        align_center=[1, 2],
    )

    # ------------------------------------------------------------------
    h1(doc, "10. Recette de calibration des seuils")
    p(
        doc,
        "La calibration consiste à choisir, pour chaque mode et si possible pour chaque secteur, "
        "le seuil qui maximise la détection utile tout en maintenant les faux positifs sous un "
        "niveau acceptable. Elle exige un jeu étiqueté et une décision explicite sur le compromis.",
    )
    table(
        doc,
        ["Étape", "Contenu"],
        [
            ["1. Étiquetage", "Faire qualifier chaque paire par un expert : doublon, "
             "quasi-doublon, distinct"],
            ["2. Balayage", "Calculer les scores pour des seuils de 0,30 à 0,90 par pas de 0,05"],
            ["3. Mesures", "Relever précision, rappel, F1 et taux de faux positifs pour chaque seuil"],
            ["4. Arbitrage", "Retenir le seuil selon la priorité du maître d'ouvrage"],
            ["5. Documentation", "Consigner la courbe, le seuil retenu et sa justification"],
        ],
        widths=[22, 78],
        caption="Tableau 9 — Protocole de calibration",
        font_size=9,
        first_col_bold=True,
    )
    p(
        doc,
        "Le cahier des charges prévoit une calibration par secteur. Elle n'est pas réalisable en "
        "l'état, faute de référentiel sectoriel fermé et de volume suffisant. La recette doit "
        "donc se limiter à un seuil global, en documentant cette limitation.",
    )

    # ------------------------------------------------------------------
    h1(doc, "11. Registre des anomalies et prononcé de la réception")
    table(
        doc,
        ["Gravité", "Définition", "Traitement"],
        [
            ["Bloquante", "Empêche un parcours essentiel ou expose une donnée", "Correction avant "
             "réception"],
            ["Majeure", "Fonction dégradée, contournement pénible", "Correction ou réserve "
             "acceptée"],
            ["Mineure", "Gêne d'usage, libellé, confort", "Correction planifiée"],
            ["Observation", "Amélioration souhaitable", "Versée au backlog"],
        ],
        widths=[18, 52, 30],
        caption="Tableau 10 — Gravité des anomalies",
        font_size=9,
        first_col_bold=True,
    )
    p(
        doc,
        "La réception est prononcée lorsque aucun défaut bloquant ne subsiste, que les critères "
        "d'acceptation sont renseignés et que les réserves sont explicitement acceptées. Le "
        "procès-verbal mentionne la version testée, les résultats obtenus, les réserves et le "
        "calendrier de levée.",
    )
    h2(doc, "11.1 Réserves prévisibles")
    bullets(doc, [
        ("OCR absent. ", "Les documents scannés ne peuvent pas être conclus ; réserve bloquante "
         "pour un usage sur archives."),
        ("Workflow de décision absent. ", "La décision humaine n'est pas formalisée ni auditée ; "
         "réserve majeure."),
        ("Métriques absentes. ", "La performance réelle n'est pas démontrée ; réserve majeure."),
        ("Décision TDR confiée au LLM. ", "Reproductibilité insuffisante ; réserve majeure au "
         "regard du cahier des charges."),
        ("API non authentifiée. ", "À corriger par le déploiement ; réserve bloquante si l'API est "
         "exposée."),
        ("Exports limités. ", "Pas d'export de sélection ; réserve mineure."),
        ("Libellés hérités. ", "Quelques références de cas anciens subsistent dans les gabarits ; "
         "réserve mineure."),
    ])

    # ------------------------------------------------------------------
    h1(doc, "12. Conditions de réussite de la recette")
    numbered(doc, [
        "Le corpus de référence est complet et indexé avant le premier test.",
        "Le jeu de données est étiqueté et accepté par le maître d'ouvrage.",
        "Les cibles de précision, de rappel et de faux positifs sont validées avant exécution.",
        "Un environnement isolé et une version figée sont disponibles.",
        "Les utilisateurs pilotes sont disponibles et formés au vocabulaire de l'outil.",
        "Les anomalies sont consignées dans un registre unique, avec gravité et responsable.",
        "Les réserves sont acceptées explicitement, avec un calendrier de levée.",
    ])
    p(
        doc,
        "Sans ces conditions, la recette se réduit à une démonstration. Elle peut convaincre un "
        "jury de la réalité du prototype, mais elle ne prouve ni la qualité de la détection, ni "
        "l'aptitude à une mise en service.",
    )
    p(doc, "Fin du plan de recette.", italic=True, align="center", size=9)

    return save(doc, OUT)


if __name__ == "__main__":
    print(build())
