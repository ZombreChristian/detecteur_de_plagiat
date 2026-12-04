# Liste des documents de la base documentaire

Ce fichier liste les fichiers attendus dans `donnees/documents/`. Les documents eux-mêmes ne sont **pas** dans Git (certains sont confidentiels) : ils sont transmis à part par l'équipe projet, dans le fichier `documents_TDRDOC-SCAN.zip` (voir le README, étape 6). Utiliser cette liste pour vérifier que le dossier reçu est complet.

- **104 PDF** : 14 TDR ou cahiers des charges, 90 rapports ou livrables d'études.
- **10 fichiers OCR** (`.ocr.txt`) : texte des PDF scannés, à garder à côté du PDF du même nom. S'ils manquent, l'application les recrée par OCR au premier démarrage (Tesseract requis).
- **Total : 114 fichiers**, environ 349 Mo.

Vérification rapide dans PowerShell, depuis la racine du dépôt :

```powershell
(Get-ChildItem donnees\documents\*.pdf).Count        # attendu : 104
(Get-ChildItem donnees\documents\*.ocr.txt).Count    # attendu : 10
```

Certains noms contiennent des caractères mal encodés (par exemple `Ã©` au lieu de `é`) : ce sont les noms d'origine des fichiers, **ne pas les renommer**. Le texte OCR est associé à son PDF par le nom exact.

## Fichiers OCR (PDF scannés)

| Fichier OCR | PDF associé |
|---|---|
| `Guide d'Ã©laboration et de mise en oeuvre SDSI.ocr.txt` | `Guide d'Ã©laboration et de mise en oeuvre SDSI.pdf` |
| `Guide pratique et Templates SDSI.ocr.txt` | `Guide pratique et Templates SDSI.pdf` |
| `Plan de renforcement de capacitÃ©s .ocr.txt` | `Plan de renforcement de capacitÃ©s .pdf` |
| `Plan_d_actions_de_la_Strategie_Nationale_de_Developpement_de_l_Economie_Numerique_2018-2020.ocr.txt` | `Plan_d_actions_de_la_Strategie_Nationale_de_Developpement_de_l_Economie_Numerique_2018-2020.pdf` |
| `RÃ©fÃ©rentiel Urbanisation SI.ocr.txt` | `RÃ©fÃ©rentiel Urbanisation SI.pdf` |
| `SNPLL 2021-2025-Scanne_1.ocr.txt` | `SNPLL 2021-2025-Scanne_1.pdf` |
| `SNPLL-PA-2021-2023-Scanne.ocr.txt` | `SNPLL-PA-2021-2023-Scanne.pdf` |
| `Strategie_Nationale_de_Developpment_de_l_Economie_Numerique_2018-2020.ocr.txt` | `Strategie_Nationale_de_Developpment_de_l_Economie_Numerique_2018-2020.pdf` |
| `Stratégie et plan de communication de l'ANPTIC 2021_2023.ocr.txt` | `Stratégie et plan de communication de l'ANPTIC 2021_2023.pdf` |
| `TDR_Etude_PICP_secteur_postal.ocr.txt` | `TDR_Etude_PICP_secteur_postal.pdf` |

## PDF

| N° | Fichier | Nature | Taille |
|---|---|---|---|
| 1 | `1-MENPTD Rapport final de l_étude CAERD- 10122021.pdf` | Rapport ou livrable d'étude | 370 Ko |
| 2 | `2-Module 1 histoire_informatique.pdf` | Rapport ou livrable d'étude | 1328 Ko |
| 3 | `20 04 08 BKF021-P2-Manuel de Procedures Techniques de l'ANPTIC  V4.0.pdf` | Rapport ou livrable d'étude | 2147 Ko |
| 4 | `22042021 - RAPPORT FINAL ETUDE SUR LA LOI SUR LA START-UP DU NUMERIQUE.pdf` | Rapport ou livrable d'étude | 2011 Ko |
| 5 | `3-Module 2 securite_numerique.pdf` | Rapport ou livrable d'étude | 875 Ko |
| 6 | `4-Module 3 Algorithmique et programmation C.pdf` | Rapport ou livrable d'étude | 750 Ko |
| 7 | `6-Module 5 developpement_mobile.pdf` | Rapport ou livrable d'étude | 7685 Ko |
| 8 | `7-Module 6 développement androïde.pdf` | Rapport ou livrable d'étude | 610 Ko |
| 9 | `A  B  Manuel des Projets de l'ANPTIC Préambule - CoRev  Déf .pdf` | Rapport ou livrable d'étude | 982 Ko |
| 10 | `Analyse_fonctionnelle_et_technique.pdf` | Rapport ou livrable d'étude | 356 Ko |
| 11 | `Audit Fonctionnel du RESINA.pdf` | Rapport ou livrable d'étude | 4353 Ko |
| 12 | `BASE DE DONNEES GEOGRAPHIQUES SIG DE TOUTES LES INFRASTRUCTURES RECENCEES ET GEO-REFERENCEES_Obs.pdf` | Rapport ou livrable d'étude | 3360 Ko |
| 13 | `BFA SIGIEP - Rapport Final V1.0-1.pdf` | Rapport ou livrable d'étude | 4891 Ko |
| 14 | `BKF_021 • Tâche 2 – Produit 12 – Base de données géolocalisées des bâtiments.pdf` | Rapport ou livrable d'étude | 1245 Ko |
| 15 | `BKF_021 • Tâche 2 – Produit 3 – Cartographie du réseau ANPTIC.pdf` | Rapport ou livrable d'étude | 2203 Ko |
| 16 | `Burkina Faso - Etat des lieux reglementaire - version finale 28062021.pdf` | Rapport ou livrable d'étude | 3639 Ko |
| 17 | `Business_plan_composante_TIC_technopole_ERTIC (2).pdf` | Rapport ou livrable d'étude | 3777 Ko |
| 18 | `C  Manuel des Projets de l'ANPTIC - Procédures de Programmation des activités  Planifaction Budgétaire - Déf .pdf` | Rapport ou livrable d'étude | 622 Ko |
| 19 | `CRISTAL_NOC-BF_APS_CVC_TN_NDC CLIMATISATION NOC.pdf` | Rapport ou livrable d'étude | 414 Ko |
| 20 | `Cahier des charges.pdf` | Rapport ou livrable d'étude | 730 Ko |
| 21 | `D  Manuel ANPTIC Procédures de Passation des marchés Déf .pdf` | Rapport ou livrable d'étude | 681 Ko |
| 22 | `DESCRIPTIF-ADDUCTION D'EAU POTABLE -IMMEUBLE R+7.pdf` | Rapport ou livrable d'étude | 264 Ko |
| 23 | `DESCRIPTIF-PLOMBERIE-IMMEUBLE R+7.pdf` | Rapport ou livrable d'étude | 301 Ko |
| 24 | `DSP BF - Etude économique_et_financière_VF_Mars2021.pdf` | Rapport ou livrable d'étude | 4260 Ko |
| 25 | `Descriptif technique_2.pdf` | TDR / cahier des charges | 7406 Ko |
| 26 | `Document RGI V1.0 .pdf` | Rapport ou livrable d'étude | 985 Ko |
| 27 | `Document RMQ-SI.pdf` | Rapport ou livrable d'étude | 610 Ko |
| 28 | `E  Manuel ANPTIC Procédures de gestion des immobilisations Déf .pdf` | Rapport ou livrable d'étude | 447 Ko |
| 29 | `E-Burkina_Benchmark V2.0 cor02082021.pdf` | Rapport ou livrable d'étude | 1881 Ko |
| 30 | `Etat des lieux des infrastructures d'acces FTTx existantes.pdf` | Rapport ou livrable d'étude | 2837 Ko |
| 31 | `Etude PICP.pdf` | Rapport ou livrable d'étude | 12516 Ko |
| 32 | `Etude PNA.pdf` | Rapport ou livrable d'étude | 3407 Ko |
| 33 | `Etude de faisabilité PNA.pdf` | Rapport ou livrable d'étude | 2650 Ko |
| 34 | `Etude de faisabilité technique de deploiement (compressé).pdf` | Rapport ou livrable d'étude | 8776 Ko |
| 35 | `Etude juridique Audit.pdf` | Rapport ou livrable d'étude | 406 Ko |
| 36 | `Etude juridique V1.2_Vf.pdf` | Rapport ou livrable d'étude | 759 Ko |
| 37 | `Etude_Densité.pdf` | Rapport ou livrable d'étude | 686 Ko |
| 38 | `Etude_Géomarketing.pdf` | Rapport ou livrable d'étude | 1483 Ko |
| 39 | `Evaluation de deux immeubles_VF.pdf` | Rapport ou livrable d'étude | 1725 Ko |
| 40 | `F  Manuel ANPTIC Procédures de gestion des RH Déf .pdf` | Rapport ou livrable d'étude | 604 Ko |
| 41 | `FACADE EST.pdf` | Rapport ou livrable d'étude | 242 Ko |
| 42 | `G  Manuel ANPTIC Procédures de gestion de la tréorerie Déf .pdf` | Rapport ou livrable d'étude | 485 Ko |
| 43 | `Gouvernance SI- DÃ©finition de la cible- ScÃ©narios d'Ã©volution et recommandations VF.pdf` | Rapport ou livrable d'étude | 774 Ko |
| 44 | `Guide d'utilisation du RMQ.pdf` | Rapport ou livrable d'étude | 1111 Ko |
| 45 | `Guide d'Ã©laboration et de mise en oeuvre SDSI.pdf` | TDR / cahier des charges — scanné, texte OCR fourni | 2649 Ko |
| 46 | `Guide de dÃ©livrance_VF.pdf` | Rapport ou livrable d'étude | 485 Ko |
| 47 | `Guide de mise en oeuvre RGI 1.0.pdf` | Rapport ou livrable d'étude | 745 Ko |
| 48 | `Guide de mise oeuvre de la gouvernance SI cible de l'administration publique VF.pdf` | Rapport ou livrable d'étude | 539 Ko |
| 49 | `Guide pratique et Templates SDSI.pdf` | TDR / cahier des charges — scanné, texte OCR fourni | 12386 Ko |
| 50 | `H  Procédures comptables  Financières - Déf .pdf` | Rapport ou livrable d'étude | 913 Ko |
| 51 | `Livrable Produit 5 - etude de faisabilite - Version finale - 20191014.pdf` | Rapport ou livrable d'étude | 2411 Ko |
| 52 | `Livrable Produit 6 - Plan d'affaires version finale - 20191014.pdf` | Rapport ou livrable d'étude | 1946 Ko |
| 53 | `MENPTD_Burkina Faso_PPP_Formation_VConsolidée.pdf` | Rapport ou livrable d'étude | 7546 Ko |
| 54 | `MENPTD_PPP_Rapport Phase I_VF.pdf` | Rapport ou livrable d'étude | 6770 Ko |
| 55 | `MENPTD_Reunion_PPP_210322_Restitution_Rapport_Phase I_vf.pdf` | Rapport ou livrable d'étude | 2770 Ko |
| 56 | `Manuel de suivi-évaluation des projets de l'ANPTIC_Finale_Novembre 2019.pdf` | Rapport ou livrable d'étude | 1762 Ko |
| 57 | `N0C BF-APD-Note de calcul-PLOMBERIE PROTECTION INCENDIE.pdf` | Rapport ou livrable d'étude | 1069 Ko |
| 58 | `NOC BF - APD - Plancher technique_CCTP.pdf` | TDR / cahier des charges | 1051 Ko |
| 59 | `NOC BF-APD-PLOMBERIE PROTECTION INCENDIE.pdf` | TDR / cahier des charges | 1277 Ko |
| 60 | `NOC BF-APD_CFO_CCTP.pdf` | TDR / cahier des charges | 1357 Ko |
| 61 | `NOC BF_APD_CFA_CCTP.pdf` | TDR / cahier des charges | 1196 Ko |
| 62 | `NOC BF_Note de calcul.pdf` | Rapport ou livrable d'étude | 3162 Ko |
| 63 | `NOC BF_Notes d'hypothèses générales.pdf` | Rapport ou livrable d'étude | 2829 Ko |
| 64 | `NOTE DE CALCUL EAUX PLUVIALES.pdf` | Rapport ou livrable d'étude | 455 Ko |
| 65 | `NOTE DE CALCUL EAUX USEES-EAUX VANNES.pdf` | Rapport ou livrable d'étude | 508 Ko |
| 66 | `PSD_Poste BF_2022-2026-VD.pdf` | Rapport ou livrable d'étude | 873 Ko |
| 67 | `Plan de conduite de changement pour la mise oeuvre de la gouvernance SI cible de l'administration publique VF.pdf` | Rapport ou livrable d'étude | 828 Ko |
| 68 | `Plan de renforcement de capacitÃ©s .pdf` | Rapport ou livrable d'étude — scanné, texte OCR fourni | 8189 Ko |
| 69 | `Plan_d_actions_SNDP.pdf` | Rapport ou livrable d'étude | 1371 Ko |
| 70 | `Plan_d_actions_de_la_Strategie_Nationale_de_Developpement_de_l_Economie_Numerique_2018-2020.pdf` | Rapport ou livrable d'étude — scanné, texte OCR fourni | 2040 Ko |
| 71 | `Produit 7 - .pdf` | Rapport ou livrable d'étude | 4182 Ko |
| 72 | `RAPPORT-DIAGNOSTIC SUR LA Maturite numérique_version finale.pdf` | Rapport ou livrable d'étude | 2225 Ko |
| 73 | `Rapport Final_VF.pdf` | Rapport ou livrable d'étude | 243 Ko |
| 74 | `Rapport Préliminaire révisé_05.12.2019.pdf` | Rapport ou livrable d'étude | 3695 Ko |
| 75 | `Rapport REC-REM VF.pdf` | Rapport ou livrable d'étude | 2565 Ko |
| 76 | `Rapport d'etat des lieux des infrastructures numeriques alternatives publiques existantes.pdf` | Rapport ou livrable d'étude | 1363 Ko |
| 77 | `Rapport d'etude sur l'état des fibres alternatives.pdf` | Rapport ou livrable d'étude | 3227 Ko |
| 78 | `Rapport diagnostic qualitÃ© DSI.pdf` | Rapport ou livrable d'étude | 1588 Ko |
| 79 | `Rapport final Etude de faisabilité JND.pdf` | Rapport ou livrable d'étude | 2301 Ko |
| 80 | `Rapport_final_Observatoire.pdf` | Rapport ou livrable d'étude | 5290 Ko |
| 81 | `RÃ©fÃ©rentiel Urbanisation SI.pdf` | Rapport ou livrable d'étude — scanné, texte OCR fourni | 20621 Ko |
| 82 | `SNPLL 2021-2025-Scanne_1.pdf` | Rapport ou livrable d'étude — scanné, texte OCR fourni | 17655 Ko |
| 83 | `SNPLL-PA-2021-2023-Scanne.pdf` | Rapport ou livrable d'étude — scanné, texte OCR fourni | 16125 Ko |
| 84 | `Strategie_Nationale_de_Developpment_de_l_Economie_Numerique_2018-2020.pdf` | Rapport ou livrable d'étude — scanné, texte OCR fourni | 2215 Ko |
| 85 | `Strategie_nationale_de_developpement_du_sous-secteur_postal.pdf` | Rapport ou livrable d'étude | 1304 Ko |
| 86 | `Stratégie Nationale de Développement de l'Accès Universel.pdf` | Rapport ou livrable d'étude | 835 Ko |
| 87 | `Stratégie et plan de communication de l'ANPTIC 2021_2023.pdf` | Rapport ou livrable d'étude — scanné, texte OCR fourni | 55505 Ko |
| 88 | `TDR_Business_plan_technopole_ERTIC.pdf` | TDR / cahier des charges | 644 Ko |
| 89 | `TDR_Etude_PICP_secteur_postal.pdf` | TDR / cahier des charges — scanné, texte OCR fourni | 4220 Ko |
| 90 | `TDR_Etude_REC-REM_emplois_competences.pdf` | TDR / cahier des charges | 491 Ko |
| 91 | `TDR_Etude_faisabilite_PNA_adressage.pdf` | TDR / cahier des charges | 349 Ko |
| 92 | `TDR_extrait_Audit_fonctionnel_RESINA.pdf` | TDR / cahier des charges | 391 Ko |
| 93 | `TDR_extrait_BKF021_Produit5_faisabilite.pdf` | TDR / cahier des charges | 114 Ko |
| 94 | `TDR_extrait_Etude_CAERD_modules_formation.pdf` | TDR / cahier des charges | 107 Ko |
| 95 | `Tache 3_Produit 10 - Cadre de Suivi-Evaluation - OCTOBRE 2019_25102019.pdf` | Rapport ou livrable d'étude | 2037 Ko |
| 96 | `Tache 3_Produit 11 - Aide a la formalisation du budget - OCTOBRE 2019_25102019.pdf` | Rapport ou livrable d'étude | 1727 Ko |
| 97 | `Tache 3_Produit 8 - Vision Strategique ANPTIC - Avril 2019.pdf` | Rapport ou livrable d'étude | 3321 Ko |
| 98 | `Tache 3_Produit 9 - Definition du Plan d'Actions - OCTOBRE 2019_25102019.pdf` | Rapport ou livrable d'étude | 3492 Ko |
| 99 | `Tâche 2 - Produit 4 - Cartographie de la demande.pdf` | Rapport ou livrable d'étude | 7656 Ko |
| 100 | `UNCDF - Plan de Renforcement de Lexpertise Numerique - V2.pdf` | Rapport ou livrable d'étude | 771 Ko |
| 101 | `UNCDF - SYNTHESE -Plan de Renforcement de Lexpertise Numerique -  V2.pdf` | Rapport ou livrable d'étude | 586 Ko |
| 102 | `VFR_Blueprint VF.pdf` | Rapport ou livrable d'étude | 3414 Ko |
| 103 | `eBF_Burkina_Référentiel_National_Pondération_v1.3_191123.pdf` | Rapport ou livrable d'étude | 4618 Ko |
| 104 | `etude transport.pdf` | Rapport ou livrable d'étude | 501 Ko |
