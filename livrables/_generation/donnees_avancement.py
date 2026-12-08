"""Matrice d'évaluation du projet TDRDOC-SCAN.

Source unique des taux cités dans les livrables. L'évaluation est une
auto-évaluation d'ingénierie fondée sur la revue du code au 2 novembre 2026
(commit 01d8908), et non sur une campagne de tests exécutée.
"""
from __future__ import annotations

REFERENCE = "commit 01d8908 — 2 novembre 2026"
BRANCHE = "feature/ollama-optimization-admin-testv1"

# (référence, libellé, priorité, poids, score, justification)
EF = [
    ("EF-01", "Déposer une fiche d'étude structurée et ses documents",
     "Essentielle", 3, 60,
     "Modèle StudyDocument complet et indexation des 120 documents ; pas d'écran de saisie "
     "de fiche, dépôt limité à l'analyse d'un fichier et à l'administration Django."),
    ("EF-02", "Ingérer des documents hétérogènes (Word, PDF natif, PDF scanné)",
     "Essentielle", 3, 60,
     "DOCX et PDF texte pris en charge ; aucun OCR, donc les scans sont inexploitables "
     "sans que l'interface les signale comme non vérifiables."),
    ("EF-03", "Calculer un score de similarité sémantique avec le registre",
     "Essentielle", 3, 85,
     "TF-IDF, embeddings et score hybride opérationnels ; pré-filtrage par secteur, "
     "zone et année non implémenté, comparaison sur la totalité du corpus."),
    ("EF-04", "Calculer un taux de recouvrement et détecter la paraphrase",
     "Essentielle", 3, 85,
     "Analyse par passages, seuil sémantique, filtre thématique et couverture ; "
     "pas d'empreintes MinHash/LSH pour la copie littérale."),
    ("EF-05", "Restituer les sources et les passages en cause",
     "Essentielle", 3, 90,
     "Sources classées, passages appariés, surlignage HTML, export Word/PDF annoté "
     "et justification textuelle du verdict."),
    ("EF-06", "Fixer et paramétrer des seuils par secteur",
     "Essentielle", 3, 35,
     "Seuil du rapport modifiable par analyse (1 à 100 %) ; aucun seuil persistant, "
     "aucune calibration ni ventilation par secteur."),
    ("EF-07", "Faire circuler l'alerte dans un workflow avec décision motivée",
     "Essentielle", 3, 15,
     "Aucune entité Alerte ni Décision ; seule la décision automatique est stockée "
     "dans Analysis. Pas de file d'instruction ni de motivation humaine."),
    ("EF-08", "Gérer les droits d'accès par profil et périmètre organisationnel",
     "Importante", 2, 60,
     "Groupes Utilisateur/Administrateur, 7 permissions métier et console "
     "d'administration ; pas de cloisonnement par structure."),
    ("EF-09", "Exporter les rapports et statistiques (PDF, Excel)",
     "Importante", 2, 70,
     "Exports PDF et Excel fonctionnels, limités à la dernière analyse de "
     "l'utilisateur ; pas d'export de statistiques ni de sélection multiple."),
    ("EF-10", "Tracer intégralement les opérations (piste d'audit)",
     "Importante", 2, 30,
     "Historique horodaté des analyses et durée de traitement ; ni journal "
     "d'audit en écriture seule, ni traçage des consultations et décisions."),
    ("EF-11", "S'interfacer par API avec les systèmes existants",
     "Souhaitable", 1, 40,
     "API FastAPI documentée et exploitable en interne ; aucune interface avec "
     "la chaîne budgétaire ou les plateformes de marchés."),
]

# (lot, contenu, poids, score, commentaire)
LOTS = [
    ("Lot 0 — Socle", "Registre, modèle de données, référentiels, ingestion et OCR",
     25, 60,
     "Registre, indexation et ingestion DOCX/PDF natif réalisés ; OCR et référentiels "
     "fermés absents."),
    ("Lot 1 — Doublon", "Moteur sémantique, pré-filtrage, restitution",
     25, 75,
     "Moteur hybride, arbitrage RAG et restitution livrés ; pré-filtrage et seuils "
     "par secteur manquants."),
    ("Lot 2 — Plagiat", "Empreintes, similarité au niveau des passages, liste blanche",
     25, 65,
     "Passages et paraphrase opérationnels, liste blanche non branchée sur le moteur."),
    ("Lot 3 — Workflow", "Décision motivée, tableau de bord",
     15, 30,
     "Tableau de bord d'activité livré ; workflow de décision et indicateurs "
     "d'économies absents."),
    ("Lot 4 — Intégrations", "Chaîne budgétaire, plateformes de marchés",
     10, 10,
     "Aucune intégration externe ; API interne disponible comme base de départ."),
]

# (composant, poids, score, commentaire)
TECH = [
    ("Interface web Django (parcours, gabarits, thème)", 8, 95,
     "19 gabarits, navigation complète, thème clair/sombre."),
    ("API FastAPI (endpoints, validation, erreurs)", 7, 90,
     "4 routes métier, validation des formats, codes 400/404/409/503."),
    ("Registre PostgreSQL et modèle StudyDocument", 8, 80,
     "Modèle riche, indexation idempotente ; embedding stocké en JSON, pas de pgvector."),
    ("Indexation du corpus et cache d'exécution", 6, 90,
     "Index construit au démarrage, mise en cache des matrices TF-IDF."),
    ("Extraction DOCX (paragraphes et tableaux)", 5, 95,
     "Extraction complète, identifiants canoniques, contrôle des doublons de fichiers."),
    ("Extraction PDF natif", 4, 80,
     "pypdf sur PDF texte ; pas de PDF image."),
    ("OCR et traitement des scans", 5, 0,
     "Absent."),
    ("Nettoyage et normalisation du texte", 4, 95,
     "NFKC, espaces insécables, normalisation des blancs."),
    ("Recherche lexicale TF-IDF", 6, 95,
     "Unigrammes et bigrammes, sublinear_tf, similarité cosinus."),
    ("Embeddings multilingues auto-hébergés", 7, 95,
     "MiniLM-L12-v2 local (466 Mo), vecteurs normalisés."),
    ("Score hybride et classement", 6, 90,
     "Pondération 30/70 paramétrable par variables d'environnement."),
    ("Analyse par passages et paraphrase", 9, 85,
     "Seuils internes, filtre thématique, appariement 1-1, couverture."),
    ("Explicabilité et restitution", 8, 85,
     "Points communs, différences, recommandation, documents annotés."),
    ("Moteur contextuel multi-dimensions", 6, 75,
     "9 dimensions pondérées, verdict et confiance ; dépend de l'extraction par libellés."),
    ("Arbitrage RAG des TDR par LLM", 7, 80,
     "Top 3, prompt contraint, 3 tentatives, garde-fous de cohérence."),
    ("Traitement asynchrone et file de messages", 5, 0,
     "Absent : appels synchrones, timeouts longs."),
    ("Stockage objet MinIO", 3, 0,
     "Absent : fichiers conservés sur le disque local."),
    ("Workflow alerte/décision et journal d'audit", 8, 15,
     "Historique seulement ; ni alerte, ni décision motivée, ni journal inviolable."),
    ("Exports PDF et Excel", 4, 70,
     "Fonctionnels mais limités à la dernière analyse."),
    ("Tableau de bord et indicateurs", 5, 60,
     "Volumes et alertes ; pas d'économies évitées ni de contribution par structure."),
    ("Rôles et permissions", 6, 80,
     "7 permissions, 2 groupes, console d'administration, récupération d'accès."),
    ("Tests automatisés et benchmarks", 6, 10,
     "Aucune suite de tests ; seul un script de connexion au LLM."),
    ("Documentation technique et utilisateur", 4, 75,
     "README, fiches d'implémentation et présent dossier de livrables."),
    ("Souveraineté et hébergement", 5, 40,
     "Modèle d'embeddings local ; LLM distant via tunnel et fichiers sur disque local."),
]

# (item, poids, score, commentaire)
QUALITE = [
    ("Tests unitaires et d'intégration automatisés", 20, 0,
     "Aucun test exécutable dans le dépôt."),
    ("Plan de recette et jeu de cas", 10, 15,
     "Plan rédigé dans ce dossier ; campagne non exécutée."),
    ("Mesures de précision, rappel et faux positifs", 15, 0,
     "Aucune métrique calculée sur le corpus."),
    ("Documentation technique", 15, 80,
     "README, fiches d'implémentation, présent dossier."),
    ("Documentation utilisateur", 15, 80,
     "Manuel utilisateur livré ; formation non réalisée."),
    ("Sécurité applicative", 15, 75,
     "Authentification, permissions, isolation par utilisateur, protections de chemins."),
    ("Journalisation et audit", 10, 20,
     "Historique métier seulement, pas de piste d'audit."),
]

def fr(value, decimals=1):
    """Formate un nombre à la française (virgule décimale)."""
    return f"{value:.{decimals}f}".replace(".", ",")


AXES = [
    ("Exigences fonctionnelles", 45),
    ("Composants techniques", 30),
    ("Lots du phasage", 15),
    ("Qualité et recette", 10),
]


def weighted(rows, score_index=4, weight_index=3):
    total_weight = sum(row[weight_index] for row in rows)
    value = sum(row[weight_index] * row[score_index] for row in rows) / total_weight
    return round(value, 1), total_weight


EF_RATE, EF_WEIGHT = weighted(EF, score_index=4, weight_index=3)
LOT_RATE, LOT_WEIGHT = weighted(LOTS, score_index=3, weight_index=2)
TECH_RATE, TECH_WEIGHT = weighted(TECH, score_index=2, weight_index=1)
QUALITY_RATE, QUALITY_WEIGHT = weighted(QUALITE, score_index=2, weight_index=1)

GLOBAL_RATE = round(
    0.45 * EF_RATE + 0.30 * TECH_RATE + 0.15 * LOT_RATE + 0.10 * QUALITY_RATE, 1
)

ESSENTIAL_RATE = round(sum(r[4] for r in EF[:7]) / 7, 1)
IMPORTANT_RATE = round(sum(r[4] for r in EF[7:10]) / 3, 1)
DESIRABLE_RATE = EF[10][4]

CORE = [r for r in TECH if 8 <= TECH.index(r) <= 14]   # recherche et analyse
CORE_RATE = round(sum(r[1] * r[2] for r in CORE) / sum(r[1] for r in CORE), 1)
SOCLE = [r for r in TECH if TECH.index(r) in (2, 3, 4, 5, 6, 7)]
SOCLE_RATE = round(sum(r[1] * r[2] for r in SOCLE) / sum(r[1] for r in SOCLE), 1)
INDUSTRIAL = [r for r in TECH if TECH.index(r) in (15, 16, 17, 21, 23)]
INDUSTRIAL_RATE = round(
    sum(r[1] * r[2] for r in INDUSTRIAL) / sum(r[1] for r in INDUSTRIAL), 1
)


if __name__ == "__main__":
    print(f"EF           : {EF_RATE} % (poids {EF_WEIGHT})")
    print(f"Lots         : {LOT_RATE} %")
    print(f"Technique    : {TECH_RATE} % (poids {TECH_WEIGHT})")
    print(f"Qualité      : {QUALITY_RATE} %")
    print(f"Global       : {GLOBAL_RATE} %")
    print(f"Essentielles : {ESSENTIAL_RATE} % | Importantes : {IMPORTANT_RATE} %")
    print(f"Cœur         : {CORE_RATE} %")
    print(f"Socle        : {SOCLE_RATE} %")
    print(f"Industrial.  : {INDUSTRIAL_RATE} %")
