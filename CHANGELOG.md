# CHANGELOG — lecteur_RSEE

## 0.9.27 — 2026-12-23

Éligibilité à la base du HUB : page ouverte par un bouton discret, en bas de l'onglet Graphiques du HUB.

- Filtres appliqués avant l'entrée dans la base, chacun OK, en avertissement ou bloquant : RSEE complet (RSET et
  RSEnv), impact carbone des lots 2 à 13, Ic construction et Ic énergie sous leur seuil 2022.
- Verdict par bâtiment : un bâtiment exclu n'exclut pas les autres.
- Lot vide = absent ou à 0. Lots 12 et 13 vides : avertissement seulement. Lot à 0 mais renseigné par étape du
  cycle de vie (7 RSEE de test sur 16) : avertissement.
- Seuil 2022 absent du RSEE : avertissement, sauf si la valeur respecte déjà le seuil donné.
- Accès direct par l'adresse `index.html?eligibilite` : la page accepte tout fichier (XML, PDF, archive…) et donne
  aussitôt le résultat ; un fichier qui n'est pas un RSEE est bloqué, avec la raison. Choisir un onglet ramène au
  lecteur normal et retire `?eligibilite` de l'adresse.
- Doublons : les 17 champs du Power BI sont affichés, avec la Sref et l'Ic construction ; pas de comparaison.

## 0.9.26 — 2026-12-21

Graphiques du HUB : confort d'été, DH par groupe.

- Une barre horizontale par groupe, face au seuil bas (350 °C.h) et au seuil haut (DH max du groupe), après les
  écarts aux seuils. Couleur selon la chaleur dans chaque bâtiment : du jaune du logo HUB (groupe le moins
  chaud) à l'orange foncé (le plus chaud) ; rouge foncé et ✕ en cas de dépassement.
- Projet : les groupes d'un même bâtiment sont resserrés sous son nom, avec un espace avant le bâtiment suivant.
- Seuil haut commun : un trait sur toute la hauteur. Seuils différents : un trait et sa valeur par groupe.
- Tableau de données avec l'écart au seuil haut et la situation de chaque groupe ; export PNG et CSV.
- DH absent (RT2012 par exemple) : la raison remplace le graphique.

## 0.9.25 — 2026-12-21

Schéma de l'organisation du fichier, groupes compris, et note d'estimation des jalons repliable.

- Onglet Informations : schéma vertical bâtiment → zone → groupe sous les fiches, avec tous les bâtiments pour
  le projet, sinon le bâtiment ou la zone choisi. Une légende rappelle ce que porte chaque niveau.
- Groupes lus dans les entrées du RSET : surface, climatisé ou non, catégorie CE1 / CE2, réseau de chaleur, numéro
  dans le fichier.
- Remplace le tableau « Zones du bâtiment » ; la SHAB d'une zone se lit dans sa fiche.
- RSEnv seul : le schéma s'arrête aux zones, avec une note.
- Arborescence : icône et nombre de groupes sur chaque zone.
- Indicateurs : la note « Seuils des jalons estimés » est repliée par défaut ; un clic l'ouvre.

## 0.9.24 — 2026-12-21

DH : groupe nommé à chaque niveau, DH manquants et études différentes signalés.

- Le DH est enregistré par groupe, jamais par zone ni par bâtiment. Le groupe retenu (le plus proche de son
  DH max) est maintenant nommé dans la Synthèse, le tableau du projet et les risques, précédé de sa zone si le
  bâtiment en a plusieurs.
- Carte DH : même libellé « zone / groupe », et étendue des DH quand il y a plusieurs groupes.
- Badge d'inconfort reformulé : un DH au-delà de 350 °C.h n'est pas un dépassement du seuil.
- Verdict : « Non renseigné » dès qu'un groupe n'a pas de DH ou de DH max, sauf si un autre groupe dépasse.
  Il pouvait être « Conforme ». Aucune valeur n'est alors retenue ; le détail reste sur la carte DH.
- Contrôle du fichier, nouvelles alertes : RSET RT2012 (Tic à la place du DH), aucun DH, groupe des entrées
  sans DH, groupe absent des entrées, bâtiment différent entre entrées et sorties, DH ou DH max vide, Sref
  différente de plus de 1 % entre RSEnv et RSET.
- RSET seul : le rattachement des groupes aux zones n'est plus « à vérifier » quand entrées et sorties concordent.
- Valeurs et verdicts DH inchangés sur les 41 RSEE et RSET disponibles.
- Tests : 12 RSEE synthétiques pour les DH ; Sref, noms de groupes et badges vérifiés sur chaque RSEE.

## 0.9.23 — 2026-12-21

Jalons RE2020 : seuils Ic construction estimés corrigés.

- Les seuils estimés pour RE2025, RE2028 et RE2031 étaient trop hauts (jusqu'à +27 %) : seul l'Ic
  construction max moyen changeait d'un jalon à l'autre. Sont maintenant recalculés pour chaque jalon :
  - Mi DED : relève le seuil en RE2022, vaut 0 en RE2025, l'abaisse à partir de RE2028 ; le lot 13 ne
    compte plus dans l'Ic DED à partir de RE2025 ;
  - Mi PV : lot 13 au-delà de 20 kg éq. CO₂/m² à partir de RE2025 ;
  - Mi surf du logement collectif : nouvelle formule jusqu'à 1 300 m² et surcroît pour les logements de
    40 m² au plus, à partir de RE2025 (surface de l'usage dans tout le bâtiment).
- Le niveau atteint estimé peut donc baisser. Les verdicts, calculés sur le seuil du RSEE, ne changent pas.
- Valeurs recopiées de l'outil Seuils RE2020 1.2.4 dans `js/reglages_seuils.js` : l'application reste
  autonome. Les Ic construction max moyens étaient déjà identiques.
- Précision sur les 4 RSEE de test qui donnent ces seuils : juste à 0,1 % près pour 7 zones sur 10. Pour les
  3 autres, de −0,3 % à −7,5 % : le logiciel y garde le Mi DED de RE2022 à tous les jalons.
- Non calculé : modulations du décret n° 2026-200 (IGH, hauteur sous plafond, agréments extérieurs…).
- Tests : quatre cas chiffrés avec l'outil Seuils RE2020, au départ de RE2022 et de RE2025.

## 0.9.22 — 2026-12-01

Graphiques du HUB : export de l'image et des chiffres de chaque graphique.

- Deux boutons sous chaque graphique : « Télécharger l'image (PNG) » et « Télécharger les données (CSV) ».
- Image : titre, sous-titre, logo du HUB, légende des contributeurs, graphique et cartes des macro-lots,
  comme à l'écran, en double résolution ; en pied, la vue, le nom du fichier et la version. Page ouverte
  depuis le disque (`file://`) : image sans le logo, le navigateur interdisant de le lire dans un canevas
  (le logo y est sur GitHub Pages).
- CSV pour Excel en français : point-virgule, virgule décimale, UTF-8 avec BOM, nombres sans espace des
  milliers, valeur absente = cellule vide. En tête : graphique, sous-titre, vue, fichier ; puis le tableau
  « Voir les données », les chiffres des cartes des macro-lots (nature des fiches) et les notes.
- Nom des fichiers : `<RSEE>_<graphique>_<vue>.png` / `.csv`, sans accents.
- CSP : images `blob:` admises (Plotly crée l'image du graphique par une URL `blob:` locale) ; toujours
  aucune connexion possible.
- Nouveau fichier `js/export_graphiques.js` ; réglages de l'export dans `REGLAGES_GRAPHIQUES.export`.
- Champs des graphiques (Ic énergie saisi, nombre de sous-lots) : la carte n'est redessinée que si la
  valeur change, et les boutons d'export restent en place au redessin (saisir puis cliquer directement
  sur un bouton perdait le clic).
- Tests : boutons d'export, CSV (nom, en-tête, Ic énergie saisi, nombres lisibles par Excel) et taille du PNG.

## 0.9.20 — 2026-12-01

Corrections issues d'un audit du code : lecture plus sûre, doublons retirés, tests utilisables sans RSEE.

- Erreur pendant la lecture d'un fichier (structure inattendue) : message « Le fichier n'a pas pu être
  lu. » et page remise à zéro. Avant, l'ancien fichier restait affiché sous le nom du nouveau, sans
  message.
- Deux fichiers ouverts coup sur coup : le dernier ouvert reste affiché, même si le premier est plus
  lent à lire (fichier OneDrive pas encore téléchargé, par exemple).
- Lot ou sous-lot sans attribut `ref` : lu, et signalé « sans référence » par le contrôle du fichier
  (il faisait échouer la lecture).
- Lien vers l'outil Seuils : les noms de départements viennent de `js/departements.js` ; seul l'écart
  propre à l'outil (2B, « Corse Haute-Corse ») reste dans `js/reglages_seuils.js` (96 lignes en moins).
  Code du département ramené à deux caractères par une seule fonction, `cleDepartement`.
- `js/enveloppe.js` reprend les outils de lecture XML de `js/lecture.js` au lieu de les recopier
  (chargé après lui).
- Tests : sans RSEE dans `tests/rsee/`, les contrôles qui n'en ont pas besoin tournent quand même. Nouveau
  RSEE synthétique écrit dans le test : erreur de lecture, ouvertures rapprochées, sous-lot sans
  référence ; contrôle du nom de département envoyé à l'outil Seuils et du badge de version du README.
- README : badge de version à jour.

## 0.9.19 — 2026-11-30

Type de donnée des fiches : codes corrigés quand le logiciel ne suit pas l'usage commun.

- Constat sur 23 RSEE (`docs/type_donnees_hypotheses.csv`) : Pleiades, ClimaWin et One Click LCA
  codent 1 les FDES et 2 les PEP, alors que Vizcab code 1 les fiches individuelles et 2 les
  collectives, FDES ou PEP (des centaines de bétons et de canalisations lus comme PEP). SustainEcho
  code 3 les lots forfaitaires et 6 les fluides frigorigènes.
- Nouvelle fonction `typeDonneesLu` (`js/codes.js`) : l'identifiant tranche (INIES_I…/INIES_C… =
  FDES, ABCD-00000-V… = PEP ecopassport), le nom repère les lots forfaitaires et les fluides.
- Onglet Composants : libellé du type corrigé, « code N dans le RSEE » à côté et raison en
  infobulle ; filtre et tri sur le type corrigé. Graphiques : nature des fiches sur le type corrigé.
- Table des codes : code 5 renommé « Donnée conventionnelle (fluide frigorigène) », indices
  complétés par les préfixes INIES.
- Tests : règles réécrites dans la référence Python, cas tirés de vrais RSEE.
- Format RSEE 2025 (`Datas_Comp version="2025.D1.0.0"`, Pleiades 6.26) : nouvelle numérotation des
  types, constatée sur un RSEE (`docs/type_donnees_format_2025.md`). 11 = fiche individuelle et
  12 = fiche collective, FDES ou PEP ; 13 = DED ; 14 = donnée conventionnelle (lots forfaitaires et
  fluides). Avant cette correction, 267 composants sur 292 s'affichaient en code brut et étaient
  classés « Autres » dans les graphiques. `typeDonneesLu` les ramène aux codes 1, 2, 3, 5 et 6
  (l'identifiant tranche entre FDES et PEP, le nom entre fluide et forfait) ; libellés ajoutés à la
  table des codes, cas de test tirés de ce RSEE.

## 0.9.18 — 2026-11-29

Jalons RE2020 : seuils Ic construction estimés quand le RSEE ne les donne pas (11 RSEE de test sur 15).

- Estimation simplifiée, signalée en toutes lettres : seul l'Ic construction max moyen change d'un
  jalon à l'autre (tableau de l'arrêté du 4 août 2021 par usage, dans `js/reglages_seuils.js`) ;
  toutes les autres modulations restent celles du RSEE.
  Seuil estimé = seuil du RSEE − (max moyen du RSEE − max moyen du jalon) × (1 + Mi combles + Mi surf).
  Bâtiment : seuil du RSEE + moyenne des écarts de ses zones pondérée par la Sref.
- Usage retrouvé par son code (maison, collectif, bureaux), sinon par l'Ic max moyen lu dans le
  RSEE ; le jalon de cette valeur est celui du seuil du RSEE, affiché sans « ≈ ».
- Précision mesurée sur les 4 RSEE de test qui donnent les seuils exacts : juste à 0,1 % près pour
  6 zones sur 10, de −4,8 % à +27 % pour les autres, surtout parce que Mi DED change avec le jalon
  et n'est pas recalculé. Cette précision est affichée sous l'estimation et contrôlée par les tests.
- Affichage : encadré « Seuils des jalons estimés », seuils précédés de « ≈ », marches en
  pointillés, « Niveau atteint (estimation) ». Les verdicts restent calculés sur le seuil du RSEE.
- Tests : estimation comparée à une lecture Python indépendante, précision annoncée recalculée,
  marquage des seuils estimés.

## 0.9.16 — 2026-11-29

Accessibilité et écrans étroits (suite de l'audit du 29/11).

- Onglet Indicateurs (bandeau de verdict) et Synthèse (en-tête du détail) : le nom du projet passe
  à la ligne au lieu d'être tronqué sur mobile quand il n'a pas d'espace. Tuiles de la Synthèse sur
  une colonne pleine largeur sous 230 px (écran de 320 px).
- Graphiques du HUB : chaque graphique est nommé pour les lecteurs d'écran (rôle image, titre du
  graphique, renvoi au tableau « Voir les données ») ; son SVG n'est plus lu point par point.
- Écran tactile : volets repliables (paramètres, « Voir les données », calcul des seuils,
  composition de l'Ic) et boutons de tri du tableau des composants portés à ~44 px de haut.
  Rien ne change à la souris.

## 0.9.14 — 2026-11-29

Jalons RE2020 (RE2022, RE2025, RE2028, RE2031) : seuil applicable et niveau atteint par l'Ic construction.

- Jalon applicable lu dans la date de dépôt du PC (2022 à 2024 : RE2022 ; 2025 à 2027 : RE2025 ;
  2028 à 2030 : RE2028 ; à partir de 2031 : RE2031). Affiché en pastille dans le bloc du projet de
  l'arborescence, en tuile dans la Synthèse, dans la carte Opération de l'onglet Informations et en
  tête de l'onglet Indicateurs. Une date au 1er janvier 2022 (8 RSEE de test sur 15) est signalée
  comme probable valeur par défaut.
- Jalon après RE2022 : les verdicts, écarts et graphiques Ic utilisent le seuil de ce jalon lu dans le
  RSEE (`ic_construction_max_2025`…, `ic_energie_max_2028` à partir de 2028, l'Ic énergie n'ayant pas
  de jalon 2031) ; la carte indique « (RE2025) ». Si le RSEE ne le donne pas, le seuil du RSEE reste
  utilisé et la carte le signale.
- Onglet Indicateurs : section « Jalons RE2020 » avant le calcul des seuils. Pour un bâtiment ou une
  zone, échelle des quatre jalons de l'Ic construction (seuil, respecté ou dépassé), niveau atteint
  mis en avant et quantité à gagner pour le jalon suivant ; Ic énergie par jalon pour information.
  Pour le projet, tableau des seuils Ic construction et niveau atteint de chaque bâtiment.
- Niveau atteint : dernier jalon dont le seuil Ic construction est respecté, ainsi que ceux des jalons
  précédents. Non calculable quand le RSEE ne donne pas les seuils par jalon (11 RSEE de test sur 15).
- Tests : jalon de 11 dates de dépôt, niveau atteint comparé à une lecture Python indépendante,
  RSEE de test modifiés avec un PC déposé en 2026, 2029 et 2032, ordre des sections.

## 0.9.12 — 2026-11-28

Graphiques du HUB : nouvelle carte « Enveloppe face aux logements de référence ».

- Indicateurs lus dans les entrées du RSET, par zone et par bâtiment (`js/enveloppe.js`), selon la
  méthode de l'explorateur Bbio / DH : Uw, Sw été et hiver, transmission lumineuse, Sw et Uw
  protection baissée, part ouvrante des baies, U des murs, de la toiture et du plancher bas, ψ moyen
  des ponts thermiques, ventilation par m², perméabilité Q4Pa-surf, inertie quotidienne ; forme :
  surface habitable, volume, surface déperditive, compacité, baies / surface habitable,
  baies / façades, baies par orientation, U moyen de l'enveloppe.
- Classement en quatre niveaux (bon, plutôt bon, plutôt faible, faible) par rapport aux niveaux
  performant / moyen / faible des typologies de logements de l'explorateur (6 opérations). Une
  réglette par indicateur classé, un point par bâtiment pour le projet ; tableau de tous les
  indicateurs ouvert sous le graphique.
- Niveaux dans `donnees/classement_enveloppe.csv` (copie `js/classement_enveloppe.js`, vérifiée par
  les tests) : les indicateurs de forme et le Sw hiver n'ont pas encore de niveaux, leur valeur est
  affichée « classement à venir ». Zones et bâtiments hors logement : valeurs sans classement.
- Débit de ventilation nul dans le RSET : affiché « non renseigné ».
- Tests : lecture Python indépendante de l'enveloppe (`tests/reference.py`), cas de classement,
  synchronisation du CSV. Valeurs identiques à celles de l'explorateur sur les zones comparables.

## 0.9.10 — 2026-11-28

Corrections issues d'un audit du design (accessibilité, affichage, feuille de style).

- Synthèse : la grille des écarts aux seuils s'adapte à la largeur de sa carte et non plus à
  celle de l'écran. Entre 950 et 1100 px de large, elle débordait de sa carte (jusqu'à 88 px)
  et les repères « sous le seuil / au-dessus » se chevauchaient.
- Accessibilité : le nom de l'application est le titre principal de la page (`h1`) ; le fichier
  ouvert et l'onglet affiché sont annoncés aux lecteurs d'écran ; les liens qui ouvrent un
  nouvel onglet (HUB, INIES, outil Seuils, OpenStreetMap) le signalent.
- Liserés décoratifs remplacés : message d'erreur (contour noir et ombre corail), note encadrée
  (contour orchidée), acteurs (fond orchidée clair), indicateurs pédagogiques (contour seul).
  Les liserés de couleur de famille (écarts, risques, calcul des seuils) sont conservés.
- Feuille de style : toutes les couleurs passent par des variables en tête de `css/style.css`
  (teintes claires, contours, filets) ; textes de 11 px portés à 12 px ; onglets plus hauts
  sur mobile (environ 40 px).

## 0.9.9 — 2026-11-14

- En-tête : petit logo du HUB des prescripteurs bas carbone juste après le titre, avec lien vers la
  page du HUB sur le site de l'IFPEB (`images/HUB-BC_logo.png`, déjà utilisé dans les graphiques).

## 0.9.8 — 2026-11-09

- Lecture d'un RSET seul (XML sans partie environnementale RSEnv), sans changer l'affichage :
  bâtiments et zones tirés de `RSET/Entree_Projet` (Sref et usage de Datas_Comp s'ils y sont),
  Bbio, Cep, Cep,nr et DH par groupe ; Ic, composants, services et parcelle « non renseigné ».
  Le modèle porte `rset_seul: true`. Seul un RSET sans bâtiment décrit est encore refusé.
- Nature du fichier lu (RSEE, RSET ou RSEnv) en tête de la ligne « taille · durée de lecture » et
  dans le titre de la colonne : « Arborescence du RSEE » (`type_fichier` dans le modèle).
- Groupes DH : rattachés à la zone qui les contient dans les sorties D du RSET. Alertes dans le
  contrôle du fichier : rattachement récapitulé pour un RSET seul ; zone des sorties qui contredit
  celle des entrées ; groupe en inconfort absent des sorties par zone, alors rattaché d'après les
  entrées (ou à aucune zone) ; groupe rattaché à une zone absente du fichier.
- Indicateurs : section « Consommation d'énergie finale » (bâtiment, chacune de ses zones s'il en
  a plusieurs, zone, et bâtiments du projet). Équation lue dans les sorties C du RSET : Chauffage +
  Refroidissement + ECS + Éclairage + Auxil. ventilation + Auxil. distribution + Déplacement
  (`O_Cef_imp_<poste>_annuel`) = Cef (`O_Cef_annuel`), en kWhef/m²/an. Mobilier affiché à part,
  hors Cef, pour information. Écart signalé si la somme s'éloigne du Cef de plus de 0,4 (arrondis) ;
  sur les RSEE et RSET de test, l'écart ne dépasse pas 0,1.
- Tests : Cef et postes comparés à la référence Python, équation affichée, mobilier à part.
- Tests : chaque RSEE de test privé de son RSEnv est relu comme RSET seul (zones, DH par groupe,
  alertes, parcours des 5 onglets sans erreur).

## 0.9.7 — 2026-11-08

- Altitude lue dans le RSET (`Entree_Projet/Simu/Altitude`), source retenue par l'observatoire
  OPEE ; celle des données administratives (Datas_Comp) n'est qu'un repli. Sur 19 RSEE, les deux
  concordent sauf pour les deux RSEE de Sète (« Plus de 800 m » dans Datas_Comp) : une note
  signale alors l'écart. Le lien vers l'outil Seuils reçoit aussi l'altitude du RSET.
- Zone sismique : note « souvent laissée à sa valeur par défaut (1, très faible) par les
  logiciels, à vérifier » (Très faible relevé à Nice, en Haute-Savoie, dans le Puy-de-Dôme…).
- Tests : altitude et notes de localisation ; un RSEE de Sète ajouté aux RSEE de test.
- README : parties utilisateurs et détails techniques séparées, captures (RSEE anonymisé), schéma des
  indicateurs, organigramme des fichiers.

## 0.9.6 — 2026-11-07

- Dates au format long (« 9 novembre 2023 », « 1er janvier 2022 »), dans les Informations et
  la Synthèse.
- Localisation : département avec son nom (`donnees/zones_departements.txt`, repris du dépôt
  zones-climatiques-re2020), altitude en classe (le champ est un code, il était affiché en
  mètres), libellés de la zone sismique, de la nature géotechnique du sol et de la pollution du
  sol. Stade d'avancement : codes 1 et 2 libellés. Libellés marqués « à valider ».
- Zones de logement : traversante ou non (RSET), sur la fiche, la tuile, l'arborescence et le
  tableau des zones.
- Exigences à risque : contour épais de la couleur du niveau, cerné de noir ; marge
  confortable : contour fin.
- Composants : identifiants INIES en lien vers base-inies.fr (fiche, et fiche mère des fiches
  configurées).

## 0.9.4 — 2026-11-07

- Logements : nombre total par bâtiment (somme des zones d'usage 1 ou 2) dans la Synthèse et
  les Informations. Il remplace les occupants pour le logement ; les occupants restent pour les
  autres usages, et le champ logements n'est plus affiché sur une zone tertiaire, où il n'a pas de sens.
- Informations du bâtiment : type de construction (`type_travaux`, code 1 « Construction
  neuve »), nombres de niveaux en sous-sol et en surface, nombre d'ascenseurs (RSET).
- Indicateurs : section « Heures d'inconfort », par groupe (t° opérative au-dessus de la
  t° d'inconfort, +1°, +2°).
- Couleur par famille d'indicateurs (bioclimatique, énergie, carbone, confort d'été) : cartes
  d'exigence, écarts, risques, calcul des seuils, Composition de l'Ic, avec légende. Les
  niveaux de risque gardent leurs couleurs ; les graphiques du HUB ne changent pas.
- Tests : logements, occupants, ascenseurs, heures d'inconfort et familles.

## 0.9.3 — 2026-11-06

Corrections de l'audit du dépôt.

- Sécurité : politique CSP dans `index.html` (aucune connexion possible, scripts et images
  locaux). `.gitignore` : dossier `RSEE/` et `*.pdf`.
- Impact d'un lot ou d'un sous-lot : une seule règle (`CalculsGraphiques.impactLot`), `<ic>`
  puis somme des phases s'il vaut 0, pour le tableau, les graphiques et le lien Seuils. Les
  sous-lots 9.1 et 8.7 de 3 RSEE de test, qui ont un Ic sans phases, ne sont plus à 0.
- Arborescence : un nom long passe à la ligne au lieu de recouvrir le détail.
- Lien OpenStreetMap : note à l'écran et `noreferrer` ; README précisé sur les deux liens externes.
- Code : `js/format.js` pour les nombres, utilitaire de tableau, table unique des coefficients
  dans `js/reglages_seuils.js`, unités et constantes regroupées dans les fichiers de réglages,
  dimensions et couleurs des graphiques dans `js/reglages_graphiques.js`.
- `js/interface.js` découpé : `js/interface_commun.js` et un fichier `js/onglet_*.js` par onglet.
- Plotly chargé à la première ouverture de l'onglet Graphiques, logo du HUB réduit à sa taille
  d'affichage.
- Graphiques libérés quand l'ouverture d'un fichier échoue ; `doc` inutilisé retiré de la lecture.
- Tests : `tests/requirements.txt`, attente sans `eval` (compatible CSP), connexion bloquée,
  arborescence dans sa colonne, règle d'impact, ouverture de fichier sans course.
- Schéma des indicateurs déplacé dans `docs/`.
- Informations : libellé de la phase du projet (Programmation, Conception, Réalisation, Exploitation).

## 0.9.1 — 2026-11-06

- En-tête : un clic sur le logo ou sur « lecteur.RSEE » ne fait plus rien (il rechargeait la
  page et fermait le RSEE ouvert).
- Graphiques du HUB : logo agrandi (86 px de haut) et placé devant le graphique.
- Test : aucun lien dans l'en-tête.

## 0.9.0 — 2026-11-06

- Composants : quand tous les lots valent 0 dans le RSEE (6 RSEE de test sur 14), l'Ic par lot
  et sous-lot est la somme des phases du cycle de vie, comme dans les graphiques, avec une
  note qui le signale. Ic DED affiché ; UDD et StockC restent non renseignés car ils valent
  aussi 0. Sans phases, l'impact par lot reste « non renseigné ».
- Graphiques du HUB : logo du HUB en haut à droite de chaque graphique (`images/HUB-BC_logo.png`).
- Graphiques du HUB : titres et « Voir les données » en noir, en-tête du tableau de données
  en jaune `#FFC000`.
- Pied de page : lien vers le HUB Bas Carbone.
- ROADMAP : fonctions livrées cochées ; impact par composant, filtre individuelle / collective
  et histogramme multi-indicateurs reportés ; une seule unité, kg éq. CO₂/m².
- Tests : Ic des lots à 0 comparé à la référence Python, tri, cas sans phases, logo sur chaque
  graphique, couleurs du HUB, lien du pied de page.

## 0.8.12 — 2026-11-05

- Arborescence : un trait relie chaque bâtiment à ses zones et un cadre regroupe le bâtiment
  et ses zones. Retrait, couleur du trait et fond du cadre en tête de `css/style.css`.
- Tests : cadre par bâtiment, zones dans le cadre de leur bâtiment, trait arrêté à la
  dernière zone.

## 0.8.11 — 2026-11-05

- Indicateurs : calcul des 6 seuils affiché en tête de page (moyen, coefficients de modulation
  du RSEE, seuil), pour le projet, les bâtiments et les zones.
- Indicateurs : lien vers l'outil Seuils RE2020, prérempli avec les données techniques du
  RSEE, sans nom ni adresse.
- Indicateurs, projet : tableau des écarts en % coloré par niveau de risque.
- Indicateurs : bloc Risques classé du plus au moins risqué, avertissement dans le bandeau,
  cartes et jauges colorées selon la marge.
- Indicateurs : composition de l'Ic présentée comme une somme (construction + bâtiment +
  projet, autres indicateurs à part), à la place de la grille d'indicateurs.
- Synthèse : orange pour une marge inférieure à 5 %.
- Onglet « Graphiques du HUB » en jaune quand il est sélectionné.

## 0.8.9 — 2026-11-05

- Contributeurs : légende HTML où un cadre regroupe composants, chantier et le trait du
  seuil, pour préciser que l'Ic construction porte sur ces deux postes seulement.
- Onglets : survol aux couleurs de l'application (corail, bleu acier, raisin, orchidée) ;
  le jaune `#FFC000` reste réservé à « Graphiques du HUB ».

## 0.8.8 — 2026-11-05

Synthèse et réorganisation des graphiques.

- Synthèse : graphique horizontal d'écart aux 6 seuils en tête, pour le projet (par
  bâtiment), le bâtiment et la zone. Logos aux couleurs de l'application : avertissement si
  la marge sous le seuil est inférieure à 10 %, gros avertissement sous 5 %, non conforme
  au-dessus du seuil. Seuils de marge dans `js/reglages_graphiques.js`.
- Onglet renommé « Graphiques du HUB », survol `#FFC000`.
- Contributeurs : trait du seuil Ic construction, lu dans le RSEE.
- Écarts aux seuils en 3e position.
- Retirés : secteurs par contributeur, répartition par étape du cycle de vie, et la lecture
  des phases par contributeur qui ne servait qu'à eux.
- Tests : niveaux d'avertissement (limites 10 % et 5 %), Synthèse par vue, ordre des
  graphiques, seuil Ic construction, nom et survol de l'onglet.

## 0.8.6 — 2026-11-05

Onglet Graphiques (prévu en 0.9, avancé à la demande).

- 9 graphiques pour un bâtiment : contributeurs,
  secteurs, lots et macro-lots, sous-lots les plus impactants (top N réglable), étapes du
  cycle de vie, types de fiches, nature des fiches par lot avec cartes de macro-lots,
  écarts aux 6 seuils, StockC face au label biosourcé.
- Vues : une barre pour un bâtiment ou une zone, une barre par bâtiment pour le projet
  (7 graphiques, un point par bâtiment pour les écarts), rien pour la parcelle.
- Lecture des phases du cycle de vie par contributeur, lot et sous-lot. Impact d'un lot =
  somme de ses phases, car `<ic>` vaut 0 dans une partie des RSEE ; Bexp n'est pas compté.
- Ic énergie absent du RSEE : champ de saisie, valeur signalée et non enregistrée.
- Chaque graphique a son tableau de données repliable ; légendes sous le tracé sur téléphone.
- Plotly.js « basic » 2.35.2 copié dans `js/` (seule dépendance, sans CDN) ; charte HUB
  dans `js/reglages_graphiques.js`.
- Liste des indicateurs ACV `donnees/indicateurs_acv_RSEE.csv` : libellés déduits, à valider.
- Tests : référence Python des graphiques (contributeurs, lots, macro-lots, étapes, natures,
  StockC), cohérence écart / verdict, top N, saisie de l'Ic énergie, captures.

## 0.8.4 — 2026-11-05

Onglets Informations et Composants.

- Onglet Informations :
  - projet : opération (PC, dates, avancement), localisation (adresse, cadastre, zone
    climatique, département, zone sismique, altitude, sol), acteurs (MOA, MOE, BET),
    logiciels et versions des blocs ;
  - bâtiment : usage, type de travaux, Sref, SHAB, SU, occupants, niveaux, parkings,
    emprise, période de référence, durée du chantier, GPS, tableau des zones ;
  - zone : usage, surfaces, occupants, logements, coefficients de modulation des seuils
    Ic (Mi, Mc, max moyen) et seuil lu dans le RSEE ;
  - parcelle : surfaces.
- Onglet Composants :
  - impacts par lot et sous-lot (Ic, part de l'Ic composants, Ic DED, UDD, StockC),
    triés par impact, avec somme de contrôle ; « non renseigné » si tous les lots valent 0 ;
  - tableau des composants et services : position, fiche (nom, identifiants, commentaire,
    paramètres du configurateur), type de donnée, quantité, unité, DVE ;
  - recherche, filtres (contributeur, lot, type de donnée), tri par colonne ;
  - vue bâtiment : lignes des zones regroupées (même fiche répartie au prorata de la Sref),
    quantités additionnées ; vue projet : tous les bâtiments et la parcelle.
- Table des codes `donnees/codes_RSEE.csv` (+ `js/codes.js`) : libellés **déduits** des
  noms de fiches, à valider ; le code est toujours affiché à côté du libellé.
- Lecture : blancs internes des textes réduits à une espace (noms sur plusieurs lignes).
- Vue large pour l'onglet Composants ; une colonne sur téléphone.
- Tests : référence indépendante des lignes (remontée des ancêtres), regroupement
  (quantités conservées, jamais deux lignes d'une même zone), impacts par lot,
  informations, filtres, tri, table des codes ; captures des 4 onglets.

## 0.8.2 — 2026-11-04

Onglet Indicateurs (prévu en 0.9, avancé à la demande).

- Onglets fonctionnels : « Synthèse » (ex-« Arborescence ») et « Indicateurs ».
- Lecture des indicateurs : RSEnv (`indicateur_perf_env` du bâtiment et de la zone),
  RSET (Bbio, Cep, Cep,nr par bâtiment et zone ; DH par groupe ; groupes en inconfort).
  Rattachement par index (les bâtiments de sortie ne sont pas toujours dans l'ordre).
- Exigences réglementaires avec seuil, écart et verdict : Ic construction, Ic énergie,
  Bbio, Cep, Cep,nr, DH (par groupe). Aucun recalcul : valeur et seuil lus dans le RSEE.
- Seuils Ic à venir (2025, 2028, 2031) affichés quand le RSEE les fournit.
- Indicateurs pédagogiques : Ic composants, énergie, eau, chantier, bâtiment (ou zone),
  parcelle, projet, Ic DED, UDD, StockC ; valeurs par occupant quand elles existent.
- Vue projet : bandeau de verdict et tableau des exigences par bâtiment ; vue zone :
  valeurs pour information ; vue parcelle : Ic et StockC parcelle par bâtiment.
- Verdicts lisibles sans la couleur (symbole et texte), jauges valeur / seuil.
- Velvet Orchid plus présent : onglet actif, titres, bandeaux, tableau, sélection.
- Définitions des indicateurs regroupées dans `js/indicateurs.js`.
- Tests : référence Python des indicateurs et des verdicts, contrôle de l'onglet
  Indicateurs, captures par RSEE.

## 0.8.1 — 2026-11-04

- Logo « atome de carbone » : fichier XML autocollant, hexagone aux sommets dorés autour
  d'un bâtiment (Velvet Orchid et Bright Gold) ; texte « RSEE » en tracés (Inter Black, OFL).
- Icône d'onglet (`images/favicon.svg`) : version courte du logo, sans bandeau.
- Le logo remplace le croissant provisoire de l'en-tête.
- Test : chargement du logo et de l'icône d'onglet.

## 0.8.0 — 2026-11-04

Socle de l'outil (non fonctionnel pour l'analyse : arborescence seulement).

- Page unique `index.html`, style rétro (palette du projet, contours épais, ombres pleines).
- Import du RSEE par sélection ou glisser-déposer, lecture locale dans le navigateur.
- Décodage selon l'encodage déclaré dans le prologue XML.
- Contrôle du format avec messages clairs : fichier non XML, XML non RSEE, RSET sans
  partie environnementale, archive zip, mauvaise extension.
- Arborescence projet / bâtiments / zones / parcelle ; détail du nœud sélectionné
  (Sref, occupants, logements, nombre de composants et de services, versions, logiciel).
- Noms des zones repris du RSET, reliés par index.
- Contrôle de cohérence : zones absentes du RSET, lots et sous-lots hors nomenclature.
- Nomenclature des lots et sous-lots RE2020 (`donnees/` et `js/nomenclatures.js`).
- Tests : référence Python indépendante comparée à la lecture JS dans le navigateur
  (6 RSEE, 4 logiciels, RSEnv 2022.C1 à 2024.C1), captures bureau et téléphone.
- RSEE et captures exclus du dépôt (`.gitignore`).
