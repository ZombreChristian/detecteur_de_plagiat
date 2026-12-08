"""Dossier de conception technique — TDRDOC-SCAN."""
from pathlib import Path

from docx_kit import (add_cover, add_toc, bullets, callout, figure, h1, h2, h3, lead,
                      new_document, numbered, p, save, src, table)

OUT = Path(__file__).resolve().parents[1] / "02_Dossier_de_conception_technique.docx"
FIG = Path(__file__).resolve().parent / "figures"


def build():
    doc = new_document("Conception technique", "TDRDOC-SCAN")

    add_cover(
        doc,
        program="Programme ELITE IT — Administration publique burkinabè",
        project="TDRDOC-SCAN — Registre national des études du PTBA",
        title="Dossier de conception technique",
        subtitle="Architecture, algorithmes, modèle de données et interfaces",
        version="1.0",
        date="Novembre 2026",
        classification="Document technique interne — diffusion restreinte",
        meta=[
            ("Objet", "Description de la conception réellement implémentée"),
            ("Périmètre", "API FastAPI, moteurs de détection, interface Django"),
            ("Branche de référence", "feature/ollama-optimization-admin-testv1"),
            ("Commit de référence", "01d8908 — 2 novembre 2026"),
            ("Auteur", "Équipe projet TDRDOC-SCAN"),
            ("Documents liés", "Dossier de restitution, manuel utilisateur, plan de recette"),
        ],
    )

    add_toc(doc)

    # ------------------------------------------------------------------
    h1(doc, "1. Objet et périmètre", new_page=True)
    p(
        doc,
        "Ce document décrit la conception du prototype TDRDOC-SCAN telle qu'elle est "
        "effectivement implémentée dans la branche évaluée. Il ne présente pas une architecture "
        "cible idéale : il documente les choix réalisés, les paramètres réellement utilisés et "
        "les limites qui en découlent. Les écarts avec le cahier des charges sont signalés au "
        "fil du texte et récapitulés au chapitre 16.",
    )
    p(
        doc,
        "Le périmètre couvre la chaîne complète : ingestion des documents, indexation du "
        "registre, calcul des similarités, analyse des passages, moteur contextuel, arbitrage "
        "RAG des TDR, persistance et restitution. L'interface est décrite dans ses principes et "
        "dans ses contrôles d'accès ; le détail des écrans relève du manuel utilisateur.",
    )
    callout(
        doc,
        "Convention de lecture",
        "Les noms de fichiers, de classes et de variables sont cités tels qu'ils apparaissent "
        "dans le code. Les valeurs numériques correspondent aux paramètres par défaut du dépôt "
        "au commit de référence ; certaines sont modifiables par variables d'environnement.",
        kind="info",
    )

    # ------------------------------------------------------------------
    h1(doc, "2. Vue d'ensemble de l'architecture")
    h2(doc, "2.1 Découpage en couches")
    p(
        doc,
        "L'application est organisée en quatre couches. La couche de présentation est portée par "
        "Django ; elle ne calcule aucune similarité et délègue toute analyse à l'API. La couche "
        "de services expose les routes FastAPI et orchestre les appels. La couche des moteurs "
        "regroupe les traitements de similarité et d'explicabilité. La couche de données réunit "
        "PostgreSQL, le corpus DOCX, le modèle d'embedding local et le fournisseur LLM distant.",
    )
    figure(doc, FIG / "architecture.png",
           "Architecture applicative : couches, services et dépendances.", width_cm=16.5, number=1)
    p(
        doc,
        "Deux processus distincts sont nécessaires : Uvicorn sert l'API sur le port 8000 et "
        "Django sert l'interface sur le port 8001. Cette séparation permet de redémarrer "
        "l'interface sans recharger le modèle d'embedding, dont le chargement initial coûte "
        "plusieurs dizaines de secondes.",
    )

    h2(doc, "2.2 Flux de données")
    numbered(doc, [
        ("Dépôt. ", "Le navigateur envoie un fichier multipart à Django. Le fichier est "
         "contrôlé, copié dans le dossier média, puis transmis à l'API avec un délai d'attente "
         "adapté au mode."),
        ("Extraction. ", "L'API écrit le fichier dans un répertoire temporaire, en extrait le "
         "texte, puis supprime le répertoire."),
        ("Préparation. ", "Le texte est nettoyé et, selon le mode, découpé en passages."),
        ("Recherche. ", "Le corpus indexé est chargé depuis PostgreSQL et mis en cache. Les "
         "scores lexicaux et sémantiques sont calculés, puis fusionnés."),
        ("Analyse fine. ", "En mode rapport, les passages des meilleures sources sont comparés "
         "et le moteur contextuel confronte neuf dimensions métier. En mode TDR, le modèle "
         "distant arbitre les trois meilleures références."),
        ("Décision et restitution. ", "Le verdict, les scores et les justifications sont "
         "assemblés en JSON, renvoyés à Django, enregistrés dans Analysis et affichés."),
    ])

    h2(doc, "2.3 Choix technologiques")
    table(
        doc,
        ["Brique", "Choix retenu", "Justification", "Limite constatée"],
        [
            ["Interface", "Django 5.x, gabarits serveur",
             "Écosystème unique avec l'ORM et l'administration ; pages légères",
             "Interactivité limitée, rechargement complet"],
            ["API", "FastAPI + Uvicorn",
             "Validation simple, documentation automatique, appels synchrones maîtrisés",
             "Pas de file de tâches, requêtes longues bloquantes"],
            ["Base", "PostgreSQL 16",
             "Transactions, contraintes, compétences locales",
             "Embeddings en JSON : pas de recherche vectorielle indexée"],
            ["Lexical", "scikit-learn TF-IDF",
             "Rapide, explicable, aucune dépendance lourde",
             "Aveugle à la paraphrase"],
            ["Sémantique", "Sentence-Transformers MiniLM multilingue",
             "Auto-hébergé, multilingue, 466 Mo, bon compromis CPU",
             "Sensible aux textes très longs, non affiné sur le corpus"],
            ["Arbitrage TDR", "Qwen3.6-35B via API OpenAI compatible",
             "Compréhension métier et justification en langage naturel",
             "Latence, indisponibilité, non-déterminisme résiduel"],
            ["Exports", "openpyxl et ReportLab",
             "Aucune dépendance bureautique côté serveur",
             "Rendus simples, exports limités"],
        ],
        widths=[16, 27, 30, 27],
        caption="Tableau 1 — Choix technologiques et arbitrages",
        font_size=8.5,
    )

    # ------------------------------------------------------------------
    h1(doc, "3. Chaîne d'ingestion documentaire")
    h2(doc, "3.1 Extraction du texte")
    p(
        doc,
        "Deux formats sont acceptés : DOCX et PDF. Un fichier d'un autre format est refusé avec "
        "le code 400. Le nom du fichier est assaini par une expression régulière avant toute "
        "écriture sur disque, puis le document est écrit dans un répertoire temporaire supprimé "
        "à la fin du traitement.",
    )
    p(
        doc,
        "Pour un DOCX, le module python-docx parcourt les paragraphes non vides, puis les "
        "tableaux. Les cellules d'une même ligne sont jointes par une barre verticale, ce qui "
        "conserve la structure des tableaux administratifs (budget, chronogramme, livrables). "
        "Les paragraphes et les lignes de tableau sont ensuite concaténés avec un double saut de "
        "ligne, marqueur utilisé plus tard pour la segmentation.",
    )
    p(
        doc,
        "Pour un PDF, pypdf extrait le texte page par page. Les pages vides sont ignorées. Ce "
        "choix ne couvre que les PDF contenant une couche texte : un PDF issu d'un scanner "
        "produit un texte vide ou fragmentaire, sans que l'application le signale comme non "
        "vérifiable. C'est la principale lacune de la chaîne d'ingestion.",
    )
    src(doc, "api/app.py — read_document(), src/tdr_rag/independent_engine.py — extract_tdr_document()")

    h2(doc, "3.2 Nettoyage et normalisation")
    p(
        doc,
        "Le nettoyage poursuit un objectif de stabilité des comparaisons. Il convertit les "
        "valeurs en chaînes, applique la normalisation Unicode NFKC, remplace les espaces "
        "insécables, transforme les retours à la ligne et les tabulations en espaces, réduit les "
        "espaces multiples et supprime les espaces de début et de fin. L'étape est volontairement "
        "conservatrice : elle ne supprime ni la ponctuation, ni les majuscules, car le modèle "
        "d'embedding en tire une partie de son contexte.",
    )
    table(
        doc,
        ["Étape", "Transformation", "Effet attendu"],
        [
            ["Normalisation", "Unicode NFKC", "Uniformise les caractères équivalents"],
            ["Espaces", "Insécables et multiples réduits", "Évite les faux écarts de tokens"],
            ["Lignes", "Retours chariot et tabulations convertis", "Facilite la segmentation"],
            ["Bornes", "Suppression des espaces extrêmes", "Évite les passages vides"],
        ],
        widths=[22, 44, 34],
        caption="Tableau 2 — Étapes de nettoyage",
        font_size=9,
    )

    h2(doc, "3.3 Segmentation en passages")
    p(
        doc,
        "Le découpage s'appuie d'abord sur les paragraphes, séparés par une ou plusieurs lignes "
        "vides. Un paragraphe de moins de 1 200 caractères constitue un passage. Au-delà, il est "
        "découpé aux frontières de phrases, puis regroupé jusqu'à la limite de 1 200 caractères. "
        "Ce seuil résulte d'un compromis : des passages trop courts multiplient les comparaisons "
        "et le bruit, des passages trop longs diluent la similarité et rendent le surlignage "
        "imprécis.",
    )

    h2(doc, "3.4 Empreinte et indexation")
    p(
        doc,
        "Le texte nettoyé de chaque document de référence est résumé par une empreinte SHA-256. "
        "Cette empreinte sert à détecter les modifications : si le fichier, son empreinte et le "
        "nom du modèle d'embedding sont inchangés, l'indexation est ignorée. Ce mécanisme rend "
        "l'indexation idempotente et évite de recalculer 120 embeddings à chaque démarrage.",
    )
    p(
        doc,
        "Chaque vecteur est calculé par le modèle local avec normalisation, puis stocké dans le "
        "champ JSON embedding du document. La norme est recalculée à la lecture, car un vecteur "
        "stocké en JSON n'est pas garanti normalisé après sérialisation. Ce stockage est "
        "fonctionnel pour 120 documents, mais il ne permet ni index vectoriel, ni recherche "
        "approximative à grande échelle.",
    )

    # ------------------------------------------------------------------
    h1(doc, "4. Registre et index de référence")
    h2(doc, "4.1 Structure du registre")
    p(
        doc,
        "Le registre repose sur le modèle StudyDocument. Il porte à la fois la fiche métier et "
        "les données techniques nécessaires à la détection. Les champs métier sont renseignés "
        "lors de l'indexation du corpus ou, à terme, par un écran de dépôt ; les champs techniques "
        "sont remplis par la chaîne d'ingestion.",
    )
    table(
        doc,
        ["Champ", "Type", "Rôle"],
        [
            ["title", "chaîne (500)", "Titre de l'étude, utilisé comme libellé"],
            ["document_type", "énumération", "TDR ou RAPPORT"],
            ["object", "texte", "Objet de l'étude (fiche métier)"],
            ["geographic_scope", "chaîne", "Périmètre géographique"],
            ["sector", "chaîne", "Secteur d'activité"],
            ["expected_results", "texte", "Résultats attendus"],
            ["commissioning_entity", "chaîne", "Structure commanditaire"],
            ["year, budget, status", "entier, décimal, chaîne", "Éléments de programmation"],
            ["file_path", "chaîne (1000)", "Chemin relatif du fichier source"],
            ["is_reference", "booléen indexé", "Appartenance au corpus de comparaison"],
            ["extracted_text, cleaned_text", "texte", "Texte brut puis normalisé"],
            ["embedding", "JSON", "Vecteur dense du document"],
            ["embedding_model", "chaîne", "Nom du modèle, pour invalider un index obsolète"],
            ["content_hash", "chaîne (64) indexée", "Empreinte du texte nettoyé"],
            ["indexed_at", "horodatage", "Date de dernière indexation"],
        ],
        widths=[30, 22, 48],
        caption="Tableau 3 — Champs du registre StudyDocument",
        font_size=8.5,
    )

    h2(doc, "4.2 Algorithme d'indexation")
    numbered(doc, [
        "Lire les fichiers DOCX des dossiers de référence : 60 TDR et 60 rapports.",
        "Extraire le texte, le nettoyer et calculer l'empreinte SHA-256.",
        "Comparer avec l'enregistrement existant de même chemin ; ignorer si l'empreinte, le "
        "modèle et le vecteur sont identiques.",
        "Calculer les embeddings manquants par lots de 32, avec normalisation.",
        "Écrire les documents dans une transaction unique : fiche, textes, vecteur, empreinte, "
        "date et statut.",
        "Construire, au premier appel, les matrices TF-IDF et les matrices d'embeddings du "
        "corpus, puis les conserver en mémoire.",
    ])
    p(
        doc,
        "Le corpus de référence est strictement séparé des documents candidats. Un document "
        "déposé par un agent n'est jamais ajouté automatiquement au registre : sans cette règle, "
        "un rapport frauduleux pourrait devenir sa propre référence et fausser les analyses "
        "ultérieures.",
    )

    h2(doc, "4.3 Cache d'exécution")
    p(
        doc,
        "Deux caches coexistent. Le premier, interne à l'API, conserve par mode la liste des "
        "documents, la matrice TF-IDF du corpus, la matrice d'embeddings et le vectoriseur. Le "
        "second, commun à tout le processus, conserve l'instance du modèle d'embedding. Ces "
        "caches ne sont pas partagés entre plusieurs workers Uvicorn : chaque worker recalcule "
        "son index, ce qui doit être pris en compte dans le dimensionnement.",
    )
    p(
        doc,
        "Le répertoire du modèle est résolu par variable d'environnement, avec une valeur par "
        "défaut pointant vers le dossier modeles. Si la copie locale est incomplète, le modèle "
        "est téléchargé puis sauvegardé. Ce comportement permet une installation hors ligne à "
        "condition de livrer le dossier du modèle avec l'application.",
    )

    # ------------------------------------------------------------------
    h1(doc, "5. Moteur de similarité")
    h2(doc, "5.1 Recherche lexicale TF-IDF")
    p(
        doc,
        "Le corpus et le document candidat sont transformés en vecteurs TF-IDF. Le vectoriseur "
        "utilise les unigrammes et les bigrammes, une fréquence sous-linéaire et un plafond de "
        "documents à 98 %. La proximité est mesurée par similarité cosinus.",
    )
    table(
        doc,
        ["Paramètre", "Valeur", "Effet"],
        [
            ["ngram_range", "(1, 2)", "Conserve les mots et les expressions de deux mots"],
            ["sublinear_tf", "True", "Compresse la fréquence des termes répétés"],
            ["max_df", "0,98", "Neutralise les termes présents dans presque tous les documents"],
            ["min_df", "1", "Conserve tous les termes observés"],
            ["Mesure", "cosinus", "Compare l'orientation des vecteurs, indépendamment de leur norme"],
        ],
        widths=[24, 18, 58],
        caption="Tableau 4 — Paramétrage TF-IDF",
        font_size=9,
    )
    p(doc, "La similarité cosinus est définie par :", space_after=2)
    p(doc, "cos(A, B) = (A · B) / (‖A‖ × ‖B‖)", align="center", bold=True, size=11)
    p(
        doc,
        "Avec la pondération sous-linéaire, la fréquence d'un terme devient 1 + log(tf) lorsque "
        "le terme est présent. La composante IDF réduit le poids des termes omniprésents. Le "
        "résultat reste un indicateur de vocabulaire partagé : deux textes peuvent dire la même "
        "chose avec des mots différents et obtenir un score faible.",
    )

    h2(doc, "5.2 Recherche sémantique par embeddings")
    p(
        doc,
        "Chaque texte est encodé par le modèle paraphrase-multilingual-MiniLM-L12-v2, avec "
        "normalisation des vecteurs. Lorsque les vecteurs sont normalisés, le produit scalaire "
        "est égal à la similarité cosinus ; le calcul se réduit donc à un produit matriciel, "
        "beaucoup plus rapide qu'une boucle de similarités.",
    )
    p(doc, "score_sémantique = ⟨v_candidat, v_référence⟩, avec ‖v‖ = 1", align="center", bold=True, size=11)
    p(
        doc,
        "Le modèle est multilingue et traite correctement le français administratif courant. Il "
        "n'a pas été affiné sur le corpus du projet : les scores doivent donc être interprétés "
        "comme des indices de proximité, non comme des probabilités. Le modèle est stocké "
        "localement, ce qui garantit le fonctionnement sans réseau pour cette étape.",
    )

    h2(doc, "5.3 Fusion hybride")
    p(
        doc,
        "Les deux signaux sont fusionnés avec une pondération favorable au sens. Les valeurs "
        "sont lues dans l'environnement et leur somme doit valoir 1, sinon l'API refuse de "
        "démarrer.",
    )
    p(doc, "score_hybride = 0,30 × score_TF-IDF + 0,70 × score_sémantique",
      align="center", bold=True, size=11)
    table(
        doc,
        ["Variable", "Valeur par défaut", "Rôle"],
        [
            ["SIMILARITY_LEXICAL_WEIGHT", "0,30", "Poids du signal lexical"],
            ["SIMILARITY_SEMANTIC_WEIGHT", "0,70", "Poids du signal sémantique"],
            ["SIMILARITY_REFERENCE_TOP_K", "10", "Nombre de sources renvoyées"],
            ["SIMILARITY_PASSAGE_TOP_K", "5", "Sources approfondies par analyse de passages"],
        ],
        widths=[38, 22, 40],
        caption="Tableau 5 — Paramètres de similarité",
        font_size=9,
    )
    p(
        doc,
        "Exemple de calcul illustratif : pour un score lexical de 0,40 et un score sémantique de "
        "0,80, le score hybride vaut 0,30 × 0,40 + 0,70 × 0,80 = 0,68. Cet exemple ne provient "
        "pas d'une analyse réelle du corpus ; il illustre uniquement la formule.",
    )

    h2(doc, "5.4 Classement et sélection")
    p(
        doc,
        "En mode plagiat, chaque rapport de référence reçoit un score hybride. Les documents sont "
        "triés par score décroissant, les dix premiers sont renvoyés et les cinq premiers font "
        "l'objet d'une analyse de passages. En mode TDR, les 120 documents, TDR et rapports "
        "confondus, sont classés de la même manière, puis les trois meilleurs sont transmis au "
        "modèle de langage.",
    )

    # ------------------------------------------------------------------
    h1(doc, "6. Analyse par passages")
    h2(doc, "6.1 Principe")
    p(
        doc,
        "Un score documentaire élevé ne dit pas où se situe la reprise. L'analyse par passages "
        "répond à cette question et produit les éléments de preuve nécessaires à la restitution. "
        "Elle compare chaque passage du candidat aux passages de la source, retient les "
        "correspondances les plus fortes, puis agrège les résultats.",
    )
    h2(doc, "6.2 Conditions d'appariement")
    table(
        doc,
        ["Condition", "Seuil", "Justification"],
        [
            ["Similarité sémantique minimale", "0,68", "Évite les rapprochements de simples "
             "tournures administratives"],
            ["Passage très court", "0,85 si moins de 7 mots", "Un fragment court est facilement "
             "ambigu"],
            ["Recouvrement thématique", "≥ 0,30", "Vérifie que le contenu, et non seulement le "
             "style, se recoupe"],
            ["Paraphrase forte", "sémantique ≥ 0,82 et thématique ≥ 0,15", "Admet une "
             "reformulation qui change le vocabulaire"],
            ["Filtre générique", "Ratio de termes structurels ≥ 0,55 et moins de 12 termes de "
             "contenu", "Écarte les blocs de livrables, profils ou candidature"],
        ],
        widths=[30, 32, 38],
        caption="Tableau 6 — Conditions d'appariement des passages",
        font_size=8.5,
    )
    p(
        doc,
        "Le recouvrement thématique est un F-score calculé sur les termes de contenu, après "
        "retrait des mots vides français et d'un vocabulaire générique de rédaction de TDR. Il "
        "ne modifie pas le score final : il sert uniquement de filtre d'acceptation.",
    )
    h2(doc, "6.3 Appariement et couverture")
    p(
        doc,
        "Toutes les correspondances possibles sont triées par similarité sémantique, puis par "
        "score lexical. Un même passage ne peut être utilisé deux fois : l'algorithme parcourt "
        "les arêtes par ordre décroissant et ignore toute arête dont le passage candidat ou le "
        "passage source est déjà consommé. Huit correspondances au maximum sont conservées par "
        "source.",
    )
    p(
        doc,
        "La couverture est la proportion de passages du candidat ayant au moins une "
        "correspondance retenue. Elle intervient dans le score sémantique du document sous la "
        "forme d'une racine carrée, afin de pénaliser les documents dont seule une petite partie "
        "est reprise, sans annuler un signal fort.",
    )
    p(doc, "score_sémantique_document = moyenne(sémantique des passages) × √couverture",
      align="center", bold=True, size=11)
    p(doc, "score_hybride = 0,30 × score_lexical + 0,70 × score_sémantique_document",
      align="center", bold=True, size=11)
    p(
        doc,
        "Si aucun passage n'est retenu, les scores sémantique et hybride sont fixés à zéro et "
        "seul le score lexical documentaire est conservé. Ce choix évite de présenter une "
        "similarité élevée alors qu'aucune preuve textuelle n'a été localisée.",
    )

    # ------------------------------------------------------------------
    h1(doc, "7. Moteur contextuel")
    h2(doc, "7.1 Rôle")
    p(
        doc,
        "Le moteur contextuel ne remplace ni les scores ni l'analyse des passages : il examine "
        "si les documents parlent réellement de la même étude. Il extrait neuf dimensions métier "
        "et compare chacune d'elles par similarité sémantique.",
    )
    table(
        doc,
        ["Dimension", "Poids", "Indices recherchés"],
        [
            ["Objet", "0,22", "Objet, thème, problématique, début du document"],
            ["Zone", "0,20", "Zone, localisation, territoire, province, commune"],
            ["Secteur", "0,18", "Secteur, domaine, filière, branche"],
            ["Objectifs", "0,16", "Objectif général, objectifs spécifiques, finalité"],
            ["Résultats", "0,12", "Résultats attendus, livrables, produits"],
            ["Activités", "0,06", "Composantes, volets, activités opérationnelles"],
            ["Population", "0,03", "Population cible, bénéficiaires, ménages"],
            ["Période", "0,02", "Période, durée, calendrier, chronogramme"],
            ["Méthodologie", "0,01", "Approche, méthode, collecte, revue documentaire"],
        ],
        widths=[18, 10, 72],
        caption="Tableau 7 — Dimensions du moteur contextuel",
        font_size=9,
        align_center=[1],
    )
    h2(doc, "7.2 Règles de verdict")
    p(
        doc,
        "Le score combiné vaut 55 % du score contextuel, 30 % de la similarité d'identité et "
        "15 % de la moyenne des dimensions critiques (objet, zone, objectifs, résultats). Une "
        "divergence forte sur l'objet, le secteur ou la zone produit un verdict DIFFERENT avec "
        "une confiance forte, même si la rédaction est proche.",
    )
    table(
        doc,
        ["Condition", "Verdict", "Confiance"],
        [
            ["Divergence forte sur une dimension d'identité ou la zone", "DIFFERENT", "Forte"],
            ["Identité ≥ 0,80, contexte ≥ 0,68, critique ≥ 0,62", "SIMILAIRE", "Forte"],
            ["Score combiné ≥ 0,68, contexte ≥ 0,62, critique ≥ 0,55", "SIMILAIRE", "Moyenne"],
            ["Score combiné < 0,48 ou identité < 0,52 et critique < 0,45", "DIFFERENT", "Moyenne"],
            ["Tous les autres cas", "À EXAMINER", "Moyenne"],
        ],
        widths=[62, 20, 18],
        caption="Tableau 8 — Règles de verdict du moteur contextuel",
        font_size=9,
        align_center=[1, 2],
    )
    p(
        doc,
        "Ces règles sont heuristiques. Elles dépendent de la qualité de l'extraction par libellés "
        "et ne remplacent pas une validation sur un jeu étiqueté. Les seuils sont des paramètres "
        "de prototype, non des valeurs calibrées.",
    )

    # ------------------------------------------------------------------
    h1(doc, "8. Moteur RAG des TDR")
    h2(doc, "8.1 Récupération")
    p(
        doc,
        "Le moteur RAG charge l'ensemble des références indexées, classe tout le corpus par "
        "similarité hybride et retient les trois premiers documents. Ce classement est une étape "
        "de récupération : il ne détermine pas le verdict.",
    )
    p(
        doc,
        "Chaque référence est présentée au modèle avec son identifiant, son titre, son type, son "
        "nom de fichier et un extrait de 2 200 caractères. Le TDR candidat est réduit à 6 000 "
        "caractères, en privilégiant les paragraphes dont l'entête contient des mots-clés "
        "structurants (objet, contexte, objectif, résultat, zone, population, méthodologie, "
        "activité, livrable, période, justification).",
    )

    h2(doc, "8.2 Invariants du prompt")
    p(
        doc,
        "Le prompt système impose une méthode et un format. Il demande de comparer le sens et "
        "non les mots, d'examiner les trois références puis d'en retenir une seule, de ne jamais "
        "mentionner les références écartées ni les scores de recherche, et de produire un objet "
        "JSON strict. Les trois cas possibles sont identifiés par des chaînes exactes, utilisées "
        "ensuite par le code.",
    )
    table(
        doc,
        ["Règle du prompt", "Objectif"],
        [
            ["Comparer le sens, pas les mots", "Ne pas conclure à une étude nouvelle sur une "
             "simple reformulation"],
            ["Retenir une seule référence", "Éviter les verdicts dispersés et non exploitables"],
            ["Ne citer que la liste autorisée", "Empêcher l'invention d'un identifiant ou d'un "
             "fichier"],
            ["Ne pas utiliser les scores comme preuve", "Séparer la récupération de l'arbitrage"],
            ["Cohérence verdict, niveau, référence et recommandation", "Éviter les réponses "
             "contradictoires"],
            ["Réponse JSON uniquement", "Permettre un traitement automatique fiable"],
        ],
        widths=[55, 45],
        caption="Tableau 9 — Invariants du prompt TDR",
        font_size=9,
    )

    h2(doc, "8.3 Appel au fournisseur")
    table(
        doc,
        ["Paramètre", "Valeur", "Commentaire"],
        [
            ["Température", "0", "Réduit la variabilité sans la supprimer"],
            ["Budget de jetons", "2 048, puis 4 096, puis 6 144", "Trois tentatives en cas de "
             "réponse vide ou de JSON invalide"],
            ["Format de réponse", "json_object", "Demandé à la première tentative"],
            ["Thinking", "Désactivé à partir de la deuxième tentative", "Évite la consommation du "
             "budget par le raisonnement"],
            ["Délai", "300 secondes minimum", "Paramétrable par TDR_LLM_TIMEOUT_SECONDS"],
            ["Reprises HTTP", "0 au niveau du client", "La reprise est gérée par le moteur"],
        ],
        widths=[24, 32, 44],
        caption="Tableau 10 — Paramètres d'appel du modèle",
        font_size=9,
    )
    p(
        doc,
        "Le client utilise la bibliothèque openai avec une base URL compatible. Une clé vide est "
        "remplacée par une valeur factice, ce qui permet d'interroger un serveur sans "
        "authentification. Le modèle demandé et le modèle effectivement renvoyé sont conservés "
        "dans un journal d'audit joint au résultat.",
    )

    h2(doc, "8.4 Garde-fous")
    numbered(doc, [
        ("Validation du cas. ", "Un identifiant de cas inconnu est remplacé par le cas « aucune "
         "correspondance »."),
        ("Cohérence texte / verdict. ", "Si le verdict est « aucune correspondance » alors que "
         "l'explication contient des formulations de forte correspondance ou de correspondance "
         "partielle, le verdict est corrigé."),
        ("Liste blanche des références. ", "Toute référence citée est rapprochée d'un document "
         "réellement transmis, par nom de fichier ou par titre. Une référence inventée est "
         "écartée."),
        ("Cohérence verdict / référence. ", "Un verdict « aucune correspondance » qui cite une "
         "référence est reclassé en correspondance forte ou partielle selon le niveau annoncé."),
        ("Référence unique. ", "Une seule référence est conservée, en privilégiant le niveau "
         "« forte »."),
        ("Bornage des textes. ", "Les listes et les chaînes sont tronquées avant stockage, afin "
         "de maîtriser la taille du JSON et l'affichage."),
    ])

    h2(doc, "8.5 Gestion des erreurs")
    table(
        doc,
        ["Situation", "Réponse", "Effet pour l'utilisateur"],
        [
            ["Fichier absent ou format non accepté", "400", "Message de validation du format"],
            ["Aucune référence indexée", "503", "Invitation à préparer l'index"],
            ["Serveur LLM injoignable ou JSON invalide après trois essais", "503 avec code "
             "TDR_RAG_UNAVAILABLE", "Aucun verdict n'est enregistré"],
            ["Délai proxy dépassé (HTTP 524)", "503 avec explication", "Attendre deux minutes "
             "puis relancer"],
            ["Document sans texte exploitable", "400", "Message explicite"],
        ],
        widths=[42, 26, 32],
        caption="Tableau 11 — Erreurs du parcours TDR",
        font_size=9,
    )

    # ------------------------------------------------------------------
    h1(doc, "9. Décision métier")
    table(
        doc,
        ["Mode", "Score utilisé", "Seuil", "Verdict produit"],
        [
            ["TDR (doublon)", "Arbitrage du modèle sur le top 3", "Aucun seuil",
             "Forte correspondance, correspondance partielle ou aucune étude"],
            ["Rapport (plagiat)", "Score hybride du meilleur groupe de passages", "55 % par "
             "défaut, réglable de 1 à 100 %", "DIFFERENT sous le seuil, sinon verdict contextuel"],
            ["Comparaison directe", "Scores de deux textes", "Aucun", "Scores et couverture, "
             "sans décision"],
        ],
        widths=[20, 34, 22, 24],
        caption="Tableau 12 — Règles de décision par mode",
        font_size=9,
    )
    p(
        doc,
        "La distinction entre score et décision est structurante. Un score est une mesure "
        "continue ; une décision est le franchissement d'un seuil ou le résultat d'un arbitrage. "
        "Dans le parcours TDR, le seuil a disparu : la décision est entièrement déléguée au "
        "modèle, ce qui constitue un écart avec la doctrine du cahier des charges.",
    )
    callout(
        doc,
        "Écart de conception assumé",
        "Le cahier des charges prévoyait un score algorithmique déterministe et un modèle de "
        "langage limité à l'explication. La branche évaluée confie le verdict TDR au modèle. "
        "Cette évolution améliore la lecture métier mais dégrade la reproductibilité et la "
        "défendabilité de la décision devant une instance de contrôle.",
        kind="warn",
    )

    # ------------------------------------------------------------------
    h1(doc, "10. Modèle de données")
    figure(doc, FIG / "modele_donnees.png",
           "Modèle de données du registre, des analyses et des droits.", width_cm=16.0, number=2)
    h2(doc, "10.1 Analyse")
    table(
        doc,
        ["Champ", "Type", "Rôle"],
        [
            ["user", "clé étrangère", "Propriétaire de l'analyse, filtre d'accès"],
            ["document", "clé étrangère nullable", "Référence éventuelle au registre"],
            ["document_name", "chaîne (255)", "Nom du fichier analysé"],
            ["mode", "énumération", "duplicate ou plagiarism"],
            ["decision", "chaîne (100)", "Verdict affiché"],
            ["hybrid_score, semantic_score, tfidf_score", "flottants nullables", "Scores de "
             "similarité"],
            ["novelty_score", "flottant nullable", "1 − score hybride"],
            ["result_json", "JSON", "Réponse complète de l'API"],
            ["status, error_message", "chaîne, texte", "État et message d'erreur"],
            ["duration_ms", "entier", "Durée du traitement"],
            ["created_at", "horodatage", "Date de l'analyse"],
        ],
        widths=[30, 22, 48],
        caption="Tableau 13 — Champs du modèle Analysis",
        font_size=9,
    )
    h2(doc, "10.2 Droits et permissions")
    p(
        doc,
        "Sept permissions sont déclarées sur le modèle StudyDocument : vérifier un TDR, "
        "analyser un rapport, consulter l'historique, exporter, gérer le registre, gérer les "
        "utilisateurs et gérer les paramètres. Deux groupes sont créés par migration : "
        "Utilisateur, avec les quatre premières, et Administrateur, avec toutes. Les vues "
        "combinent login_required, contrôle de permission et filtrage par utilisateur.",
    )
    h2(doc, "10.3 Liste blanche")
    p(
        doc,
        "Le modèle WhitelistedPassage existe avec un texte unique, un motif et un indicateur "
        "d'activation. Il est enregistré dans l'administration Django et dispose d'un formulaire, "
        "mais il n'est pas encore consulté par le moteur de passages. La neutralisation des "
        "passages administratifs récurrents n'est donc pas effective.",
    )

    # ------------------------------------------------------------------
    h1(doc, "11. API FastAPI")
    table(
        doc,
        ["Route", "Entrée", "Traitement", "Sortie"],
        [
            ["GET /", "—", "Identité du service", "service, status, version"],
            ["GET /api/health", "—", "Comptage des références, état du modèle et du cache",
             "status, model, reference_counts, cache_ready"],
            ["POST /api/detect/{kind}", "fichier, seuil optionnel", "Détection complète selon le "
             "mode", "décision, scores, sources, passages, durée"],
            ["POST /api/compare", "deux fichiers", "Comparaison directe de deux textes",
             "scores, couverture, nombre de passages"],
            ["POST /api/tdr-rag/analyze", "fichier", "Arbitrage RAG indépendant",
             "verdict, références, justification, audit du modèle"],
        ],
        widths=[26, 20, 30, 24],
        caption="Tableau 14 — Contrat des routes",
        font_size=8.5,
    )
    p(
        doc,
        "La route de détection accepte un seuil en formulaire. Une valeur supérieure à 1 est "
        "interprétée comme un pourcentage ; une valeur hors de l'intervalle 1 à 100 % est "
        "refusée. En mode TDR, le seuil est ignoré puisque l'arbitrage est confié au modèle.",
    )
    p(
        doc,
        "Les réponses sont sérialisées en JSON. Le champ result_json de l'analyse conserve la "
        "réponse intégrale, ce qui permet de faire évoluer l'affichage sans migration de base. "
        "Les objets internes, notamment les instances de documents, ne sont jamais renvoyés.",
    )

    # ------------------------------------------------------------------
    h1(doc, "12. Interface Django")
    table(
        doc,
        ["Vue", "Rôle", "Contrôle d'accès"],
        [
            ["dashboard", "Indicateurs, moteurs, dernières analyses", "Authentifié"],
            ["reception", "Dépôt et vérification d'un TDR ou d'un rapport", "can_verify_tdr"],
            ["tdr_rag_independent", "Analyse TDR RAG avec suivi de progression", "can_verify_tdr"],
            ["analyser", "Analyse générique d'un document", "can_analyze_report"],
            ["resultats", "Historique filtré et paginé", "can_view_history"],
            ["analysis_detail", "Détail d'une analyse", "Propriétaire"],
            ["download_annotated_document", "Document Word ou PDF annoté", "Propriétaire"],
            ["open_reference_document", "Consultation d'une référence", "Authentifié"],
            ["upload_report_for_tdr", "Association d'un rapport à un TDR validé", "can_analyze_report"],
            ["export_excel, export_pdf", "Exports de la dernière analyse", "can_export_results"],
            ["administration", "Comptes, rôles et permissions", "Administrateur"],
        ],
        widths=[28, 48, 24],
        caption="Tableau 15 — Vues principales",
        font_size=8.5,
    )
    p(
        doc,
        "Les gabarits sont rendus côté serveur et partagent une feuille de style institutionnelle. "
        "Le JavaScript est cantonné au thème clair/sombre et au suivi de progression de la page "
        "RAG. Aucune donnée métier n'est calculée dans le navigateur.",
    )
    p(
        doc,
        "Le téléchargement annoté présente une particularité technique : pour un DOCX, les runs "
        "du paragraphe sont fusionnés puis reconstruits avec les passages en rouge et en gras ; "
        "pour un PDF, un nouveau document est généré avec ReportLab, les passages étant insérés "
        "en rouge dans le texte extrait. Le fichier d'origine n'est jamais modifié.",
    )

    # ------------------------------------------------------------------
    h1(doc, "13. Configuration")
    table(
        doc,
        ["Variable", "Valeur par défaut", "Usage"],
        [
            ["POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD", "detecteur_plagiat, postgres, "
             "postgres", "Connexion à la base"],
            ["POSTGRES_HOST, POSTGRES_PORT", "127.0.0.1, 5432", "Localisation du serveur"],
            ["DJANGO_SECRET_KEY", "valeur de développement", "Signature des sessions et jetons"],
            ["DJANGO_DEBUG", "True", "Mode de développement"],
            ["DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost", "Hôtes autorisés"],
            ["FASTAPI_URL", "http://127.0.0.1:8000", "Adresse de l'API vue par Django"],
            ["SIMILARITY_MODEL_NAME", "paraphrase-multilingual-MiniLM-L12-v2", "Modèle "
             "d'embedding"],
            ["SIMILARITY_MODEL_DIR", "modeles/paraphrase-multilingual-MiniLM-L12-v2", "Copie "
             "locale"],
            ["SIMILARITY_LEXICAL_WEIGHT", "0,30", "Poids lexical"],
            ["SIMILARITY_SEMANTIC_WEIGHT", "0,70", "Poids sémantique"],
            ["TDR_LLM_BASE_URL", "URL du fournisseur", "Endpoint compatible OpenAI"],
            ["TDR_LLM_MODEL", "qwen3.6-35b", "Modèle demandé"],
            ["TDR_LLM_API_KEY", "vide", "Clé si le serveur l'exige"],
            ["TDR_LLM_TIMEOUT_SECONDS", "300", "Délai minimal d'appel"],
            ["EMAIL_HOST, EMAIL_PORT, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD", "vides", "Envoi "
             "des messages de réinitialisation"],
            ["ALLOW_ADMIN_BOOTSTRAP", "False", "Autorise la récupération d'accès hors DEBUG"],
        ],
        widths=[36, 34, 30],
        caption="Tableau 16 — Variables d'environnement",
        font_size=8,
    )

    # ------------------------------------------------------------------
    h1(doc, "14. Sécurité applicative")
    table(
        doc,
        ["Mesure", "Mise en œuvre", "Portée"],
        [
            ["Authentification", "Django auth, sessions, login requis", "Toutes les vues métier"],
            ["Autorisation", "Permissions métier et groupes", "Vues sensibles"],
            ["Isolation", "Filtrage des analyses sur request.user", "Détail, suppression, "
             "téléchargement"],
            ["Chemins", "Résolution puis vérification dans la racine autorisée", "Références et "
             "fichiers média"],
            ["Upload", "Extension contrôlée, nom assaini, répertoire temporaire", "API"],
            ["CSRF", "Jeton Django sur les formulaires", "Interface"],
            ["Secrets", "Variables d'environnement, .env ignoré", "Configuration"],
        ],
        widths=[22, 48, 30],
        caption="Tableau 17 — Mesures de sécurité",
        font_size=9,
    )
    p(
        doc,
        "Les manques sont connus : pas de TLS applicatif, pas de chiffrement au repos, pas de "
        "journal d'audit en écriture seule, pas de cloisonnement par structure. La protection "
        "contre les traversées de répertoire est en revanche effective, et les fichiers "
        "candidats ne sont jamais ajoutés au registre.",
    )

    # ------------------------------------------------------------------
    h1(doc, "15. Performances et limites")
    p(
        doc,
        "Aucune campagne de mesure n'a été réalisée. Les éléments suivants sont des ordres de "
        "grandeur déduits de la conception et ne doivent pas être présentés comme des résultats "
        "mesurés.",
    )
    table(
        doc,
        ["Étape", "Facteur dominant", "Conséquence"],
        [
            ["Chargement initial", "Modèle de 466 Mo et embeddings du corpus", "Plusieurs "
             "dizaines de secondes au premier démarrage"],
            ["Extraction DOCX", "Taille et nombre de tableaux", "Rapide, quelques secondes"],
            ["Extraction PDF", "Nombre de pages et couche texte", "Variable, peut être vide sur "
             "un scan"],
            ["Classement du corpus", "120 documents, TF-IDF et produit matriciel", "Faible coût "
             "après construction de l'index"],
            ["Analyse des passages", "5 sources, découpage et encodage", "Coût sensible, "
             "plusieurs secondes à dizaines de secondes"],
            ["Arbitrage LLM", "Latence du fournisseur distant", "De plusieurs secondes à "
             "plusieurs minutes ; risque de 524"],
        ],
        widths=[24, 38, 38],
        caption="Tableau 18 — Facteurs de performance",
        font_size=9,
    )
    p(
        doc,
        "L'absence de traitement asynchrone expose l'utilisateur à des attentes longues et le "
        "serveur à des délais d'expiration. Les délais configurés dans Django atteignent 600 "
        "secondes pour un rapport et 1 800 secondes pour un TDR, ce qui dépasse largement les "
        "délais usuels d'un proxy inverse. Ce point doit être corrigé avant toute mise en "
        "production.",
    )

    # ------------------------------------------------------------------
    h1(doc, "16. Dette technique et recommandations")
    table(
        doc,
        ["Sujet", "État actuel", "Cible recommandée", "Priorité"],
        [
            ["OCR", "Absent", "Tesseract puis PaddleOCR, score de confiance et statut non "
             "vérifiable", "P0"],
            ["Workflow", "Historique seul", "Alerte, décision motivée, journal chaîné", "P0"],
            ["Tests", "Aucun test automatisé", "Tests unitaires, intégration, jeu étiqueté", "P0"],
            ["Décision TDR", "LLM décideur", "Score déterministe, LLM explicatif", "P1"],
            ["Asynchrone", "Appels synchrones", "Celery, file de messages, suivi de tâche", "P1"],
            ["Référentiels", "Texte libre", "Nomenclatures secteur et géographie", "P1"],
            ["Pré-filtrage", "Absent", "Filtrage secteur, zone, année avant similarité", "P1"],
            ["Vecteurs", "JSON en base", "pgvector et index HNSW", "P2"],
            ["Stockage", "Disque local", "Stockage objet compatible S3", "P2"],
            ["Liste blanche", "Modèle non branché", "Filtrage effectif des passages récurrents", "P2"],
            ["Exports", "Dernière analyse", "Sélection, statistiques, indicateurs d'économies", "P2"],
            ["Souveraineté", "LLM distant par tunnel", "Modèle et données sur infrastructure "
             "nationale", "P1"],
        ],
        widths=[16, 24, 44, 16],
        caption="Tableau 19 — Dette technique et cible",
        font_size=8.5,
        align_center=[3],
    )
    p(
        doc,
        "La conception actuelle constitue une base saine pour un prototype : les responsabilités "
        "sont séparées, les scores sont calculés à part de la décision, et le JSON intégral "
        "permet de faire évoluer la restitution. L'industrialisation demande surtout de "
        "l'infrastructure, des tests et de la traçabilité, non une réécriture des algorithmes.",
    )

    p(doc, "Fin du dossier de conception technique.", italic=True, align="center", size=9)

    return save(doc, OUT)


if __name__ == "__main__":
    print(build())
