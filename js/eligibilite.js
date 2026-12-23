/* =====================================================================
   lecteur_RSEE — éligibilité à la base du HUB (fonctions sans interface)
   Filtres appliqués à un RSEE entre la collecte et le Power BI du HUB.
   Chaque filtre : { libelle, niveau, detail }.
   niveau : "ok", "avertissement", "bloquant" ou "non_controle".
   ===================================================================== */

"use strict";

const Eligibilite = (() => {
  const R = REGLAGES.eligibilite;
  const filtre = (libelle, niveau, detail) => ({ libelle, niveau, detail });
  const nomsLots = (refs) => refs.map((r) => `lot ${r} (${NOMENCLATURE_LOTS[r].nom})`).join(", ");

  // Fichier que le lecteur n'a pas pu ouvrir (PDF, archive, autre XML…)
  const filtresRefus = (nomFichier, raison) => [filtre("Le fichier est un RSEE", "bloquant", `${nomFichier} : ${raison}`)];

  function filtresFichier(modele) {
    const manquant = { RSET: "RSEnv", RSEnv: "RSET" }[modele.type_fichier];
    return [
      filtre("Le fichier est un RSEE", "ok", modele.fichier),
      filtre("RSET et RSEnv présents", manquant ? "bloquant" : "ok",
        manquant ? `${manquant} absent : le fichier n'est pas chargé dans la base.` : "Les deux parties sont dans le fichier."),
    ];
  }

  // Impact de chaque lot contrôlé. Vide = absent ou 0 ; un lot à 0 dont les phases sont
  // renseignées n'est pas vide (écriture de certains logiciels), mais il est signalé.
  function filtreLots(batiment) {
    const refs = Object.keys(NOMENCLATURE_LOTS).filter((r) => !R.lots_ignores.includes(r));
    const lot = (r) => batiment.impacts_lots[r];
    const vides = refs.filter((r) => !CalculsGraphiques.impactLot(lot(r)));
    const bloquants = vides.filter((r) => !R.lots_facultatifs.includes(r));
    const facultatifs = vides.filter((r) => R.lots_facultatifs.includes(r));
    const parPhases = refs.filter((r) => !vides.includes(r) && !lot(r).ic);
    const details = [];
    if (bloquants.length) details.push(`Vide : ${nomsLots(bloquants)}.`);
    if (facultatifs.length) details.push(`Vide, sans exclure le bâtiment : ${nomsLots(facultatifs)}.`);
    if (parPhases.length) details.push(`Total à 0 dans le RSEE, mais impact renseigné par étape du cycle de vie : lots ${parPhases.join(", ")}.`);
    return filtre("Impact carbone des lots renseigné (hors lot 1)",
      bloquants.length ? "bloquant" : details.length ? "avertissement" : "ok",
      details.join(" ") || "Tous les lots contrôlés sont renseignés.");
  }

  // Seuil 2022 : balise du jalon, sinon seuil du RSEE s'il est lui-même celui de 2022.
  // Les seuils baissent d'un jalon à l'autre : respecter un seuil plus récent suffit.
  function filtreSeuil(batiment, cle) {
    const def = INDICATEURS.exigences.find((d) => d.cle === cle);
    const ind = batiment.indicateurs;
    const libelle = `${def.libelle} sous le seuil 2022`;
    const valeur = ind[def.valeur] ?? null;
    const balise = ind[def.jalons[2022]];
    const seuil = balise > 0 ? balise : ind[def.seuil];
    if (valeur === null || !(seuil > 0)) {
      return filtre(libelle, "avertissement", `${valeur === null ? "Valeur absente" : "Seuil absent"} du RSEE : à vérifier.`);
    }
    const jalon = balise > 0 ? 2022 : ind.ic_construction_max_estime?.jalon_rsee ?? ind.jalon_pc;
    const n = (v) => Format.nombre(v, def.decimales);
    const comparaison = `${n(valeur)} pour un seuil ${jalon ?? "de jalon inconnu"} de ${n(seuil)} ${def.unite}`;
    if (valeur <= seuil) return filtre(libelle, "ok", comparaison + ".");
    if (jalon === 2022) return filtre(libelle, "bloquant", comparaison + ".");
    return filtre(libelle, "avertissement", `${comparaison}. Seuil 2022 absent du RSEE : à vérifier.`);
  }

  const filtresBatiment = (b) => [filtreLots(b), filtreSeuil(b, "ic_construction"), filtreSeuil(b, "ic_energie")];

  // Niveau le plus grave d'une liste de filtres
  function bilan(filtres) {
    return ["bloquant", "avertissement"].find((n) => filtres.some((f) => f.niveau === n)) ?? "ok";
  }

  // Champs comparés pour repérer les doublons : { champ, valeurs: [{ nom, valeur }], code }.
  // nom : bâtiment ou parcelle quand le fichier en compte plusieurs ; code : table de js/codes.js.
  function champsDoublons(modele) {
    const { operation: op, localisation: loc, logiciels } = modele.informations;
    const un = (champ, valeur, code) => ({ champ, code, valeurs: [{ nom: null, valeur }] });
    const par = (champ, noeuds, lire) => ({
      champ, valeurs: noeuds.map((x) => ({ nom: noeuds.length > 1 ? x.nom : null, valeur: lire(x) })),
    });
    const bats = modele.batiments;
    const date = Format.date;
    const arrondi = (v) => (v === null || v === undefined ? null : Format.nombre(v, 1));
    const datesEtude = [...new Set(logiciels.map((l) => l.date_etude).filter(Boolean))];
    return [
      un("dateDepotPC", date(op.date_depot_pc)),
      un("dateLivraison", date(op.date_livraison)),
      un("dateEtude", datesEtude.map(date).join(" ; ")),
      un("dateEtudeCarbone", date(modele.projet.date_etude)),
      un("nbBatiment", bats.length),
      un("nbZone", bats.reduce((s, b) => s + b.zones.length, 0)),
      un("departement", loc.departement),
      un("altitude", loc.altitude, "altitude"),
      un("avancement", op.avancement, "avancement"),
      un("zone_climatique", loc.zone_climatique),
      un("zone_sismique", loc.zone_sismique, "zone_sismique"),
      un("geotech", loc.geotech, "geotech"),
      un("sol_pollution", loc.sol_pollution, "sol_pollution"),
      par("nb_place_parking_infra", bats, (b) => b.informations.parking_infra),
      par("nb_place_parking_supra", bats, (b) => b.informations.parking_supra),
      par("nb_place_parking_ext", bats, (b) => b.informations.parking_ext),
      par("surface_parcelle", modele.parcelles, (p) => arrondi(p.surface_parcelle)),
      // Hors des 17 champs du Power BI : distinguent deux variantes étudiées le même jour
      { ...par("Sref (m²)", bats, (b) => arrondi(b.sref)), ajoute: true },
      { ...par(`Ic construction (${REGLAGES.unite_ic})`, bats, (b) => arrondi(b.indicateurs.ic_construction)), ajoute: true },
    ];
  }

  return { filtresRefus, filtresFichier, filtresBatiment, bilan, champsDoublons };
})();
