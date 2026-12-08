"""Lisez-moi — index des livrables TDRDOC-SCAN."""
from pathlib import Path

from docx_kit import (add_cover, bullets, callout, h1, h2, new_document, numbered, p, save,
                      table)
import donnees_avancement as d
from donnees_avancement import fr

OUT = Path(__file__).resolve().parents[1] / "00_Lisez-moi_Livrables.docx"


def build():
    doc = new_document("Lisez-moi", "Livrables TDRDOC-SCAN")

    add_cover(
        doc,
        program="Programme ELITE IT — Administration publique burkinabè",
        project="TDRDOC-SCAN — Registre national des études du PTBA",
        title="Livrables du projet",
        subtitle="Index, chiffres clés et ordre de lecture",
        version="1.0",
        date="Novembre 2026",
        classification="Document interne — diffusion restreinte",
        meta=[
            ("Objet", "Présenter le dossier de restitution et son contenu"),
            ("Périmètre", "Six documents Word et leurs annexes"),
            ("Référence", d.REFERENCE),
            ("Auteur", "Équipe projet TDRDOC-SCAN"),
            ("Format", "Word (.docx), police Times New Roman"),
            ("Destinataires", "Encadreurs, évaluateurs, équipe projet"),
        ],
    )

    # ------------------------------------------------------------------
    h1(doc, "1. Objet du dossier", new_page=True)
    p(
        doc,
        "Ce dossier constitue la restitution du projet TDRDOC-SCAN. Il décrit ce qui a été "
        "réalisé, comment le système fonctionne, comment il s'installe et s'utilise, où en est "
        "l'avancement et comment le valider.",
    )
    p(
        doc,
        "Les six documents sont autonomes mais cohérents entre eux. Ils partagent la même charte "
        "graphique, la même police Times New Roman et les mêmes chiffres de référence. Le taux de "
        "réalisation est calculé dans le rapport d'avancement et repris, en synthèse, dans le "
        "dossier de restitution.",
    )

    h1(doc, "2. Les livrables")
    table(
        doc,
        ["Réf.", "Fichier", "Contenu", "Destinataire"],
        [
            ["01", "Dossier_de_restitution_TDRDOC-SCAN.docx",
             "Synthèse, périmètre, fonctionnalités réalisées, architecture, taux de réalisation, "
             "écarts, sécurité, recommandations", "Évaluateurs, maître d'ouvrage"],
            ["02", "Dossier_de_conception_technique.docx",
             "Architecture, ingestion, moteurs, formules, seuils, modèle de données, API, "
             "configuration, dette technique", "Équipe technique, architectes"],
            ["03", "Manuel_utilisateur.docx",
             "Connexion, parcours TDR, contrôle de rapport, historique, exports, administration, "
             "messages d'erreur", "Agents et validateurs"],
            ["04", "Guide_installation_et_exploitation.docx",
             "Prérequis, installation, configuration, indexation, démarrage, sauvegarde, "
             "dépannage, checklist", "Administrateurs système"],
            ["05", "Rapport_avancement_et_taux_de_realisation.docx",
             "Méthode, notes par exigence, par lot et par composant, fonctions absentes, "
             "trajectoire de complétude", "Pilotage, jury"],
            ["06", "Plan_de_recette.docx",
             "Stratégie, jeu de données, 28 cas fonctionnels, 10 cas API, 12 cas sécurité, "
             "critères d'acceptation", "Recette, qualité"],
        ],
        widths=[6, 34, 40, 20],
        caption="Tableau 1 — Inventaire des livrables",
        font_size=7,
        align_center=[0],
    )

    h1(doc, "3. Chiffres clés à retenir")
    table(
        doc,
        ["Indicateur", "Valeur"],
        [
            ["Taux de réalisation global", f"{fr(d.GLOBAL_RATE)} %"],
            ["Cœur de détection", f"{fr(d.CORE_RATE)} %"],
            ["Socle documentaire", f"{fr(d.SOCLE_RATE)} %"],
            ["Industrialisation et mise en service", f"{fr(d.INDUSTRIAL_RATE)} %"],
            ["Exigences fonctionnelles", f"{fr(d.EF_RATE)} %"],
            ["Composants techniques", f"{fr(d.TECH_RATE)} %"],
            ["Documents de référence", "120 (60 TDR, 60 rapports)"],
            ["Routes applicatives", "24 routes Django, 4 routes d'API métier"],
            ["Historique de développement", "483 commits, 212 fichiers suivis"],
        ],
        widths=[58, 42],
        caption="Tableau 2 — Chiffres clés",
        font_size=9.5,
        first_col_bold=True,
    )
    callout(
        doc,
        "Lecture recommandée du taux",
        "Le taux global de " + fr(d.GLOBAL_RATE) + " % mesure un prototype avancé, pas un produit "
        "fini. Le cœur algorithmique est réalisé à " + fr(d.CORE_RATE) + " %, mais "
        "l'industrialisation reste à " + fr(d.INDUSTRIAL_RATE) + " %. Cette distinction est "
        "essentielle pour interpréter correctement le dossier.",
        kind="info",
    )

    h1(doc, "4. Ordre de lecture conseillé")
    numbered(doc, [
        ("Dossier de restitution. ", "Pour comprendre le projet, ses fonctions et son niveau "
         "d'avancement en une lecture."),
        ("Rapport d'avancement. ", "Pour vérifier le détail du calcul et les justifications "
         "exigence par exigence."),
        ("Dossier de conception. ", "Pour examiner les choix techniques, les formules et les "
         "seuils."),
        ("Manuel utilisateur. ", "Pour reproduire les parcours et préparer une démonstration."),
        ("Guide d'installation. ", "Pour installer l'environnement et exécuter les contrôles."),
        ("Plan de recette. ", "Pour organiser la validation et prononcer la réception."),
    ])
    p(
        doc,
        "Un lecteur pressé peut se limiter au dossier de restitution et au tableau de synthèse du "
        "rapport d'avancement. Un évaluateur technique lira en complément la conception et le plan "
        "de recette.",
    )

    h1(doc, "5. Conventions et avertissements")
    bullets(doc, [
        ("Périmètre évalué. ", "Branche " + d.BRANCHE + ", commit du 2 novembre 2026."),
        ("Nature des taux. ", "Auto-évaluation d'ingénierie fondée sur la revue du code ; aucune "
         "campagne de tests n'a été exécutée."),
        ("Absence de métriques. ", "Aucune mesure de précision, de rappel ou de faux positifs "
         "n'est disponible à ce jour."),
        ("Documents confidentiels. ", "Les documents ne contiennent aucun secret, aucune clé ni "
         "mot de passe."),
        ("Mise à jour. ", "Toute modification du code postérieure au 2 novembre 2026 rend les "
         "chiffres caducs."),
    ])
    callout(
        doc,
        "Avertissement",
        "Les documents distinguent systématiquement ce qui est réalisé, ce qui est partiel et ce "
        "qui est absent. Cette rigueur est volontaire : elle permet au jury d'évaluer le projet "
        "sur des faits vérifiables, et à l'équipe de construire une feuille de route crédible.",
        kind="warn",
    )

    h2(doc, "5.1 Reproductibilité")
    p(
        doc,
        "Les documents ont été générés par script à partir des données du dépôt et de la matrice "
        "d'évaluation. Les sources de génération sont conservées dans le dossier _generation : "
        "charte de mise en page, figures, matrice d'avancement et un script par livrable. Les "
        "fichiers produits sont des documents Word autonomes, images comprises.",
    )
    table(
        doc,
        ["Élément", "Rôle"],
        [
            ["docx_kit.py", "Charte Times New Roman, styles, tableaux, encadrés, figures"],
            ["figures.py", "Schémas d'architecture, de parcours, de données et graphiques"],
            ["donnees_avancement.py", "Matrice d'évaluation et calcul des taux"],
            ["00 à 06_*.py", "Génération de chaque livrable"],
            ["figures/", "Images PNG utilisées dans les documents"],
        ],
        widths=[30, 70],
        caption="Tableau 3 — Sources de génération",
        font_size=9,
        first_col_bold=True,
    )
    p(doc, "Fin du document.", italic=True, align="center", size=9)

    return save(doc, OUT)


if __name__ == "__main__":
    print(build())
