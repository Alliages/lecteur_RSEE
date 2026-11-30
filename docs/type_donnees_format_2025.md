# Type de donnée des fiches dans le format RSEE 2025

Constat du 30/11/2026 sur un RSEE exporté par **Pleiades 6.26.2.1** (IZUBA énergies) au format
**`Datas_Comp version="2025.D1.0.0"`**, issu du dossier de travail `RSEE_C4`. Le fichier n'est pas
dans le dépôt, qui ne contient aucun RSEE (données nominatives).

Les 10 autres RSEE de ce dossier sont aux formats `2022.D1.0.0` ou `2023.D1.0.0` et emploient
toujours les codes 1, 2, 3, 5, 6, 7 et 10 (voir `type_donnees_hypotheses.csv`). Le RSEE au format
2025 n'en emploie plus aucun, sauf le 7 : il utilise une **nouvelle numérotation, de 11 à 14**.

## Codes observés (292 composants)

| Code | Nb | id_produit | Exemples de noms | Lecture retenue |
|---|---|---|---|---|
| 7 | 25 | bloc `donnees_configurateur`, `id_base` 1001 (bétons), 1004, 1014 | « Dalle C40_50 XC CEMIIIB 90kg_m³ en m3 » | Fiche configurée (inchangé) |
| 11 | 69 | 59 `INIES_I…`, 10 PEP ecopassport (SCGA, PGRP, OTIS, SPWR, MEFR, SCHN) | « Fibraroc 35 200mm », « GEN Platform 1000 & 1600 kg » | **Fiche individuelle**, FDES ou PEP |
| 12 | 53 | 49 `INIES_C…`, 2 PEP collectifs `UNIC-…`, 2 `INIES_I…` | « Escalier droit en béton », « Bouche d'extraction d'air » | **Fiche collective**, FDES ou PEP |
| 13 | 140 | 100 % `INIES_D…` | « Acier de ferraillage - DONNEE ENVIRONNEMENTALE PAR DEFAUT » | **Donnée par défaut (DED)** |
| 14 | 5 | `INIES_D…` : 4 lots forfaitaires (lots 10 et 11), 1 fluide `INIES_DFLU…` | « [RE2020] Lot forfaitaire – Lot 10 – … », « Fluide frigorigène R410A - DONNEE ENVIRONNEMENTALE CONVENTIONNELLE » | **Donnée conventionnelle** (anciens 5 et 6 réunis) |

Comptage croisé code × famille d'identifiant :

| Code | INIES_I | INIES_C | INIES_D | PEP ecopassport | Configurateur |
|---|---|---|---|---|---|
| 7 | | | | | 25 |
| 11 | 59 | | | 10 | |
| 12 | 2 | 49 | | 2 | |
| 13 | | | 140 | | |
| 14 | | | 5 | | |

## Ce qu'il faut en retenir

- La nouvelle numérotation sépare les fiches **individuelles (11)** des **collectives (12)**, et non
  plus les FDES des PEP. C'est la logique que Vizcab appliquait déjà aux codes 1 et 2. Pour savoir
  si une fiche est une FDES ou un PEP, il faut lire l'identifiant (`ABCD-00000-V…` = PEP ecopassport).
- Le code **13** remplace le 3 (DED).
- Le code **14** réunit les anciens 5 (fluide frigorigène) et 6 (lot ou sous-lot forfaitaire),
  tous deux nommés « DONNEE ENVIRONNEMENTALE CONVENTIONNELLE » dans INIES.
- Anomalie mineure : la cornière en acier recyclé `INIES_IGOE20250709_125520`, qui est une FDES
  individuelle, apparaît deux fois en code 12.
- Codes à surveiller : le réemploi (ancien 10) et les autres codes éventuels du format 2025 n'ont
  pas été observés. Un code inconnu reste affiché brut.
- Statut : **déduit** du contenu des fiches, faute de description officielle du format 2025. À
  confirmer par la XSD du RSEE 2025 ou par d'autres logiciels exportant ce format.

## Effet sur le lecteur avant correction (0.9.19)

- 267 composants sur 292 affichés « code 11 », « code 12 »… sans libellé.
- Graphiques : toutes ces fiches classées en « Autres », sans répartition FDES / PEP / DED ni
  forfaitaire détecté, car `estForfaitaire` ne testait que les codes 5 et 6.
- Filtre par type : entrées « Type (code 11) », etc.

## Correction

`typeDonneesLu` (`js/codes.js`) ramène les codes du format 2025 aux codes de 2022, qui servent au
tri, au filtre et aux graphiques :

| Code 2025 | Règle | Code retenu |
|---|---|---|
| 11, 12 | identifiant de PEP ecopassport | 2 (PEP) |
| 11, 12 | sinon | 1 (FDES) |
| 13 | nom contenant « forfaitaire » | 6 |
| 13 | sinon | 3 (DED) |
| 14 | `INIES_DFLU…` ou nom contenant « fluide frigorig » | 5 (fluide frigorigène) |
| 14 | sinon | 6 (lot ou sous-lot forfaitaire) |

L'onglet Composants affiche le libellé du type retenu, avec « code 11 dans le RSEE » à côté ; la
raison du changement apparaît dans l'infobulle. Les codes 11 à 14 ont leur libellé dans
`donnees/codes_RSEE.csv`. La référence Python (`tests/reference.py`) applique les mêmes règles, et
`tests/test_lecture.py` vérifie des cas tirés de ce RSEE.
