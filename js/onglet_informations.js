/* =====================================================================
   lecteur_RSEE — onglet Informations
   Opération, localisation, acteurs, bâtiments, zones et parcelles ;
   schéma de l'organisation du fichier (bâtiment, zone, groupe).
   ===================================================================== */

"use strict";

const OngletInformations = (() => {
  const {
    ESP, UNITE_IC, el, nouvelOnglet, formatNombre, formatCoefficient, formatDate, pluriel, texteTraversant,
    creer, pastilleIcone, pastilles, valeurCodee,
  } = Commun;

  // Liste « libellé : valeur » ; une valeur peut être un texte ou un élément.
  // Les lignes sans valeur sont affichées « non renseigné ».
  function listeInfos(paires) {
    const dl = creer("dl", "infos");
    for (const [libelle, valeur] of paires) {
      dl.append(creer("dt", null, libelle));
      const dd = creer("dd");
      if (valeur instanceof Node) dd.append(valeur);
      else if (valeur === null || valeur === undefined || valeur === "") {
        dd.className = "absent";
        dd.textContent = "non renseigné";
      } else dd.textContent = valeur;
      dl.append(dd);
    }
    return dl;
  }

  function carteInfos(titre, paires, ...suite) {
    const carte = creer("article", "carte carte-infos");
    carte.append(creer("h3", null, titre), listeInfos(paires), ...suite);
    return carte;
  }

  // Dates au format long (« 9 novembre 2023 ») ; autres formats laissés tels quels
  const date = formatDate;

  // Département : code sur deux caractères et nom (donnees/zones_departements.txt) ;
  // code seul s'il n'est pas dans la table (outre-mer par exemple)
  function departement(code) {
    if (!code) return null;
    const cle = cleDepartement(code);
    return DEPARTEMENTS[cle] ? `${cle} – ${DEPARTEMENTS[cle]}` : code;
  }
  const nombreOuNull = (n, unite, dec = 0) => (n === null || n === undefined ? null : `${formatNombre(n, dec)}${unite ? ESP + unite : ""}`);

  const formatCoef = (n) => (n === null || n === undefined ? null : formatCoefficient(n));

  // Coefficients de modulation d'une zone et seuil résultant lu dans le RSEE
  function carteCoefficients(zone) {
    const carte = creer("article", "carte carte-infos");
    carte.append(creer("h3", null, "Modulation des seuils Ic"));
    const grille = creer("div", "colonnes-infos");
    for (const [cle, titre, seuil] of [
      ["ic_construction", "Ic construction", "ic_construction_max"],
      ["ic_energie", "Ic énergie", "ic_energie_max"],
    ]) {
      const coefs = zone.coefficients[cle] || {};
      const connues = REGLAGES_SEUILS.ordre_coefficients[cle];
      const paires = connues
        .filter((balise) => balise in coefs)
        .map((balise) => [REGLAGES_SEUILS.libelles_coefficients[balise], formatCoef(coefs[balise])]);
      // Balises inconnues de la table : affichées sous leur nom d'origine
      for (const balise of Object.keys(coefs)) {
        if (!connues.includes(balise)) paires.push([balise, formatCoef(coefs[balise])]);
      }
      paires.push(["Seuil (RSEE)", nombreOuNull(zone.indicateurs[seuil], UNITE_IC, 1)]);
      const bloc = creer("div");
      bloc.append(creer("h4", "sous-titre-infos", titre), listeInfos(paires));
      grille.append(bloc);
    }
    carte.append(grille, creer("p", "note", "Valeurs lues dans le RSEE, sans recalcul du seuil."));
    return carte;
  }

  /* ---------- Schéma de l'organisation : bâtiment > zone > groupe ---------- */

  // Ce que porte chaque niveau, rappelé au-dessus du schéma
  const LEGENDE_NIVEAUX = [
    ["Bâtiment", "Exigences Ic, Bbio et Cep"],
    ["Zone", "Usage, traversant, composants"],
    ["Groupe", "Climatisation, catégorie CE1 / CE2, DH"],
  ];

  // Badges d'un nœud du schéma ; les valeurs absentes ne sont pas affichées
  function badgesNiveau(noeud) {
    const surface = (n) => (n ? nombreOuNull(n, "m²", 1) : null);
    switch (noeud.type) {
      case "batiment":
        return [surface(noeud.sref), pluriel(noeud.zones.length, "zone"), pluriel(noeud.zones.reduce((s, z) => s + z.groupes.length, 0), "groupe")];
      case "zone": {
        const personnes = noeud.logement ? [noeud.nb_logement, "logement"] : [noeud.n_occ, "occupant"];
        return [
          noeud.usage && (libelleCode("usage", noeud.usage) || "Usage code " + noeud.usage),
          surface(noeud.sref), personnes[0] ? pluriel(...personnes) : null, texteTraversant(noeud),
        ];
      }
      default:
        return [
          surface(noeud.surface),
          noeud.climatise === null ? null : noeud.climatise ? "Climatisé" : "Non climatisé",
          noeud.categorie === null ? null : "CE" + noeud.categorie,
          noeud.reseau_chaleur ? "Réseau de chaleur" : null,
        ];
    }
  }

  // Un nœud et ses enfants. Le numéro d'un groupe est précisé : son nom en contient souvent un autre.
  function elementSchema(noeud) {
    const li = creer("li");
    const boite = creer("div", "niveau niveau-" + noeud.type);
    const corps = creer("div");
    const numero = { batiment: "Bâtiment ", zone: "Zone ", groupe: "Groupe n° " }[noeud.type] + noeud.index + (noeud.type === "groupe" ? " dans le fichier" : "");
    corps.append(creer("span", "nom-niveau", noeud.nom), creer("span", "numero-niveau", numero), pastilles(badgesNiveau(noeud)));
    boite.append(pastilleIcone(noeud.type), corps);
    li.append(boite);
    const enfants = noeud.zones || noeud.groupes || [];
    if (enfants.length) {
      const ul = creer("ul");
      ul.append(...enfants.map(elementSchema));
      li.append(ul);
    }
    return li;
  }

  // Carte du schéma, à partir des bâtiments du projet, d'un bâtiment ou d'une zone
  function carteOrganisation(titre, noeuds) {
    const carte = creer("article", "carte carte-infos carte-organisation");
    const legende = creer("dl", "legende-niveaux");
    for (const [niveau, contenu] of LEGENDE_NIVEAUX) {
      const bloc = creer("div");
      bloc.append(creer("dt", null, niveau), creer("dd", null, contenu));
      legende.append(bloc);
    }
    const schema = creer("ul", "arbre schema");
    schema.append(...noeuds.map(elementSchema));
    carte.append(creer("h3", null, titre), legende, schema);
    const zones = noeuds.flatMap((n) => n.zones || [n]);
    if (zones.some((z) => z.groupes.length === 0)) {
      carte.append(creer("p", "note", "Zone sans groupe : les groupes sont décrits dans les entrées du RSET, absentes de ce fichier pour cette zone."));
    }
    return carte;
  }

  function afficherInformations(noeud, parent) {
    const blocs = [];
    switch (noeud.type) {
      case "projet": {
        const inf = Etat.modele.informations;
        const op = inf.operation;
        const loc = inf.localisation;
        const notesLocalisation = [];
        if (loc.zone_sismique !== null) {
          notesLocalisation.push("Zone sismique : souvent laissée à sa valeur par défaut (1, très faible) par les logiciels, même en zone sismique. À vérifier.");
        }
        if (loc.altitude_datas_comp !== null && loc.altitude !== null && loc.altitude_datas_comp !== loc.altitude) {
          notesLocalisation.push(`Altitude : classe lue dans le RSET. Les données administratives indiquent une autre classe (${libelleCode("altitude", loc.altitude_datas_comp) || "code " + loc.altitude_datas_comp}), probablement mal saisie.`);
        }
        blocs.push(
          carteInfos("Opération", [
            ["Nom", op.nom],
            ["Description", op.description && op.description !== op.nom ? op.description : null],
            ["N° de permis de construire", op.num_permis],
            ["Dépôt du PC", date(op.date_depot_pc)],
            ["Jalon RE2020 applicable", Etat.modele.jalon ? EvaluationIndicateurs.libelleJalon(Etat.modele.jalon.annee) : null],
            ["Obtention du PC", date(op.date_obtention_pc)],
            ["Livraison prévue", date(op.date_livraison)],
            ["Stade d'avancement", valeurCodee("avancement", op.avancement)],
            ["Phase (RSEnv)", valeurCodee("phase", Etat.modele.projet.phase)],
            ["Date d'étude (RSEnv)", date(Etat.modele.projet.date_etude)],
          ], ...(Etat.modele.jalon?.par_defaut
            ? [creer("p", "note", "Dépôt du PC au 1er janvier 2022 : souvent la valeur par défaut des logiciels. Le jalon RE2020 est à vérifier.")]
            : [])),
          carteInfos("Localisation", [
            ["Adresse", loc.adresse],
            ["Référence cadastrale", loc.cadastre],
            ["Zone climatique", loc.zone_climatique],
            ["Département (RSET)", departement(loc.departement)],
            ["Zone sismique", valeurCodee("zone_sismique", loc.zone_sismique)],
            ["Altitude", valeurCodee("altitude", loc.altitude)],
            ["Nature géotechnique du sol", valeurCodee("geotech", loc.geotech)],
            ["Pollution du sol", valeurCodee("sol_pollution", loc.sol_pollution)],
          ], ...notesLocalisation.map((t) => creer("p", "note", t)))
        );
        // Acteurs : une carte par acteur dans une grille
        const acteurs = creer("div", "grille-acteurs");
        for (const a of inf.acteurs) {
          const titre = a.role + (a.ref && a.role === "Bureau d'études" ? ` (réf. ${a.ref})` : "");
          const carte = creer("div", "acteur");
          carte.append(creer("p", "role", titre), creer("p", "nom-acteur", a.nom || "non renseigné"));
          if (a.adresse) carte.append(creer("p", "detail-acteur", a.adresse));
          if (a.siret) carte.append(creer("p", "detail-acteur", "SIRET " + a.siret));
          acteurs.append(carte);
        }
        const carteActeurs = creer("article", "carte carte-infos");
        carteActeurs.append(creer("h3", null, "Acteurs"), inf.acteurs.length ? acteurs : creer("p", "note", "Aucun acteur renseigné."));
        blocs.push(carteActeurs);

        const logiciels = inf.logiciels.map((l, i) => [
          inf.logiciels.length > 1 ? `Logiciel ${i + 1}` : "Logiciel",
          [l.nom, l.version].filter(Boolean).join(" ") + (l.editeur ? ` — ${l.editeur}` : "") + (l.date_etude ? ` — étude du ${date(l.date_etude)}` : ""),
        ]);
        const p = Etat.modele.projet;
        blocs.push(carteInfos("Logiciels et versions du fichier", [
          ...logiciels,
          ["Version Datas_Comp", p.version_datas_comp],
          ["Version RSET", p.version_rset],
          ["Version RSEnv", p.version_rsenv],
          ["Fichier", Etat.modele.fichier],
        ]));
        if (Etat.modele.batiments.length) blocs.push(carteOrganisation("Organisation du fichier", Etat.modele.batiments));
        break;
      }
      case "batiment": {
        const inf = noeud.informations;
        const gps = inf.latitude !== null && inf.longitude !== null && inf.latitude !== undefined
          ? (() => {
              // Lien vers OpenStreetMap (ouvert seulement si l'utilisateur clique)
              const a = creer("a", null, `${formatNombre(inf.latitude, 5)} ; ${formatNombre(inf.longitude, 5)}`);
              a.href = `https://www.openstreetmap.org/?mlat=${inf.latitude}&mlon=${inf.longitude}#map=17/${inf.latitude}/${inf.longitude}`;
              return nouvelOnglet(a);
            })()
          : null;
        blocs.push(
          carteInfos(noeud.nom, [
            ["Usage principal", valeurCodee("usage", inf.usage_principal)],
            ...(noeud.nb_logement !== null ? [["Nombre de logements", nombreOuNull(noeud.nb_logement, "")]] : []),
            ["Type de construction", valeurCodee("type_travaux", inf.type_travaux)],
            ["Sref", nombreOuNull(noeud.sref, "m²", 1)],
            ["SHAB", nombreOuNull(inf.shab, "m²", 1)],
            ["Surface utile (SU)", inf.su ? nombreOuNull(inf.su, "m²", 1) : null],
            ...(noeud.nb_logement === null || noeud.zones.some((z) => !z.logement) ? [["Occupants", nombreOuNull(inf.n_occ, "")]] : []),
            ["Nombre de niveaux en sous-sol", nombreOuNull(inf.nb_niv_ssol, "")],
            ["Nombre de niveaux en surface", nombreOuNull(inf.nb_niv_surface, "")],
            ["Nombre d'ascenseurs", nombreOuNull(noeud.nb_ascenseurs, "")],
            ["Places de parking (infra / supra / ext.)",
              [inf.parking_infra, inf.parking_supra, inf.parking_ext].some((v) => v !== null && v !== undefined)
                ? [inf.parking_infra, inf.parking_supra, inf.parking_ext].map((v) => (v === null || v === undefined ? "–" : formatNombre(v))).join(" / ")
                : null],
            ["Emprise au sol (RSEnv)", noeud.emprise_au_sol ? nombreOuNull(noeud.emprise_au_sol, "m²", 1) : null],
            ["Période de référence", nombreOuNull(noeud.periode_reference, "ans")],
            ["Durée du chantier", nombreOuNull(noeud.duree_chantier, "mois")],
            ["Coordonnées GPS", gps],
          ], ...(gps ? [creer("p", "note", "Le lien des coordonnées GPS ouvre OpenStreetMap, un site externe, en lui transmettant ces coordonnées.")] : [])),
          carteOrganisation("Organisation du bâtiment", [noeud])
        );
        break;
      }
      case "zone": {
        blocs.push(
          carteInfos(noeud.nom, [
            ["Bâtiment", parent ? parent.nom : null],
            ["Usage", valeurCodee("usage", noeud.usage)],
            ["Sref", nombreOuNull(noeud.sref, "m²", 1)],
            ["SHAB", nombreOuNull(noeud.informations.shab, "m²", 1)],
            noeud.logement
              ? ["Nombre de logements", nombreOuNull(noeud.nb_logement, "")]
              : ["Occupants", nombreOuNull(noeud.n_occ, "")],
            ...(texteTraversant(noeud) ? [["Zone traversante", noeud.traversant ? "Oui" : "Non"]] : []),
          ]),
          carteCoefficients(noeud),
          carteOrganisation("Organisation de la zone", [noeud])
        );
        break;
      }
      case "parcelle":
        blocs.push(carteInfos(noeud.nom, [
          ["Surface de la parcelle", nombreOuNull(noeud.surface_parcelle, "m²", 1)],
          ["Surface végétalisée", nombreOuNull(noeud.surface_veg, "m²", 1)],
          ["Surface arrosée", nombreOuNull(noeud.surface_arrosee, "m²", 1)],
          ["Surface imperméabilisée", nombreOuNull(noeud.surface_imper, "m²", 1)],
          ["Données de service", formatNombre(noeud.nb_services)],
        ]));
        break;
    }
    el.detail.replaceChildren(...blocs);
  }

  return { afficher: afficherInformations };
})();
