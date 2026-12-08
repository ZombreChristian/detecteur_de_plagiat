"""Manuel utilisateur — TDRDOC-SCAN."""
from pathlib import Path

from docx_kit import (add_cover, add_toc, bullets, callout, h1, h2, h3, lead,
                      new_document, numbered, p, save, table)

OUT = Path(__file__).resolve().parents[1] / "03_Manuel_utilisateur.docx"


def build():
    doc = new_document("Manuel utilisateur", "TDRDOC-SCAN")

    add_cover(
        doc,
        program="Programme ELITE IT — Administration publique burkinabè",
        project="TDRDOC-SCAN — Registre national des études du PTBA",
        title="Manuel utilisateur",
        subtitle="Prendre en main la vérification des TDR et le contrôle des rapports",
        version="1.0",
        date="Novembre 2026",
        classification="Document destiné aux utilisateurs habilités",
        meta=[
            ("Public", "Agents programmateurs, gestionnaires de marchés, validateurs, "
             "administrateurs"),
            ("Objet", "Mode d'emploi des parcours et des écrans"),
            ("Prérequis", "Un compte actif et un document Word ou PDF"),
            ("Version applicative", "API 2.0.0, interface Django"),
            ("Auteur", "Équipe projet TDRDOC-SCAN"),
            ("Documents liés", "Dossier de restitution, guide d'installation, plan de recette"),
        ],
    )

    add_toc(doc)

    # ------------------------------------------------------------------
    h1(doc, "1. À qui s'adresse ce manuel", new_page=True)
    p(
        doc,
        "Ce manuel décrit l'utilisation de TDRDOC-SCAN au quotidien. Il s'adresse aux agents "
        "qui déposent un terme de référence avant programmation, aux gestionnaires qui "
        "réceptionnent un rapport d'étude, aux validateurs qui consultent les résultats et aux "
        "administrateurs qui gèrent les comptes.",
    )
    p(
        doc,
        "L'application ne prend aucune décision administrative à votre place. Elle produit une "
        "alerte, des scores et des justifications ; c'est vous qui appréciez, motivez et assumez "
        "la suite donnée. Cette règle n'est pas une précaution de rédaction : elle conditionne "
        "la sécurité juridique de la structure.",
    )
    table(
        doc,
        ["Profil", "Ce que vous pouvez faire"],
        [
            ["Utilisateur", "Vérifier un TDR, analyser un rapport, consulter votre historique, "
             "exporter vos résultats"],
            ["Validateur", "Consulter les résultats et les documents annotés, apprécier la suite "
             "à donner"],
            ["Administrateur", "Gérer les comptes, les rôles et les permissions, superviser "
             "l'ensemble des fonctions"],
        ],
        widths=[24, 76],
        caption="Tableau 1 — Profils et droits",
        font_size=9.5,
        first_col_bold=True,
    )

    # ------------------------------------------------------------------
    h1(doc, "2. Se connecter et gérer son compte")
    h2(doc, "2.1 Connexion")
    numbered(doc, [
        "Ouvrez l'adresse de l'application communiquée par votre administrateur.",
        "Saisissez votre nom d'utilisateur et votre mot de passe.",
        "Validez. Vous arrivez sur le tableau de bord.",
    ])
    p(
        doc,
        "Si vos identifiants sont refusés, vérifiez la casse du nom d'utilisateur et l'état de "
        "votre compte. Un compte désactivé par un administrateur ne peut plus se connecter, même "
        "avec le bon mot de passe.",
    )
    h2(doc, "2.2 Mot de passe oublié")
    p(
        doc,
        "Le lien « Mot de passe oublié » vous demande votre nom, votre prénom et votre adresse "
        "e-mail. Ces trois informations doivent correspondre exactement au compte existant. Un "
        "message contenant un lien de réinitialisation est envoyé à l'adresse enregistrée.",
    )
    p(
        doc,
        "Le lien est temporaire et à usage unique. Si aucun message n'arrive, vérifiez le dossier "
        "des indésirables, puis contactez l'administrateur : l'envoi d'e-mails peut ne pas être "
        "configuré sur l'installation.",
    )
    h2(doc, "2.3 Création de compte et changement de mot de passe")
    p(
        doc,
        "Selon la configuration retenue par votre structure, un compte peut être créé depuis la "
        "page d'inscription ou par l'administrateur. Dans les deux cas, l'accès aux fonctions "
        "métier dépend ensuite du rôle attribué.",
    )
    p(
        doc,
        "La page « Mon compte » permet de changer votre mot de passe. Après validation, la "
        "session reste active : vous n'avez pas besoin de vous reconnecter.",
    )

    # ------------------------------------------------------------------
    h1(doc, "3. Le tableau de bord")
    p(
        doc,
        "Le tableau de bord donne une vue d'ensemble en une page. Il comporte trois zones.",
    )
    bullets(doc, [
        ("Indicateurs. ", "Nombre d'études au registre, TDR référencés, rapports référencés, "
         "vérifications effectuées et alertes de similarité."),
        ("Moteur doublon. ", "Accès à la vérification d'un TDR avant validation."),
        ("Moteur plagiat. ", "Accès au contrôle d'un rapport reçu."),
    ])
    p(
        doc,
        "Le menu latéral reste visible sur tous les écrans. Il donne accès au tableau de bord, à "
        "la vérification d'un TDR, à l'analyse TDR RAG complète, à une nouvelle analyse, à "
        "l'historique et à votre compte. L'entrée Administration n'apparaît que pour les profils "
        "habilités.",
    )
    callout(
        doc,
        "Deux entrées pour les TDR",
        "« Vérifier un TDR » et « Analyse TDR — RAG complet » utilisent le même moteur de verdict. "
        "La première convient au contrôle courant et enchaîne sur la réception ; la seconde offre "
        "un suivi de progression détaillé et ouvre directement le résultat complet.",
        kind="info",
    )

    # ------------------------------------------------------------------
    h1(doc, "4. Vérifier un TDR avant programmation")
    p(
        doc,
        "Cette fonction répond à une question simple : le sujet que vous vous apprêtez à "
        "programmer existe-t-il déjà, en tout ou partie, dans le registre ?",
    )
    h2(doc, "4.1 Déposer le document")
    numbered(doc, [
        "Cliquez sur « Vérifier un TDR » dans le menu.",
        "Sélectionnez un fichier Word (.docx) ou PDF (.pdf).",
        "Cliquez sur « Analyser le TDR ». Le bouton se désactive pendant le traitement.",
        "Attendez la fin de l'analyse. Elle peut durer de quelques secondes à plusieurs minutes, "
        "selon la disponibilité du modèle.",
    ])
    p(
        doc,
        "Le fichier est conservé dans votre historique. Il n'est jamais ajouté automatiquement au "
        "registre de référence : une analyse ne vaut pas validation.",
    )
    callout(
        doc,
        "Avant de déposer",
        "Vérifiez que le document contient bien du texte sélectionnable. Un PDF issu d'un scanner "
        "sans reconnaissance de caractères ne peut pas être analysé correctement ; l'application "
        "ne le détecte pas encore et peut retourner une absence de correspondance trompeuse.",
        kind="warn",
    )

    h2(doc, "4.2 Suivre l'analyse")
    p(
        doc,
        "La page « Analyse TDR — RAG complet » affiche une barre de progression, un chronomètre "
        "et huit étapes : réception, extraction, chargement des références, recherche des "
        "similarités, sélection des références, analyse par le modèle, préparation du verdict et "
        "enregistrement. Cette progression est indicative : elle estime le temps écoulé, elle ne "
        "reflète pas l'avancement réel du serveur.",
    )
    p(
        doc,
        "N'interrompez pas la page pendant l'analyse. Si vous devez la quitter, le traitement "
        "peut aboutir et le résultat rester accessible dans l'historique.",
    )

    h2(doc, "4.3 Lire le verdict")
    p(
        doc,
        "Le résultat s'ouvre sur une page de détail. Trois conclusions sont possibles.",
    )
    table(
        doc,
        ["Verdict affiché", "Ce que cela signifie", "Conduite à tenir"],
        [
            ["Forte correspondance", "Le TDR reprend la même étude ou une étude quasi identique, "
             "même si les mots changent", "Ne pas engager le sujet en l'état ; consulter la "
             "référence et confronter les objectifs"],
            ["Correspondance partielle", "Des objectifs, une démarche ou des activités se "
             "recoupent, mais des différences existent", "Examiner les points communs et les "
             "différences, puis motiver la décision"],
            ["Aucune correspondance", "Aucune référence examinée ne présente de proximité métier "
             "suffisante", "Le sujet peut poursuivre son processus, sous réserve de votre "
             "appréciation"],
        ],
        widths=[22, 42, 36],
        caption="Tableau 2 — Interprétation du verdict TDR",
        font_size=9,
    )
    p(
        doc,
        "La page précise également le niveau de confiance annoncé par le modèle, la référence "
        "retenue, les points communs, les différences, une justification et une recommandation. "
        "Le lien « Ouvrir le document » permet de consulter la référence sans quitter "
        "l'application.",
    )
    bullets(doc, [
        ("Points communs. ", "Éléments de contenu qui rapprochent les deux documents (objet, "
         "objectifs, zone, activités, livrables)."),
        ("Différences. ", "Éléments qui distinguent le TDR candidat de la référence."),
        ("Justification. ", "Explication du raisonnement, fondée sur le contenu examiné."),
        ("Recommandation. ", "Suite opérationnelle proposée par le modèle, à apprécier par vos "
         "soins."),
    ])
    p(
        doc,
        "Les scores de recherche internes ne sont pas affichés pour un TDR. Ils servent à "
        "retrouver les références, pas à prouver une correspondance : les afficher pourrait "
        "laisser croire à une preuve chiffrée alors qu'il s'agit d'un simple indice de "
        "récupération.",
    )

    h2(doc, "4.4 Après le verdict")
    p(
        doc,
        "Si le verdict est « aucune correspondance », le TDR peut être poursuivi et un rapport "
        "peut être associé ultérieurement à cette vérification. Si le verdict est une "
        "correspondance, le TDR n'est pas retenu en l'état : examinez la référence, échangez avec "
        "le programmateur et documentez votre décision.",
    )
    p(
        doc,
        "Une correspondance partielle n'est ni un rejet ni une validation. Elle signale un "
        "recoupement réel qui doit être arbitré : une étude peut légitimement compléter une étude "
        "antérieure sur une autre zone ou avec une méthodologie différente.",
    )

    # ------------------------------------------------------------------
    h1(doc, "5. Contrôler un rapport d'étude")
    h2(doc, "5.1 Lancer l'analyse")
    numbered(doc, [
        "Cliquez sur « Nouvelle analyse » ou « Contrôler un rapport ».",
        "Sélectionnez le rapport Word ou PDF.",
        "Réglez le seuil de similarité, exprimé en pourcentage. La valeur proposée est 55 %.",
        "Lancez l'analyse et attendez le résultat.",
    ])
    p(
        doc,
        "Le seuil transforme le score en décision. Plus il est bas, plus l'outil signale ; plus "
        "il est élevé, plus il devient sélectif. Pour un premier contrôle, la valeur de 55 % "
        "constitue un compromis. Une campagne de calibration reste nécessaire avant de figer une "
        "valeur par type de document.",
    )
    callout(
        doc,
        "Le seuil n'est pas une vérité",
        "Un seuil à 55 % ne signifie pas que 55 % du rapport est copié. Il s'agit d'un seuil de "
        "décision appliqué à un score composite. Seuls les passages signalés indiquent les "
        "recouvrements observés.",
        kind="warn",
    )

    h2(doc, "5.2 Lire les résultats")
    table(
        doc,
        ["Élément affiché", "Signification"],
        [
            ["Décision", "SIMILAIRE, DIFFERENT ou À EXAMINER"],
            ["Score de similarité", "Score hybride du meilleur groupe de passages (30 % lexical, "
             "70 % sémantique)"],
            ["Score TF-IDF", "Proximité de vocabulaire"],
            ["Score sémantique", "Proximité de sens, pondérée par la couverture"],
            ["Couverture", "Part des passages du rapport ayant une correspondance retenue"],
            ["Sources", "Documents de référence les plus proches, classés"],
            ["Passages signalés", "Extraits du rapport et extraits de la source mis en regard"],
            ["Verdict contextuel", "Comparaison de l'objet, de la zone, des objectifs et des "
             "résultats"],
        ],
        widths=[28, 72],
        caption="Tableau 3 — Éléments du résultat de plagiat",
        font_size=9,
        first_col_bold=True,
    )
    p(
        doc,
        "SIMILAIRE signifie que le score dépasse le seuil et que l'analyse contextuelle "
        "concorde. DIFFERENT signifie que le score reste sous le seuil ou que les documents "
        "divergent sur des dimensions essentielles. À EXAMINER signale une proximité réelle mais "
        "une identité d'étude ambiguë : c'est le cas typique d'une reprise partielle.",
    )
    p(
        doc,
        "Chaque source peut être dépliée. Les passages du rapport et ceux de la source sont "
        "présentés côte à côte, avec leurs scores. Un passage surligné n'est pas une preuve "
        "juridique : il indique une zone à vérifier.",
    )

    h2(doc, "5.3 Télécharger le document annoté")
    p(
        doc,
        "Le bouton de téléchargement produit une copie du rapport avec les passages signalés en "
        "rouge et en gras. Pour un fichier Word, la mise en forme d'origine est conservée. Pour "
        "un PDF, un nouveau document lisible est généré : le fichier d'origine n'est jamais "
        "modifié. Cette copie annotée facilite l'instruction et la discussion avec le consultant.",
    )

    # ------------------------------------------------------------------
    h1(doc, "6. Consulter l'historique")
    p(
        doc,
        "L'historique regroupe toutes les analyses que vous avez lancées. Il ne montre pas les "
        "analyses des autres agents. Trois filtres sont disponibles : une recherche libre sur le "
        "nom du document ou la source, un filtre par décision et un filtre par type d'analyse.",
    )
    table(
        doc,
        ["Décision", "Filtre à utiliser"],
        [
            ["SIMILAIRE", "Alertes de similarité"],
            ["SIMILARITÉ PARTIELLE", "Correspondances partielles"],
            ["DIFFERENT", "Analyses sans alerte"],
            ["À EXAMINER", "Cas nécessitant une instruction"],
        ],
        widths=[32, 68],
        caption="Tableau 4 — Filtres de l'historique",
        font_size=9,
        first_col_bold=True,
    )
    p(
        doc,
        "Les résultats sont paginés par dix. Cliquez sur une ligne pour ouvrir le détail. Le "
        "bouton « Retirer » supprime l'analyse de votre historique, après confirmation ; le "
        "fichier déposé est également supprimé. Cette action est définitive.",
    )

    # ------------------------------------------------------------------
    h1(doc, "7. Exporter un résultat")
    p(
        doc,
        "Deux formats sont disponibles depuis l'historique : Excel et PDF. L'export reprend les "
        "informations principales de votre dernière analyse : document, type, décision, scores, "
        "durée et document de comparaison. Le PDF ajoute la liste des sources proches.",
    )
    callout(
        doc,
        "Limite actuelle",
        "L'export porte sur la dernière analyse, et non sur une sélection ou sur une période. "
        "Pour archiver plusieurs dossiers, ouvrez chaque détail et téléchargez le document annoté.",
        kind="warn",
    )

    # ------------------------------------------------------------------
    h1(doc, "8. Administration des comptes")
    p(
        doc,
        "L'espace Administration est réservé aux profils administrateurs. Il permet de créer un "
        "compte, de l'activer ou de le désactiver, de créer des rôles, de leur attribuer des "
        "permissions et de modifier le rôle d'un utilisateur.",
    )
    table(
        doc,
        ["Permission", "Ce qu'elle autorise"],
        [
            ["Vérifier un TDR", "Déposer et analyser un TDR"],
            ["Analyser un rapport", "Contrôler un rapport et l'associer à un TDR"],
            ["Consulter l'historique", "Voir et filtrer ses analyses"],
            ["Exporter les résultats", "Produire les exports PDF et Excel"],
            ["Gérer le registre", "Administrer les documents de référence"],
            ["Gérer les utilisateurs", "Créer, modifier et désactiver les comptes"],
            ["Gérer les paramètres", "Modifier les paramètres applicatifs"],
        ],
        widths=[35, 65],
        caption="Tableau 5 — Permissions métier",
        font_size=9,
        first_col_bold=True,
    )
    p(
        doc,
        "Deux garde-fous s'appliquent : un administrateur ne peut ni désactiver son propre "
        "compte, ni se retirer son rôle. Si aucun administrateur actif ne subsiste, la page de "
        "récupération permet à un utilisateur connecté de retrouver l'accès, lorsque "
        "l'installation l'autorise.",
    )

    # ------------------------------------------------------------------
    h1(doc, "9. Messages fréquents et conduite à tenir")
    table(
        doc,
        ["Message ou situation", "Cause probable", "Action"],
        [
            ["« Veuillez sélectionner un document Word ou PDF valide »",
             "Fichier absent, vide ou d'un autre format", "Choisir un .docx ou .pdf non vide"],
            ["« Format non pris en charge »", "Extension refusée", "Convertir le document"],
            ["« Le moteur d'analyse est indisponible »", "API arrêtée ou inaccessible",
             "Prévenir l'administrateur, réessayer plus tard"],
            ["« Analyse non terminée : … »", "Erreur renvoyée par l'API",
             "Lire le message, vérifier le format, réessayer"],
            ["« Le serveur LLM distant a dépassé le délai »",
             "Génération trop longue ou proxy interrompu",
             "Attendre au moins deux minutes, relancer l'analyse"],
            ["« Aucun verdict n'a été enregistré »",
             "Modèle indisponible ou réponse inexploitable",
             "Aucun résultat partiel n'est conservé ; relancer"],
            ["Aucune correspondance sur un document scanné",
             "PDF image sans texte", "OCR non disponible : traiter le document à la source"],
        ],
        widths=[36, 32, 32],
        caption="Tableau 6 — Messages et actions",
        font_size=8.5,
    )

    # ------------------------------------------------------------------
    h1(doc, "10. Bonnes pratiques et limites")
    bullets(doc, [
        ("Considérez le résultat comme une aide. ", "L'outil compare à un corpus interne ; il ne "
         "prouve ni l'originalité absolue, ni la fraude."),
        ("Lisez les passages, pas seulement le score. ", "Un score élevé peut provenir d'un "
         "vocabulaire administratif partagé ; un score moyen peut cacher une reprise ciblée."),
        ("Documentez votre décision. ", "Notez la référence consultée, les différences retenues et "
         "le motif de votre choix. La traçabilité formelle reste à renforcer dans l'application."),
        ("Ne déposez pas de document confidentiel sans autorisation. ", "Les fichiers sont "
         "conservés sur le serveur applicatif et les extraits sont transmis au fournisseur du "
         "modèle pour les TDR."),
        ("Signalez les anomalies. ", "Un document non analysable, un verdict incohérent ou une "
         "lenteur anormale doivent être remontés à l'administrateur."),
    ])
    p(
        doc,
        "Les limites actuelles sont connues : corpus interne, absence d'OCR, absence de "
        "workflow de décision, absence de mesure de performance. Elles n'empêchent pas un usage "
        "d'assistance, mais interdisent de présenter l'outil comme un dispositif de sanction "
        "automatique.",
    )

    # ------------------------------------------------------------------
    h1(doc, "Annexe — Lexique")
    table(
        doc,
        ["Terme", "Définition"],
        [
            ["TDR", "Termes de référence : document qui cadre une étude avant son lancement"],
            ["PTBA", "Plan de travail et budget annuel d'une structure"],
            ["Doublon", "Étude qui reprend un objet, un périmètre ou des objectifs déjà couverts"],
            ["Similarité hybride", "Score combinant proximité de vocabulaire et proximité de sens"],
            ["Embedding", "Représentation vectorielle du sens d'un texte"],
            ["Passage", "Extrait de document, généralement un paragraphe ou un groupe de phrases"],
            ["Couverture", "Part des passages du document candidat ayant une correspondance"],
            ["Verdict contextuel", "Appréciation portée sur l'identité de l'étude, au-delà du score"],
            ["RAG", "Recherche documentaire suivie d'une génération assistée par modèle de langage"],
        ],
        widths=[24, 76],
        caption="Tableau 7 — Lexique",
        font_size=9,
        first_col_bold=True,
    )
    p(doc, "Fin du manuel utilisateur.", italic=True, align="center", size=9)

    return save(doc, OUT)


if __name__ == "__main__":
    print(build())
