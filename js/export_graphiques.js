/* =====================================================================
   lecteur_RSEE — export des graphiques du HUB
   Image PNG : titre, sous-titre, logo du HUB, légende, graphique Plotly et
   cartes des macro-lots, dessinés sur un canevas comme à l'écran.
   Données CSV : chiffres du tableau « Voir les données » (et annexes),
   au format Excel français (point-virgule, virgule décimale, UTF-8 avec BOM).
   Tout reste dans le navigateur : le fichier est créé puis téléchargé.
   ===================================================================== */

"use strict";

const ExportGraphiques = (() => {
  const R = REGLAGES_GRAPHIQUES;
  const X = R.export;

  /* ---------- Outils ---------- */

  // Nom de fichier sans accents ni caractères interdits : « 2022_1_contributeurs_Batiment-A.png »
  function nomFichier(morceaux, extension) {
    const propre = (s) => String(s ?? "").normalize("NFD").replace(/[̀-ͯ]/g, "")
      .replace(/\.xml$/i, "").replace(/[^\w-]+/g, "-").replace(/^-+|-+$/g, "");
    return morceaux.map(propre).filter(Boolean).join("_").slice(0, 120) + "." + extension;
  }

  // Téléchargement d'un fichier créé dans la page
  function telecharger(blob, nom) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = nom;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  /* ---------- Données CSV ---------- */

  // Cellule CSV. Nombre affiché (« 1 234,5 », « −12 % ») : séparateurs de milliers retirés
  // pour qu'Excel le lise comme un nombre ; « – » (valeur absente) : cellule vide.
  function celluleCSV(valeur) {
    let t = String(valeur ?? "");
    const compact = t.replace(/[\s  ]/g, "").replace(/−/g, "-").replace(/^\+/, "");
    if (/^-?\d+(,\d+)?%?$/.test(compact)) t = compact;
    else if (t === "–") t = "";
    return /[";\r\n]/.test(t) || t.includes(X.separateur_csv) ? `"${t.replace(/"/g, '""')}"` : t;
  }

  // Contenu du CSV : en-tête (graphique, unité, vue, fichier), tableau, annexes, notes
  function texteCSV(def, spec, contexte) {
    const lignes = [["Graphique", def.titre]];
    if (def.sous_titre) lignes.push(["Sous-titre", def.sous_titre]);
    lignes.push(["Vue", contexte.vue], ["Fichier", contexte.fichier], []);
    lignes.push(spec.tableau.colonnes, ...spec.tableau.lignes);
    for (const annexe of spec.annexes || []) lignes.push([], [annexe.titre], annexe.colonnes, ...annexe.lignes);
    if (spec.notes?.length) lignes.push([], ...spec.notes.map((n) => ["Note", n]));
    return "﻿" + lignes.map((l) => l.map(celluleCSV).join(X.separateur_csv)).join("\r\n") + "\r\n";
  }

  function exporterCSV(def, spec, contexte) {
    const blob = new Blob([texteCSV(def, spec, contexte)], { type: "text/csv;charset=utf-8" });
    telecharger(blob, nomFichier([contexte.fichier, def.id, contexte.vue], "csv"));
  }

  /* ---------- Image PNG ---------- */

  function chargerImage(src) {
    return new Promise((reussi, echoue) => {
      const img = new Image();
      img.onload = () => reussi(img);
      img.onerror = echoue;
      img.src = src;
    });
  }

  const police = (taille, gras) => `${gras ? "700 " : ""}${taille}px ${R.police}`;

  // Découpe un texte en lignes tenant dans la largeur donnée
  function couperTexte(ctx, texte, largeur) {
    const lignes = [];
    let ligne = "";
    for (const mot of texte.split(" ")) {
      const essai = ligne ? ligne + " " + mot : mot;
      if (ligne && ctx.measureText(essai).width > largeur) {
        lignes.push(ligne);
        ligne = mot;
      } else ligne = essai;
    }
    if (ligne) lignes.push(ligne);
    return lignes;
  }

  // Légende du graphique des contributeurs (HTML à l'écran) : entrées hors cadre,
  // puis cadre « Ic construction » (titre, postes, trait du seuil), alignés à droite.
  // Les entrées du cadre passent à la ligne si elles ne tiennent pas dans largeurMax.
  function mesurerLegende(ctx, legende, largeurMax) {
    ctx.font = police(X.legende);
    const largeurEntree = (texte) => 14 + 6 + ctx.measureText(texte).width;
    const hors = legende.hors_cadre.map((p) => ({ ...p, largeur: largeurEntree(p.legende) }));
    const dansCadre = legende.cadre.postes.map((p) => ({ ...p, largeur: largeurEntree(p.legende) }));
    if (legende.cadre.seuil) dansCadre.push({ ...legende.cadre.seuil, legende: legende.cadre.seuil.libelle, trait: true, largeur: 22 + 6 + ctx.measureText(legende.cadre.seuil.libelle).width });
    // Rangées du cadre : x relatif au bord intérieur, numéro de rangée
    let x = 0;
    let rang = 0;
    let largeurRangs = 0;
    for (const e of dansCadre) {
      if (x > 0 && x + e.largeur > largeurMax - 24) { x = 0; rang += 1; }
      Object.assign(e, { x, rang });
      x += e.largeur + 16;
      largeurRangs = Math.max(largeurRangs, x - 16);
    }
    ctx.font = police(X.legende, true);
    const largeurCadre = Math.min(largeurMax, Math.max(ctx.measureText(legende.cadre.titre).width, largeurRangs) + 24);
    const largeurHors = hors.reduce((s, e) => s + e.largeur + 18, 0);
    return { hors, dansCadre, largeurCadre, largeurHors, hauteur: 6 + 18 + 4 + (rang + 1) * 22 + 2 };
  }

  function dessinerEntree(ctx, e, x, yMilieu) {
    ctx.fillStyle = e.couleur;
    if (e.trait) ctx.fillRect(x, yMilieu - 1.5, 22, 3);
    else ctx.fillRect(x, yMilieu - 7, 14, 14);
    ctx.fillStyle = R.couleur_texte;
    ctx.font = police(X.legende);
    ctx.textBaseline = "middle";
    ctx.fillText(e.legende, x + (e.trait ? 22 : 14) + 6, yMilieu);
  }

  // Dessine la légende ; renvoie sa hauteur. Trop large : le cadre passe sous les entrées hors cadre.
  function dessinerLegende(ctx, legende, gauche, largeur, y) {
    const m = mesurerLegende(ctx, legende, largeur);
    const surDeuxLignes = m.largeurHors + m.largeurCadre > largeur;
    const droite = gauche + largeur;
    // Cadre
    const xCadre = droite - m.largeurCadre;
    const yCadre = surDeuxLignes ? y + 24 : y;
    ctx.strokeStyle = R.couleur_texte;
    ctx.lineWidth = 1.5;
    ctx.strokeRect(xCadre, yCadre, m.largeurCadre, m.hauteur);
    ctx.fillStyle = R.couleur_texte;
    ctx.font = police(X.legende, true);
    ctx.textBaseline = "middle";
    ctx.fillText(legende.cadre.titre, xCadre + 12, yCadre + 6 + 9, m.largeurCadre - 24);
    for (const e of m.dansCadre) dessinerEntree(ctx, e, xCadre + 12 + e.x, yCadre + 6 + 18 + 4 + 11 + e.rang * 22);
    // Entrées hors cadre, à gauche du cadre (ou sur la ligne du dessus)
    let x = (surDeuxLignes ? droite : xCadre) - m.largeurHors;
    const yHors = surDeuxLignes ? y + 9 : yCadre + m.hauteur / 2;
    for (const e of m.hors) {
      dessinerEntree(ctx, e, x, yHors);
      x += e.largeur + 18;
    }
    return (surDeuxLignes ? 24 : 0) + m.hauteur;
  }

  // Cartes des macro-lots (sous le graphique de la nature des fiches) ; renvoie leur hauteur
  const LIGNES_CARTE = [
    // [champ, taille, gras, couleur du macro-lot, hauteur de ligne]
    ["nom", 17, true, true, 24], ["lots", 13, false, false, 18], ["part_specifique", 46, true, true, 56],
    ["$FDES / PEP", 13, false, false, 18], ["part_defaut", 22, false, false, 32],
    ["$DED + forfaitaire", 13, false, false, 18], ["detail", 13, false, false, 18], ["effectif", 13, false, false, 18],
  ];
  const HAUTEUR_CARTE = 14 * 2 + 5 + LIGNES_CARTE.reduce((s, l) => s + l[4], 0);

  function dessinerCartes(ctx, cartes, gauche, largeur, y) {
    ctx.font = police(X.sous_titre, true);
    ctx.fillStyle = R.couleur_texte;
    ctx.textBaseline = "top";
    const titre = "Part des FDES / PEP face aux DED et au forfaitaire, par macro-lot (en nombre de fiches)";
    const lignesTitre = couperTexte(ctx, titre, largeur);
    lignesTitre.forEach((l, i) => ctx.fillText(l, gauche, y + i * 20));
    let haut = y + lignesTitre.length * 20 + 10;
    const colonnes = largeur >= 520 ? cartes.length : 1;
    const ecart = 14;
    const largeurCarte = (largeur - ecart * (colonnes - 1)) / colonnes;
    cartes.forEach((c, i) => {
      const x = gauche + (i % colonnes) * (largeurCarte + ecart);
      const yCarte = haut + Math.floor(i / colonnes) * (HAUTEUR_CARTE + ecart);
      ctx.strokeStyle = X.contour_cartes;
      ctx.lineWidth = 1;
      ctx.strokeRect(x + 0.5, yCarte + 0.5, largeurCarte - 1, HAUTEUR_CARTE - 1);
      ctx.fillStyle = c.couleur;
      ctx.fillRect(x, yCarte, largeurCarte, 5);
      let yTexte = yCarte + 5 + 14;
      ctx.textAlign = "center";
      for (const [champ, taille, gras, couleur, hauteur] of LIGNES_CARTE) {
        ctx.font = police(taille, gras);
        ctx.fillStyle = couleur ? c.couleur : X.couleur_doux;
        ctx.fillText(champ.startsWith("$") ? champ.slice(1) : c[champ], x + largeurCarte / 2, yTexte, largeurCarte - 12);
        yTexte += hauteur;
      }
      ctx.textAlign = "left";
    });
    const rangs = Math.ceil(cartes.length / colonnes);
    haut += rangs * HAUTEUR_CARTE + (rangs - 1) * ecart;
    return haut - y;
  }

  // Compose l'image complète ; logo absent si null
  function composer(def, spec, contexte, graphique, logo) {
    const largeur = graphique.width / X.echelle;
    const hauteurGraphique = graphique.height / X.echelle;
    const m = X.marge;
    const largeurLogo = logo ? (logo.naturalWidth / logo.naturalHeight) * X.hauteur_logo : 0;
    const largeurTexte = largeur - (logo ? largeurLogo + 16 : 0);

    // Mesures sur un canevas de travail, puis dessin à la bonne hauteur
    const mesure = document.createElement("canvas").getContext("2d");
    mesure.font = police(X.titre, true);
    const lignesTitre = couperTexte(mesure, def.titre, largeurTexte);
    mesure.font = police(X.sous_titre);
    const lignesSousTitre = def.sous_titre ? couperTexte(mesure, def.sous_titre, largeurTexte) : [];
    const hauteurTextes = lignesTitre.length * (X.titre + 6) + lignesSousTitre.length * (X.sous_titre + 6);
    const hauteurEntete = Math.max(hauteurTextes, logo ? X.hauteur_logo : 0) + 8;
    let hauteurLegende = 0;
    if (spec.legende) {
      const l = mesurerLegende(mesure, spec.legende, largeur);
      hauteurLegende = (l.largeurHors + l.largeurCadre > largeur ? 24 : 0) + l.hauteur + 8;
    }
    let hauteurCartes = 0;
    if (spec.cartes) {
      mesure.font = police(X.sous_titre, true);
      const lignes = couperTexte(mesure, "Part des FDES / PEP face aux DED et au forfaitaire, par macro-lot (en nombre de fiches)", largeur).length;
      const rangs = largeur >= 520 ? 1 : spec.cartes.length;
      hauteurCartes = 16 + lignes * 20 + 10 + rangs * HAUTEUR_CARTE + (rangs - 1) * 14;
    }
    const hauteurPied = X.pied + 14;
    const hauteur = m + hauteurEntete + hauteurLegende + hauteurGraphique + hauteurCartes + hauteurPied + m;

    const canevas = document.createElement("canvas");
    canevas.width = Math.round((largeur + 2 * m) * X.echelle);
    canevas.height = Math.round(hauteur * X.echelle);
    const ctx = canevas.getContext("2d");
    ctx.scale(X.echelle, X.echelle);
    ctx.fillStyle = "#FFFFFF";
    ctx.fillRect(0, 0, largeur + 2 * m, hauteur);

    // Titre et sous-titre, logo à droite
    let y = m;
    ctx.textBaseline = "top";
    ctx.fillStyle = X.couleur_titre;
    ctx.font = police(X.titre, true);
    for (const l of lignesTitre) { ctx.fillText(l, m, y); y += X.titre + 6; }
    ctx.fillStyle = X.couleur_doux;
    ctx.font = police(X.sous_titre);
    for (const l of lignesSousTitre) { ctx.fillText(l, m, y); y += X.sous_titre + 6; }
    if (logo) ctx.drawImage(logo, m + largeur - largeurLogo, m, largeurLogo, X.hauteur_logo);
    y = m + hauteurEntete;

    if (spec.legende) y += dessinerLegende(ctx, spec.legende, m, largeur, y) + 8;
    ctx.drawImage(graphique, m, y, largeur, hauteurGraphique);
    y += hauteurGraphique;
    if (spec.cartes) y += 16 + dessinerCartes(ctx, spec.cartes, m, largeur, y + 16);

    // Pied : vue et source
    ctx.fillStyle = X.couleur_doux;
    ctx.font = police(X.pied);
    ctx.textBaseline = "bottom";
    ctx.fillText(`${contexte.vue} · ${contexte.fichier} · lecteur RSEE ${REGLAGES.version}`, m, hauteur - m, largeur);
    return canevas;
  }

  const enBlob = (canevas) => new Promise((reussi, echoue) => {
    try {
      canevas.toBlob((b) => (b ? reussi(b) : echoue(new Error("image vide"))), "image/png");
    } catch (e) {
      echoue(e); // canevas « souillé » : logo lu depuis un fichier local (page ouverte en file://)
    }
  });

  async function exporterImage(def, spec, contexte, zone) {
    const url = await Plotly.toImage(zone, {
      format: "png", width: zone.clientWidth, height: zone.clientHeight, scale: X.echelle,
    });
    const graphique = await chargerImage(url);
    const logo = await chargerImage(R.logo_hub).catch(() => null);
    let blob;
    try {
      blob = await enBlob(composer(def, spec, contexte, graphique, logo));
    } catch (e) {
      // Page ouverte depuis le disque : le navigateur interdit de lire une image locale dans le canevas
      blob = await enBlob(composer(def, spec, contexte, graphique, null));
    }
    telecharger(blob, nomFichier([contexte.fichier, def.id, contexte.vue], "png"));
  }

  return { exporterImage, exporterCSV, texteCSV, nomFichier };
})();
