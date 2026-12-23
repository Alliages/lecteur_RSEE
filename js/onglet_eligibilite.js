/* =====================================================================
   lecteur_RSEE — page « Éligibilité à la base du HUB »
   Ouverte par le bouton en bas de l'onglet Graphiques du HUB, ou par
   l'adresse index.html?eligibilite ; porte sur tout le fichier. Règles dans js/eligibilite.js.
   ===================================================================== */

"use strict";

const OngletEligibilite = (() => {
  const { el, creer, creerTableau, logoNiveau, valeurCodee } = Commun;

  // [classe du logo, icône, libellé]
  const NIVEAUX = {
    ok: ["conforme", "coche", "OK"],
    avertissement: ["alerte", "alerte", "Avertissement"],
    bloquant: ["depasse", "croix", "Bloquant"],
    non_controle: ["absent", "tiret", "Non contrôlé"],
  };
  const VERDICTS = { ok: "Retenu", avertissement: "Retenu, à vérifier", bloquant: "Exclu de la base" };

  function ligneFiltre({ libelle, niveau, detail }) {
    const [classe, icone, texteNiveau] = NIVEAUX[niveau];
    const li = creer("li", "critere");
    li.dataset.niveau = niveau;
    const texte = creer("div");
    texte.append(creer("p", "critere-titre", `${libelle} : ${texteNiveau}`), creer("p", "critere-detail", detail));
    li.append(logoNiveau(classe, { icone }), texte);
    return li;
  }

  function carteFiltres(titre, filtres, verdict) {
    const carte = creer("article", "carte carte-filtres");
    const liste = creer("ul", "liste-criteres");
    liste.append(...filtres.map(ligneFiltre));
    carte.append(creer("h3", null, titre));
    if (verdict) carte.append(creer("p", "verdict-eligibilite", verdict));
    carte.append(liste);
    return carte;
  }

  function carteDoublons() {
    const carte = carteFiltres("Doublons", [{
      libelle: "Projet absent de la base", niveau: "non_controle",
      detail: "Le lecteur n'ouvre qu'un fichier et ne connaît pas la base : les champs à comparer sont affichés ci-dessous.",
    }]);
    const { enveloppe, tbody } = creerTableau("tableau tableau-doublons", ["Champ", "Valeur"]);
    for (const { champ, valeurs, code, ajoute } of Eligibilite.champsDoublons(Etat.modele)) {
      const tr = creer("tr");
      const td = creer("td");
      for (const { nom, valeur } of valeurs.length ? valeurs : [{ nom: null, valeur: null }]) {
        const p = creer("p", null, nom ? nom + " : " : null);
        const vide = valeur === null || valeur === undefined || valeur === "";
        p.append(vide ? creer("span", "absent", "non renseigné") : code ? valeurCodee(code, valeur) : String(valeur));
        td.append(p);
      }
      tr.append(creer("th", null, champ + (ajoute ? " *" : "")), td);
      tbody.append(tr);
    }
    carte.append(enveloppe, creer("p", "note", "* Ajouté aux 17 champs du Power BI, pour distinguer deux variantes étudiées le même jour."));
    return carte;
  }

  const FICHIER_REFUSE = "Fichier non chargé";

  function afficherRefus(nomFichier, raison) {
    el.detail.replaceChildren(carteFiltres("Fichier", Eligibilite.filtresRefus(nomFichier, raison), FICHIER_REFUSE));
  }

  // voirGraphiques : action du bouton qui mène aux graphiques
  function afficher(voirGraphiques) {
    const { filtresFichier, filtresBatiment, bilan } = Eligibilite;
    const entete = creer("article", "carte carte-filtres");
    const titre = creer("h3", null, "Éligibilité à la base du HUB");
    titre.tabIndex = -1; // reçoit le focus à l'ouverture de la page
    const retour = creer("button", "bouton-export", "Voir les graphiques");
    retour.type = "button";
    retour.addEventListener("click", voirGraphiques);
    entete.append(titre, creer("p", "note", "Filtres appliqués au fichier entier, bâtiment par bâtiment. Un bâtiment exclu n'exclut pas les autres."), retour);

    const fichier = filtresFichier(Etat.modele);
    const refuse = bilan(fichier) === "bloquant";
    const cartes = [carteFiltres("Fichier", fichier, refuse ? FICHIER_REFUSE : null)];
    // Un fichier non chargé n'atteint pas les filtres par bâtiment
    if (!refuse) {
      for (const b of Etat.modele.batiments) {
        const filtres = filtresBatiment(b);
        cartes.push(carteFiltres(b.nom, filtres, VERDICTS[bilan(filtres)]));
      }
    }
    el.detail.replaceChildren(entete, ...cartes, carteDoublons());
  }

  return { afficher, afficherRefus };
})();
