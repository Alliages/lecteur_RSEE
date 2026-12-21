/* =====================================================================
   lecteur_RSEE — définitions des indicateurs
   Liste des indicateurs affichés dans l'onglet « Indicateurs » : libellé,
   balise lue dans le RSEE, seuil associé, unité, nombre de décimales.
   Aucun recalcul réglementaire : la valeur et le seuil sont ceux du RSEE ;
   on se contente de les comparer (valeur ≤ seuil) et d'afficher l'écart.

   Les clés « valeur » et « seuil » désignent les champs du modèle construit
   par js/lecture.js :
     - champs RSEnv (indicateur_perf_env) : noms de balise d'origine ;
     - champs RSET : bbio, bbio_max, cep, cep_max, cep_nr, cep_nr_max ;
     - DH : liste groupes_dh (exigence vérifiée groupe par groupe).
   ===================================================================== */

"use strict";

const INDICATEURS = {
  // Familles d'indicateurs : libellés de la légende (couleurs : css/style.css)
  familles: { bioclimatique: "Bioclimatique", energie: "Énergie", carbone: "Carbone", confort: "Confort d'été" },

  // Jalons RE2020 : le seuil Ic qui s'applique dépend de l'année de dépôt du PC
  // (2022 à 2024 : jalon 2022 ; 2025 à 2027 : 2025 ; 2028 à 2030 : 2028 ; à partir de 2031 : 2031).
  // Seuils par jalon lus dans le RSEE (ic_construction_max_2025…), donnés par certains logiciels seulement.
  jalons: [2022, 2025, 2028, 2031],
  // Date de dépôt du PC souvent laissée à cette valeur par défaut (8 RSEE de test sur 15)
  date_pc_par_defaut: "2022-01-01",

  // Exigences réglementaires (dans l'ordre d'affichage)
  exigences: [
    {
      cle: "ic_construction", libelle: "Ic construction", source: "RSEnv",
      valeur: "ic_construction", seuil: "ic_construction_max",
      famille: "carbone", unite: REGLAGES.unite_ic, decimales: 0,
      jalons: { 2022: "ic_construction_max_2022", 2025: "ic_construction_max_2025", 2028: "ic_construction_max_2028", 2031: "ic_construction_max_2031" },
      par_occupant: "ic_construction_occ",
    },
    {
      cle: "ic_energie", libelle: "Ic énergie", source: "RSEnv",
      valeur: "ic_energie", seuil: "ic_energie_max",
      famille: "carbone", unite: REGLAGES.unite_ic, decimales: 1,
      // pas de jalon 2031 : le seuil 2028 s'applique ensuite
      jalons: { 2022: "ic_energie_max_2022", 2025: "ic_energie_max_2025", 2028: "ic_energie_max_2028" },
      par_occupant: "ic_energie_occ",
    },
    { cle: "bbio", libelle: "Bbio", source: "RSET", famille: "bioclimatique", valeur: "bbio", seuil: "bbio_max", unite: "points", decimales: 1 },
    { cle: "cep", libelle: "Cep", source: "RSET", famille: "energie", valeur: "cep", seuil: "cep_max", unite: "kWhep/m²/an", decimales: 1 },
    { cle: "cep_nr", libelle: "Cep,nr", source: "RSET", famille: "energie", valeur: "cep_nr", seuil: "cep_nr_max", unite: "kWhep/m²/an", decimales: 1 },
    { cle: "dh", libelle: "DH (degrés-heures)", libelle_court: "DH", source: "RSET", famille: "confort", groupes: true, unite: "°C.h", decimales: 0 },
  ],

  // Indicateurs pédagogiques (sans seuil). Pour une zone, « zone » et « libelle_zone »
  // remplacent la clé et le libellé du bâtiment.
  pedagogiques: [
    { libelle: "Ic composants", valeur: "ic_composant", unite: REGLAGES.unite_ic, decimales: 0 },
    { libelle: "Ic énergie", valeur: "ic_energie", unite: REGLAGES.unite_ic, decimales: 1 },
    { libelle: "Ic eau", valeur: "ic_eau", unite: REGLAGES.unite_ic, decimales: 1 },
    { libelle: "Ic chantier", valeur: "ic_chantier", unite: REGLAGES.unite_ic, decimales: 1 },
    { libelle: "Ic bâtiment", libelle_zone: "Ic zone", valeur: "ic_batiment", zone: "ic_zone", unite: REGLAGES.unite_ic, decimales: 0,
      par_occupant: "ic_batiment_occ", par_occupant_zone: "ic_zone_occ" },
    { libelle: "Ic parcelle", valeur: "ic_parcelle", unite: REGLAGES.unite_ic, decimales: 1 },
    { libelle: "Ic projet", valeur: "ic_projet", unite: REGLAGES.unite_ic, decimales: 0, par_occupant: "ic_projet_occ" },
    { libelle: "Ic DED (données par défaut)", valeur: "ic_ded", unite: REGLAGES.unite_ic, decimales: 0 },
    { libelle: "UDD (part de données par défaut)", valeur: "udd", unite: "%", decimales: 0, pourcentage: true },
    { libelle: "StockC bâtiment", libelle_zone: "StockC zone", valeur: "stock_c_batiment", zone: "stock_c", unite: "kg C/m²", decimales: 1 },
    { libelle: "StockC parcelle", valeur: "stock_c_parcelle", unite: "kg C/m²", decimales: 1 },
  ],

  // Composition de l'Ic, lue de gauche à droite comme une somme : chaque total s'ajoute au
  // bloc suivant. « seuil » : l'indicateur porte une exigence.
  composition: [
    {
      cle: "construction", titre: "Relatifs à la construction",
      termes: [{ libelle: "Ic composants", valeur: "ic_composant" }, { libelle: "Ic chantier", valeur: "ic_chantier" }],
      total: { libelle: "Ic construction", valeur: "ic_construction", seuil: "ic_construction_max", occupant: "ic_construction_occ" },
    },
    {
      cle: "batiment", titre: "Relatifs au bâtiment",
      termes: [{ libelle: "Ic eau", valeur: "ic_eau" }, { libelle: "Ic énergie", valeur: "ic_energie", seuil: "ic_energie_max", occupant: "ic_energie_occ" }],
      total: { libelle: "Ic bâtiment", libelle_zone: "Ic zone", valeur: "ic_batiment", zone: "ic_zone", occupant: "ic_batiment_occ", occupant_zone: "ic_zone_occ" },
    },
    {
      cle: "projet", titre: "Relatifs au projet",
      termes: [{ libelle: "Ic parcelle", valeur: "ic_parcelle" }],
      total: { libelle: "Ic projet", valeur: "ic_projet", occupant: "ic_projet_occ" },
    },
  ],

  // Indicateurs hors de la somme (champs de « pedagogiques »)
  composition_autres: ["stock_c_batiment", "stock_c_parcelle", "ic_ded", "udd"],

  // Unité des valeurs par occupant
  unite_occupant: "kg éq. CO₂/occ.",
};

/* ---------- Évaluation (comparaisons seulement, sans recalcul) ---------- */

const EvaluationIndicateurs = (() => {
  // Famille d'une exigence d'après sa clé (undefined si la clé n'est pas une exigence)
  const familleDe = (cle) => INDICATEURS.exigences.find((e) => e.cle === cle)?.famille;

  // "conforme" si valeur ≤ seuil, "depasse" sinon, "absent" si l'un manque
  function statut(valeur, seuil) {
    if (valeur === null || valeur === undefined || seuil === null || seuil === undefined) return "absent";
    return valeur <= seuil ? "conforme" : "depasse";
  }

  // Écart signé valeur − seuil et écart relatif (null si non calculable)
  function ecart(valeur, seuil) {
    if (valeur === null || valeur === undefined || seuil === null || seuil === undefined) {
      return { absolu: null, relatif: null };
    }
    return { absolu: valeur - seuil, relatif: seuil !== 0 ? (valeur - seuil) / seuil : null };
  }

  // Évalue une exigence sur un objet d'indicateurs (bâtiment ou zone)
  function evaluer(def, ind) {
    if (def.groupes) {
      const groupes = (ind.groupes_dh || []).map((g) => ({
        ...g,
        statut: statut(g.dh, g.dh_max),
        ecart: ecart(g.dh, g.dh_max),
      }));
      // Statut global : dépassé si un groupe dépasse, conforme si tous les groupes le sont,
      // absent si aucun groupe ou si l'un d'eux n'est pas renseigné
      let global = "absent";
      if (groupes.some((g) => g.statut === "depasse")) global = "depasse";
      else if (groupes.length && groupes.every((g) => g.statut === "conforme")) global = "conforme";
      // Groupe le plus proche (ou le plus au-delà) de son seuil, pour les synthèses ; aucun sans verdict
      const pire = global === "absent" ? null : groupes
        .filter((g) => g.statut !== "absent")
        .sort((a, b) => b.dh / b.dh_max - a.dh / a.dh_max)[0];
      return { def, statut: global, groupes, groupe: pire, valeur: pire ? pire.dh : null, seuil: pire ? pire.dh_max : null };
    }
    const valeur = ind[def.valeur] ?? null;
    // Seuil du jalon du PC (ind.jalon_pc, posé par js/lecture.js) quand il n'est pas 2022 et que
    // le RSEE le donne ; sinon le seuil du RSEE (celui du jalon 2022 dans tous les RSEE de test)
    let seuil = ind[def.seuil] ?? null;
    let seuil_jalon = null;
    let jalon_absent = false;
    const jalon = ind.jalon_pc ?? null;
    if (def.jalons && jalon !== null && jalon > INDICATEURS.jalons[0]) {
      const s = seuilJalon(def, ind, jalon);
      if (s !== null) [seuil, seuil_jalon] = [s, jalon];
      else jalon_absent = true;
    }
    const jalons = def.jalons
      ? INDICATEURS.jalons.map((annee) => ({ annee, seuil: seuilJalon(def, ind, annee) })).filter((j) => j.seuil !== null)
      : [];
    return {
      def,
      valeur,
      seuil,
      seuil_jalon,
      jalon_absent,
      statut: statut(valeur, seuil),
      ecart: ecart(valeur, seuil),
      jalons,
      par_occupant: def.par_occupant ? ind[def.par_occupant] ?? null : null,
    };
  }

  function evaluerTout(ind) {
    return INDICATEURS.exigences.map((def) => evaluer(def, ind || {}));
  }

  /* ---------- Jalons RE2020 ---------- */

  // Seuil d'une exigence pour un jalon : celui du dernier jalon défini (Ic énergie 2031 = 2028).
  // null si le RSEE ne le donne pas (balise absente ou à 0).
  // avecEstimation : à défaut, seuil Ic construction estimé (js/seuils.js), jamais pour les verdicts.
  function seuilJalon(def, ind, annee, avecEstimation = false) {
    const annees = Object.keys(def.jalons || {}).map(Number).filter((a) => a <= annee);
    if (annees.length === 0) return null;
    const s = ind[def.jalons[Math.max(...annees)]];
    if (typeof s === "number" && s > 0) return s;
    if (avecEstimation && def.cle === "ic_construction") return ind.ic_construction_max_estime?.seuils[annee] ?? null;
    return null;
  }

  // Jalon applicable d'après la date de dépôt du PC (AAAA-MM-JJ) :
  // { annee, date, par_defaut } ou null si la date est absente ou illisible
  function jalonApplicable(datePC) {
    const annee = Number(String(datePC || "").slice(0, 4));
    if (!annee) return null;
    const jalon = INDICATEURS.jalons.filter((j) => j <= annee).pop() ?? INDICATEURS.jalons[0];
    return { annee: jalon, date: datePC, par_defaut: String(datePC).slice(0, 10) === INDICATEURS.date_pc_par_defaut };
  }

  // Nom d'un jalon : « RE2025 »
  const libelleJalon = (annee) => "RE" + annee;

  // Niveau atteint par un bâtiment ou une zone : Ic construction (par défaut) sous le seuil de
  // chaque jalon. { disponible, jalons: [{ annee, respecte }], atteint } ;
  // atteint : dernier jalon respecté sans interruption depuis 2022 (null si 2022 est dépassé).
  // disponible : faux si les seuils de tous les jalons manquent ; estime : seuils Ic construction
  // estimés (le RSEE ne les donne pas, voir js/seuils.js).
  function niveauJalons(ind, cles = ["ic_construction"]) {
    const defs = INDICATEURS.exigences.filter((d) => cles.includes(d.cle));
    const estime = cles.includes("ic_construction") && !(ind.ic_construction_max_2025 > 0) && Boolean(ind.ic_construction_max_estime);
    const jalons = INDICATEURS.jalons.map((annee) => {
      const tests = defs.map((d) => {
        const v = ind[d.valeur] ?? null;
        const s = seuilJalon(d, ind, annee, true);
        return v === null || s === null ? null : v <= s;
      });
      return { annee, respecte: tests.includes(null) ? null : tests.every(Boolean) };
    });
    const disponible = jalons.every((j) => j.respecte !== null);
    let atteint = null;
    if (disponible) for (const j of jalons) { if (!j.respecte) break; atteint = j.annee; }
    return { disponible, jalons, atteint, estime };
  }

  return { familleDe, statut, ecart, evaluer, evaluerTout, seuilJalon, jalonApplicable, niveauJalons, libelleJalon };
})();
