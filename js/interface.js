/* =====================================================================
   lecteur_RSEE — interface
   Import du fichier (sélection, glisser-déposer), arborescence projet /
   bâtiments / zones / parcelles et navigation entre les onglets, dont
   chacun a son fichier js/onglet_*.js.
   ===================================================================== */

"use strict";

(() => {
  const {
    ICONES, el, formatNombre, formatTaille, pluriel, creer, pastilleIcone, pastilles, decrire,
  } = Commun;

  // Sélection courante : onglet actif, nœud et parent affichés
  // Adresse « index.html?eligibilite » : tout fichier ouvert mène à la page d'éligibilité à la base du HUB,
  // jusqu'à ce qu'un onglet soit choisi
  let accesEligibilite = new URLSearchParams(location.search).has("eligibilite");
  let ongletActif = "synthese";
  let noeudCourant = null;
  let parentCourant = null;

  // Texte d'information affiché tant qu'aucun fichier n'est lu
  const INFO_INITIALE = el.infoFichier.textContent.trim();
  const TITRE_ARBRE = el.titreArbre.textContent.trim();

  /* ---------- Arborescence ---------- */

  // Nombre de groupes d'une zone : icône des groupes et nombre, en toutes lettres au survol et pour les lecteurs d'écran
  function badgeGroupes(n) {
    const badge = creer("span", "badge badge-groupes");
    badge.innerHTML = ICONES.groupe; // SVG constant, jamais issu du fichier
    badge.append(document.createTextNode(n), creer("span", "visuellement-cache", n > 1 ? " groupes" : " groupe"));
    badge.title = pluriel(n, "groupe");
    return badge;
  }

  // Carte cliquable représentant un nœud
  function carteNoeud(noeud, parent, petit) {
    const d = decrire(noeud, parent);
    const bouton = creer("button", "noeud" + (petit ? " petit" : ""));
    bouton.type = "button";
    bouton.dataset.type = noeud.type; // repère du type de nœud (projet, batiment, zone, parcelle)
    bouton.append(pastilleIcone(noeud.type));
    const corps = creer("span");
    const badges = pastilles(d.badges);
    if (noeud.type === "zone" && noeud.groupes.length) badges.append(badgeGroupes(noeud.groupes.length));
    corps.append(creer("span", "titre", d.titre), creer("span", "sous-titre", d.sous_titre), badges);
    bouton.append(corps);
    bouton.addEventListener("click", () => selectionner(noeud, parent, bouton));
    return bouton;
  }

  function construireArbre() {
    el.arbre.replaceChildren();
    const racine = { type: "projet" };

    const liProjet = creer("li");
    const boutonProjet = carteNoeud(racine, null, false);
    liProjet.append(boutonProjet);
    el.arbre.append(liProjet);

    for (const b of Etat.modele.batiments) {
      const li = creer("li", "groupe-batiment"); // cadre autour du bâtiment et de ses zones
      li.append(carteNoeud(b, null, false));
      if (b.zones.length) {
        const ul = creer("ul");
        for (const z of b.zones) {
          const liZone = creer("li");
          liZone.append(carteNoeud(z, b, true));
          ul.append(liZone);
        }
        li.append(ul);
      }
      el.arbre.append(li);
    }
    for (const p of Etat.modele.parcelles) {
      const li = creer("li");
      li.append(carteNoeud(p, null, false));
      el.arbre.append(li);
    }
    selectionner(racine, null, boutonProjet);
  }

  function selectionner(noeud, parent, bouton) {
    for (const b of el.arbre.querySelectorAll(".noeud")) b.removeAttribute("aria-current");
    bouton.setAttribute("aria-current", "true");
    noeudCourant = noeud;
    parentCourant = parent;
    afficherVue();
  }

  /* ---------- Onglets ---------- */

  // Affiche le panneau de droite selon l'onglet actif et le nœud sélectionné
  function afficherVue() {
    el.titreDetail.textContent = REGLAGES.titres_onglets[ongletActif];
    OngletGraphiques.liberer();
    if (!Etat.modele || !noeudCourant) return afficherVide();
    // Composants, Graphiques : colonne d'arborescence plus étroite pour laisser la place au contenu
    el.detail.closest(".colonnes").classList.toggle("vue-large", ongletActif !== "synthese" && ongletActif !== "informations");
    const vues = {
      synthese: OngletSynthese.afficher,
      informations: OngletInformations.afficher,
      indicateurs: OngletIndicateurs.afficher,
      composants: OngletComposants.afficher,
      graphiques: OngletGraphiques.afficher,
      eligibilite: () => OngletEligibilite.afficher(() => changerOnglet("graphiques")), // sans bouton dans l'en-tête
    };
    vues[ongletActif](noeudCourant, parentCourant);
  }

  function activerOnglet(nom) {
    ongletActif = nom;
    for (const o of el.onglets) {
      if (o.dataset.onglet === nom) o.setAttribute("aria-current", "page");
      else o.removeAttribute("aria-current");
    }
  }

  function changerOnglet(nom) {
    const quitteAcces = accesEligibilite;
    if (quitteAcces) reglerAccesEligibilite(false);
    activerOnglet(nom);
    afficherVue();
    annoncer(`Onglet ${REGLAGES.titres_onglets[nom]} affiché.`);
    if (quitteAcces) {
      const adresse = new URL(location.href);
      adresse.searchParams.delete("eligibilite");
      history.replaceState(null, "", adresse);
    }
  }

  // Zone d'import : tout fichier pour l'éligibilité (un PDF se choisit aussi, pour être refusé avec la raison), sinon .xml
  const IMPORT_NORMAL = { accept: el.selecteur.accept, bouton: el.boutonOuvrir.textContent, depot: el.texteDepot.textContent };
  const IMPORT_ELIGIBILITE = { accept: "", bouton: "Choisir un fichier", depot: "Glissez ici le fichier à contrôler (.xml, .pdf…)" };
  function reglerAccesEligibilite(actif) {
    accesEligibilite = actif;
    const textes = actif ? IMPORT_ELIGIBILITE : IMPORT_NORMAL;
    el.selecteur.accept = textes.accept;
    el.boutonOuvrir.textContent = textes.bouton;
    if (!el.texteDepot.querySelector(".nom-fichier")) el.texteDepot.textContent = textes.depot; // garde le nom du fichier ouvert
  }

  // Message lu par les lecteurs d'écran (zone #annonce, invisible à l'écran).
  // Vidée puis remplie au tour suivant : un même texte est annoncé de nouveau.
  function annoncer(texte) {
    el.annonce.textContent = "";
    requestAnimationFrame(() => { el.annonce.textContent = texte; });
  }

  // État initial : aucun fichier ouvert (l'arborescence est vidée)
  function afficherVide() {
    el.arbre.replaceChildren();
    noeudCourant = null;
    parentCourant = null;
    const carte = creer("article", "carte vide");
    const p = creer("span", "pastille-icone fond-or");
    p.innerHTML = ICONES.fichier;
    carte.append(
      p,
      creer("h2", null, "Aucun RSEE ouvert"),
      creer("p", null, accesEligibilite
        ? "Ouvrez ou glissez un fichier pour savoir s'il peut entrer dans la base du HUB."
        : "Ouvrez ou glissez un fichier RSEE (.xml) pour afficher son arborescence.")
    );
    el.detail.replaceChildren(carte);
  }

  /* ---------- Import ---------- */

  function afficherErreur(texteErreur) {
    el.message.textContent = texteErreur;
    el.message.hidden = false;
  }

  // Numéro de la dernière ouverture : un fichier lent à lire, ouvert avant un autre,
  // ne remplace pas celui-ci en arrivant après lui
  let derniereOuverture = 0;

  async function ouvrir(fichier) {
    if (!fichier) return;
    const ouverture = ++derniereOuverture;
    const M = REGLAGES.messages;
    el.message.hidden = true;
    if (accesEligibilite) activerOnglet("eligibilite");
    el.texteDepot.replaceChildren(creer("span", "nom-fichier", fichier.name));

    const debut = performance.now();
    let octets;
    try {
      octets = await fichier.arrayBuffer();
    } catch (e) {
      if (ouverture !== derniereOuverture) return;
      return echec(M.lecture);
    }
    if (ouverture !== derniereOuverture) return;
    if (LectureRSEE.estZip(octets)) return echec(M.zip);
    const extensionOk = REGLAGES.extensions_acceptees.some((x) => fichier.name.toLowerCase().endsWith(x));
    if (!extensionOk) return echec(M.extension);

    // Structure inattendue : message d'erreur plutôt que l'ancien fichier laissé à l'écran
    let resultat;
    try {
      resultat = LectureRSEE.analyser(LectureRSEE.decoder(octets), fichier.name);
    } catch (e) {
      console.error(e);
      return echec(M.lecture);
    }
    if (resultat.erreur) return echec(resultat.erreur);

    Etat.modele = resultat.modele;
    OngletComposants.reinitialiser(); // nouveaux filtres pour un nouveau fichier
    OngletGraphiques.reinitialiser();
    const duree = Math.round(performance.now() - debut);
    el.infoFichier.replaceChildren(
      document.createTextNode(`${Etat.modele.type_fichier} · ${formatTaille(fichier.size)} · lu en ${formatNombre(duree)} ms, localement.`)
    );
    el.titreArbre.textContent = `${TITRE_ARBRE} du ${Etat.modele.type_fichier}`;
    if (fichier.size > REGLAGES.taille_alerte) {
      el.infoFichier.append(document.createTextNode(" Fichier volumineux : l'affichage peut être lent."));
    }
    construireArbre();
    annoncer(`${fichier.name} ouvert. ${el.infoFichier.textContent}`);

    function echec(texteErreur) {
      OngletGraphiques.liberer();
      Etat.modele = null;
      el.infoFichier.textContent = INFO_INITIALE;
      el.titreArbre.textContent = TITRE_ARBRE;
      afficherVide();
      if (!accesEligibilite) return afficherErreur(texteErreur);
      el.titreDetail.textContent = REGLAGES.titres_onglets.eligibilite;
      OngletEligibilite.afficherRefus(fichier.name, texteErreur);
      annoncer(`${fichier.name} : ${texteErreur}`);
    }
  }

  /* ---------- Événements ---------- */

  el.version.textContent = "v" + REGLAGES.version;
  for (const o of el.onglets) o.addEventListener("click", () => changerOnglet(o.dataset.onglet));
  el.boutonOuvrir.addEventListener("click", () => el.selecteur.click());
  el.selecteur.addEventListener("change", () => {
    ouvrir(el.selecteur.files[0]);
    el.selecteur.value = ""; // permet de rouvrir le même fichier
  });

  // Glisser-déposer : accepté sur toute la page, la zone de dépôt s'éclaire
  let compteurSurvol = 0;
  document.addEventListener("dragenter", (e) => {
    e.preventDefault();
    compteurSurvol++;
    el.zoneDepot.classList.add("survol");
  });
  document.addEventListener("dragleave", () => {
    compteurSurvol = Math.max(0, compteurSurvol - 1);
    if (compteurSurvol === 0) el.zoneDepot.classList.remove("survol");
  });
  document.addEventListener("dragover", (e) => e.preventDefault());
  document.addEventListener("drop", (e) => {
    e.preventDefault();
    compteurSurvol = 0;
    el.zoneDepot.classList.remove("survol");
    if (e.dataTransfer.files.length) ouvrir(e.dataTransfer.files[0]);
  });

  if (accesEligibilite) {
    reglerAccesEligibilite(true);
    activerOnglet("eligibilite");
    el.titreDetail.textContent = REGLAGES.titres_onglets.eligibilite;
  }
  afficherVide();
})();
