/* =====================================================================
   lecteur_RSEE — calcul des seuils et lien vers l'outil Seuils RE2020
   Met en forme la modulation lue dans le RSEE. Le seuil affiché reste
   celui du RSEE : le calcul sert à l'expliquer et à contrôler l'écart.
   ===================================================================== */

"use strict";

const CalculSeuils = (() => {
  const R = REGLAGES_SEUILS;

  // Formule : moyen × (1 + termes du produit) + termes ajoutés (balises du RSEE)
  const FORMULES = {
    ic_construction: {
      libelle: "Ic construction max", unite: REGLAGES.unite_ic,
      produit: ["micombles", "misurf", "misurf_moy", "misurf_tot"],
      ajout: ["migeo", "miinfra", "mivrd", "mipv", "mided"],
    },
    ic_energie: {
      libelle: "Ic énergie max", unite: REGLAGES.unite_ic,
      produit: ["mcgeo", "mccombles", "mcsurf_moy", "mcsurf_tot", "mccat"],
      ajout: [],
    },
    bbio: {
      libelle: "Bbio max", unite: "points",
      produit: ["O_Mbgeo", "O_Mbcombles", "O_Mbsurf_moy", "O_Mbsurf_tot", "O_Mbbruit"],
      ajout: [],
    },
    cep: {
      libelle: "Cep max", unite: "kWhep/m²/an",
      produit: ["O_Mcgeo", "O_Mccombles", "O_Mcsurf_moy", "O_Mcsurf_tot", "O_Mccat"],
      ajout: [],
    },
  };
  FORMULES.cep_nr = { ...FORMULES.cep, libelle: "Cep,nr max" };

  // Termes non nuls d'une liste de coefficients
  const termes = (coefs, liste) => liste
    .filter((balise) => coefs[balise])
    .map((balise) => ({ libelle: R.libelles_coefficients[balise], valeur: coefs[balise] }));
  const somme = (liste) => liste.reduce((s, t) => s + t.valeur, 0);

  // Équation d'un seuil. Sans valeur moyenne dans le RSEE (Bbio, Cep, Cep,nr),
  // elle est déduite du seuil et arrondie à l'unité.
  function equation(cle, coefs, seuil, moyenLu) {
    const f = FORMULES[cle];
    const produit = termes(coefs, f.produit);
    const ajout = termes(coefs, f.ajout);
    const deduit = moyenLu === null || moyenLu === undefined;
    const facteur = 1 + somme(produit);
    const sansSeuil = seuil === null || seuil === undefined;
    const moyen = deduit ? (sansSeuil || facteur <= 0 ? null : Math.round((seuil - somme(ajout)) / facteur)) : moyenLu;
    const calcule = moyen === null ? null : moyen * facteur + somme(ajout);
    const ecart = calcule === null || !seuil ? null : (calcule - seuil) / seuil;
    return {
      cle, libelle: f.libelle, unite: f.unite, moyen, deduit, produit, ajout, calcule, seuil: seuil ?? null, ecart,
      concordant: deduit || ecart === null || Math.abs(ecart) <= R.tolerance_calcul,
    };
  }

  // Une équation par jeu distinct de coefficients (les groupes d'une zone sont souvent identiques)
  function distinctes(groupes, cle, champ) {
    const vues = new Map();
    for (const g of groupes) {
      const e = equation(cle, g, g[champ] ?? null);
      vues.set(JSON.stringify([e.moyen, e.produit, e.seuil]), e);
    }
    return Array.from(vues.values());
  }

  // Équations des cinq seuils modulés d'une zone
  function equations(zone) {
    const ind = zone.indicateurs || {};
    const coefs = zone.coefficients || {};
    const mod = zone.modulation || { bbio: [], cep: [] };
    const rset = (cle, liste, champ, seuilZone) =>
      (liste.length ? distinctes(liste, cle, champ) : [equation(cle, {}, seuilZone ?? null)]);
    return [
      equation("ic_construction", coefs.ic_construction || {}, ind.ic_construction_max ?? null, coefs.ic_construction?.ic_construction_maxmoyen),
      equation("ic_energie", coefs.ic_energie || {}, ind.ic_energie_max ?? null, coefs.ic_energie?.ic_energie_maxmoyen),
      ...rset("bbio", mod.bbio, "O_Bbio_Max", ind.bbio_max),
      ...rset("cep", mod.cep, "O_Cep_Max", ind.cep_max),
      ...rset("cep_nr", mod.cep, "O_Cep_nr_Max", ind.cep_nr_max),
    ];
  }

  // Seuils DH distincts des groupes d'une zone
  function seuilsDH(zone) {
    const liste = (zone.indicateurs?.groupes_dh || []).map((g) => g.dh_max).filter((v) => v !== null && v !== undefined);
    return Array.from(new Set(liste));
  }

  // Impact d'un lot pour le lien : omis s'il est nul
  const impactDuLien = (source, ref) => CalculsGraphiques.impactLot(source.impacts_lots?.[ref]) || null;

  // Période de dépôt du PC au sens de l'outil
  function periode(datePC) {
    const annee = Number(String(datePC || "").slice(0, 4));
    if (!annee) return null;
    const trouve = R.periodes_pc.find(([debut]) => annee >= debut);
    return trouve ? trouve[1] : R.periodes_pc[R.periodes_pc.length - 1][1];
  }

  // Paramètres du lien : données techniques seulement, sans nom ni adresse. Les valeurs
  // inconnues sont omises : l'outil prend alors sa valeur par défaut.
  // L'outil calcule un bâtiment d'un seul usage : si toutes les zones ont le même usage, le lien
  // porte sur le bâtiment entier, sinon sur la zone. La Sref est celle du RSET (celle du RSEnv
  // en diffère parfois).
  function parametresLien(zone, batiment, informations) {
    const loc = informations?.localisation || {};
    const datePC = informations?.operation?.date_depot_pc || "";
    const p = zone.parametres_seuils || {};
    const pc = periode(datePC);
    const zones = batiment?.zones || [zone];
    const entier = zones.every((z) => z.usage === zone.usage);
    const source = entier && batiment ? batiment : zone;
    const logements = (entier ? zones : [zone]).reduce((s, z) => s + (z.nb_logement || 0), 0);
    const sref = source.informations?.sref ?? source.sref;
    // Le bruit se lit à la modulation : l'exposition par baie surestime celle du groupe
    const bruitModule = (zone.modulation?.bbio || []).some((g) => g.O_Mbbruit);
    const oui = (v) => (v === null || v === undefined ? null : Number(v));
    const dep = cleDepartement(loc.departement);
    const brut = {
      usage: libelleCode("usage", zone.usage) ? zone.usage : null,
      dep: R.departements_outil[dep] ?? DEPARTEMENTS[dep] ?? null,
      alt: R.altitudes[loc.altitude] ?? null,
      sref: sref >= 1 ? sref : null,
      nl: logements >= 1 ? logements : null,
      combles: p.s_combles > 0 ? p.s_combles : null,
      pc,
      juillet: pc === "2025 à 2027" ? Number(datePC >= R.date_decret_2026) : null,
      cat: [1, 2, 3].includes(p.categorie) ? p.categorie : null,
      bruit: bruitModule && [1, 2, 3].includes(p.bruit) ? "BR" + p.bruit : null,
      clim: oui(p.climatise),
      rcu: oui(p.reseau_chaleur),
      lot1: impactDuLien(source, "1"),
      lot2: impactDuLien(source, "2"),
      // Le lot 13 du RSEE ne se confond pas avec le photovoltaïque : on repart de Mi PV
      lot13: zone.coefficients?.ic_construction?.mipv > 0 ? zone.coefficients.ic_construction.mipv + R.franchise_lot13 : null,
      ded: source.indicateurs?.ic_ded ?? null,
    };
    const parametres = { v: R.version_outil };
    for (const [cle, valeur] of Object.entries(brut)) {
      if (valeur === null || valeur === undefined) continue;
      parametres[cle] = typeof valeur === "number" ? Math.round(Math.max(valeur, 0) * 1000) / 1000 : valeur;
    }
    return parametres;
  }

  function lienOutil(zone, batiment, informations) {
    const requete = Object.entries(parametresLien(zone, batiment, informations))
      .map(([cle, valeur]) => `${cle}=${encodeURIComponent(valeur)}`).join("&");
    return `${R.url_outil}?${requete}`;
  }

  /* ---------- Estimation simplifiée des seuils Ic construction par jalon ---------- */

  // Quand le RSEE ne donne pas les seuils des jalons : on part de son seuil et on remplace ce que
  // l'annexe fait varier d'un jalon à l'autre (max moyen, Mi DED, Mi PV, Mi surf du logement collectif).
  // Les autres modulations restent celles du RSEE.
  // shortcut: décret 2026-200 (IGH, hauteur sous plafond, agrément extérieur, climatisation sur réseau) non
  // calculé, à ajouter quand un RSEE donnera ces données.

  // Ligne du tableau d'une zone : usage connu dont la série contient l'Ic max moyen du RSEE,
  // sinon la seule série qui le contient (préférée en RE2022). { ligne, colonne } ou null.
  function ligneMaxMoyen(usage, moyen) {
    const lignes = R.ic_construction_maxmoyen_jalons;
    const parUsage = lignes.find((l) => l.codes.includes(String(usage ?? "")));
    if (parUsage && (moyen === null || parUsage.valeurs.includes(moyen))) {
      return { ligne: parUsage, colonne: moyen === null ? 0 : parUsage.valeurs.indexOf(moyen) };
    }
    if (moyen === null) return null;
    let candidates = lignes.filter((l) => l.valeurs.includes(moyen));
    if (candidates.some((l) => l.valeurs[0] === moyen)) candidates = candidates.filter((l) => l.valeurs[0] === moyen);
    const series = new Set(candidates.map((l) => [...l.valeurs, l.seuil_ded].join("/")));
    if (series.size !== 1) return null;
    return { ligne: candidates[0], colonne: candidates[0].valeurs.indexOf(moyen) };
  }

  // Zone : { seuils: { 2022: …, 2025: … }, usage, jalon_rsee } ou null si non estimable.
  // zones : zones du bâtiment, car Mi surf dépend de la surface totale de l'usage dans le bâtiment.
  function estimerJalonsZone(zone, zones) {
    const seuil = zone.indicateurs?.ic_construction_max;
    const ded = zone.indicateurs?.ic_ded ?? null;
    if (!(seuil > 0) || ded === null) return null;
    const coefs = zone.coefficients?.ic_construction || {};
    const moyen = coefs.ic_construction_maxmoyen > 0 ? coefs.ic_construction_maxmoyen : null;
    const trouve = ligneMaxMoyen(zone.usage, moyen);
    if (!trouve) return null;
    const { ligne, colonne } = trouve;
    // Valeur d'un terme au jalon i : celle du RSEE à son propre jalon, sinon celle d'avant ou depuis RE2025
    const auJalon = (i, lu, avant, depuis) => (i === colonne ? lu : i === 0 ? avant : depuis);

    const mipv = coefs.mipv || 0;
    const lot13 = zone.impacts_lots?.["13"];
    const mipvDepuis = mipv || Math.max(0, (CalculsGraphiques.impactLot(lot13) || 0) - R.franchise_lot13);

    // Le lot 13 compte dans l'Ic DED avant RE2025 seulement, sauf bureaux où Mi PV s'applique déjà
    const dedLot13 = lot13?.ic_ded || 0;
    const dedAvant = colonne === 0 ? ded : ded + dedLot13;
    const dedDepuis = colonne === 0 && !mipv ? ded - dedLot13 : ded;
    const mided = (i) => R.mided.signes[i] * R.mided.coefficient * Math.max(0, (i === 0 ? dedAvant : dedDepuis) - ligne.seuil_ded);

    let ecartSurf = 0; // Mi surf depuis RE2025 − Mi surf avant
    let surfMoyLu = 0; // Mi surf moy × max moyen, en kg éq. CO₂/m² : le même à tous les jalons depuis RE2025
    let surfMoyDepuis = 0;
    if (ligne.codes.includes(R.misurf_collectif.code)) {
      const memeUsage = (zones || [zone]).filter((z) => z.usage === zone.usage);
      const sref = memeUsage.reduce((s, z) => s + (z.sref || 0), 0);
      const logements = memeUsage.reduce((s, z) => s + (z.nb_logement || 0), 0);
      if (!(sref > 0)) return null;
      const { avant_2025: a, depuis_2025: d, sref_max } = R.misurf_collectif;
      if (sref <= sref_max) ecartSurf = d.base - a.base + (d.pente - a.pente) * sref;
      const m = R.misurf_moy_collectif;
      surfMoyLu = (coefs.misurf_moy || 0) * ligne.valeurs[colonne];
      if (colonne > 0) surfMoyDepuis = surfMoyLu;
      else if (logements > 0 && sref / logements <= m.surface_max) surfMoyDepuis = m.base - (m.pente * sref) / logements;
    }
    const facteurLu = 1 + FORMULES.ic_construction.produit.reduce((s, c) => s + (coefs[c] || 0), 0) - surfMoyLu / ligne.valeurs[colonne];

    const variable = (i) => ligne.valeurs[i] * (facteurLu + auJalon(i, 0, -ecartSurf, colonne === 0 ? ecartSurf : 0)) +
      auJalon(i, surfMoyLu, 0, surfMoyDepuis) + auJalon(i, mipv, 0, mipvDepuis) + auJalon(i, coefs.mided || 0, mided(i), mided(i));
    const seuils = {};
    INDICATEURS.jalons.forEach((annee, i) => {
      seuils[annee] = ligne.valeurs[i] === null ? null : seuil + (variable(i) - variable(colonne));
    });
    return { seuils, usage: ligne.usage, jalon_rsee: INDICATEURS.jalons[colonne] };
  }

  // Bâtiment : seuil du RSEE + moyenne des écarts de ses zones pondérée par la Sref
  // (le seuil d'un bâtiment est la moyenne des seuils de ses zones pondérée par la Sref)
  function estimerJalonsBatiment(batiment, estimations) {
    const seuil = batiment.indicateurs?.ic_construction_max;
    const zones = batiment.zones;
    if (!(seuil > 0) || zones.length === 0 || estimations.some((e) => !e) || zones.some((z) => !(z.sref > 0))) return null;
    const sref = zones.reduce((s, z) => s + z.sref, 0);
    const seuils = {};
    for (const annee of INDICATEURS.jalons) {
      if (estimations.some((e) => e.seuils[annee] === null)) { seuils[annee] = null; continue; }
      seuils[annee] = seuil + zones.reduce((s, z, i) => s + z.sref * (estimations[i].seuils[annee] - z.indicateurs.ic_construction_max), 0) / sref;
    }
    return {
      seuils,
      usage: [...new Set(estimations.map((e) => e.usage))].join(", "),
      jalon_rsee: estimations.every((e) => e.jalon_rsee === estimations[0].jalon_rsee) ? estimations[0].jalon_rsee : null,
    };
  }

  // Pose l'estimation (indicateurs.ic_construction_max_estime) sur les bâtiments et zones
  // dont le RSEE ne donne pas les seuils des jalons
  function estimerJalons(batiments) {
    const sansJalons = (ind) => !(ind?.ic_construction_max_2025 > 0);
    for (const b of batiments) {
      const estimations = b.zones.map((z) => estimerJalonsZone(z, b.zones));
      b.zones.forEach((z, i) => {
        if (sansJalons(z.indicateurs) && estimations[i]) z.indicateurs.ic_construction_max_estime = estimations[i];
      });
      const eb = estimerJalonsBatiment(b, estimations);
      if (sansJalons(b.indicateurs) && eb) b.indicateurs.ic_construction_max_estime = eb;
    }
  }

  return { FORMULES, equation, equations, seuilsDH, periode, parametresLien, lienOutil, estimerJalonsZone, estimerJalons };
})();
