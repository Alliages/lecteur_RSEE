/* =====================================================================
   lecteur_RSEE — indicateurs d'enveloppe lus dans les entrées du RSET
   Une valeur par zone et par bâtiment, calculée sur ses groupes
   (RSET/Entree_Projet/.../Groupe), selon la méthode de l'explorateur
   Bbio / DH (_resultats/caracteristiques_rset.py), qui a établi les
   niveaux de référence de js/classement_enveloppe.js :
     baies       moyennes pondérées par la surface Ab
                 Uw = Usp_Vert ; Sw = Sw1 + Sw2 + Sw3 sans protection,
                 été (_sp_e) et hiver (_sp_c) ; Tl = Tli_sp ;
                 protection baissée (volets et stores enroulables,
                 Choix_PM_GPM 1 à 6) : Uap_Vert, Sw1 + Sw2 + Sw3 _ap ;
                 part ouvrante : Rouv_Max des baies ouvrables
     parois      U moyen pondéré par Ak, par Type_Paroi_Inclk
                 (1 mur, 2 toiture, 3 plancher bas)
     ponts       ψ moyen = Σ Psil × b × Ll / Σ Ll (b de l'espace tampon)
     air         Qv_occ_BBIO / SHAB ; Q4PaSurf pondéré par la SHAB
     inertie     classe portée par la plus grande SHAB ; une inertie
                 saisie (code 0) est classée par Amq_surf et Cmq_surf
   Forme : compacité, taux de vitrage, U moyen (indicateurs de
   l'explorateur, interface/indicateurs.py). Surface d'un groupe : SHAB,
   ou SU si la SHAB est nulle (tertiaire).
   Aucun recalcul réglementaire : on ne fait que moyenner les entrées.
   ===================================================================== */

"use strict";

const EnveloppeRSET = (() => {
  // Codes du moteur Th-BCE
  const TYPES_PAROI = { "1": "mur", "2": "toiture", "3": "plancher_bas" };
  const PROTECTIONS_MODELISEES = ["1", "2", "3", "4", "5", "6"]; // volets et stores enroulables (comme l'explorateur)
  const INCLINAISON_VERTICALE_MIN = 60; // baie à 60° ou plus : en façade, sinon en toiture
  // Secteurs d'orientation (Alpha : 0 sud, 90 ouest, ± 180 nord, − 90 est)
  const SECTEURS = [["S", -45, 45], ["O", 45, 135], ["E", -135, -45]]; // le reste : N
  const ORDRE_ORIENTATIONS = ["S", "O", "N", "E", "toit"];

  // Inertie quotidienne : classes Th-I, de la plus légère à la plus lourde.
  // Code 1 à 5 = classe ; code 0 = valeurs saisies, classées par le tableau ci-dessous
  // (fascicule inertie, tableau 11 : colonnes = bornes basses de Cmq_surf en kJ/m².K,
  // lignes = bornes basses de Amq_surf ; 0 très légère … 4 très lourde).
  const CLASSES_INERTIE = ["très légère", "légère", "moyenne", "lourde", "très lourde"];
  const INERTIE_SAISIE = "0";
  const BORNES_CMQ = [80, 110, 165, 220, 260, 310, 330, 350, 370, 500];
  const BORNES_AMQ = [1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0];
  const TABLE_INERTIE = [
    [0, 0, 0, 0, 1, 1, 1, 1, 1, 1],
    [0, 0, 1, 2, 2, 2, 2, 2, 2, 2],
    [0, 1, 2, 2, 2, 2, 2, 3, 3, 3],
    [0, 1, 2, 2, 3, 3, 3, 3, 3, 3],
    [0, 1, 2, 3, 3, 3, 3, 3, 3, 4],
    [0, 1, 2, 3, 3, 3, 3, 3, 4, 4],
    [0, 1, 2, 3, 3, 3, 3, 4, 4, 4],
    [0, 1, 2, 3, 3, 3, 4, 4, 4, 4],
    [0, 1, 2, 3, 3, 4, 4, 4, 4, 4],
  ];

  // Classement : niveau selon la position par rapport à performant / moyen / faible
  const NIVEAUX = [
    { cle: "bon", libelle: "bon" },
    { cle: "plutot_bon", libelle: "plutôt bon" },
    { cle: "plutot_faible", libelle: "plutôt faible" },
    { cle: "faible", libelle: "faible" },
  ];

  /* ---------- Lecture XML (enfants directs) ---------- */

  const enfant = (el, nom) => (el ? Array.from(el.children).find((c) => c.tagName === nom) || null : null);
  const enfants = (el, nom) => (el ? Array.from(el.children).filter((c) => c.tagName === nom) : []);
  const collection = (el, nomCollection, nom) => enfants(enfant(el, nomCollection), nom);
  function texte(el, nom) {
    const c = enfant(el, nom);
    const t = c ? c.textContent.trim() : "";
    return t === "" ? null : t;
  }
  function nombre(el, nom) {
    const t = texte(el, nom);
    if (t === null) return null;
    const n = Number(t.replace(",", "."));
    return Number.isFinite(n) ? n : null;
  }
  const somme = (el, noms) => noms.reduce((s, n) => s + (nombre(el, n) ?? 0), 0);

  function secteur(alpha) {
    const a = ((((alpha + 180) % 360) + 360) % 360) - 180;
    const trouve = SECTEURS.find(([, debut, fin]) => debut <= a && a < fin);
    return trouve ? trouve[0] : "N";
  }

  // Indice de classe d'inertie (0 à 4) d'un groupe, ou null
  function classeInertie(inertie) {
    if (!inertie) return null;
    const code = texte(inertie, "Type_Inertie_Quotidienne");
    if (code === INERTIE_SAISIE) {
      const amq = nombre(inertie, "Amq_surf");
      const cmq = nombre(inertie, "Cmq_surf");
      if (amq === null || cmq === null) return null;
      const rang = (bornes, v) => Math.max(bornes.filter((b) => b <= v).length - 1, 0);
      return TABLE_INERTIE[rang(BORNES_AMQ, amq)][rang(BORNES_CMQ, cmq)];
    }
    const n = Number(code);
    return Number.isInteger(n) && n >= 1 && n <= 5 ? n - 1 : null;
  }

  /* ---------- Cumuls : un par zone et un par bâtiment ---------- */

  function nouveauCumul() {
    return {
      nb_groupes: 0, shab: 0, volume: 0, a_parois: 0, a_baies: 0,
      ua_parois: 0, ua_baies: 0, psi_l_brut: 0, qv: 0,
      a_baies_verticales: 0, a_murs: 0,
      moyennes: {}, // cle -> { s: Σ valeur × poids, p: Σ poids }
      orientations: {}, // secteur -> m² de baies
      inertie: {}, // indice de classe -> SHAB
    };
  }

  function moyenner(cumul, cle, valeur, poids) {
    if (valeur === null || valeur === undefined || !poids) return;
    const m = (cumul.moyennes[cle] ??= { s: 0, p: 0 });
    m.s += valeur * poids;
    m.p += poids;
  }

  // Ajoute un groupe du RSET à un ou plusieurs cumuls ; b : coefficients des espaces tampons
  function ajouterGroupe(g, cumuls, b) {
    const shabLue = nombre(g, "SHAB");
    const shab = shabLue || nombre(g, "SU") || 0;
    const parois = collection(g, "Paroi_opaque_Collection", "Paroi_Opaque");
    const baies = collection(g, "Baie_Collection", "Baie");
    const ponts = collection(g, "Lineaire_Collection", "Lineaire");
    const q4pa = nombre(enfant(g, "Permeabilite"), "Q4PaSurf");
    const classe = classeInertie(enfant(g, "Inertie"));
    const qv = nombre(g, "Qv_occ_BBIO") ?? 0;

    for (const c of cumuls) {
      c.nb_groupes += 1;
      c.shab += shab;
      c.volume += nombre(g, "V") ?? 0;
      c.qv += qv;
      moyenner(c, "permeabilite_q4pa", q4pa, shab);
      if (classe !== null) c.inertie[classe] = (c.inertie[classe] || 0) + shab;

      for (const p of parois) {
        const a = nombre(p, "Ak") ?? 0;
        const u = nombre(p, "Uk");
        const type = TYPES_PAROI[texte(p, "Type_Paroi_Inclk")];
        c.a_parois += a;
        c.ua_parois += (u ?? 0) * a;
        if (type === "mur") c.a_murs += a;
        if (type) moyenner(c, "u_" + type, u, a);
      }

      for (const baie of baies) {
        const a = nombre(baie, "Ab") ?? 0;
        const uw = nombre(baie, "Usp_Vert");
        c.a_baies += a;
        c.ua_baies += (uw ?? 0) * a;
        moyenner(c, "uw", uw, a);
        if (nombre(baie, "Sw1_sp_e") !== null) moyenner(c, "sw_e", somme(baie, ["Sw1_sp_e", "Sw2_sp_e", "Sw3_sp_e"]), a);
        if (nombre(baie, "Sw1_sp_c") !== null) moyenner(c, "sw_c", somme(baie, ["Sw1_sp_c", "Sw2_sp_c", "Sw3_sp_c"]), a);
        moyenner(c, "tl", nombre(baie, "Tli_sp"), a);
        if (PROTECTIONS_MODELISEES.includes(texte(baie, "Choix_PM_GPM"))) {
          moyenner(c, "sw_protege", somme(baie, ["Sw1_ap", "Sw2_ap", "Sw3_ap"]), a);
          moyenner(c, "uw_protege", nombre(baie, "Uap_Vert"), a);
        }
        const rouv = nombre(baie, "Rouv_Max");
        if (texte(baie, "Baie_ouvrable") === "1" && rouv > 0) moyenner(c, "ratio_ouverture_max", rouv, a);
        // Orientation : baies en façade par secteur, les autres en toiture
        const verticale = (nombre(baie, "Beta") ?? 90) >= INCLINAISON_VERTICALE_MIN;
        const alpha = nombre(baie, "Alpha");
        const cle = verticale && alpha !== null ? secteur(alpha) : verticale ? null : "toit";
        if (verticale) c.a_baies_verticales += a;
        if (cle) c.orientations[cle] = (c.orientations[cle] || 0) + a;
      }

      for (const pt of ponts) {
        const l = nombre(pt, "Ll") ?? 0;
        const psi = nombre(pt, "Psil");
        const espace = texte(pt, "Id_Et");
        const coef = espace && espace !== "0" ? b[espace] ?? 1 : 1;
        c.psi_l_brut += (psi ?? 0) * l;
        moyenner(c, "psi_moyen", psi === null ? null : psi * coef, l);
      }
    }
  }

  // Valeurs finales d'un cumul
  function finaliser(c) {
    const ratio = (n, d) => (d > 0 ? n / d : null);
    const moyenne = (cle) => {
      const m = c.moyennes[cle];
      return m && m.p > 0 ? m.s / m.p : null;
    };
    const surface = c.a_parois + c.a_baies;
    const valeurs = {
      shab: c.shab || null,
      volume: c.volume || null,
      surface_deperditive: surface || null,
      compacite: ratio(surface, c.shab),
      baies_sur_shab: c.shab > 0 ? (100 * c.a_baies) / c.shab : null,
      baies_sur_facades: c.a_baies_verticales + c.a_murs > 0 ? (100 * c.a_baies_verticales) / (c.a_baies_verticales + c.a_murs) : null,
      u_moyen: ratio(c.ua_parois + c.ua_baies + c.psi_l_brut, surface),
      ventilation_m3h_m2: c.qv > 0 ? ratio(c.qv, c.shab) : null,
    };
    for (const cle of ["uw", "sw_e", "sw_c", "tl", "sw_protege", "uw_protege", "ratio_ouverture_max",
      "u_mur", "u_toiture", "u_plancher_bas", "psi_moyen", "permeabilite_q4pa"]) {
      valeurs[cle] = moyenne(cle);
    }
    // Inertie : classe portée par la plus grande surface
    const classes = Object.entries(c.inertie).sort((a, b) => b[1] - a[1] || b[0] - a[0]);
    valeurs.inertie_quotidienne = classes.length ? CLASSES_INERTIE[Number(classes[0][0])] : null;
    const orientations = ORDRE_ORIENTATIONS
      .filter((o) => c.orientations[o] > 0)
      .map((o) => ({ orientation: o, surface: c.orientations[o] }));
    return { nb_groupes: c.nb_groupes, valeurs, orientations };
  }

  // Point d'entrée : { zones: { index: résultat }, batiments: { index: résultat } }
  function lire(racine, blocEnergie) {
    const resultat = { zones: {}, batiments: {} };
    const entree = enfant(enfant(racine, blocEnergie), "Entree_Projet");
    for (const bat of collection(entree, "Batiment_Collection", "Batiment")) {
      // Coefficients b des espaces tampons non solarisés du bâtiment (1 si absent)
      const b = {};
      for (const et of bat.getElementsByTagName("Espace_Tampon_Non_Solarise")) {
        const index = texte(et, "Index");
        if (index !== null) b[index] = nombre(et, "b_et_ns") ?? 1;
      }
      const cumulBat = nouveauCumul();
      for (const z of collection(bat, "Zone_Collection", "Zone")) {
        const cumulZone = nouveauCumul();
        for (const g of collection(z, "Groupe_Collection", "Groupe")) ajouterGroupe(g, [cumulZone, cumulBat], b);
        if (cumulZone.nb_groupes) resultat.zones[texte(z, "Index")] = finaliser(cumulZone);
      }
      if (cumulBat.nb_groupes) resultat.batiments[texte(bat, "Index")] = finaliser(cumulBat);
    }
    return resultat;
  }

  /* ---------- Classement ---------- */

  // Position sur la réglette : 1 = performant, 2 = moyen, 3 = faible (interpolée entre
  // les niveaux, prolongée au-delà), et niveau. null si la ligne n'a pas de niveaux.
  function classer(valeur, ligne) {
    if (valeur === null || valeur === undefined) return null;
    const { performant, moyen, faible } = ligne;
    if (performant === null || moyen === null || faible === null) return null;
    // Classes d'inertie : rang de la classe (une classe inconnue empêche le classement)
    const enNombre = (x) => (typeof x === "string" ? (CLASSES_INERTIE.includes(x) ? CLASSES_INERTIE.indexOf(x) : NaN) : x);
    const brut = [valeur, performant, moyen, faible].map(enNombre);
    if (!brut.every(Number.isFinite)) return null;
    // Ramené au sens « bas = performant »
    const s = ligne.sens === "haut = performant" ? -1 : 1;
    const [v, p, m, f] = brut.map((x) => s * x);
    const pas = m - p || f - m || Math.abs(p) * 0.1 || 1; // largeur des prolongements
    let position;
    if (v <= p) position = 1 - (p - v) / pas;
    else if (v <= m) position = 1 + (v - p) / (m - p);
    else if (v <= f) position = 2 + (v - m) / (f - m);
    else position = 3 + (v - f) / (f - m || pas);
    const rang = position <= 1 ? 0 : position <= 2 ? 1 : position <= 3 ? 2 : 3;
    return { position, niveau: NIVEAUX[rang].cle, libelle: NIVEAUX[rang].libelle };
  }

  const aDesNiveaux = (ligne) => ligne.performant !== null && ligne.moyen !== null && ligne.faible !== null;

  return { lire, classer, aDesNiveaux, NIVEAUX, CLASSES_INERTIE };
})();
