/* =====================================================================
   lecteur_RSEE — classement des indicateurs d'enveloppe
   Source : donnees/classement_enveloppe.csv (à garder synchronisé : le test
   tests/test_lecture.py le vérifie). Une ligne par indicateur, dans l'ordre
   d'affichage de l'onglet Graphiques du HUB.
   performant / moyen / faible : niveaux de référence (1er quartile, médiane,
   3e quartile de logements RE2020) ; vides = classement à venir, la valeur
   est affichée sans classement. sens : « bas = performant » ou
   « haut = performant ». Inertie : niveaux en classes Th-I.
   Calcul des valeurs : js/enveloppe.js.
   ===================================================================== */

"use strict";

const CLASSEMENT_ENVELOPPE = [
  { cle: "shab", famille: "Forme", indicateur: "Surface habitable", unite: "m²", decimales: 0, sens: null, performant: null, moyen: null, faible: null, source: null, remarque: "SHAB des groupes (SU hors habitation)" },
  { cle: "volume", famille: "Forme", indicateur: "Volume habitable", unite: "m³", decimales: 0, sens: null, performant: null, moyen: null, faible: null, source: null, remarque: null },
  { cle: "surface_deperditive", famille: "Forme", indicateur: "Surface déperditive", unite: "m²", decimales: 0, sens: null, performant: null, moyen: null, faible: null, source: null, remarque: "parois opaques et baies décrites dans le RSET (les parois adiabatiques n'y sont pas)" },
  { cle: "compacite", famille: "Forme", indicateur: "Compacité (surface déperditive / surface habitable)", unite: "m²/m²", decimales: 2, sens: null, performant: null, moyen: null, faible: null, source: null, remarque: null },
  { cle: "baies_sur_shab", famille: "Forme", indicateur: "Baies / surface habitable", unite: "%", decimales: 0, sens: null, performant: null, moyen: null, faible: null, source: null, remarque: null },
  { cle: "baies_sur_facades", famille: "Forme", indicateur: "Baies / façades", unite: "%", decimales: 0, sens: null, performant: null, moyen: null, faible: null, source: null, remarque: "baies verticales / (baies verticales + murs)" },
  { cle: "u_moyen", famille: "Forme", indicateur: "U moyen de l'enveloppe", unite: "W/m².K", decimales: 2, sens: null, performant: null, moyen: null, faible: null, source: null, remarque: "(Σ U.A des parois et des baies + Σ ψ.l) / surface déperditive, sans protection ni coefficient b ; proche de l'Ubât" },
  { cle: "uw", famille: "Baies", indicateur: "Uw des baies", unite: "W/m².K", decimales: 2, sens: "bas = performant", performant: 1.2, moyen: 1.3, faible: 1.4, source: "typologies_logements.csv (explorateur_Bbio_DH), 6 opérations de logements", remarque: null },
  { cle: "sw_e", famille: "Baies", indicateur: "Sw été (sans protection)", unite: "-", decimales: 2, sens: "bas = performant", performant: 0.35, moyen: 0.4, faible: 0.45, source: "typologies_logements.csv (explorateur_Bbio_DH), 6 opérations de logements", remarque: "bas = performant en été seulement ; en hiver, un Sw élevé est préférable" },
  { cle: "sw_c", famille: "Baies", indicateur: "Sw hiver (sans protection)", unite: "-", decimales: 2, sens: "haut = performant", performant: null, moyen: null, faible: null, source: null, remarque: "haut = performant en hiver (apports solaires gratuits) ; absent des typologies de l'explorateur" },
  { cle: "tl", famille: "Baies", indicateur: "Transmission lumineuse", unite: "-", decimales: 2, sens: "haut = performant", performant: 0.55, moyen: 0.5, faible: 0.45, source: "typologies_logements.csv (explorateur_Bbio_DH), 6 opérations de logements", remarque: null },
  { cle: "sw_protege", famille: "Baies", indicateur: "Facteur solaire, protection baissée", unite: "-", decimales: 2, sens: "bas = performant", performant: 0.03, moyen: 0.07, faible: 0.1, source: "typologies_logements.csv (explorateur_Bbio_DH), 6 opérations de logements", remarque: "bas = performant en été seulement ; en hiver, un Sw élevé est préférable" },
  { cle: "uw_protege", famille: "Baies", indicateur: "Uw, protection baissée", unite: "W/m².K", decimales: 2, sens: "bas = performant", performant: 1.05, moyen: 1.1, faible: 1.25, source: "typologies_logements.csv (explorateur_Bbio_DH), 6 opérations de logements", remarque: null },
  { cle: "ratio_ouverture_max", famille: "Baies", indicateur: "Part ouvrante des baies (ratio d'ouverture max)", unite: "-", decimales: 2, sens: "haut = performant", performant: 0.8, moyen: 0.78, faible: 0.64, source: "typologies_logements.csv (explorateur_Bbio_DH), 6 opérations de logements", remarque: "ratio d'ouverture maximale de la baie" },
  { cle: "u_mur", famille: "Parois", indicateur: "U des murs", unite: "W/m².K", decimales: 2, sens: "bas = performant", performant: 0.25, moyen: 0.3, faible: 0.35, source: "typologies_logements.csv (explorateur_Bbio_DH), 6 opérations de logements", remarque: null },
  { cle: "u_toiture", famille: "Parois", indicateur: "U de la toiture", unite: "W/m².K", decimales: 2, sens: "bas = performant", performant: 0.12, moyen: 0.15, faible: 0.18, source: "typologies_logements.csv (explorateur_Bbio_DH), 6 opérations de logements", remarque: null },
  { cle: "u_plancher_bas", famille: "Parois", indicateur: "U du plancher bas", unite: "W/m².K", decimales: 2, sens: "bas = performant", performant: 0.18, moyen: 0.22, faible: 0.26, source: "typologies_logements.csv (explorateur_Bbio_DH), 6 opérations de logements", remarque: null },
  { cle: "psi_moyen", famille: "Parois", indicateur: "Ponts thermiques (ψ moyen, tous ponts)", unite: "W/m.K", decimales: 2, sens: "bas = performant", performant: 0.12, moyen: 0.22, faible: 0.27, source: "typologies_logements.csv (explorateur_Bbio_DH), 6 opérations de logements", remarque: "tous ponts thermiques confondus (pas seulement les planchers)" },
  { cle: "ventilation_m3h_m2", famille: "Air", indicateur: "Ventilation (par m² habitable)", unite: "m³/h.m²", decimales: 1, sens: "haut = performant", performant: 1.5, moyen: 1.4, faible: 1.2, source: "typologies_logements.csv (explorateur_Bbio_DH), 6 opérations de logements", remarque: null },
  { cle: "permeabilite_q4pa", famille: "Air", indicateur: "Perméabilité à l'air Q4Pa-surf", unite: "m³/h.m²", decimales: 2, sens: "bas = performant", performant: 0.7, moyen: 0.8, faible: 0.9, source: "typologies_logements.csv (explorateur_Bbio_DH), 6 opérations de logements", remarque: null },
  { cle: "inertie_quotidienne", famille: "Inertie", indicateur: "Inertie quotidienne", unite: "classe", decimales: null, sens: "haut = performant", performant: "très lourde", moyen: "lourde", faible: "lourde", source: "typologies_logements.csv (explorateur_Bbio_DH), 6 opérations de logements", remarque: "classes Th-I ; « personnalisée » convertie via cmq_surf et amq_surf" },
];
