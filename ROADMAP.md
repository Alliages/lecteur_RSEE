# ROADMAP — lecteur_RSEE

Seule liste de suivi du projet. Cocher au fil des versions et reporter dans CHANGELOG.md.

## Principe
- Lecture seule d'un RSEE RE2020 (XML), sans recalcul réglementaire.
- Une seule page HTML + JS, hébergée sur GitHub Pages.
- Traitement 100 % local dans le navigateur : le fichier ne quitte pas le poste.
- Dépendances minimales (une bibliothèque de graphiques au plus, à valider).
- Aucun RSEE dans le dépôt (même anonymisé) : fichiers de test gardés en local.

## À décider
- [x] Palette de couleurs : charte HUB dans les graphiques (`js/reglages_graphiques.js`), Velvet Orchid pour le reste de l'interface
- [x] Bibliothèque de graphiques : Plotly.js « basic » 2.35.2, copié dans `js/` (sans CDN)
- [ ] Versions de RSEE à prendre en charge
- [ ] RSEE de test (anonymisés, hors dépôt) pour comparer aux valeurs de référence

## À vérifier
- [ ] Codes de fiches : Forfaitaire = types 5 et 6, plus les types 3 dont le nom contient « forfaitaire » (retirés des DED). Règle appliquée dans les graphiques, à confirmer
- [ ] Code des PEP extrapolées : non identifiable dans les RSEE de test (les codes 4, 8 et 9 n'y apparaissent pas ; `id_fiche_mere` seulement sur les fiches configurées). En attendant, elles comptent comme PEP
- [ ] Liste des indicateurs ACV `donnees/indicateurs_acv_RSEE.csv` : libellés déduits (références 1 à 24 et 101 à 136), à confirmer avec une source officielle ; contrôler les sommes 120 + 121 = 122 et 123 + 124 = 125, justes sur 4 bâtiments sur 8 seulement
- [ ] Combinaisons de versions : `2025_1` et `2025_2` (2022.D1 / 2022.E2.1.0 / 2022.C2) absentes de la page du ministère ; date de diffusion de RSEnv 2022.C1.0.0 (28/02/2021) à confirmer, coquille probable
- [ ] Code d'altitude du RSEE (0 = moins de 400 m, 1 = 400 à 800 m, 2 = plus de 800 m) : 0 et 1 cohérents sur 19 RSEE (1 en Haute-Savoie et Haute-Loire) ; le code 2 n'apparaît que dans Datas_Comp de deux RSEE de Sète, où il est faux
- [ ] Lien vers l'outil Seuils : 10 bâtiments de test sur 16 retrouvent exactement les seuils du RSEE. Écarts à comprendre : `2022_4` (Sref de 681,6 m² au RSEnv, 1 435 m² au RSET), `rsee.xml` BAT C (Ic construction 687,6 contre 654,6), un RSEE de test (Bbio 59,7 contre 58,3), bâtiments à plusieurs zones (écart inférieur à 1 %)
- [ ] Calcul des seuils : un RSEE de test (RSET 2021.E1.0.0) s'écarte de 0,4 % de la formule, signalé à l'écran
- [ ] Phase du projet : le code 5 apparaît dans 7 RSEE de test sur 14 mais pas dans la liste des phases (1 à 4), il reste affiché « code 5 »
- [ ] Repères du label biosourcé (15, 25, 45 kg C/m²) : vérifier s'ils dépendent de l'usage
- [ ] Seuil Ic d'un PC déposé à partir de 2025 : dans les 15 RSEE de test (tous déposés avant 2025), `ic_construction_max` est celui du jalon 2022. À vérifier sur un RSEE plus récent : le moteur donne-t-il alors le seuil du jalon du PC ? 8 RSEE sur 15 ont un dépôt au 1er janvier 2022, probable valeur par défaut
- [ ] Écart entre somme des phases et Ic composants dans 3 RSEE de test sur 14 (de 0,8 à 1,5 %) : origine trouvée, un sous-lot par fichier (9.1 ou 8.7) a un Ic sans aucune phase. Reste à décider si ces sous-lots s'ajoutent au total de leur lot

## À corriger
- [x] Synthèse : grille des écarts aux seuils qui déborde de sa carte entre 950 et 1100 px de large (0.9.10)
- [x] Onglets à vue large (Indicateurs, Composants, Graphiques) : à 1360 px, les cartes de l'arborescence débordent sur le détail et masquent le début des tableaux (présent depuis au moins la 0.8.12)
- [x] Audit du code : erreur de lecture rattrapée, ouvertures rapprochées, sous-lot sans référence, table des départements et outils XML dédoublonnés, tests sans RSEE (0.9.20)

## 0.8.x — socle (outil non fonctionnel)
- [x] Structure : index.html, VERSION, README.md, CHANGELOG.md, ROADMAP.md
- [x] .gitignore excluant les RSEE (*.xml, *.zip)
- [x] Import du fichier XML (sélection + glisser-déposer) et lecture locale
- [x] Contrôle du format et message d'erreur clair si le fichier n'est pas un RSEE
- [x] Arborescence projet / bâtiment / zone (et parcelle), zones reliées à leur bâtiment par un trait, bâtiment et zones encadrés

## 0.9 — outil fonctionnel
### Informations
- [x] Projet : opération, n° PC, dates, avancement
- [x] Localisation : adresse, cadastre, zone climatique, altitude, zone sismique, sol
- [x] Acteurs : MOA, MOE, BET énergie et environnement, bureau de contrôle
- [x] Bâtiment / zone : usage, Sref, logements (occupants hors logement), type de construction, niveaux, ascenseurs, emprise, parkings, zone traversante
- [x] Schéma de l'organisation du fichier : bâtiments, zones et groupes ; nombre de groupes de chaque zone dans l'arborescence (0.9.25)
- [x] Dates au format long, département avec son nom, libellés des codes de localisation (stade, sismicité, géotechnique, pollution, altitude)
- [x] Liens vers les fiches de la base INIES
- [ ] Libellés à confirmer : stade d'avancement 3, nature géotechnique 2 et 12, altitude 2
- [x] Altitude lue dans le RSET (comme OPEE), note si Datas_Comp diffère ; note sur la zone sismique souvent laissée par défaut
- [ ] Département de Corse : le moteur RE2020 code 99 et 100 (d'après OPEE), à traduire en 2A et 2B
- [x] Coefficients de modulation et détail du calcul des seuils

### Indicateurs
- [x] Indicateurs réglementaires avec seuil et écart : Ic construction, Ic énergie, Bbio, Cep, Cep,nr, DH
- [x] Couleur par famille d'indicateurs (bioclimatique, énergie, carbone, confort d'été), hors graphiques du HUB
- [x] Heures d'inconfort par groupe (t° d'inconfort, +1°, +2°)
- [x] DH : groupe retenu nommé à chaque niveau, DH manquants et Sref différente entre RSEnv et RSET signalés, verdict « Non renseigné » si un groupe n'a pas de DH (0.9.24)
- [x] Contour marqué des exigences à risque (marge < 10 %, < 5 %, dépassement)
- [x] Indicateurs pédagogiques : Ic composants, énergie, eau, chantier, bâtiment ; StockC ; UDD ; Ic ded
- [x] Synthèse visuelle conforme / non conforme, écarts et risques (marge < 10 %, < 5 %)
- [x] Calcul des seuils en tête de page et lien vers l'outil Seuils RE2020
- [x] Composition de l'Ic présentée comme une somme
- [x] Jalon RE2020 applicable (RE2022 à RE2031) d'après la date de dépôt du PC, seuils Ic du jalon quand le RSEE les donne, niveau atteint par l'Ic construction (0.9.14)

### Composants
- [x] Tableau de tous les composants : nom, quantité, unité, contributeur, lot / sous-lot, fiche (type, id, nom), DVE
- [x] Tri par nom, fiche, quantité, position
- [x] Filtres : bâtiment / zone / parcelle, contributeur, lot, type de donnée
- [x] Unité : kg éq. CO₂/m²
- [x] Impacts par lot : somme des phases quand tous les lots valent 0 dans le RSEE

### Graphiques
Modèles : graphiques 2 à 8 (Gx ci-dessous), transposés à un seul bâtiment.
Onglet « Graphiques du HUB » : une barre pour un bâtiment ou une zone, une barre par bâtiment pour le projet, pas de graphique pour la parcelle.
Ordre : contributeurs, lots, écarts aux seuils, DH, sous-lots, types de fiches, nature des fiches, StockC.
Écartés à la demande : secteurs par contributeur, répartition par étape du cycle de vie.
- [x] Onglet Synthèse : graphique horizontal d'écart aux seuils en tête, avec logos (marge < 10 %, gros avertissement si marge < 5 %, non conforme au-dessus du seuil)
- [x] Sous-lots les plus impactants (top N réglable, bâtiment ou zone) : le RSEE ne donne pas d'impact par fiche
- [x] Répartition par contributeur : composants, chantier, énergie, eau, parts en % de composants + chantier + énergie, trait du seuil Ic construction, composants et chantier encadrés dans la légende ; champ de saisie si Ic énergie absent (G2)
- [x] Ic composant par lot (13 lots empilés, somme des phases) et part des macro-lots gros œuvre / second œuvre / lots techniques (G3)
- [x] Nombre de fiches par type : FDES, fiches configurées, PEP, DED, autres (G5)
- [x] Nature des fiches par lot en % (FDES, FDES configurée, fiche configurée, PEP, DED, forfaitaire, autres) et part FDES / PEP face à DED + forfaitaire par macro-lot (G6)
- [x] Écart aux 6 seuils réglementaires en % : Bbio, Cep, Cep,nr, DH, Ic construction, Ic énergie (G7, lien avec la synthèse conforme / non conforme)
- [x] DH par groupe face au seuil bas (350 °C.h) et au seuil haut (DH max) (0.9.26)
- [x] StockC face aux niveaux du label bâtiment biosourcé (15, 25, 45 kg C/m²) (G8)
- [x] Logo du HUB en haut à droite de chaque graphique, titres et « Voir les données » en noir, tableau de données en jaune HUB
- [x] Enveloppe face aux logements de référence : indicateurs lus dans les entrées du RSET (baies, parois, ponts thermiques, air, inertie, forme), situés entre les niveaux performant / moyen / faible de l'explorateur Bbio / DH (0.9.12)
- [x] Export de chaque graphique : image PNG (titre, logo, légende, cartes des macro-lots) et chiffres en CSV pour Excel (0.9.22)
- [ ] Niveaux de classement à renseigner dans `donnees/classement_enveloppe.csv` : surface habitable, volume, surface déperditive, compacité, baies / surface habitable, baies / façades, U moyen, Sw hiver

### Accessibilité et finitions
- [x] Titre principal `h1`, annonces aux lecteurs d'écran (fichier ouvert, onglet affiché), liens vers un nouvel onglet signalés (0.9.10)
- [x] Couleurs de la feuille de style toutes en variables, liserés décoratifs retirés (0.9.10)
- [x] Graphiques nommés pour les lecteurs d'écran, noms de projet sans espace non tronqués sur mobile, cibles de ~44 px au doigt (0.9.16)

### Éligibilité à la base du HUB
- [x] Filtres OK / avertissement / bloquant par bâtiment, champs des doublons affichés (0.9.27)
- [x] Accès direct `index.html?eligibilite`, tout type de fichier accepté (0.9.27)
- [ ] Règles à confirmer avec Mehdi : contraintes d'extraction vers DBeaver, règles codées dans le Power BI
- [ ] Lots à 0 mais renseignés par étape du cycle de vie : le Power BI les compte-t-il comme vides ?
- [ ] `dateEtude` : lue dans les logiciels de Datas_Comp (une ou deux dates), champ retenu par la base à confirmer
- [ ] Renommage du fichier : proposer un nom normalisé (convention à définir)
- [ ] Doublons : comparer les champs affichés à ceux de la base

## Plus tard (idées)
- [ ] Histogramme multi-indicateurs : en attente de la validation de `donnees/indicateurs_acv_RSEE.csv`
- [ ] Impact Ic par composant et tri par impact : recalcul de la pondération dynamique à partir des valeurs par module (point délicat ; Vizcab ne le fait pas pour énergie, chantier, eau ni fiches configurées)
- [ ] Fiches les plus impactantes et distinction individuelle / collective : base INIES embarquée
- [ ] Vérification de cohérence du RSEE (règles de base DHUP)
- [ ] Contrôle des combinaisons de versions Datas_Comp / RSET / RSEnv selon la date de dépôt du PC (tableaux de la page du ministère)
- [ ] Export CSV du tableau des composants
- [ ] Impression / PDF via feuille de style d'impression
- [x] Seuils des jalons 2025, 2028 et 2031 quand le RSEE ne les donne pas (4 RSEE de test sur 15 les donnent) : estimation, avec Mi DED, Mi PV et Mi surf recalculés par jalon (0.9.23). Le jalon applicable et le niveau atteint sont affichés aussi quand le RSEE donne ces seuils (0.9.14)
- [ ] Axonométrie simplifiée du bâtiment : volume équivalent (boîte ou prisme) à partir des parois du RSET (surface, orientation, inclinaison, type, mitoyenneté) et des baies par orientation, avec le nombre de niveaux et l'emprise de la RENV. Pas de coordonnées ni de contiguïté dans le RSEE : forme réelle (plan en L, décrochés) non reconstituable
- [ ] Comparaison de deux RSEE (variantes) ; avec plusieurs RSEE, graphiques statistiques (G4 médiane par matériau de structure, quartiles de G5)


## Références
- Vizcab — Lecture seule de RSEE RE2020 : https://vizcab.zendesk.com/hc/fr/articles/7437720347281--RE2020-Lecture-seule-de-RSEE-RE2020
  (arborescence projet/bâtiment/zone/parcelle ; onglets Informations, Indicateurs, Composants, Fiches impactantes)
- Izuba Pleiades — Energie-carbone / Résultats : https://docs.izuba.fr/v4/fr/index.php/Energie-carbone_/_R%C3%A9sultats?toc-id=505
  (tableau par contributeur, détail par étape / lot / usage, histogramme et secteurs, indicateurs de performance)
- Graphiques 2 à 8 (Plotly)
  (palette charte HUB, formes et calculs de chaque graphique)
