"""Rapport d'avancement et taux de réalisation — TDRDOC-SCAN."""
from pathlib import Path

from docx_kit import (add_cover, add_toc, bullets, callout, figure, h1, h2, h3, lead,
                      new_document, numbered, p, save, table)
import donnees_avancement as d
from donnees_avancement import fr

OUT = Path(__file__).resolve().parents[1] / "05_Rapport_avancement_et_taux_de_realisation.docx"
FIG = Path(__file__).resolve().parent / "figures"


def build():
    doc = new_document("Avancement et taux de réalisation", "TDRDOC-SCAN")

    add_cover(
        doc,
        program="Programme ELITE IT — Administration publique burkinabè",
        project="TDRDOC-SCAN — Registre national des études du PTBA",
        title="Rapport d'avancement et taux de réalisation",
        subtitle="Évaluation au regard du cahier des charges fonctionnel et technique",
        version="1.0",
        date="Novembre 2026",
        classification="Document de pilotage — diffusion restreinte",
        meta=[
            ("Objet", "Mesurer la part du périmètre effectivement réalisée"),
            ("Référence d'évaluation", d.REFERENCE),
            ("Branche", d.BRANCHE),
            ("Méthode", "Notation pondérée par exigence, lot et composant"),
            ("Auteur", "Équipe projet TDRDOC-SCAN"),
            ("Documents liés", "Dossier de restitution, conception technique, plan de recette"),
        ],
    )

    add_toc(doc)

    # ------------------------------------------------------------------
    h1(doc, "1. Objet et périmètre de l'évaluation", new_page=True)
    p(
        doc,
        "Ce rapport répond à une question simple : quelle part du projet décrit dans le cahier "
        "des charges est réellement réalisée ? Il ne se contente pas d'un pourcentage global, il "
        "détaille l'origine du chiffre, exigence par exigence, lot par lot et composant par "
        "composant, afin que chaque écart puisse être discuté.",
    )
    p(
        doc,
        "L'évaluation porte sur la branche " + d.BRANCHE + ", au commit du 2 novembre 2026. Elle "
        "couvre les deux moteurs de détection, le registre, l'interface, l'administration, la "
        "sécurité applicative, la documentation et la qualité. Les éléments purement "
        "organisationnels, comme l'acte réglementaire ou la numérisation rétrospective, sont "
        "signalés lorsqu'ils conditionnent l'usage réel de l'outil.",
    )
    callout(
        doc,
        "Nature du chiffre",
        "Il s'agit d'une auto-évaluation d'ingénierie fondée sur la revue du code et la "
        "confrontation au cahier des charges. Aucune campagne de tests fonctionnels n'a été "
        "exécutée à ce jour, et aucune métrique de précision ou de rappel n'est disponible. Les "
        "taux mesurent l'état de réalisation, non la performance du système.",
        kind="warn",
    )

    # ------------------------------------------------------------------
    h1(doc, "2. Méthode de calcul")
    h2(doc, "2.1 Échelle de notation")
    table(
        doc,
        ["Note", "Signification", "Critère de preuve"],
        [
            ["100 %", "Fonction complète et conforme", "Parcours utilisable de bout en bout, "
             "contrôles présents"],
            ["75 %", "Fonction utilisable, compléments attendus", "Écran ou service opérationnel, "
             "cas limites non traités"],
            ["50 %", "Fonction partielle", "Socle technique présent, usage incomplet"],
            ["25 %", "Amorce seulement", "Champ, modèle ou ébauche sans usage réel"],
            ["0 %", "Absent", "Aucun code, aucun écran"],
        ],
        widths=[10, 42, 48],
        caption="Tableau 1 — Échelle de notation",
        font_size=9,
        align_center=[0],
    )
    p(
        doc,
        "Chaque note est justifiée par un constat vérifiable dans le dépôt : modèle, vue, route, "
        "paramètre ou absence explicite. Les notes intermédiaires ne sont pas utilisées afin "
        "d'éviter les faux degrés de précision.",
    )

    h2(doc, "2.2 Pondérations")
    p(
        doc,
        "Le taux global combine quatre axes. Les exigences fonctionnelles pèsent le plus, car "
        "elles portent la valeur attendue par le maître d'ouvrage ; les composants techniques "
        "mesurent la réalité de l'implémentation ; les lots traduisent le phasage contractuel ; "
        "la qualité et la recette conditionnent la confiance dans le résultat.",
    )
    table(
        doc,
        ["Axe", "Poids", "Justification du poids"],
        [
            ["Exigences fonctionnelles", "45 %", "Cœur de la valeur métier attendue"],
            ["Composants techniques", "30 %", "Réalité de l'architecture livrée"],
            ["Lots du phasage", "15 %", "Lecture contractuelle de l'avancement"],
            ["Qualité et recette", "10 %", "Capacité à prouver le bon fonctionnement"],
        ],
        widths=[30, 12, 58],
        caption="Tableau 2 — Pondération des axes",
        font_size=9,
        align_center=[1],
        first_col_bold=True,
    )
    p(
        doc,
        "À l'intérieur de chaque axe, les exigences essentielles reçoivent un poids de 3, les "
        "importantes un poids de 2 et les souhaitables un poids de 1. Les composants techniques "
        "sont pondérés selon leur contribution à la chaîne de valeur, de 3 à 9.",
    )
    p(doc, "Le taux d'un axe est la moyenne pondérée de ses notes :", space_after=2)
    p(doc, "Taux = Σ (poids × note) / Σ (poids)", align="center", bold=True, size=11)
    p(doc, "Le taux global est ensuite la moyenne pondérée des quatre taux d'axe :", space_after=2)
    p(doc, "Global = 0,45 × EF + 0,30 × Technique + 0,15 × Lots + 0,10 × Qualité",
      align="center", bold=True, size=11)

    h2(doc, "2.3 Limites de la méthode")
    bullets(doc, [
        ("Subjectivité résiduelle. ", "Le choix de la note reste un jugement d'ingénieur ; la "
         "grille réduit la dispersion mais ne l'annule pas."),
        ("Absence de mesure de performance. ", "La note apprécie la présence et la cohérence des "
         "fonctions, pas leur précision réelle sur un jeu de données étiqueté."),
        ("Périmètre mouvant. ", "Le cahier des charges contient des éléments organisationnels que "
         "le code ne peut pas satisfaire ; ils sont néanmoins comptés lorsqu'ils conditionnent "
         "l'usage."),
        ("Date de référence. ", "Les chiffres décrivent un instant précis ; toute évolution "
         "ultérieure du dépôt les rend caducs."),
    ])

    # ------------------------------------------------------------------
    h1(doc, "3. Synthèse générale")
    figure(doc, FIG / "taux_axes.png",
           "Taux de réalisation par axe d'évaluation.", width_cm=15.2, number=1)
    table(
        doc,
        ["Axe", "Poids", "Taux exact", "Contribution"],
        [
            ["Exigences fonctionnelles", "45 %", f"{fr(d.EF_RATE)} %",
             f"{fr(0.45 * d.EF_RATE)} pts"],
            ["Composants techniques", "30 %", f"{fr(d.TECH_RATE)} %",
             f"{fr(0.30 * d.TECH_RATE)} pts"],
            ["Lots du phasage", "15 %", f"{fr(d.LOT_RATE)} %",
             f"{fr(0.15 * d.LOT_RATE)} pts"],
            ["Qualité et recette", "10 %", f"{fr(d.QUALITY_RATE)} %",
             f"{fr(0.10 * d.QUALITY_RATE)} pts"],
            ["Taux global", "100 %", f"{fr(d.GLOBAL_RATE)} %", f"{fr(d.GLOBAL_RATE)} pts"],
        ],
        widths=[38, 16, 22, 24],
        caption="Tableau 3 — Calcul du taux global",
        font_size=9.5,
        align_center=[1, 2, 3],
        first_col_bold=True,
    )
    p(
        doc,
        "Le taux global s'établit à " + fr(d.GLOBAL_RATE) + " %. Trois lectures complémentaires "
        "permettent d'interpréter ce chiffre :",
    )
    bullets(doc, [
        ("Cœur de détection : " + fr(d.CORE_RATE) + " %. ", "Les algorithmes qui produisent la "
         "valeur — recherche lexicale, sémantique, passages, explication, arbitrage RAG — sont "
         "réalisés et cohérents."),
        ("Socle documentaire : " + fr(d.SOCLE_RATE) + " %. ", "Le registre, l'extraction et "
         "l'indexation fonctionnent ; l'OCR et les référentiels fermés manquent."),
        ("Industrialisation : " + fr(d.INDUSTRIAL_RATE) + " %. ", "File de traitement, stockage "
         "objet, workflow, audit, tests et souveraineté restent à construire."),
    ])
    figure(doc, FIG / "taux_perimetre.png",
           "Répartition du périmètre : le déséquilibre entre algorithmique et industrialisation.",
           width_cm=14.6, number=2)
    p(
        doc,
        "Ce déséquilibre est la conclusion centrale du rapport. Le projet est avancé là où il "
        "fallait inventer et comparer des textes, il est en retard là où il faut sécuriser, "
        "tracer et prouver. Pour une restitution académique, le premier point suffit à démontrer "
        "la maîtrise du sujet ; pour une mise en service, le second est bloquant.",
    )

    # ------------------------------------------------------------------
    h1(doc, "4. Exigences fonctionnelles")
    p(
        doc,
        "Les onze exigences du cahier des charges sont évaluées ci-dessous. La colonne « constat » "
        "résume la preuve ou l'absence observée dans le dépôt.",
    )
    table(
        doc,
        ["Réf.", "Exigence", "Priorité", "Poids", "Note", "Constat et preuve"],
        [
            [row[0], row[1], row[2], str(row[3]), f"{row[4]} %", row[5]]
            for row in d.EF
        ],
        widths=[7, 24, 11, 7, 7, 44],
        caption="Tableau 4 — Évaluation détaillée des exigences fonctionnelles",
        font_size=8,
        align_center=[0, 2, 3, 4],
    )
    table(
        doc,
        ["Catégorie", "Nombre", "Taux moyen", "Lecture"],
        [
            ["Essentielles (EF-01 à EF-07)", "7", f"{fr(d.ESSENTIAL_RATE)} %",
             "Le socle métier est présent ; le workflow et la calibration manquent"],
            ["Importantes (EF-08 à EF-10)", "3", f"{fr(d.IMPORTANT_RATE)} %",
             "Droits et exports utilisables ; audit insuffisant"],
            ["Souhaitable (EF-11)", "1", f"{fr(d.DESIRABLE_RATE)} %",
             "API interne disponible, intégrations absentes"],
        ],
        widths=[28, 10, 16, 46],
        caption="Tableau 5 — Synthèse par priorité",
        font_size=9,
        align_center=[1, 2],
    )
    p(
        doc,
        "Le taux pondéré de l'axe est de " + fr(d.EF_RATE) + " %. L'écart entre exigences "
        "essentielles et importantes n'est pas le plus préoccupant : le vrai point faible est "
        "l'exigence EF-07, le workflow de décision, qui pèse lourd dans la crédibilité "
        "institutionnelle de l'outil.",
    )
    h2(doc, "4.1 Commentaire par exigence")
    bullets(doc, [
        ("EF-01 — Dépôt d'une fiche structurée. ", "Le modèle StudyDocument contient tous les "
         "champs attendus et l'indexation les renseigne partiellement. Il manque un écran de "
         "saisie métier : le registre est alimenté par le corpus, pas par un agent."),
        ("EF-02 — Ingestion hétérogène. ", "DOCX et PDF texte sont traités. L'OCR est absent, "
         "ainsi que le statut « non vérifiable », ce qui crée un risque de faux négatif "
         "silencieux sur les documents scannés."),
        ("EF-03 — Score de similarité. ", "Les scores lexical, sémantique et hybride sont "
         "calculés sur l'ensemble du corpus. Le pré-filtrage par secteur, zone et année n'existe "
         "pas."),
        ("EF-04 — Recouvrement et paraphrase. ", "L'analyse par passages, le seuil sémantique et "
         "la couverture sont opérationnels. Les empreintes MinHash/LSH prévues pour la copie "
         "littérale ne sont pas implémentées ; le TF-IDF en tient lieu partiellement."),
        ("EF-05 — Restitution des sources et passages. ", "C'est la fonction la plus aboutie : "
         "sources classées, passages appariés, surlignage et documents annotés."),
        ("EF-06 — Seuils paramétrables par secteur. ", "Seul le seuil du rapport est réglable, "
         "analyse par analyse. Aucune persistance, aucune ventilation sectorielle, aucune "
         "calibration documentée."),
        ("EF-07 — Workflow de décision. ", "Absent. L'analyse enregistre une décision "
         "automatique, sans alerte formelle, sans instruction, sans motivation humaine ni "
         "journalisation inviolable."),
        ("EF-08 — Droits par profil et périmètre. ", "Les profils et permissions existent ; le "
         "cloisonnement par structure, exigé pour les études concurrentes, n'est pas implémenté."),
        ("EF-09 — Exports. ", "PDF et Excel fonctionnent, mais seulement sur la dernière analyse."),
        ("EF-10 — Traçabilité. ", "L'historique horodaté existe ; il ne constitue pas une piste "
         "d'audit : pas de journal en écriture seule, pas de trace des consultations."),
        ("EF-11 — Intégration API. ", "L'API interne est propre et documentée, mais aucune "
         "interface avec la chaîne budgétaire ou les marchés publics n'est développée."),
    ])

    # ------------------------------------------------------------------
    h1(doc, "5. Lots du phasage")
    table(
        doc,
        ["Lot", "Contenu", "Poids", "Note", "Constat"],
        [
            [row[0], row[1], f"{row[2]} %", f"{row[3]} %", row[4]]
            for row in d.LOTS
        ],
        widths=[16, 28, 8, 8, 40],
        caption="Tableau 6 — Évaluation des lots",
        font_size=8.5,
        align_center=[2, 3],
    )
    figure(doc, FIG / "taux_lots.png",
           "Avancement par lot du phasage.", width_cm=15.2, number=3)
    p(
        doc,
        "Le lot 1 (doublon) est le plus avancé : il concentre la valeur budgétaire immédiate et a "
        "bénéficié des développements récents, notamment du moteur RAG. Le lot 2 (plagiat) est "
        "solide sur les passages et la paraphrase, mais la liste blanche n'est pas branchée. Le "
        "lot 0 reste incomplet faute d'OCR et de référentiels. Le lot 3 est le plus en retard : "
        "le tableau de bord existe, le workflow de décision non. Le lot 4 n'est pas engagé.",
    )
    p(
        doc,
        "Le taux pondéré des lots atteint " + fr(d.LOT_RATE) + " %. Ce chiffre est cohérent avec "
        "le taux fonctionnel : les deux mesurent la même réalité sous deux angles différents.",
    )

    # ------------------------------------------------------------------
    h1(doc, "6. Composants techniques")
    p(
        doc,
        "Les 24 composants ci-dessous décrivent l'implémentation réelle. Les poids traduisent "
        "leur importance dans la chaîne de traitement ; la somme des poids vaut " +
        str(d.TECH_WEIGHT) + ".",
    )
    table(
        doc,
        ["Composant", "Poids", "Note", "Constat"],
        [
            [row[0], str(row[1]), f"{row[2]} %", row[3]]
            for row in d.TECH
        ],
        widths=[34, 8, 8, 50],
        caption="Tableau 7 — Évaluation des composants techniques",
        font_size=8,
        align_center=[1, 2],
    )
    p(
        doc,
        "Le taux pondéré de l'axe technique est de " + fr(d.TECH_RATE) + " %. Les composants de "
        "recherche et d'analyse atteignent " + fr(d.CORE_RATE) + " %, le socle documentaire " +
        fr(d.SOCLE_RATE) + " % et l'industrialisation " + fr(d.INDUSTRIAL_RATE) + " %.",
    )

    # ------------------------------------------------------------------
    h1(doc, "7. Qualité, recette et documentation")
    table(
        doc,
        ["Item", "Poids", "Note", "Constat"],
        [
            [row[0], str(row[1]), f"{row[2]} %", row[3]]
            for row in d.QUALITE
        ],
        widths=[34, 8, 8, 50],
        caption="Tableau 8 — Évaluation de la qualité",
        font_size=8.5,
        align_center=[1, 2],
    )
    p(
        doc,
        "Le taux de l'axe qualité est de " + fr(d.QUALITY_RATE) + " %. Il est tiré vers le bas par "
        "deux absences majeures : aucune suite de tests automatisés et aucune mesure de "
        "précision, de rappel ou de faux positifs. La documentation, en revanche, est fournie et "
        "les contrôles de sécurité applicative sont réels.",
    )
    callout(
        doc,
        "Conséquence directe",
        "Sans jeu de recette étiqueté, il est impossible d'affirmer que les seuils actuels (55 % "
        "pour les rapports, 0,68 pour les passages, 0,82 pour la paraphrase forte) sont adaptés. "
        "Ces valeurs sont des paramètres de prototype, pas des valeurs calibrées.",
        kind="warn",
    )

    # ------------------------------------------------------------------
    h1(doc, "8. Ce qui est livré et démontrable")
    p(doc, "Les fonctions suivantes peuvent être montrées et argumentées dès maintenant :")
    bullets(doc, [
        "Connexion, inscription, changement et réinitialisation du mot de passe.",
        "Tableau de bord avec volumes du registre et activité de l'utilisateur.",
        "Dépôt d'un TDR ou d'un PDF et extraction du texte, y compris les tableaux DOCX.",
        "Indexation des 120 documents de référence avec embeddings locaux.",
        "Classement lexical et sémantique du corpus, avec pondération 30 / 70.",
        "Arbitrage TDR par le modèle distant, avec trois niveaux de conclusion et justification.",
        "Analyse de rapport par passages, détection de paraphrase et calcul de couverture.",
        "Moteur contextuel sur neuf dimensions métier, avec verdict et confiance.",
        "Restitution des sources, points communs, différences et recommandation.",
        "Téléchargement d'un document Word ou PDF avec passages signalés.",
        "Historique filtré, pagination et suppression d'une analyse.",
        "Administration des comptes, rôles et permissions, avec récupération d'accès.",
        "API documentée : santé, détection, comparaison directe, analyse RAG.",
    ])

    # ------------------------------------------------------------------
    h1(doc, "9. Ce qui est partiel")
    table(
        doc,
        ["Fonction", "Note", "Ce qui manque"],
        [
            ["Dépôt d'une fiche d'étude", "60 %", "Écran de saisie métier et validation des "
             "champs obligatoires"],
            ["Ingestion documentaire", "60 %", "OCR, score de confiance et statut non vérifiable"],
            ["Seuils d'alerte", "35 %", "Persistance, ventilation sectorielle, manuel de "
             "calibration"],
            ["Droits d'accès", "60 %", "Cloisonnement par structure et visibilité restreinte des "
             "études concurrentes"],
            ["Traçabilité", "30 %", "Journal en écriture seule, traçage des consultations et des "
             "décisions"],
            ["Exports", "70 %", "Export d'une sélection, statistiques agrégées"],
            ["Tableau de bord", "60 %", "Économies évitées, contribution par structure, "
             "indicateurs de qualité"],
            ["Explicabilité", "85 %", "Mise en évidence des passages pour les TDR, qui ne "
             "affichent que la justification textuelle"],
            ["Interface", "95 %", "Uniformisation de quelques libellés et de l'avancement réel "
             "des traitements"],
        ],
        widths=[28, 10, 62],
        caption="Tableau 9 — Fonctions partielles",
        font_size=9,
        align_center=[1],
    )

    # ------------------------------------------------------------------
    h1(doc, "10. Ce qui est absent")
    table(
        doc,
        ["Fonction absente", "Exigence concernée", "Priorité", "Effort"],
        [
            ["OCR et gestion des scans", "EF-02, B.3", "P0 — bloquant", "M"],
            ["Workflow alerte / décision motivée", "EF-07, B.7", "P0 — bloquant", "L"],
            ["Journal d'audit inviolable", "EF-10, C.7", "P0 — bloquant", "M"],
            ["Tests automatisés et métriques", "B.14", "P0 — bloquant", "M"],
            ["Traitement asynchrone et file", "B.1, B.11", "P1 — majeur", "L"],
            ["Pré-filtrage secteur / zone / année", "B.4", "P1 — majeur", "M"],
            ["Référentiels fermés", "C.3", "P1 — majeur", "M"],
            ["Décision TDR déterministe", "B.6", "P1 — majeur", "M"],
            ["Hébergement souverain du modèle", "6.1, B.8", "P1 — majeur", "L"],
            ["pgvector et index vectoriel", "B.10.1, C.5", "P2 — important", "M"],
            ["Stockage objet compatible S3", "B.10.4", "P2 — important", "M"],
            ["Liste blanche effective", "B.12", "P2 — important", "S"],
            ["Intégrations chaîne budgétaire et marchés", "EF-11, B.9", "P2 — important", "L"],
            ["Acte réglementaire et numérisation rétrospective", "§ 8, B.13", "P2 — important", "L"],
        ],
        widths=[38, 22, 20, 20],
        caption="Tableau 10 — Fonctions absentes",
        font_size=8.5,
        align_center=[2, 3],
    )
    p(
        doc,
        "Les efforts sont indiqués en ordre de grandeur : S pour quelques jours, M pour quelques "
        "semaines, L pour un ou plusieurs mois. Ils supposent une équipe disposant des "
        "compétences Django, FastAPI, PostgreSQL et traitement du langage.",
    )

    # ------------------------------------------------------------------
    h1(doc, "11. Trajectoire pour atteindre le périmètre complet")
    p(
        doc,
        "Les projections ci-dessous sont indicatives. Elles supposent que les travaux sont menés "
        "dans l'ordre proposé et que les dépendances externes, notamment l'hébergement du modèle "
        "et les intégrations, sont disponibles.",
    )
    table(
        doc,
        ["Vague", "Contenu", "Effet estimé sur le taux global"],
        [
            ["Vague 1 — rendre le prototype défendable",
             "Tests et jeu de recette étiqueté, workflow alerte/décision, journal d'audit, OCR "
             "et statut non vérifiable", "environ 73 %"],
            ["Vague 2 — conformer l'architecture",
             "Décision TDR déterministe, traitement asynchrone, référentiels fermés, "
             "pré-filtrage, hébergement souverain", "environ 85 %"],
            ["Vague 3 — industrialiser",
             "pgvector, stockage objet, liste blanche, exports et statistiques, intégrations "
             "externes, calibration des seuils", "environ 95 %"],
            ["Hors périmètre logiciel",
             "Acte réglementaire rendant le dépôt obligatoire, numérisation rétrospective, "
             "formation et maintenance", "conditionne l'usage réel"],
        ],
        widths=[26, 50, 24],
        caption="Tableau 11 — Trajectoire de complétude",
        font_size=9,
    )
    p(
        doc,
        "La marche la plus rentable est la première : elle ne porte que sur environ un quart du "
        "périmètre restant, mais elle transforme un prototype démontrable en outil défendable "
        "devant un auditeur. La deuxième vague est plus lourde et conditionne une mise en "
        "production institutionnelle.",
    )

    # ------------------------------------------------------------------
    h1(doc, "12. Conclusion")
    p(
        doc,
        "Le projet est réalisé à " + fr(d.GLOBAL_RATE) + " % au regard de son cahier des charges. "
        "Ce niveau correspond à un prototype avancé, fonctionnel sur les deux parcours métier, "
        "mais incomplet sur l'industrialisation, la traçabilité et la preuve de performance.",
    )
    p(
        doc,
        "La distinction essentielle à retenir est la suivante : la détection est réalisée, "
        "l'exploitation ne l'est pas. Les algorithmes répondent au besoin de comparaison "
        "sémantique et de restitution explicable ; ils ne sont ni mesurés, ni asynchrones, ni "
        "auditables, ni hébergés de manière souveraine. C'est sur ce second volet que porteront "
        "les efforts d'une mise en service.",
    )
    callout(
        doc,
        "Recommandation de pilotage",
        "Ne pas présenter le taux de " + fr(d.GLOBAL_RATE) + " % comme un achèvement presque "
        "complet. Le présenter comme la mesure d'un prototype dont le cœur est mature et dont "
        "l'industrialisation reste à conduire. Cette lecture est plus exigeante, mais elle est "
        "défendable et cohérente avec les constats du dossier de restitution.",
        kind="info",
    )

    # ------------------------------------------------------------------
    h1(doc, "Annexe — Détail du calcul", new_page=True)
    table(
        doc,
        ["Axe", "Somme des poids", "Somme pondérée", "Taux"],
        [
            ["Exigences fonctionnelles", str(d.EF_WEIGHT),
             fr(sum(r[3] * r[4] for r in d.EF), 0), f"{fr(d.EF_RATE)} %"],
            ["Composants techniques", str(d.TECH_WEIGHT),
             fr(sum(r[1] * r[2] for r in d.TECH), 0), f"{fr(d.TECH_RATE)} %"],
            ["Lots du phasage", str(d.LOT_WEIGHT),
             fr(sum(r[2] * r[3] for r in d.LOTS), 0), f"{fr(d.LOT_RATE)} %"],
            ["Qualité et recette", str(d.QUALITY_WEIGHT),
             fr(sum(r[1] * r[2] for r in d.QUALITE), 0), f"{fr(d.QUALITY_RATE)} %"],
        ],
        widths=[30, 20, 24, 16],
        caption="Tableau 12 — Sommes pondérées",
        font_size=9,
        align_center=[1, 2, 3],
    )
    p(
        doc,
        "Exemple de lecture : pour les exigences fonctionnelles, la somme des poids vaut " +
        str(d.EF_WEIGHT) + " et la somme pondérée " +
        fr(sum(r[3] * r[4] for r in d.EF), 0) + ", soit un taux de " + fr(d.EF_RATE) + " %.",
    )
    p(
        doc,
        "La contribution de chaque axe au taux global est obtenue en multipliant son taux par son "
        "poids : " + fr(0.45 * d.EF_RATE) + " points pour les exigences, " +
        fr(0.30 * d.TECH_RATE) + " pour la technique, " + fr(0.15 * d.LOT_RATE) +
        " pour les lots et " + fr(0.10 * d.QUALITY_RATE) + " pour la qualité. La somme donne " +
        fr(d.GLOBAL_RATE) + " %.",
    )
    p(doc, "Fin du rapport d'avancement.", italic=True, align="center", size=9)

    return save(doc, OUT)


if __name__ == "__main__":
    print(build())
