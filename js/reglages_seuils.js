/* =====================================================================
   lecteur_RSEE — réglages du calcul des seuils et du lien vers l'outil
   « Les 6 seuils de la RE2020 » (https://github.com/Alliages/Seuils-RE2020).
   ===================================================================== */

"use strict";

const REGLAGES_SEUILS = {
  // Outil externe et version de ses paramètres d'URL
  url_outil: "https://seuils-re2020.streamlit.app/",
  version_outil: "1.0.2",

  // Écart relatif toléré entre le calcul affiché et le seuil lu dans le RSEE
  tolerance_calcul: 0.001,

  // Notation RE2020 des coefficients de modulation, d'après les balises du RSEE
  libelles_coefficients: {
    migeo: "Mi géo", micombles: "Mi combles", misurf: "Mi surf", misurf_moy: "Mi surf moy", misurf_tot: "Mi surf tot",
    miinfra: "Mi infra", mivrd: "Mi VRD", mipv: "Mi PV", mided: "Mi DED",
    ic_construction_maxmoyen: "Ic construction max moyen",
    mcgeo: "Mc géo", mccombles: "Mc combles", mcsurf_moy: "Mc surf moy", mcsurf_tot: "Mc surf tot", mccat: "Mc cat",
    ic_energie_maxmoyen: "Ic énergie max moyen",
    O_Mbgeo: "Mb géo", O_Mbcombles: "Mb combles", O_Mbsurf_moy: "Mb surf moy", O_Mbsurf_tot: "Mb surf tot", O_Mbbruit: "Mb bruit",
    O_Mcgeo: "Mc géo", O_Mccombles: "Mc combles", O_Mcsurf_moy: "Mc surf moy", O_Mcsurf_tot: "Mc surf tot", O_Mccat: "Mc cat",
  },

  // Ordre d'affichage des coefficients Ic dans l'onglet Informations
  ordre_coefficients: {
    ic_construction: ["migeo", "micombles", "misurf", "misurf_moy", "misurf_tot", "miinfra", "mivrd", "mided", "mipv", "ic_construction_maxmoyen"],
    ic_energie: ["mcgeo", "mccombles", "mcsurf_moy", "mcsurf_tot", "mccat", "ic_energie_maxmoyen"],
  },

  // Franchise du lot 13 dans l'outil : Mi PV = lot 13 − franchise
  franchise_lot13: 20,

  // Code d'altitude du RSEE -> valeur de l'outil (déduit : 0 = 100 m et 1 = 500 m dans le RSET)
  altitudes: { "0": "<400m", "1": "400m-800m", "2": ">800m" },

  // Périodes de dépôt du PC de l'outil : [première année, libellé]
  // Ic construction max moyen par usage et par jalon RE2022, RE2025, RE2028, RE2031
  // (kg éq. CO₂/m², tableau de l'arrêté du 4 août 2021 ; null : pas de valeur à ce jalon).
  // Sert seulement à estimer les seuils des jalons quand le RSEE ne les donne pas (js/seuils.js).
  // codes : code d'usage du RSEE quand il est connu (donnees/codes_RSEE.csv).
  ic_construction_maxmoyen_jalons: [
    { usage: "Maisons individuelles ou accolées", codes: ["1"], valeurs: [640, 530, 475, 415] },
    { usage: "Logements collectifs", codes: ["2"], valeurs: [740, 650, 580, 490] },
    { usage: "Bureaux", codes: ["3"], valeurs: [980, 810, 710, 600] },
    { usage: "Enseignement primaire ou secondaire", codes: [], valeurs: [900, 770, 680, 590] },
    { usage: "Médiathèques et bibliothèques", codes: [], valeurs: [null, 940, 785, 630] },
    { usage: "Bâtiments universitaires d'enseignement et de recherche, enseignement atypique", codes: [], valeurs: [null, 940, 790, 640] },
    { usage: "Hôtels", codes: [], valeurs: [null, 820, 680, 540] },
    { usage: "Établissements d'accueil de la petite enfance", codes: [], valeurs: [null, 950, 780, 630] },
    { usage: "Restaurants", codes: [], valeurs: [null, 800, 670, 540] },
    { usage: "Commerces", codes: [], valeurs: [null, 800, 670, 540] },
    { usage: "Vestiaires seuls", codes: [], valeurs: [null, 1050, 900, 750] },
    { usage: "Établissements sanitaires avec hébergement", codes: [], valeurs: [null, 880, 760, 620] },
    { usage: "Établissements de santé", codes: [], valeurs: [null, 880, 760, 620] },
    { usage: "Aérogares", codes: [], valeurs: [null, 1120, 950, 780] },
    { usage: "Industries ou artisanats", codes: [], valeurs: [null, 840, 695, 550] },
    { usage: "Établissements sportifs municipaux ou scolaires", codes: [], valeurs: [null, 900, 760, 620] },
    { usage: "Restaurants scolaires", codes: [], valeurs: [null, 800, 670, 540] },
    { usage: "Établissements sportifs privés", codes: [], valeurs: [null, 900, 760, 620] },
  ],

  // Précision de l'estimation mesurée sur les RSEE de test qui donnent les seuils exacts
  // (bornes en %, vérifiées par tests/test_lecture.py ; texte affiché sous l'estimation)
  precision_estimation: {
    ecart_min: -5, ecart_max: 28,
    texte: "4 RSEE de test qui donnent les seuils exacts, l'estimation tombe juste (à 0,1 % près) pour 6 zones sur 10 ; pour les autres, elle s'en écarte de −4,8 % à +27 %, surtout à cause de Mi DED",
  },

  periodes_pc: [[2031, "à partir de 2031"], [2028, "2028 à 2030"], [2025, "2025 à 2027"], [2022, "2022 à 2024"]],
  date_decret_2026: "2026-07-01",

  // Code du département dans le RSET -> nom attendu par l'outil
  departements: {
    "1": "Ain",
    "2": "Aisne",
    "3": "Allier",
    "4": "Alpes-de-Haute-Provence",
    "5": "Hautes-Alpes",
    "6": "Alpes-Maritimes",
    "7": "Ardèche",
    "8": "Ardennes",
    "9": "Ariège",
    "10": "Aube",
    "11": "Aude",
    "12": "Aveyron",
    "13": "Bouches-du-Rhône",
    "14": "Calvados",
    "15": "Cantal",
    "16": "Charente",
    "17": "Charente-Maritime",
    "18": "Cher",
    "19": "Corrèze",
    "21": "Côte-d'Or",
    "22": "Côtes-d'Armor",
    "23": "Creuse",
    "24": "Dordogne",
    "25": "Doubs",
    "26": "Drôme",
    "27": "Eure",
    "28": "Eure-et-Loir",
    "29": "Finistère",
    "2A": "Corse-du-Sud",
    "2B": "Corse Haute-Corse",
    "30": "Gard",
    "31": "Haute-Garonne",
    "32": "Gers",
    "33": "Gironde",
    "34": "Hérault",
    "35": "Ille-et-Vilaine",
    "36": "Indre",
    "37": "Indre-et-Loire",
    "38": "Isère",
    "39": "Jura",
    "40": "Landes",
    "41": "Loir-et-Cher",
    "42": "Loire",
    "43": "Haute-Loire",
    "44": "Loire-Atlantique",
    "45": "Loiret",
    "46": "Lot",
    "47": "Lot-et-Garonne",
    "48": "Lozère",
    "49": "Maine-et-Loire",
    "50": "Manche",
    "51": "Marne",
    "52": "Haute-Marne",
    "53": "Mayenne",
    "54": "Meurthe-et-Moselle",
    "55": "Meuse",
    "56": "Morbihan",
    "57": "Moselle",
    "58": "Nièvre",
    "59": "Nord",
    "60": "Oise",
    "61": "Orne",
    "62": "Pas-de-Calais",
    "63": "Puy-de-Dôme",
    "64": "Pyrénées-Atlantiques",
    "65": "Hautes-Pyrénées",
    "66": "Pyrénées-Orientales",
    "67": "Bas-Rhin",
    "68": "Haut-Rhin",
    "69": "Rhône",
    "70": "Haute-Saône",
    "71": "Saône-et-Loire",
    "72": "Sarthe",
    "73": "Savoie",
    "74": "Haute-Savoie",
    "75": "Paris",
    "76": "Seine-Maritime",
    "77": "Seine-et-Marne",
    "78": "Yvelines",
    "79": "Deux-Sèvres",
    "80": "Somme",
    "81": "Tarn",
    "82": "Tarn-et-Garonne",
    "83": "Var",
    "84": "Vaucluse",
    "85": "Vendée",
    "86": "Vienne",
    "87": "Haute-Vienne",
    "88": "Vosges",
    "89": "Yonne",
    "90": "Territoire de Belfort",
    "91": "Essonne",
    "92": "Hauts-de-Seine",
    "93": "Seine-Saint-Denis",
    "94": "Val-de-Marne",
    "95": "Val-d'Oise",
  },
};
