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

  // Ic construction max moyen par usage et par jalon RE2022, RE2025, RE2028, RE2031
  // (kg éq. CO₂/m² ; null : pas de valeur à ce jalon), et Ic DED au-delà duquel Mi DED s'applique.
  // Valeurs et règles par jalon recopiées de l'outil Seuils RE2020 1.2.4 (donnees/moyen_icconstruction.csv et
  // regles.csv, annexe à l'article R. 172-4). Servent seulement à estimer les seuils des jalons quand le RSEE
  // ne les donne pas (js/seuils.js).
  // codes : code d'usage du RSEE quand il est connu (donnees/codes_RSEE.csv).
  ic_construction_maxmoyen_jalons: [
    { usage: "Maisons individuelles ou accolées", codes: ["1"], valeurs: [640, 530, 475, 415], seuil_ded: 370 },
    { usage: "Logements collectifs", codes: ["2"], valeurs: [740, 650, 580, 490], seuil_ded: 250 },
    { usage: "Bureaux", codes: ["3"], valeurs: [980, 810, 710, 600], seuil_ded: 275 },
    { usage: "Enseignement primaire ou secondaire", codes: [], valeurs: [900, 770, 680, 590], seuil_ded: 300 },
    { usage: "Médiathèques et bibliothèques", codes: [], valeurs: [null, 940, 785, 630], seuil_ded: 440 },
    { usage: "Bâtiments universitaires d'enseignement et de recherche, enseignement atypique", codes: [], valeurs: [null, 940, 790, 640], seuil_ded: 320 },
    { usage: "Hôtels", codes: [], valeurs: [null, 820, 680, 540], seuil_ded: 300 },
    { usage: "Établissements d'accueil de la petite enfance", codes: [], valeurs: [null, 950, 780, 630], seuil_ded: 530 },
    { usage: "Restaurants", codes: [], valeurs: [null, 800, 670, 540], seuil_ded: 480 },
    { usage: "Commerces", codes: [], valeurs: [null, 800, 670, 540], seuil_ded: 580 },
    { usage: "Vestiaires seuls", codes: [], valeurs: [null, 1050, 900, 750], seuil_ded: 580 },
    { usage: "Établissements sanitaires avec hébergement", codes: [], valeurs: [null, 880, 760, 620], seuil_ded: 580 },
    { usage: "Établissements de santé", codes: [], valeurs: [null, 880, 760, 620], seuil_ded: 580 },
    { usage: "Aérogares", codes: [], valeurs: [null, 1120, 950, 780], seuil_ded: 665 },
    { usage: "Industries ou artisanats", codes: [], valeurs: [null, 840, 695, 550], seuil_ded: 500 },
    { usage: "Établissements sportifs municipaux ou scolaires", codes: [], valeurs: [null, 900, 760, 620], seuil_ded: 480 },
    { usage: "Restaurants scolaires", codes: [], valeurs: [null, 800, 670, 540], seuil_ded: 480 },
    { usage: "Établissements sportifs privés", codes: [], valeurs: [null, 900, 760, 620], seuil_ded: 480 },
  ],

  // Modulations de l'Ic construction qui changent avec le jalon
  // Mi DED = signe du jalon × coefficient × (Ic DED − seuil_ded)
  mided: { coefficient: 0.3, signes: [1, 0, -1, -1] },
  // Logement collectif jusqu'à sref_max : Mi surf (tot) = base + pente × Sref, avant et depuis RE2025 ;
  // depuis RE2025, Mi surf moy × max moyen = base − pente × surface moyenne des logements, jusqu'à surface_max
  misurf_collectif: { code: "2", sref_max: 1300, avant_2025: { base: -0.169, pente: 0.00013 }, depuis_2025: { base: -0.104, pente: 0.00008 } },
  misurf_moy_collectif: { surface_max: 40, base: 100, pente: 2.5 },

  // Précision de l'estimation mesurée sur les RSEE de test qui donnent les seuils des jalons
  // (bornes en %, vérifiées par tests/test_lecture.py ; texte affiché sous l'estimation)
  precision_estimation: {
    ecart_min: -8, ecart_max: 1,
    texte: "Sur les 4 RSEE de test qui donnent ces seuils, l'estimation est juste à 0,1 % près pour 7 zones sur 10 ; pour les 3 autres, elle est plus basse de 0,3 % à 7,5 %, car le logiciel y garde le Mi DED de RE2022 à tous les jalons.",
  },

  // Périodes de dépôt du PC de l'outil : [première année, libellé]
  periodes_pc: [[2031, "à partir de 2031"], [2028, "2028 à 2030"], [2025, "2025 à 2027"], [2022, "2022 à 2024"]],
  date_decret_2026: "2026-07-01",

  // Nom de département attendu par l'outil quand il diffère de js/departements.js
  // (code à deux caractères ; les autres noms sont ceux de js/departements.js)
  departements_outil: { "2B": "Corse Haute-Corse" },
};
