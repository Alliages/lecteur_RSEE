/* =====================================================================
   lecteur_RSEE — onglet Graphiques du HUB
   Cartes, légendes et tracé des graphiques définis dans js/graphiques_traces.js.
   ===================================================================== */

"use strict";

const OngletGraphiques = (() => {
  const {
    el, creer, creerTableau,
  } = Commun;

  // Réglages saisis dans l'onglet, remis à zéro à chaque nouveau fichier
  const etatGraphiquesParDefaut = () => ({ top_n: REGLAGES_GRAPHIQUES.top_n_defaut, energie: {} });
  let etatGraphiques = etatGraphiquesParDefaut();

  // Plotly (1 Mo) n'est chargé qu'à la première ouverture de l'onglet
  let chargement = null;
  function chargerPlotly() {
    chargement ??= new Promise((reussi, echoue) => {
      const script = document.createElement("script");
      script.src = REGLAGES_GRAPHIQUES.script_plotly;
      script.onload = reussi;
      script.onerror = echoue;
      document.head.append(script);
    });
    return chargement;
  }

  // Augmente à chaque changement de vue : un chargement terminé trop tard ne trace rien
  let vueCourante = 0;

  // Objet tracé : une barre par entité (un bâtiment, une zone, ou chaque bâtiment du projet)
  // logement : zone de logement, ou bâtiment dont toutes les zones le sont (classement de l'enveloppe)
  function entite(cle, noeud, lignes) {
    return {
      cle, nom: noeud.nom, indicateurs: noeud.indicateurs, impacts_lots: noeud.impacts_lots,
      lignes: lignes.filter((l) => l.contributeur === "composant"),
      enveloppe: noeud.enveloppe || null,
      // Groupes DH, avec le nom de leur zone si le bâtiment en a plusieurs
      groupes_dh: noeud.indicateurs.groupes_dh.map((g) => ({
        ...g, nom_zone: noeud.type === "batiment" && noeud.zones.length > 1 ? noeud.zones.find((z) => z.index === g.zone)?.nom ?? null : null,
      })),
      logement: noeud.type === "zone" ? noeud.logement : noeud.zones.length > 0 && noeud.zones.every((z) => z.logement),
    };
  }
  const entiteBatiment = (b) => entite("b" + b.index, b, Composants.regrouper(b.zones.flatMap((z) => z.lignes)));

  function entitesDuNoeud(noeud) {
    switch (noeud.type) {
      case "projet": return Etat.modele.batiments.map(entiteBatiment);
      case "batiment": return [entiteBatiment(noeud)];
      case "zone": return [entite("z" + noeud.index, noeud, noeud.lignes)];
    }
    return [];
  }

  // Libère la mémoire des graphiques affichés avant de changer de vue
  function libererGraphiques() {
    vueCourante += 1;
    if (typeof Plotly === "undefined") return;
    for (const g of el.detail.querySelectorAll(".graphique.avec-trace")) Plotly.purge(g);
  }

  // Tableau des données d'un graphique, replié sous celui-ci (lecture sans la couleur)
  function tableauDonnees(tableau) {
    const details = creer("details", "donnees-graphique");
    details.open = Boolean(tableau.ouvert);
    details.append(creer("summary", null, "Voir les données"));
    const { enveloppe, tbody } = creerTableau("tableau", tableau.colonnes.map((c, i) => (i ? [c, "nombre"] : c)));
    for (const ligne of tableau.lignes) {
      const tr = creer("tr");
      ligne.forEach((v, i) => tr.append(creer(i ? "td" : "th", i ? "nombre" : null, v)));
      tbody.append(tr);
    }
    details.append(enveloppe);
    return details;
  }

  // Légende du graphique des contributeurs : composants et chantier encadrés avec leur seuil
  function legendeContributeurs(legende) {
    const entree = (poste) => {
      const e = creer("span", "entree-legende");
      const pastille = creer("span", "pastille-legende");
      pastille.style.background = poste.couleur;
      e.append(pastille, creer("span", null, poste.legende));
      return e;
    };
    const bloc = creer("div", "legende-contributeurs");
    bloc.append(...legende.hors_cadre.map(entree));
    const cadre = creer("div", "legende-cadre");
    cadre.append(creer("span", "titre-cadre", legende.cadre.titre), ...legende.cadre.postes.map(entree));
    if (legende.cadre.seuil) {
      const seuil = creer("span", "entree-legende");
      const trait = creer("span", "trait-legende");
      trait.style.background = legende.cadre.seuil.couleur;
      seuil.append(trait, creer("span", null, legende.cadre.seuil.libelle));
      cadre.append(seuil);
    }
    bloc.append(cadre);
    return bloc;
  }

  // Cartes des macro-lots sous le graphique de la nature des fiches
  function cartesMacroLots(cartes) {
    const bloc = creer("div");
    bloc.append(creer("h4", "sous-titre-infos", "Part des FDES / PEP face aux DED et au forfaitaire, par macro-lot (en nombre de fiches)"));
    const grille = creer("div", "cartes-macro");
    for (const c of cartes) {
      const carte = creer("div", "carte-macro");
      carte.style.borderTopColor = c.couleur;
      const nom = creer("p", "macro-nom", c.nom);
      const part = creer("p", "macro-part", c.part_specifique);
      nom.style.color = c.couleur;
      part.style.color = c.couleur;
      carte.append(nom, creer("p", "macro-detail", c.lots), part, creer("p", "macro-detail", "FDES / PEP"),
        creer("p", "macro-versus", c.part_defaut), creer("p", "macro-detail", "DED + forfaitaire"),
        creer("p", "macro-detail", c.detail), creer("p", "macro-detail", c.effectif));
      grille.append(carte);
    }
    bloc.append(grille);
    return bloc;
  }

  // Champ numérique réglant un graphique (top N, Ic énergie saisi)
  function champParametre(p, redessiner) {
    const label = creer("label", "parametre-graphique");
    label.append(creer("span", null, p.libelle));
    const champ = creer("input");
    champ.type = "number";
    champ.step = p.pas ?? "any";
    if (p.min !== undefined) champ.min = p.min;
    if (p.max !== undefined) champ.max = p.max;
    champ.value = p.valeur ?? "";
    // Redessine seulement si la valeur a changé : le champ renvoie « change » en perdant le focus,
    // et redessiner sous un clic ferait disparaître le bouton visé (export, par exemple)
    let derniere = champ.value;
    champ.addEventListener("change", () => {
      if (champ.value === derniere) return;
      derniere = champ.value;
      p.appliquer(champ.value === "" ? null : Number(champ.value));
      redessiner();
    });
    label.append(champ);
    return label;
  }

  // Barre d'export sous un graphique : image PNG (si tracé) et données CSV (si tableau).
  // Créée une fois par carte et seulement mise à jour au redessin : un champ qui perd le focus
  // redessine la carte, et des boutons recréés à ce moment-là perdraient le clic.
  function barreExport(def, zone, exportation) {
    const barre = creer("div", "export-graphique");
    let spec = null;
    const bouton = (texte, action) => {
      const b = creer("button", "bouton-export", texte);
      b.type = "button";
      b.addEventListener("click", async () => {
        b.disabled = true;
        barre.querySelector(".erreur-export")?.remove();
        try {
          await action(spec);
        } catch (e) {
          console.error(e); // détail pour le débogage
          barre.append(creer("span", "note erreur-export", "Le fichier n'a pas pu être créé."));
        } finally {
          b.disabled = false;
        }
      });
      return b;
    };
    const png = bouton("Télécharger l'image (PNG)", (s) => ExportGraphiques.exporterImage(def, s, exportation, zone));
    const csv = bouton("Télécharger les données (CSV)", (s) => ExportGraphiques.exporterCSV(def, s, exportation));
    barre.append(png, csv);
    const mettreAJour = (nouvelle) => {
      spec = nouvelle;
      png.hidden = !spec.traces;
      csv.hidden = !spec.tableau;
      barre.hidden = png.hidden && csv.hidden;
      barre.querySelector(".erreur-export")?.remove();
    };
    return { barre, mettreAJour };
  }

  // Carte d'un graphique ; le contenu est reconstruit quand un réglage change.
  // exportation : nom de la vue et du fichier, repris dans les fichiers exportés
  function carteGraphique(def, exportation) {
    const carte = creer("article", "carte carte-graphique");
    carte.dataset.graphique = def.id;
    const logo = creer("img", "logo-hub");
    logo.src = REGLAGES_GRAPHIQUES.logo_hub;
    logo.alt = "HUB Bas Carbone";
    carte.append(logo, creer("h3", null, def.titre));
    if (def.sous_titre) carte.append(creer("p", "note", def.sous_titre));
    const parametres = creer("div", "parametres-graphique");
    const legende = creer("div");
    const zone = creer("div", "graphique");
    const suite = creer("div");
    const exporter = barreExport(def, zone, exportation);
    carte.append(parametres, legende, zone, suite, exporter.barre);

    const dessiner = () => {
      const spec = def.construire(zone.clientWidth || el.detail.clientWidth);
      suite.replaceChildren();
      exporter.mettreAJour(spec);
      if (spec.message) {
        suite.append(creer("p", "note", spec.message));
        return;
      }
      if (spec.traces) {
        zone.classList.add("avec-trace");
        // Lecteurs d'écran : le graphique est une image nommée, ses SVG ne sont pas lus
        // (axes et étiquettes en vrac) ; les chiffres sont dans le tableau « Voir les données »
        Plotly.react(zone, spec.traces, spec.layout, TracesGraphiques.CONFIG).then(() => {
          for (const svg of zone.querySelectorAll("svg")) svg.setAttribute("aria-hidden", "true");
        });
        zone.setAttribute("role", "img");
        zone.setAttribute("aria-label", `Graphique : ${def.titre}.` +
          (spec.tableau ? " Chiffres dans le tableau « Voir les données » sous le graphique." : ""));
      }
      legende.replaceChildren(...(spec.legende ? [legendeContributeurs(spec.legende)] : []));
      if (spec.cartes) suite.append(cartesMacroLots(spec.cartes));
      for (const n of spec.notes || []) suite.append(creer("p", "note", n));
      if (spec.tableau) suite.append(tableauDonnees(spec.tableau));
    };
    parametres.replaceChildren(...(def.parametres || []).map((p) => champParametre(p, dessiner)));
    return { carte, dessiner };
  }

  // Bouton discret sous les graphiques ; au retour, le focus revient dessus
  function boutonEligibilite(noeud) {
    const b = creer("button", "bouton-export bouton-eligibilite", "Éligibilité à la base du HUB");
    b.type = "button";
    b.addEventListener("click", () => {
      libererGraphiques();
      OngletEligibilite.afficher(async () => {
        await afficherGraphiques(noeud);
        el.detail.querySelector(".bouton-eligibilite")?.focus();
      });
      el.detail.querySelector("h3").focus();
    });
    return b;
  }

  async function afficherGraphiques(noeud) {
    if (noeud.type === "parcelle") {
      el.detail.replaceChildren(creer("p", "note note-encadree", "Pas de graphique pour la parcelle : sélectionnez un bâtiment ou le projet."));
      return;
    }
    if (typeof Plotly === "undefined") {
      const vue = vueCourante;
      el.detail.replaceChildren(creer("p", "note", "Chargement des graphiques…"));
      try {
        await chargerPlotly();
      } catch (e) {
        chargement = null; // nouvel essai à la prochaine ouverture
        if (vue === vueCourante) {
          el.detail.replaceChildren(creer("p", "note note-encadree", `La bibliothèque de graphiques n'a pas pu être chargée (${REGLAGES_GRAPHIQUES.script_plotly}).`));
        }
        return;
      }
      if (vue !== vueCourante) return;
    }
    const contexte = { etat: etatGraphiques, type: noeud.type, dh_absent: Etat.modele.dh_absent };
    const exportation = {
      fichier: Etat.modele.fichier,
      vue: noeud.type === "projet" ? `Projet ${Etat.modele.projet.nom}` : noeud.nom,
    };
    const cartes = TracesGraphiques.liste(entitesDuNoeud(noeud), contexte).map((def) => carteGraphique(def, exportation));
    el.detail.replaceChildren(...cartes.map((c) => c.carte), boutonEligibilite(noeud));
    // Tracé une fois les cartes dans la page : Plotly a besoin de leur largeur
    for (const c of cartes) c.dessiner();
  }

  return {
    afficher: afficherGraphiques,
    liberer: libererGraphiques,
    reinitialiser: () => { etatGraphiques = etatGraphiquesParDefaut(); },
  };
})();
