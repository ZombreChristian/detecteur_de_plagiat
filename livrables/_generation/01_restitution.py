"""Dossier de restitution du projet TDRDOC-SCAN."""
from pathlib import Path

from docx.enum.text import WD_ALIGN_PARAGRAPH

from docx_kit import (add_cover, add_toc, bullets, callout, figure, h1, h2, h3, lead,
                      new_document, numbered, p, save, src, table)
import donnees_avancement as d
from donnees_avancement import fr

OUT = Path(__file__).resolve().parents[1] / "01_Dossier_de_restitution_TDRDOC-SCAN.docx"
FIG = Path(__file__).resolve().parent / "figures"


def build():
    doc = new_document("Dossier de restitution", "TDRDOC-SCAN")

    add_cover(
        doc,
        program="Programme ELITE IT — Administration publique burkinabè",
        project="TDRDOC-SCAN — Registre national des études du PTBA",
        title="Dossier de restitution du projet",
        subtitle="Fonctionnalités réalisées, architecture et évaluation de l'avancement",
        version="1.0",
        date="Novembre 2026",
        classification="Document interne — diffusion restreinte à l'équipe projet et aux évaluateurs",
        meta=[
            ("Maître d'ouvrage", "Programme ELITE IT"),
            ("Objet", "Restitution fonctionnelle et technique du projet"),
            ("Périmètre évalué", f"Branche {d.BRANCHE}"),
            ("Référence d'évaluation", d.REFERENCE),
            ("Auteur", "Équipe projet TDRDOC-SCAN"),
            ("Destinataires", "Encadreurs, évaluateurs et parties prenantes du projet"),
        ],
    )

    add_toc(doc)

    # ------------------------------------------------------------------
    h1(doc, "1. Synthèse exécutive", new_page=True)
    lead(
        doc,
        "TDRDOC-SCAN est une application web de contrôle documentaire destinée à deux usages "
        "complémentaires de l'administration : vérifier qu'un terme de référence (TDR) ne "
        "reprend pas une étude déjà programmée, et contrôler qu'un rapport d'étude remis par "
        "un consultant ne recopie pas un document existant. Le projet associe une interface "
        "Django, une API FastAPI, une base PostgreSQL, des moteurs de similarité lexicale et "
        "sémantique, et un arbitrage métier par un modèle de langage distant.",
        label="Objet du projet. ",
    )
    p(
        doc,
        "À la date du 2 novembre 2026, le dépôt compte 483 commits, 212 fichiers suivis et "
        "environ 10 000 lignes de code Python, HTML, CSS et JavaScript. Le corpus de référence "
        "comprend 120 documents DOCX : 60 TDR et 60 rapports d'étude. Les deux parcours "
        "métier sont opérationnels de bout en bout, depuis le dépôt du fichier jusqu'à "
        "l'enregistrement du résultat et à sa restitution détaillée.",
    )

    table(
        doc,
        ["Indicateur", "Valeur constatée"],
        [
            ["Documents de référence indexés", "120 (60 TDR, 60 rapports d'étude)"],
            ["Moteurs de détection", "2 : doublon TDR et plagiat de rapport"],
            ["Écrans et gabarits Django", "19 gabarits, 24 routes applicatives"],
            ["Routes de l'API FastAPI", "4 routes métier (santé, détection, comparaison, RAG)"],
            ["Modèles de données", "3 modèles métier + utilisateurs et groupes Django"],
            ["Migrations de base", "4 migrations appliquées"],
            ["Historique de développement", "483 commits, du 4 septembre au 2 novembre 2026"],
            ["Taux de réalisation global estimé", f"{fr(d.GLOBAL_RATE)} %"],
            ["Taux du cœur de détection", f"{fr(d.CORE_RATE)} %"],
        ],
        widths=[52, 48],
        caption="Tableau 1 — Chiffres clés du projet",
        first_col_bold=True,
    )

    callout(
        doc,
        "Ce que le projet démontre",
        "Le dépôt d'un TDR ou d'un rapport, l'extraction du texte, la recherche des documents "
        "les plus proches, l'analyse fine des passages, la production d'un verdict expliqué, "
        "la conservation dans un historique et l'export des résultats fonctionnent. Le cœur "
        "algorithmique est réalisé à " + fr(d.CORE_RATE) + " %.",
        kind="ok",
    )
    callout(
        doc,
        "Ce que le projet ne démontre pas encore",
        "L'industrialisation reste inachevée : pas d'OCR pour les documents scannés, pas de "
        "traitement asynchrone, pas de workflow d'alerte et de décision motivée, pas de piste "
        "d'audit inviolable, pas de tests automatisés ni de mesures de précision et de rappel. "
        "Le taux de réalisation global est estimé à " + fr(d.GLOBAL_RATE) + " %.",
        kind="warn",
    )
    p(
        doc,
        "La suite du document détaille le contexte, les fonctionnalités réellement livrées, "
        "l'architecture, la méthode de calcul du taux de réalisation, les écarts au cahier des "
        "charges et les recommandations pour achever le projet.",
    )

    # ------------------------------------------------------------------
    h1(doc, "2. Contexte, problématique et objectifs")
    h2(doc, "2.1 Contexte")
    p(
        doc,
        "Chaque structure de l'État programme ses études dans le cadre de son Plan de Travail "
        "et Budget Annuel (PTBA). Ce processus souffre de trois difficultés récurrentes : des "
        "études sont commandées et payées alors qu'une étude quasi identique existe déjà dans "
        "un autre ministère, chez un partenaire technique et financier ou dans un projet "
        "clôturé ; des livrables de consultants sont recyclés à partir de rapports antérieurs ; "
        "enfin, la mémoire institutionnelle reste fragmentée entre services, sans vision "
        "consolidée de ce qui a déjà été produit.",
    )
    p(
        doc,
        "Le projet répond à ces difficultés par un registre commun des études, sur lequel "
        "s'appuient deux moteurs : le premier intervient à la programmation, le second à la "
        "réception des livrables. Cette architecture est déterminante : un détecteur adossé à "
        "une base vide ne détecte rien, faute de matière à comparer.",
    )

    h2(doc, "2.2 Objectifs")
    bullets(doc, [
        ("Réduire le gaspillage budgétaire ", "lié au financement d'études redondantes."),
        ("Objectiver le contrôle qualité des livrables ", "en fournissant aux agents une mesure "
         "quantifiée et explicable, en complément de leur appréciation."),
        ("Constituer une mémoire institutionnelle ", "exploitable des études de l'administration, "
         "au bénéfice de la programmation future."),
    ])
    p(
        doc,
        "Le projet ne se substitue ni au contrôle du contrôleur financier, ni à l'Inspection "
        "générale des finances. Il produit une alerte documentée ; la décision reste humaine. "
        "Ce principe, posé par le cahier des charges, structure l'ensemble des parcours "
        "implémentés.",
    )

    h2(doc, "2.3 Périmètre")
    table(
        doc,
        ["Dans le périmètre", "Hors périmètre (phase 1)"],
        [
            ["Constitution et indexation du registre des études",
             "Outil anti-corruption ou système de sanction automatique"],
            ["Détection de doublon à la programmation (TDR)",
             "Jugement de la qualité scientifique d'une étude"],
            ["Détection de plagiat à la réception (rapports)",
             "Substitution aux corps de contrôle (IGF, Cour des comptes)"],
            ["Restitution explicable : sources, passages, justification",
             "Études du secteur privé et mémoires universitaires"],
            ["Historique, exports, administration des comptes et des rôles",
             "Comparaison au web ouvert (phase 2)"],
        ],
        widths=[50, 50],
        caption="Tableau 2 — Périmètre du projet",
    )
    p(
        doc,
        "La comparaison reste limitée au corpus interne. Un plagiat provenant d'une source non "
        "déposée, telle qu'un rapport d'institution internationale ou une thèse en ligne, "
        "n'est pas détecté. Cette limite est assumée et doit être rappelée aux utilisateurs.",
    )

    # ------------------------------------------------------------------
    h1(doc, "3. Acteurs et rôles")
    p(
        doc,
        "Le cahier des charges distingue sept catégories d'acteurs. L'application implémente "
        "les profils opérationnels correspondant aux usages directs ; les profils de contrôle "
        "et d'hébergement restent, à ce stade, des consommateurs externes.",
    )
    table(
        doc,
        ["Acteur", "Rôle attendu", "Prise en charge dans l'application"],
        [
            ["Agent programmateur / DEP", "Dépose les fiches d'étude et reçoit les alertes de doublon",
             "Profil Utilisateur : vérification TDR, historique"],
            ["Gestionnaire de marché / PRM", "Soumet les livrables au contrôle de plagiat",
             "Profil Utilisateur : analyse de rapport"],
            ["Validateur (DG, SG)", "Tranche sur une alerte avec traçabilité",
             "Partiel : décision automatique consultable, pas de décision motivée"],
            ["Administrateur de la base", "Gère référentiel, droits et qualité des données",
             "Profil Administrateur : comptes, rôles, permissions"],
            ["Consultants / bureaux d'études", "Sujets du contrôle, non utilisateurs directs",
             "Non pris en charge (dépôt libre-service absent)"],
            ["Contrôle et audit (IGF, Cour des comptes)", "Consommateurs de rapports et statistiques",
             "Partiel : exports PDF/Excel, pas de piste d'audit"],
            ["Hébergeur / DSI de l'État (ANPTIC)", "Souveraineté et hébergement des données",
             "Non couvert : déploiement local, LLM distant"],
        ],
        widths=[24, 38, 38],
        caption="Tableau 3 — Acteurs et couverture fonctionnelle",
        font_size=9,
    )

    # ------------------------------------------------------------------
    h1(doc, "4. Fonctionnalités réalisées")
    h2(doc, "4.1 Vue d'ensemble des modules")
    table(
        doc,
        ["Module", "Contenu livré", "État"],
        [
            ["Authentification", "Connexion, déconnexion, inscription, changement et "
             "réinitialisation du mot de passe par e-mail", "Réalisé"],
            ["Registre des études", "Modèle StudyDocument, indexation des 120 documents, "
             "ouverture du document de référence", "Réalisé"],
            ["Vérification TDR", "Dépôt DOCX/PDF, classement du corpus, top 3, arbitrage "
             "Qwen, verdict en trois cas", "Réalisé"],
            ["Analyse de rapport", "Dépôt, score hybride, top 10 sources, analyse de "
             "5 sources, passages et verdict contextuel", "Réalisé"],
            ["Restitution", "Sources classées, passages appariés, justification, "
             "documents annotés, pages de détail", "Réalisé"],
            ["Historique", "Recherche, filtres par décision et par mode, pagination, "
             "suppression d'une analyse", "Réalisé"],
            ["Exports", "Export Excel et PDF de la dernière analyse", "Réalisé, limité"],
            ["Administration", "Création et désactivation de comptes, rôles, permissions, "
             "récupération d'accès", "Réalisé"],
            ["Workflow d'alerte", "Alerte, instruction, décision motivée, journalisation",
             "Non réalisé"],
            ["OCR", "Extraction des PDF scannés et score de confiance",
             "Non réalisé"],
            ["Traitement asynchrone", "File de messages et workers", "Non réalisé"],
        ],
        widths=[20, 62, 18],
        caption="Tableau 4 — Inventaire des modules",
        font_size=9,
    )

    h2(doc, "4.2 Vérification d'un TDR — mode « doublon »")
    p(
        doc,
        "Le parcours TDR a été profondément remanié dans la branche évaluée. L'ancien arbitrage "
        "par seuil a été remplacé par une chaîne de récupération documentaire suivie d'un "
        "arbitrage métier par le modèle Qwen3.6-35B, servi par un fournisseur distant "
        "compatible avec l'API OpenAI.",
    )
    figure(doc, FIG / "parcours_tdr.png",
           "Parcours de vérification d'un TDR : recherche documentaire puis arbitrage métier.",
           width_cm=16.2, number=1)

    h3(doc, "4.2.1 Déroulement du traitement")
    numbered(doc, [
        ("Dépôt et validation. ", "L'utilisateur sélectionne un fichier DOCX ou PDF. Django "
         "vérifie l'extension, enregistre une copie dans le dossier média, puis transmet le "
         "fichier à l'API."),
        ("Extraction. ", "Les paragraphes non vides et les tableaux du document sont extraits. "
         "Les cellules d'une même ligne sont jointes par une barre verticale, ce qui conserve "
         "la structure des tableaux administratifs."),
        ("Nettoyage. ", "Le texte est normalisé (NFKC), les espaces insécables et les retours "
         "à la ligne sont traités, les espaces multiples sont réduits."),
        ("Classement du corpus. ", "Le texte candidat est comparé aux 120 documents de "
         "référence, TDR et rapports confondus, par TF-IDF (30 %) et similarité sémantique "
         "(70 %). Ce classement sert uniquement à retrouver les références candidates."),
        ("Sélection. ", "Les trois références les mieux classées sont retenues et transmises "
         "au modèle, sous forme d'extraits bornés à 2 200 caractères chacune."),
        ("Arbitrage. ", "Qwen compare l'objet, la problématique, les objectifs, les activités, "
         "la zone, la population cible, la période, la méthode et les livrables. Il renvoie un "
         "objet JSON unique : verdict, niveau de correspondance, confiance, référence retenue, "
         "points communs, différences, preuves et recommandation."),
        ("Garde-fous. ", "Le moteur vérifie la cohérence entre le verdict et la référence citée, "
         "écarte toute référence absente de la liste autorisée et corrige les contradictions "
         "textuelles manifestes avant restitution."),
        ("Enregistrement. ", "Le résultat complet est conservé dans l'analyse et affiché dans "
         "l'historique et la page de détail."),
    ])

    h3(doc, "4.2.2 Les trois niveaux de conclusion")
    table(
        doc,
        ["Verdict", "Signification métier", "Conséquence pour l'agent"],
        [
            ["Forte correspondance", "Le TDR reprend la même étude ou une étude quasi identique, "
             "malgré une reformulation", "Le TDR n'est pas retenu en l'état ; vérification de la "
             "référence citée"],
            ["Correspondance partielle", "Des dimensions importantes se recoupent, mais des "
             "différences subsistent (zone, méthode, livrables)", "Analyse approfondie et "
             "décision motivée de l'agent"],
            ["Aucune étude pertinente", "Aucune des références examinées ne présente de "
             "correspondance métier suffisante", "Le sujet peut poursuivre son processus"],
        ],
        widths=[22, 45, 33],
        caption="Tableau 5 — Niveaux de conclusion du moteur TDR",
    )
    p(
        doc,
        "Une zone géographique différente n'exclut pas une correspondance partielle si les "
        "objectifs et la démarche se recoupent réellement. À l'inverse, une simple proximité "
        "de rédaction ou de vocabulaire générique ne suffit pas à conclure à un doublon.",
    )

    h3(doc, "4.2.3 Comportement en cas d'indisponibilité")
    p(
        doc,
        "Si le fournisseur LLM est injoignable, renvoie une réponse vide ou un JSON "
        "inexploitable après trois tentatives, l'API répond par une erreur 503 explicitement "
        "qualifiée. Aucun verdict n'est fabriqué à partir des seuls scores de recherche. Ce "
        "choix évite de présenter une décision métier non fondée. Le cas particulier du délai "
        "dépassé côté proxy (HTTP 524) est détecté et expliqué à l'utilisateur, avec invitation "
        "à relancer après au moins deux minutes.",
    )
    callout(
        doc,
        "Point d'attention",
        "Ce parcours place de fait le modèle de langage au centre de la décision métier, alors "
        "que le cahier des charges prévoyait un cœur déterministe et un LLM cantonné à l'aide à "
        "la lecture. Cet écart de conception est assumé dans la branche évaluée ; il est "
        "documenté au chapitre 7 et devra être arbitré avant mise en production.",
        kind="warn",
    )

    h2(doc, "4.3 Analyse d'un rapport — mode « plagiat »")
    p(
        doc,
        "Le parcours des rapports conserve le moteur historique fondé sur les scores et les "
        "seuils, complété par une analyse des passages et un moteur contextuel. Il compare le "
        "rapport reçu aux 60 rapports du corpus.",
    )
    figure(doc, FIG / "parcours_rapport.png",
           "Parcours d'analyse d'un rapport : scores, passages, contexte et décision.",
           width_cm=16.2, number=2)
    numbered(doc, [
        ("Comparaison documentaire. ", "TF-IDF et embeddings sont calculés pour chaque rapport "
         "de référence. Le score hybride combine 30 % de lexical et 70 % de sémantique."),
        ("Présélection. ", "Les dix meilleures sources sont classées ; les cinq premières font "
         "l'objet d'une analyse approfondie."),
        ("Analyse des passages. ", "Chaque document est découpé en paragraphes, puis en groupes "
         "de phrases limités à 1 200 caractères. Un passage n'est retenu que si sa similarité "
         "sémantique atteint 0,68 et si un recouvrement thématique réel est constaté, sauf "
         "paraphrase très forte."),
        ("Agrégation. ", "La moyenne des similarités des passages est pondérée par la racine "
         "carrée de la couverture, afin qu'un seul passage isolé ne suffise pas à produire un "
         "score élevé."),
        ("Analyse contextuelle. ", "Neuf dimensions métier sont comparées et pondérées : objet, "
         "secteur, activités, zone, objectifs, résultats, population, période et méthodologie. "
         "Une divergence forte sur l'objet ou la zone peut neutraliser une proximité de "
         "rédaction."),
        ("Décision. ", "Le score du meilleur groupe de passages est comparé au seuil choisi par "
         "l'agent (55 % par défaut). En dessous du seuil, la décision est DIFFERENT ; au-dessus, "
         "le verdict contextuel détermine SIMILAIRE ou À EXAMINER."),
        ("Restitution. ", "Les passages du candidat et de la source sont surlignés, et un "
         "document Word ou PDF annoté peut être téléchargé."),
    ])

    h2(doc, "4.4 Registre de référence et indexation")
    p(
        doc,
        "Le registre est matérialisé par le modèle StudyDocument. Il conserve la fiche "
        "structurée de l'étude (titre, objet, périmètre géographique, secteur, résultats "
        "attendus, structure commanditaire, année, budget, statut, type), le chemin du fichier, "
        "le texte extrait et nettoyé, l'empreinte du contenu, le vecteur d'embedding et la date "
        "d'indexation.",
    )
    p(
        doc,
        "L'indexation est idempotente. Au démarrage, l'API applique les migrations, lit les "
        "120 fichiers du corpus, calcule les embeddings manquants et ignore les documents dont "
        "l'empreinte et le modèle d'embedding n'ont pas changé. Une réindexation forcée reste "
        "possible par commande. Un document candidat n'est jamais ajouté automatiquement au "
        "registre : c'est une garantie contre la pollution du corpus de comparaison.",
    )

    h2(doc, "4.5 Restitution, historique et exports")
    p(
        doc,
        "La page de détail restitue le verdict, le niveau de confiance, la référence retenue, "
        "les points communs, les différences, les preuves et la recommandation. En mode rapport, "
        "elle affiche en outre les scores, la couverture, le verdict contextuel par source et les "
        "passages signalés. Pour un TDR, les scores de recherche ne sont volontairement pas "
        "présentés comme des preuves : ils ne servent qu'à la récupération.",
    )
    bullets(doc, [
        ("Historique. ", "Chaque utilisateur ne voit que ses propres analyses. La recherche "
         "porte sur le nom du document et la source ; les filtres couvrent la décision et le "
         "mode ; la pagination est fixée à dix lignes."),
        ("Documents annotés. ", "Les passages problématiques sont colorés en rouge dans une "
         "copie Word ; pour un PDF, un nouveau PDF lisible est généré avec les passages en "
         "rouge, sans modifier l'original."),
        ("Exports. ", "Un export Excel et un export PDF restituent les informations principales "
         "de la dernière analyse et les sources proches."),
        ("Suppression. ", "Une analyse peut être retirée de l'historique, avec son fichier "
         "associé, après confirmation."),
    ])

    h2(doc, "4.6 Administration, rôles et permissions")
    p(
        doc,
        "L'application définit sept permissions métier : vérifier un TDR, analyser un rapport, "
        "consulter l'historique, exporter les résultats, gérer le registre, gérer les "
        "utilisateurs et gérer les paramètres. Deux groupes sont créés par migration : "
        "Utilisateur, qui reçoit les quatre premières, et Administrateur, qui reçoit toutes les "
        "permissions.",
    )
    p(
        doc,
        "La console d'administration permet de créer un compte, de l'activer ou de le "
        "désactiver, de créer des rôles, d'attribuer des permissions et de changer le rôle d'un "
        "utilisateur. Deux garde-fous empêchent un administrateur de se retirer lui-même son "
        "accès. Une procédure de récupération existe lorsqu'aucun administrateur actif ne "
        "subsiste ; elle est conditionnée par le mode DEBUG ou un indicateur dédié.",
    )

    h2(doc, "4.7 Comptes, authentification et sécurité d'accès")
    p(
        doc,
        "L'accès est nominatif. Les vues métier sont protégées par login_required et par un "
        "contrôle de permission explicite. Le détail, la suppression et le téléchargement d'une "
        "analyse sont filtrés sur l'utilisateur connecté, ce qui empêche l'accès à l'analyse "
        "d'un tiers par changement d'identifiant dans l'URL. Les chemins de fichiers sont "
        "résolus puis vérifiés comme restant dans le dossier autorisé, afin de prévenir les "
        "traversées de répertoire.",
    )
    p(
        doc,
        "La réinitialisation du mot de passe repose sur un jeton signé envoyé par e-mail. Si la "
        "configuration SMTP est incomplète, l'application affiche un message explicite au lieu "
        "d'échouer silencieusement. Les paramètres sensibles sont lus dans le fichier "
        "d'environnement et ne sont pas versionnés.",
    )

    h2(doc, "4.8 Interface et expérience utilisateur")
    p(
        doc,
        "L'interface repose sur des gabarits Django rendus côté serveur, sans application "
        "monopage, conformément à la contrainte de légèreté. Elle comprend une barre latérale "
        "de navigation, un tableau de bord, des indicateurs de volume, un thème clair ou sombre "
        "mémorisé localement et une mise en page adaptative. La page d'analyse RAG affiche une "
        "progression par étapes et un chronomètre ; cette progression est indicative, le serveur "
        "ne transmettant pas encore l'avancement réel.",
    )

    h2(doc, "4.9 API exposée")
    table(
        doc,
        ["Route", "Méthode", "Rôle", "Réponse principale"],
        [
            ["/", "GET", "Identité du service", "Service, statut, version"],
            ["/api/health", "GET", "Santé de l'API", "Modèle, chemins, volumes indexés, cache"],
            ["/api/detect/{kind}", "POST", "Détection plagiat ou doublon", "Décision, scores, "
             "sources, passages, durée"],
            ["/api/compare", "POST", "Comparaison directe de deux fichiers", "Scores, couverture, "
             "nombre de passages"],
            ["/api/tdr-rag/analyze", "POST", "Arbitrage RAG d'un TDR", "Verdict, références "
             "examinées, justification"],
        ],
        widths=[24, 10, 26, 40],
        caption="Tableau 6 — Routes de l'API FastAPI",
        font_size=9,
        align_center=[1],
    )

    # ------------------------------------------------------------------
    h1(doc, "5. Architecture réalisée")
    p(
        doc,
        "L'architecture effective est plus simple que la cible du cahier des charges : elle "
        "est synchrone, sans file de messages ni stockage objet. Elle n'en reste pas moins "
        "découpée en quatre couches, ce qui permet d'isoler les traitements et de faire évoluer "
        "les moteurs sans réécrire l'interface.",
    )
    figure(doc, FIG / "architecture.png",
           "Architecture applicative réalisée : présentation, services, moteurs et données.",
           width_cm=16.5, number=3)

    h2(doc, "5.1 Composants et technologies")
    table(
        doc,
        ["Composant", "Technologie", "Rôle effectif"],
        [
            ["Interface web", "Django 5.x, gabarits, CSS et JavaScript minimal",
             "Parcours métier, tableau de bord, historique, administration"],
            ["API", "FastAPI 2.0.0, Uvicorn", "Extraction, scoring, arbitrage, orchestration"],
            ["Base de données", "PostgreSQL 16", "Registre, analyses, utilisateurs et droits"],
            ["Recherche lexicale", "scikit-learn, TF-IDF unigrammes et bigrammes",
             "Proximité de vocabulaire"],
            ["Recherche sémantique", "Sentence-Transformers, MiniLM multilingue L12-v2",
             "Proximité de sens, paraphrase"],
            ["Arbitrage TDR", "Qwen3.6-35B, API compatible OpenAI",
             "Verdict métier expliqué sur les trois meilleures références"],
            ["Extraction", "python-docx, pypdf", "Texte des DOCX et des PDF natifs"],
            ["Exports", "openpyxl, ReportLab", "Fichiers Excel et PDF"],
        ],
        widths=[20, 40, 40],
        caption="Tableau 7 — Composants techniques",
        font_size=9,
    )

    h2(doc, "5.2 Chaîne de traitement")
    p(
        doc,
        "Le flux nominal s'établit ainsi : dépôt du document, extraction du texte, nettoyage, "
        "vectorisation lexicale et sémantique, classement des références, analyse fine, "
        "restitution et persistance. Les modèles d'embedding sont chargés une seule fois par "
        "processus. Les matrices TF-IDF du corpus sont construites au démarrage et conservées "
        "en mémoire, ce qui évite de recalculer l'index à chaque requête.",
    )
    p(
        doc,
        "Les limites de cette architecture sont connues : le temps de réponse dépend du "
        "fournisseur LLM pour les TDR, le chargement initial du modèle prend plusieurs dizaines "
        "de secondes, et deux processus Uvicorn ne partagent pas le cache. Ces points sont "
        "traités dans le dossier de conception technique.",
    )

    # ------------------------------------------------------------------
    h1(doc, "6. Taux de réalisation du projet")
    h2(doc, "6.1 Méthode d'évaluation")
    p(
        doc,
        "Le taux de réalisation présenté ici est une auto-évaluation d'ingénierie, établie par "
        "revue du code et confrontation au cahier des charges. Il ne résulte pas d'une campagne "
        "de tests, aucune métrique de précision ou de rappel n'étant disponible à ce jour. "
        "Chaque élément est noté selon une échelle à cinq niveaux, puis pondéré.",
    )
    table(
        doc,
        ["Niveau", "Signification", "Exemple de preuve attendue"],
        [
            ["100 %", "Fonction complète, conforme et vérifiable", "Parcours testé de bout en bout"],
            ["75 %", "Fonction utilisable, quelques compléments attendus", "Écran opérationnel, "
             "cas limites non traités"],
            ["50 %", "Fonction partielle, socle présent", "Modèle ou service en place, interface "
             "ou automatisation incomplète"],
            ["25 %", "Amorce technique seulement", "Champs, modèle ou ébauche sans usage réel"],
            ["0 %", "Absent", "Aucun code ni écran"],
        ],
        widths=[10, 45, 45],
        caption="Tableau 8 — Échelle de notation",
        align_center=[0],
    )
    p(
        doc,
        "Le taux global combine quatre axes : exigences fonctionnelles (45 %), composants "
        "techniques (30 %), lots du phasage (15 %) et qualité, recette et documentation (10 %). "
        "La formule appliquée est la moyenne pondérée des taux d'axe.",
    )

    h2(doc, "6.2 Synthèse des taux")
    figure(doc, FIG / "taux_axes.png",
           "Taux de réalisation par axe d'évaluation.", width_cm=15.4, number=4)
    table(
        doc,
        ["Axe", "Poids", "Taux", "Contribution au taux global"],
        [
            ["Exigences fonctionnelles", "45 %", f"{fr(d.EF_RATE)} %", f"{fr(0.45 * d.EF_RATE)} points"],
            ["Composants techniques", "30 %", f"{fr(d.TECH_RATE)} %", f"{fr(0.30 * d.TECH_RATE)} points"],
            ["Lots du phasage", "15 %", f"{fr(d.LOT_RATE)} %", f"{fr(0.15 * d.LOT_RATE)} points"],
            ["Qualité et recette", "10 %", f"{fr(d.QUALITY_RATE)} %", f"{fr(0.10 * d.QUALITY_RATE)} points"],
            ["Taux global", "100 %", f"{fr(d.GLOBAL_RATE)} %", f"{fr(d.GLOBAL_RATE)} points"],
        ],
        widths=[42, 14, 18, 26],
        caption="Tableau 9 — Calcul du taux global",
        align_center=[1, 2, 3],
        first_col_bold=True,
    )
    p(
        doc,
        "Le résultat s'établit à " + fr(d.GLOBAL_RATE) + " %. Ce chiffre doit être lu avec "
        "deux nuances importantes : le cœur de détection atteint " + fr(d.CORE_RATE) + " %, "
        "tandis que l'industrialisation et la mise en service restent à " +
        fr(d.INDUSTRIAL_RATE) + " %. Autrement dit, le projet sait détecter, mais il n'est pas "
        "encore en état d'être exploité en production.",
    )

    h2(doc, "6.3 Réalisation des exigences fonctionnelles")
    table(
        doc,
        ["Réf.", "Exigence", "Priorité", "Taux", "Constat"],
        [
            [row[0], row[1], row[2], f"{row[4]} %", row[5]]
            for row in d.EF
        ],
        widths=[8, 27, 12, 8, 45],
        caption="Tableau 10 — Évaluation des exigences fonctionnelles",
        font_size=8.5,
        align_center=[0, 2, 3],
    )
    p(
        doc,
        "Le taux pondéré des exigences fonctionnelles est de " + fr(d.EF_RATE) + " %. Les "
        "exigences essentielles atteignent " + fr(d.ESSENTIAL_RATE) + " %, les importantes " +
        fr(d.IMPORTANT_RATE) + " % et la seule exigence souhaitable " +
        fr(d.DESIRABLE_RATE) + " %. Le détail des justifications et des preuves figure dans le "
        "rapport d'avancement (livrable 05).",
    )

    h2(doc, "6.4 Réalisation par lot")
    figure(doc, FIG / "taux_lots.png",
           "Avancement par lot du phasage du cahier des charges.", width_cm=15.4, number=5)
    table(
        doc,
        ["Lot", "Poids", "Taux", "Situation"],
        [
            [row[0], f"{row[2]} %", f"{row[3]} %", row[4]]
            for row in d.LOTS
        ],
        widths=[20, 9, 9, 62],
        caption="Tableau 11 — Avancement par lot",
        font_size=9,
        align_center=[1, 2],
    )
    p(
        doc,
        "Le lot 1 est le plus avancé, car il porte la valeur métier immédiate et a concentré "
        "l'essentiel des développements récents. Le lot 3 reste le plus en retard : le tableau "
        "de bord existe, mais le workflow de décision motivée, qui conditionne la traçabilité "
        "attendue par les corps de contrôle, n'est pas implémenté.",
    )

    h2(doc, "6.5 Répartition du périmètre réalisé")
    figure(doc, FIG / "taux_perimetre.png",
           "Répartition du périmètre : cœur de détection, socle documentaire, industrialisation.",
           width_cm=14.6, number=6)
    bullets(doc, [
        ("Cœur de détection — " + fr(d.CORE_RATE) + " %. ", "Les algorithmes de recherche, de "
         "comparaison, d'analyse des passages, d'explicabilité et l'arbitrage RAG sont en place "
         "et cohérents entre eux."),
        ("Socle documentaire — " + fr(d.SOCLE_RATE) + " %. ", "Le registre, l'extraction DOCX "
         "et PDF natif, le nettoyage et l'indexation sont opérationnels ; l'OCR et les "
         "référentiels fermés manquent."),
        ("Industrialisation — " + fr(d.INDUSTRIAL_RATE) + " %. ", "Traitement asynchrone, "
         "stockage objet, workflow, audit, tests et souveraineté d'hébergement restent à "
         "traiter."),
    ])

    # ------------------------------------------------------------------
    h1(doc, "7. Écarts par rapport au cahier des charges")
    p(
        doc,
        "Les écarts ci-dessous ne sont pas des oublis de documentation : ils correspondent à "
        "des choix de prototype ou à des travaux non engagés. Ils sont classés par incidence "
        "sur la valeur du produit.",
    )
    table(
        doc,
        ["Écart", "Incidence", "Traitement recommandé"],
        [
            ["Aucun OCR ni score de confiance d'extraction",
             "Les PDF scannés entrent sans texte exploitable et produisent un faux négatif "
             "silencieux", "Intégrer Tesseract puis PaddleOCR, stocker un score de confiance et "
             "un statut « non vérifiable »"],
            ["Embeddings stockés en JSON, sans pgvector",
             "Recherche vectorielle en mémoire, limitée en volume et sans index HNSW",
             "Migrer vers pgvector et un index adapté avant montée en charge"],
            ["Arbitrage TDR confié au LLM",
             "Décision non strictement reproductible, contraire à la règle du cœur déterministe",
             "Conserver le RAG comme aide à la lecture et rétablir un score déterministe comme "
             "base de décision"],
            ["Modèle distant via tunnel, fichiers sur disque local",
             "Contredit l'exigence d'hébergement souverain et la séparation du stockage",
             "Déployer le modèle sur l'infrastructure nationale et un stockage objet compatible S3"],
            ["Pas de traitement asynchrone",
             "Requêtes longues, risque d'expiration côté proxy, pas de reprise sur erreur",
             "Introduire Celery et une file de messages, avec suivi de tâche"],
            ["Pas de workflow alerte/décision ni de journal d'audit",
             "Traçabilité incomplète, décision humaine non formalisée",
             "Créer les entités Alerte, Décision et Journal, avec chaînage d'empreintes"],
            ["Référentiels secteur et géographie en texte libre",
             "Pré-filtrage impossible et harmonisation des libellés non garantie",
             "Charger les nomenclatures de la Direction générale du budget"],
            ["Pas de pré-filtrage par secteur, zone et année",
             "Comparaison sur tout le corpus, davantage de faux positifs et temps de calcul plus long",
             "Implémenter le filtrage avant la similarité sémantique"],
            ["Liste blanche non branchée sur le moteur",
             "Les passages administratifs récurrents peuvent être signalés à tort",
             "Filtrer les passages whitelistés dans l'analyse par passages"],
            ["Exports limités à la dernière analyse",
             "Pas d'export d'un dossier ou d'un ensemble d'analyses pour l'audit",
             "Exporter une sélection et produire des statistiques agrégées"],
            ["Aucun test automatisé ni métrique de qualité",
             "La performance réelle des moteurs n'est pas démontrée",
             "Constituer un jeu de recette étiqueté et mesurer précision, rappel et faux positifs"],
        ],
        widths=[30, 36, 34],
        caption="Tableau 12 — Écarts et mesures correctives",
        font_size=8.5,
    )

    # ------------------------------------------------------------------
    h1(doc, "8. Sécurité et protection des données")
    table(
        doc,
        ["Contrôle", "État", "Observation"],
        [
            ["Authentification nominative", "En place", "Django auth, sessions, login requis"],
            ["Gestion des rôles et permissions", "En place", "7 permissions, 2 groupes, console "
             "d'administration"],
            ["Isolation des analyses par utilisateur", "En place", "Filtrage sur user dans les "
             "vues de détail, de suppression et de téléchargement"],
            ["Protection contre les traversées de répertoire", "En place", "Résolution puis "
             "vérification du chemin dans la racine autorisée"],
            ["Fichiers temporaires", "En place", "TemporaryDirectory et noms de fichiers assainis"],
            ["Protection CSRF", "En place", "Middleware Django et jeton dans les formulaires"],
            ["Secrets hors du dépôt", "En place", "Variables d'environnement, fichier .env ignoré"],
            ["Chiffrement au repos et en transit", "Absent", "Ni TLS applicatif, ni chiffrement "
             "des fichiers ou de la base"],
            ["Piste d'audit inviolable", "Absent", "Historique métier seulement"],
            ["Cloisonnement par structure", "Absent", "Toutes les références sont visibles des "
             "utilisateurs habilités"],
            ["Sauvegarde et plan de reprise", "Non documenté", "À formaliser avant mise en service"],
        ],
        widths=[34, 16, 50],
        caption="Tableau 13 — Contrôles de sécurité",
        font_size=9,
        align_center=[1],
    )

    # ------------------------------------------------------------------
    h1(doc, "9. Limites connues et risques résiduels")
    bullets(doc, [
        ("Corpus interne uniquement. ", "Un plagiat provenant d'une source externe n'est pas "
         "détecté ; l'outil ne constitue pas une preuve d'originalité absolue."),
        ("Risque de faux positifs. ", "Deux études légitimes sur le même secteur peuvent "
         "partager un vocabulaire et une structure ; les seuils doivent être calibrés et la "
         "décision rester humaine."),
        ("Dépendance au fournisseur LLM. ", "Une indisponibilité du service distant bloque le "
         "verdict TDR ; le tunnel utilisé n'offre pas de garantie de service."),
        ("Reproductibilité partielle. ", "À température nulle, un modèle génératif peut encore "
         "varier ; la décision n'est pas strictement déterministe."),
        ("Qualité de l'extraction. ", "Les tableaux complexes, les en-têtes et les documents "
         "scannés peuvent produire un texte incomplet sans signalement."),
        ("Absence de mesures. ", "Sans jeu de recette étiqueté, aucune affirmation de performance "
         "n'est possible ; les seuils actuels sont des paramètres de prototype."),
        ("Adhésion des contributeurs. ", "Sans obligation réglementaire de dépôt, le registre "
         "risque de rester peu alimenté, ce qui limite mécaniquement la détection."),
    ])
    p(
        doc,
        "Ces limites sont cohérentes avec le positionnement du cahier des charges : l'outil "
        "signale et documente, il ne sanctionne pas. Elles doivent être explicitées dans la "
        "documentation utilisateur et dans la communication institutionnelle.",
    )

    # ------------------------------------------------------------------
    h1(doc, "10. Conclusion et recommandations")
    p(
        doc,
        "Le projet a franchi l'étape du prototype démontrable. Les deux parcours métier "
        "existent, le registre est indexé, les résultats sont expliqués et conservés, et "
        "l'administration des comptes est opérationnelle. Le taux de réalisation global de " +
        fr(d.GLOBAL_RATE) + " % traduit toutefois un déséquilibre : la valeur algorithmique est "
        "là, l'industrialisation ne l'est pas.",
    )
    p(
        doc,
        "Pour une restitution académique, le projet est défendable sur le plan de la conception "
        "et de la démonstration fonctionnelle. Pour une mise en service dans l'administration, "
        "il reste conditionné à la levée des réserves de sécurité, de traçabilité et de "
        "qualité.",
    )
    table(
        doc,
        ["Priorité", "Action", "Effet attendu"],
        [
            ["P0 — bloquant", "Tests de recette étiquetés et mesure précision/rappel",
             "Preuve de performance et calibration des seuils"],
            ["P0 — bloquant", "Workflow alerte, décision motivée et journal d'audit",
             "Traçabilité exigée par les corps de contrôle"],
            ["P0 — bloquant", "OCR et statut « non vérifiable »",
             "Suppression des faux négatifs silencieux"],
            ["P1 — majeur", "Décision TDR déterministe, LLM en aide à la lecture",
             "Reproductibilité et conformité au cahier des charges"],
            ["P1 — majeur", "Traitement asynchrone et suivi de tâche",
             "Robustesse sur les documents volumineux"],
            ["P1 — majeur", "Référentiels fermés et pré-filtrage secteur / zone / année",
             "Précision de la détection et réduction des faux positifs"],
            ["P2 — important", "pgvector, stockage objet, hébergement souverain",
             "Passage à l'échelle et conformité"],
            ["P2 — important", "Exports de sélections et statistiques d'économies",
             "Pilotage et justification budgétaire"],
        ],
        widths=[16, 46, 38],
        caption="Tableau 14 — Feuille de route recommandée",
        font_size=9,
    )

    # ------------------------------------------------------------------
    h1(doc, "Annexe A — Inventaire des écrans et des routes", new_page=True)
    table(
        doc,
        ["Route", "Écran ou action", "Accès"],
        [
            ["/connexion/", "Connexion", "Public"],
            ["/inscription/", "Création de compte", "Public"],
            ["/mot-de-passe-oublie/", "Demande de réinitialisation", "Public"],
            ["/mot-de-passe-oublie/envoye/", "Confirmation d'envoi", "Public"],
            ["/mot-de-passe-reinitialiser/<uid>/<token>/", "Saisie du nouveau mot de passe",
             "Public, jeton valide"],
            ["/mot-de-passe-reinitialise/", "Confirmation de réinitialisation", "Public"],
            ["/deconnexion/", "Déconnexion", "Authentifié"],
            ["/mon-compte/", "Changement de mot de passe", "Authentifié"],
            ["/", "Tableau de bord", "Authentifié"],
            ["/reception/", "Vérification d'un TDR", "Permission can_verify_tdr"],
            ["/analyse-tdr-rag/", "Analyse TDR RAG complet", "Permission can_verify_tdr"],
            ["/analyser/", "Nouvelle analyse (TDR ou rapport)", "Permission can_analyze_report"],
            ["/resultats/", "Historique complet", "Permission can_view_history"],
            ["/analyse/<id>/", "Détail d'une analyse", "Propriétaire de l'analyse"],
            ["/analyse/<id>/supprimer/", "Suppression d'une analyse", "Propriétaire"],
            ["/analyse/<id>/telecharger/", "Document annoté", "Propriétaire"],
            ["/analyse/<id>/rapport/", "Association d'un rapport à un TDR", "Permission can_analyze_report"],
            ["/reference/<id>/ouvrir/", "Ouverture d'un document de référence", "Authentifié"],
            ["/export/excel/", "Export Excel", "Permission can_export_results"],
            ["/export/pdf/", "Export PDF", "Permission can_export_results"],
            ["/administration/", "Console d'administration", "Administrateur"],
            ["/administration/utilisateur/<id>/", "Fiche utilisateur", "Administrateur"],
            ["/administration/utilisateur/<id>/supprimer/", "Désactivation d'un compte",
             "Administrateur"],
            ["/administration/recuperation/", "Récupération d'accès", "Authentifié, sans "
             "administrateur actif"],
        ],
        widths=[38, 38, 24],
        caption="Tableau 15 — Routes applicatives",
        font_size=8.5,
    )

    h1(doc, "Annexe B — Fichiers de référence")
    table(
        doc,
        ["Fichier ou dossier", "Responsabilité"],
        [
            ["api/app.py", "API FastAPI, extraction, scoring, orchestration des parcours"],
            ["src/tdr_rag/independent_engine.py", "Moteur RAG TDR, appel LLM et garde-fous"],
            ["src/similarity/", "TF-IDF, embeddings, gestion du modèle, moteur contextuel"],
            ["src/passages/passage_engine.py", "Découpage et comparaison des passages"],
            ["src/indexing/reference_index.py", "Indexation et lecture du corpus de référence"],
            ["src/extraction/extract_docx.py", "Extraction des documents DOCX"],
            ["frontend/detector/", "Modèles, vues, formulaires, permissions et routes Django"],
            ["frontend/templates/", "19 gabarits d'interface"],
            ["frontend/detector/migrations/", "4 migrations, dont rôles et index de référence"],
            ["donnees/", "Corpus de 120 documents et métadonnées"],
            ["modeles/", "Modèle d'embedding local (466 Mo)"],
        ],
        widths=[42, 58],
        caption="Tableau 16 — Fichiers de référence",
        font_size=9,
    )

    p(doc, "Fin du dossier de restitution.", italic=True, align="center", size=9, color=None)

    return save(doc, OUT)


if __name__ == "__main__":
    print(build())
