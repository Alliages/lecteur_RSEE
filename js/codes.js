/* =====================================================================
   lecteur_RSEE — libellés des codes du RSEE
   Source : donnees/codes_RSEE.csv (à garder synchronisé : le test
   tests/test_lecture.py le vérifie).
   statut « déduit » : libellé déduit des noms de fiches d'un corpus de
   RSEE, pas d'une documentation officielle — à valider. Le code est
   toujours affiché à côté du libellé. Un code absent reste affiché brut.
   statut « documenté » : libellé repris d'une description du format.
   ===================================================================== */

"use strict";

const CODES_RSEE = {
  type_donnees: {
    "1": { libelle: "FDES", statut: "déduit" },
    "2": { libelle: "PEP", statut: "déduit" },
    "3": { libelle: "Donnée par défaut (DED)", statut: "déduit" },
    "5": { libelle: "Donnée conventionnelle (fluide frigorigène)", statut: "déduit" },
    "6": { libelle: "Lot ou sous-lot forfaitaire", statut: "déduit" },
    "7": { libelle: "Fiche configurée", statut: "déduit" },
    "10": { libelle: "Réemploi", statut: "déduit" },
    "11": { libelle: "Fiche individuelle, FDES ou PEP (format 2025)", statut: "déduit" },
    "12": { libelle: "Fiche collective, FDES ou PEP (format 2025)", statut: "déduit" },
    "13": { libelle: "Donnée par défaut (DED, format 2025)", statut: "déduit" },
    "14": { libelle: "Donnée conventionnelle : lot forfaitaire ou fluide frigorigène (format 2025)", statut: "déduit" },
  },
  unite_uf: {
    "1": { libelle: "m³", statut: "déduit" },
    "2": { libelle: "m²", statut: "déduit" },
    "3": { libelle: "kg", statut: "déduit" },
    "4": { libelle: "m³", statut: "déduit" },
    "5": { libelle: "m (linéaire)", statut: "déduit" },
    "7": { libelle: "kWh", statut: "déduit" },
    "11": { libelle: "m (linéaire)", statut: "déduit" },
    "13": { libelle: "unité", statut: "déduit" },
  },
  usage: {
    "1": { libelle: "Maison individuelle ou accolée", statut: "déduit" },
    "2": { libelle: "Logement collectif", statut: "déduit" },
    "3": { libelle: "Bureaux", statut: "déduit" },
  },
  type_travaux: {
    "1": { libelle: "Construction neuve", statut: "déduit" },
  },
  avancement: {
    "1": { libelle: "Stade Permis de construire", statut: "déduit" },
    "2": { libelle: "Stade Provisoire dossier DCE", statut: "déduit" },
  },
  zone_sismique: {
    "1": { libelle: "Très faible", statut: "déduit" },
    "2": { libelle: "Faible", statut: "déduit" },
    "3": { libelle: "Modérée", statut: "déduit" },
    "4": { libelle: "Moyenne", statut: "déduit" },
    "5": { libelle: "Forte", statut: "déduit" },
  },
  sol_pollution: {
    "0": { libelle: "Non", statut: "déduit" },
    "1": { libelle: "Oui", statut: "déduit" },
  },
  geotech: {
    "1": { libelle: "Limons, argiles limoneuses", statut: "déduit" },
  },
  altitude: {
    "0": { libelle: "Entre 0 et 400 m inclus", statut: "déduit" },
    "1": { libelle: "Entre 400 et 800 m", statut: "déduit" },
    "2": { libelle: "Plus de 800 m", statut: "déduit" },
  },
  phase: {
    "1": { libelle: "Programmation", statut: "documenté" },
    "2": { libelle: "Conception", statut: "documenté" },
    "3": { libelle: "Réalisation", statut: "documenté" },
    "4": { libelle: "Exploitation", statut: "documenté" },
  },
  contributeur: {
    "composant": { libelle: "Composants", statut: "balise" },
    "energie": { libelle: "Énergie", statut: "balise" },
    "eau": { libelle: "Eau", statut: "balise" },
    "chantier": { libelle: "Chantier", statut: "balise" },
  },
};

// Libellé d'un code, ou null s'il n'est pas dans la table
function libelleCode(champ, code) {
  const table = CODES_RSEE[champ];
  return table && code !== null && code !== undefined && table[code] ? table[code].libelle : null;
}

/* Type de donnée d'une fiche, corrigé quand son identifiant ou son nom contredit le code.
   Les logiciels n'emploient pas tous les codes de la même façon (docs/type_donnees_hypotheses.csv) :
   - Vizcab code 1 les fiches individuelles et 2 les collectives, FDES ou PEP ;
     l'identifiant tranche : INIES_I… / INIES_C… = FDES, ABCD-00000-V… = PEP ecopassport ;
   - SustainEcho code 3 les lots forfaitaires et 6 les fluides frigorigènes ;
   - le format RSEE 2025 (Datas_Comp version 2025.D1, Pleiades 6.26) renumérote (docs/type_donnees_format_2025.md) :
     11 = fiche individuelle et 12 = fiche collective, FDES ou PEP (l'identifiant tranche),
     13 = DED, 14 = donnée conventionnelle (lots forfaitaires et fluides frigorigènes).
     Ces codes sont ramenés aux codes 1, 2, 3, 5 et 6, qui servent au tri, au filtre et aux graphiques.
   Renvoie { code, raison } ; raison vaut null si le code du RSEE est gardé. */
const ID_FDES_INIES = /^INIES_[IC]/;
const ID_PEP_ECOPASSPORT = /^[A-Z]{4}-\d{5}-V\d/;
function typeDonneesLu(l) {
  const code = l.type_donnees;
  const id = l.id_produit || "";
  const nom = l.nom || "";
  const fluide = id.startsWith("INIES_DFLU") || /fluide frigorig/i.test(nom);
  if (code === "11" || code === "12") {
    return ID_PEP_ECOPASSPORT.test(id)
      ? { code: "2", raison: "la numérotation du format 2025 et son identifiant de PEP ecopassport" }
      : { code: "1", raison: "la numérotation du format 2025 (FDES, faute d'identifiant de PEP)" };
  }
  if (code === "13") {
    return /forfaitaire/i.test(nom)
      ? { code: "6", raison: "la numérotation du format 2025 et son nom de lot ou sous-lot forfaitaire" }
      : { code: "3", raison: "la numérotation du format 2025" };
  }
  if (code === "14") {
    return fluide
      ? { code: "5", raison: "la numérotation du format 2025 et son identifiant ou son nom de fluide frigorigène" }
      : { code: "6", raison: "la numérotation du format 2025 (lot ou sous-lot forfaitaire)" };
  }
  if (code === "1" && ID_PEP_ECOPASSPORT.test(id)) return { code: "2", raison: "son identifiant de PEP ecopassport" };
  if (code === "2" && ID_FDES_INIES.test(id)) return { code: "1", raison: "son identifiant INIES de FDES" };
  if (code === "3" && /forfaitaire/i.test(nom)) return { code: "6", raison: "son nom de lot ou sous-lot forfaitaire" };
  if (code === "6" && fluide) {
    return { code: "5", raison: "son identifiant ou son nom de fluide frigorigène" };
  }
  return { code, raison: null };
}
