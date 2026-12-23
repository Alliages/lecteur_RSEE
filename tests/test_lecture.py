"""
lecteur_RSEE — tests

Ouvre index.html dans un navigateur sans fenêtre (Playwright) et vérifie :
  1. la version de js/reglages.js et du badge du README = fichier VERSION ;
  2. js/nomenclatures.js et js/codes.js = leurs CSV dans donnees/, fonctions de calcul
     sur des cas écrits à la main, RSEE synthétiques (erreur de lecture, ouvertures rapprochées, DH par groupe) ;
  3. pour chaque RSEE du dossier : le modèle JS = la référence Python
     (indicateurs, verdicts, informations, lignes de composants et services,
     regroupement par bâtiment, impacts par lot, filtres et tri),
     puis l'affichage des 5 onglets avec captures ;
  4. la lecture d'un RSET seul (RSEE privé de son RSEnv) : zones et DH ;
  5. les messages d'erreur (fichier non XML, XML non RSEE, RSET vide, zip,
     mauvaise extension).

Les RSEE de test ne sont jamais versionnés (voir .gitignore). Sans RSEE dans le dossier,
les sections 1, 2, 4 et 6 tournent quand même (contrôles qui n'ont pas besoin de fichier réel).
Usage : python tests/test_lecture.py [dossier_rsee]   (défaut : tests/rsee)
"""

import base64
import csv
import io
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from urllib.parse import unquote

from playwright.sync_api import sync_playwright

from reference import (ecarts_sref_reference, enveloppe_reference, graphiques_reference, groupes_zones_reference, indicateurs_reference,
                       reference)

# --- Réglages des tests ---
RACINE = Path(__file__).resolve().parent.parent
DOSSIER_RSEE = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "tests" / "rsee"
DOSSIER_CAPTURES = RACINE / "tests" / "captures"
FICHIER_CSV = RACINE / "donnees" / "nomenclature_lots_sous_lots_RE2020.csv"
FICHIER_CODES = RACINE / "donnees" / "codes_RSEE.csv"
FICHIER_CLASSEMENT = RACINE / "donnees" / "classement_enveloppe.csv"
TOLERANCE = 1e-9
LARGEUR_ECRAN = 1360

erreurs = []
nb_controles = 0
nb_lots_nuls = 0  # bâtiments de test dont tous les lots valent 0


def verifier(condition, message):
    """Enregistre un échec sans interrompre la suite des tests."""
    global nb_controles
    nb_controles += 1
    if not condition:
        erreurs.append(message)
        print("  ÉCHEC :", message)


def egal(a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= TOLERANCE * max(1, abs(b))
    return a == b


def comparer(js, ref, chemin=""):
    """Compare récursivement les clés de la référence au modèle JS."""
    if isinstance(ref, dict):
        for cle, valeur in ref.items():
            verifier(isinstance(js, dict) and cle in js, f"{chemin}.{cle} absent du modèle JS")
            if isinstance(js, dict) and cle in js:
                comparer(js[cle], valeur, f"{chemin}.{cle}")
    elif isinstance(ref, list) and ref and isinstance(ref[0], dict):
        verifier(len(js) == len(ref), f"{chemin} : {len(js)} éléments au lieu de {len(ref)}")
        for i, (a, b) in enumerate(zip(js, ref)):
            comparer(a, b, f"{chemin}[{i}]")
    else:
        verifier(egal(js, ref), f"{chemin} : JS={js!r} référence={ref!r}")


def attendre(page, expression, delai_ms=20000):
    """Attend qu'une expression soit vraie. page.wait_for_function passe par eval, que la CSP de la page interdit."""
    for _ in range(delai_ms // 50):
        if page.evaluate(expression):
            return
        page.wait_for_timeout(50)
    raise TimeoutError(expression)


def ouvrir_rsee(page, fichier):
    """Ouvre un fichier et attend la nouvelle arborescence (l'ancienne reste affichée pendant la lecture)."""
    page.evaluate("document.querySelector('.noeud').dataset.ancien = '1'")
    page.set_input_files("#selecteur", str(fichier))
    attendre(page, "document.querySelector('.noeud') && !document.querySelector('.noeud[data-ancien]')")


def lire_ic_lots(page):
    """Lots affichés dans l'onglet Composants : [référence, Ic, Ic DED, UDD, StockC] en texte."""
    return page.evaluate("""() => [...document.querySelectorAll('.tableau-lots tr.ligne-lot')].map(tr => {
        const c = tr.querySelectorAll('td');
        return [tr.querySelector('.ref').textContent, c[0].textContent, c[2].textContent, c[3].textContent, c[4].textContent];
    })""")


def lire_nombre(texte_affiche):
    """Nombre affiché à la française (espaces fines, virgule)."""
    return float(re.sub(r"\s", "", texte_affiche).replace(",", "."))


def lire_nomenclature_csv():
    with open(FICHIER_CSV, encoding="utf-8-sig", newline="") as f:
        lignes = list(csv.DictReader(f, delimiter=";"))
    return {
        "lots": {l["lot_ref"]: l["lot_nom"] for l in lignes},
        "sous_lots": {l["sous_lot_id"]: l["sous_lot_nom"] for l in lignes},
    }


def lire_classement_csv():
    """donnees/classement_enveloppe.csv au format de js/classement_enveloppe.js (nombres, null pour vide)."""
    def valeur(t):
        t = t.strip()
        if t == "":
            return None
        try:
            return float(t.replace(",", "."))
        except ValueError:
            return t
    with open(FICHIER_CLASSEMENT, encoding="utf-8-sig", newline="") as f:
        lignes = list(csv.DictReader(f, delimiter=";"))
    return [{**{k: valeur(v) for k, v in l.items()}, "cle": l["cle"], "famille": l["famille"],
             "indicateur": l["indicateur"], "unite": l["unite"]} for l in lignes]


def comparer_enveloppe(js, attendu, nom):
    """Valeurs d'enveloppe du modèle JS = lecture Python indépendante."""
    for cle, v in attendu.items():
        lu = (js or {}).get("valeurs", {}).get(cle)
        ok = (lu is None and v is None) or (isinstance(v, str) and lu == v) or \
             (isinstance(v, float) and isinstance(lu, (int, float)) and abs(lu - v) <= 1e-9 * max(1, abs(v)))
        verifier(ok, f"{nom} : enveloppe {cle} JS={lu} référence={v}")


def mini_rsee(nom):
    """RSEE synthétique, sans donnée réelle : un bâtiment, une zone, un sous-lot sans attribut ref."""
    return f"""<?xml version="1.0" encoding="utf-8"?>
<projet>
  <RSEnv version="test">
    <entree_projet>
      <batiment>
        <index>1</index><nom>{nom}</nom><sref>100</sref>
        <zone>
          <index>1</index><sref>100</sref><usage>2</usage>
          <contributeur><composant><lot ref="2"><sous_lot>
            <donnees_composant><nom>Béton</nom><type_donnees>1</type_donnees><quantite>3</quantite></donnees_composant>
          </sous_lot></lot></composant></contributeur>
        </zone>
      </batiment>
    </entree_projet>
  </RSEnv>
</projet>"""


def rsee_dh(entrees, sorties, sref_rsenv=100, tic=False):
    """RSEE synthétique : bâtiment 1, zones 1 et 2 de 100 m² ; DH de groupes.
    entrees : [(bâtiment, zone, groupe)] ; sorties : [(bâtiment, zone, groupe, DH, DH max)], None = balise absente."""
    def balise(nom, valeur):
        return "" if valeur is None else f"<{nom}>{valeur}</{nom}>"

    def imbriquer(lignes, noms, contenu):
        bat, zone, groupe = noms
        xml = ""
        for b in dict.fromkeys(l[0] for l in lignes):
            xml += f"<{bat}><Index>{b}</Index><Name>Bât {b}</Name><{zone}_Collection>"
            for z in dict.fromkeys(l[1] for l in lignes if l[0] == b):
                xml += f"<{zone}><Index>{z}</Index><Name>Zone {'ABC'[z - 1]}</Name><O_SREF>100</O_SREF><{groupe}_Collection>"
                for l in lignes:
                    if l[:2] == (b, z):
                        xml += f"<{groupe}><Index>{l[2]}</Index><Name>G{l[2]}</Name>{contenu(l)}</{groupe}>"
                xml += f"</{groupe}_Collection></{zone}>"
            xml += f"</{zone}_Collection></{bat}>"
        return xml
    noms_d = ("Sortie_Batiment_D", "Sortie_Zone_D", "Sortie_Groupe_D")
    zones = "".join(f"<zone><index>{i}</index><sref>{sref_rsenv}</sref><usage>2</usage></zone>" for i in (1, 2))
    return f"""<?xml version="1.0" encoding="utf-8"?><projet>
      <RSET><Entree_Projet><Batiment_Collection>{imbriquer(entrees, ("Batiment", "Zone", "Groupe"), lambda l: "")}</Batiment_Collection></Entree_Projet>
      <Sortie_Projet><Sortie_Batiment_D_Collection>{imbriquer(sorties, noms_d,
          lambda l: balise("O_NbDegresHeures", l[3]) + balise("O_NbDegresHeures_max", l[4]))}</Sortie_Batiment_D_Collection>
      {"<Sortie_Batiment_E_Collection><O_Tic>28</O_Tic></Sortie_Batiment_E_Collection>" if tic else ""}</Sortie_Projet></RSET>
      <RSEnv><entree_projet><batiment><index>1</index><nom>Bât 1</nom><sref>200</sref>{zones}</batiment></entree_projet></RSEnv></projet>"""


def lire_dh(page):
    """Graphique des DH : valeurs des barres, abscisses des traits de seuil, lignes du tableau."""
    return page.evaluate("""() => {
        const carte = document.querySelector("[data-graphique=dh]"), g = carte.querySelector(".graphique");
        return { barres: g.data ? Array.from(g.data[0].x) : null, positions: g.data ? Array.from(g.data[0].y) : null, couleurs: g.data ? Array.from(g.data[0].marker.color) : null, textes: g.data ? Array.from(g.data[0].text) : null,
                 traits: g.data ? g.layout.shapes.filter(s => s.type === "line").map(s => s.x0) : null,
                 lignes: [...carte.querySelectorAll("tbody tr")].map(r => [...r.children].map(c => c.textContent)),
                 note: [...carte.querySelectorAll(".note")].map(n => n.textContent).join(" ") };
    }""")


def lancer_navigateur(p):
    try:
        return p.chromium.launch()
    except Exception:
        return p.chromium.launch(channel="chrome")  # Chrome installé sur le poste


def main():
    global nb_lots_nuls
    rsee = sorted(DOSSIER_RSEE.glob("*.xml"))
    if not rsee:
        print(f"Aucun RSEE dans {DOSSIER_RSEE} : contrôles sans RSEE seulement (sections 3 et capture téléphone sautées)")
    DOSSIER_CAPTURES.mkdir(parents=True, exist_ok=True)
    nomenclature = lire_nomenclature_csv()

    with sync_playwright() as p:
        navigateur = lancer_navigateur(p)
        page = navigateur.new_page(viewport={"width": LARGEUR_ECRAN, "height": 900})
        messages_console = []
        page.on("pageerror", lambda e: messages_console.append(str(e)))
        page.on("console", lambda m: "Content Security Policy" in m.text and messages_console.append(m.text))
        page.goto((RACINE / "index.html").as_uri())

        verifier(page.evaluate("typeof Plotly") == "undefined", "Plotly chargé avant l'ouverture des graphiques")

        print("1. Version")
        version_js = page.evaluate("REGLAGES.version")
        version_fichier = (RACINE / "VERSION").read_text(encoding="utf-8").strip()
        verifier(version_js == version_fichier, f"version JS {version_js} ≠ VERSION {version_fichier}")
        badge = re.search(r"badge/version-([\d.]+)-", (RACINE / "README.md").read_text(encoding="utf-8"))
        verifier(badge is not None and badge.group(1) == version_fichier,
                 f"badge de version du README {badge and badge.group(1)} ≠ VERSION {version_fichier}")

        verifier(page.inner_text("[data-onglet=graphiques]") == "Graphiques du HUB", "nom de l'onglet Graphiques du HUB")
        page.hover("[data-onglet=graphiques]")
        fond = page.evaluate("getComputedStyle(document.querySelector('[data-onglet=graphiques]')).backgroundColor")
        verifier(fond == "rgb(255, 192, 0)", f"couleur de survol de l'onglet : {fond}")
        # Onglet HUB actif : jaune aussi, hors survol ; marge < 5 % : logo orange
        page.click("[data-onglet=graphiques]")
        page.mouse.move(2, 2)
        page.wait_for_timeout(250)
        fond = page.evaluate("getComputedStyle(document.querySelector('[data-onglet=graphiques]')).backgroundColor")
        verifier(fond == "rgb(255, 192, 0)", f"onglet HUB sélectionné : {fond}")
        page.click("[data-onglet=synthese]")
        page.wait_for_timeout(250)
        fond = page.evaluate("(() => { const l = document.createElement('span'); l.className = 'logo-marge logo-forte'; document.body.append(l); const c = getComputedStyle(l).backgroundColor; l.remove(); return c; })()")
        verifier(fond == "rgb(255, 140, 26)", f"logo de marge < 5 % : {fond}")
        # Survol des autres onglets : couleurs de l'application (la Synthèse est active au chargement)
        for onglet, attendu_s in (("informations", "rgb(132, 169, 192)"), ("indicateurs", "rgb(106, 102, 163)"), ("composants", "rgb(84, 46, 113)")):
            page.hover(f"[data-onglet={onglet}]")
            fond = page.evaluate("o => getComputedStyle(document.querySelector(`[data-onglet=${o}]`)).backgroundColor", onglet)
            verifier(fond == attendu_s, f"survol de l'onglet {onglet} : {fond}")

        print("1 bis. Logo et icône d'onglet")
        attendre(page, "document.querySelector('.logo-marque').complete")
        verifier(page.evaluate("document.querySelector('.logo-marque').naturalWidth") > 0, "logo non chargé")
        icone = page.get_attribute("link[rel=icon]", "href")
        verifier(icone is not None and (RACINE / icone).is_file(), "icône d'onglet introuvable")
        for svg in ("images/logo.svg", "images/favicon.svg"):
            try:
                ET.parse(RACINE / svg)
            except ET.ParseError as e:
                verifier(False, f"{svg} invalide : {e}")

        print("2. Nomenclature")
        nom_js = page.evaluate("""() => {
            const lots = {}, sous = {};
            for (const [r, l] of Object.entries(NOMENCLATURE_LOTS)) {
                lots[r] = l.nom; Object.assign(sous, l.sous_lots);
            }
            return { lots, sous_lots: sous };
        }""")
        verifier(nom_js == nomenclature, "js/nomenclatures.js diffère du CSV")

        print("2 bis. Table des codes")
        with open(FICHIER_CODES, encoding="utf-8-sig", newline="") as f:
            codes_csv = {}
            for l in csv.DictReader(f, delimiter=";"):
                codes_csv.setdefault(l["champ"], {})[l["code"]] = {"libelle": l["libelle"], "statut": l["statut"]}
        verifier(page.evaluate("CODES_RSEE") == codes_csv, "js/codes.js diffère de donnees/codes_RSEE.csv")
        # Type de donnée corrigé (codes propres à Vizcab et SustainEcho, exemples tirés de vrais RSEE)
        for code, id_produit, nom, attendu in [
            ("2", "INIES_CBÉT20190724_092615", "semelle béton armé", "1"),           # Vizcab : FDES collective codée 2
            ("1", "LGRP-00617-V02.01-FR", "Interrupteur va et vient", "2"),         # PEP codé 1
            ("3", "INIES_DPZM20211012_091649", "[RE2020] Sous-lot forfaitaire – Sous-lot 8.4", "6"),  # SustainEcho
            ("6", "INIES_DFLU20161116_164211", "Fluide frigorigène R410A", "5"),    # SustainEcho
            ("6", "INIES_DBDE20211012_091819", "Lot forfaitaire CFO", "6"),
            ("2", "KONE-00001-V01.01-FR", "Ascenseur", "2"),
            ("1", "INIES_IPAN20130125_141810", "Panneau isolant", "1"),
            ("3", "INIES_DFEN20170317_174056", "Fenêtre en acier", "3"),
            # Format 2025 (Pleiades 6.26) : nouvelle numérotation, ramenée aux codes de 2022
            ("11", "INIES_IFIB20200311_160003", "Fibraroc 35 200mm", "1"),
            ("11", "OTIS-00004-V01.01-FR", "GEN Platform 1000 & 1600 kg", "2"),
            ("12", "INIES_CESC20191203_105346", "Escalier droit en béton", "1"),
            ("12", "INIES_IGOE20250709_125520", "Cornière en acier recyclé", "1"),
            ("12", "UNIC-00030-V01.01-FR", "Bouche d'extraction d'air", "2"),
            ("13", "INIES_DACI20180314_161853", "Acier de ferraillage - DONNEE ENVIRONNEMENTALE PAR DEFAUT", "3"),
            ("14", "INIES_DFLU20161116_164211", "Fluide frigorigène R410A - DONNEE ENVIRONNEMENTALE CONVENTIONNELLE", "5"),
            ("14", "INIES_DBDE20211012_091819", "[RE2020] Lot forfaitaire – Lot 10 – Bureau – Réseaux d'énergie", "6"),
        ]:
            lu = page.evaluate("l => typeDonneesLu(l)", {"type_donnees": code, "id_produit": id_produit, "nom": nom})
            verifier(lu["code"] == attendu and (lu["raison"] is None) == (code == attendu),
                     f"typeDonneesLu : code {code} « {nom} » lu {lu['code']}, attendu {attendu}")
        with open(RACINE / "donnees" / "zones_departements.txt", encoding="utf-8") as f:
            departements = {l.split("|")[1]: l.split("|")[2] for l in f.read().strip().splitlines()[1:]}
        verifier(page.evaluate("DEPARTEMENTS") == departements, "js/departements.js diffère de donnees/zones_departements.txt")
        verifier(page.evaluate("CLASSEMENT_ENVELOPPE") == lire_classement_csv(),
                 "js/classement_enveloppe.js diffère de donnees/classement_enveloppe.csv")

        print("2 ter. Classement de l'enveloppe")
        # (valeur, sens, performant, moyen, faible, niveau attendu) ; None : pas de classement
        cas_classement = [
            (1.1, "bas = performant", 1.2, 1.3, 1.4, "bon"), (1.2, "bas = performant", 1.2, 1.3, 1.4, "bon"),
            (1.25, "bas = performant", 1.2, 1.3, 1.4, "plutot_bon"), (1.3, "bas = performant", 1.2, 1.3, 1.4, "plutot_bon"),
            (1.35, "bas = performant", 1.2, 1.3, 1.4, "plutot_faible"), (1.5, "bas = performant", 1.2, 1.3, 1.4, "faible"),
            (1.6, "haut = performant", 1.5, 1.4, 1.2, "bon"), (1.45, "haut = performant", 1.5, 1.4, 1.2, "plutot_bon"),
            (1.3, "haut = performant", 1.5, 1.4, 1.2, "plutot_faible"), (1.0, "haut = performant", 1.5, 1.4, 1.2, "faible"),
            ("très lourde", "haut = performant", "très lourde", "lourde", "lourde", "bon"),
            ("lourde", "haut = performant", "très lourde", "lourde", "lourde", "plutot_bon"),
            ("moyenne", "haut = performant", "très lourde", "lourde", "lourde", "faible"),
            (None, "bas = performant", 1.2, 1.3, 1.4, None), (1.0, "bas = performant", None, None, None, None),
            ("inconnue", "haut = performant", "très lourde", "lourde", "lourde", None),
        ]
        for v, sens, pe, mo, fa, attendu_c in cas_classement:
            lu = page.evaluate("([v, l]) => EnveloppeRSET.classer(v, l)?.niveau ?? null",
                               [v, {"sens": sens, "performant": pe, "moyen": mo, "faible": fa}])
            verifier(lu == attendu_c, f"classement de {v} ({sens}, {pe}/{mo}/{fa}) : {lu}, attendu {attendu_c}")
        for iso, attendu_d in (("2022-01-01", "1er janvier 2022"), ("2023-11-09", "9 novembre 2023"), ("2024-08-31", "31 août 2024")):
            lu_d = page.evaluate("d => Format.date(d)", iso)
            verifier(lu_d == attendu_d, f"date {iso} : {lu_d}")

        print("2 quater. Jalon RE2020 d'après la date de dépôt du PC")
        for date_pc, attendu_j in (("2021-05-01", 2022), ("2022-01-01", 2022), ("2024-12-31", 2022), ("2025-01-01", 2025),
                                   ("2027-12-31", 2025), ("2028-03-02", 2028), ("2031-01-01", 2031), ("2035-06-30", 2031),
                                   ("", None), (None, None), ("inconnue", None)):
            lu_j = page.evaluate("d => EvaluationIndicateurs.jalonApplicable(d)?.annee ?? null", date_pc)
            verifier(lu_j == attendu_j, f"jalon du PC {date_pc!r} : {lu_j}, attendu {attendu_j}")
        verifier(page.evaluate("EvaluationIndicateurs.jalonApplicable('2022-01-01').par_defaut") is True, "date de PC par défaut non signalée")
        verifier(page.evaluate("EvaluationIndicateurs.jalonApplicable('2022-06-30').par_defaut") is False, "date de PC signalée à tort")

        print("2 quinquies. Avertissements : seuils de marge")
        cas_marge = [(-12, "conforme", "conforme"), (-10, "conforme", "conforme"), (-9.9, "conforme", "alerte"),
                     (-5, "conforme", "alerte"), (-4.9, "conforme", "forte"), (0, "conforme", "forte"),
                     (3, "depasse", "depasse"), (None, "absent", "absent")]
        for ecart, statut, attendu_n in cas_marge:
            lu = page.evaluate("e => CalculsGraphiques.niveauMarge(e)", {"ecart": ecart, "statut": statut})
            verifier(lu == attendu_n, f"niveauMarge({ecart}) = {lu}, attendu {attendu_n}")

        print("2 sexies. Lots à 0 : somme des phases")
        for lot, attendu_i in [({"ic": 5, "phases": {"B": 1}}, 5), ({"ic": 0, "phases": {"B": 1}}, 1), ({"ic": 0, "phases": {}}, 0), (None, None)]:
            verifier(page.evaluate("l => CalculsGraphiques.impactLot(l)", lot) == attendu_i, f"impactLot({lot})")

        print("2 septies. Lien vers l'outil Seuils : nom du département")
        for code, attendu_dep in (("1", "Ain"), ("01", "Ain"), ("75", "Paris"), ("2A", "Corse-du-Sud"),
                                  ("2B", "Corse Haute-Corse"), ("971", None), (None, None)):
            lu_dep = page.evaluate("c => CalculSeuils.parametresLien({}, null, { localisation: { departement: c } }).dep ?? null", code)
            verifier(lu_dep == attendu_dep, f"lien Seuils, département {code!r} : {lu_dep}, attendu {attendu_dep}")

        print("2 septies bis. Estimation des seuils des jalons : cas chiffrés")
        # Seuils RE2022 à RE2031 calculés par l'outil Seuils RE2020 1.2.4 (H1a, moins de 400 m), et modulations de
        # RE2022 et RE2025. Chaque jalon doit redonner les trois autres. lot13 : [Ic, Ic DED] ; ded : Ic DED avant RE2025.
        cas_estimation = [
            ("logement collectif", "2", [600, 400], [20, 10], [50, 20], 300, [746.14, 701.0666667, 623.7466667, 535.9066667],
             [{"ic_construction_maxmoyen": 740, "misurf": -0.039, "mivrd": 20, "mided": 15},
              {"ic_construction_maxmoyen": 650, "misurf_moy": 0.0256410256, "misurf_tot": -0.024, "mivrd": 20, "mipv": 30}]),
            ("bureaux", "3", [2000], [0], [45, 15], 400, [882.26, 723.22, 604.02, 509.2],
             [{"ic_construction_maxmoyen": 980, "misurf": -0.138, "mided": 37.5},
              {"ic_construction_maxmoyen": 810, "misurf_tot": -0.138, "mipv": 25}]),
            ("maison", "1", [100], [1], None, 400, [661.8, 540.6, 475.5, 414.3],
             [{"ic_construction_maxmoyen": 640, "micombles": 0.02, "mided": 9},
              {"ic_construction_maxmoyen": 530, "micombles": 0.02}]),
            ("enseignement", "4", [3000], [0], None, 350, [933.9, 786.17, 679.28, 587.39],
             [{"ic_construction_maxmoyen": 900, "misurf": 0.021, "mided": 15},
              {"ic_construction_maxmoyen": 770, "misurf_tot": 0.021}]),
        ]
        for nom, usage, srefs, logements, lot13, ded, attendus, departs in cas_estimation:
            for k, coefs in enumerate(departs):
                zones = [{"usage": usage, "sref": s, "nb_logement": n, "coefficients": {"ic_construction": coefs},
                          "impacts_lots": {"13": {"ic": lot13[0], "ic_ded": lot13[1]}} if lot13 else {},
                          "indicateurs": {"ic_construction_max": attendus[k], "ic_ded": ded - (lot13[1] if lot13 and k else 0)}}
                         for s, n in zip(srefs, logements)]
                e = page.evaluate("zones => CalculSeuils.estimerJalonsZone(zones[0], zones)", zones)
                lus = list(e["seuils"].values()) if e else []
                verifier(len(lus) == 4 and all(abs(l - a) <= 1e-4 for l, a in zip(lus, attendus)),
                         f"estimation {nom} depuis RE{(2022, 2025)[k]} : {lus}, attendu {attendus}")

        print("2 septies ter. Éligibilité à la base du HUB : filtres")
        pleins = {str(k): {"ic": 10, "phases": {}} for k in range(1, 14)}
        sans = lambda *refs: {k: v for k, v in pleins.items() if k not in refs}
        ind_ok = {"ic_construction": 700, "ic_construction_max": 740, "ic_energie": 100, "ic_energie_max": 160, "jalon_pc": 2022}
        cas_eligibilite = [  # nom, lots, indicateurs modifiés, niveaux attendus : lots, Ic construction, Ic énergie
            ("tout bon", pleins, {}, ["ok", "ok", "ok"]),
            ("lot 1 absent", sans("1"), {}, ["ok", "ok", "ok"]),
            ("lot 9 absent", sans("9"), {}, ["bloquant", "ok", "ok"]),
            ("lot 9 à 0", {**pleins, "9": {"ic": 0, "phases": {}}}, {}, ["bloquant", "ok", "ok"]),
            ("lot 9 à 0, phases renseignées", {**pleins, "9": {"ic": 0, "phases": {"B": 3}}}, {}, ["avertissement", "ok", "ok"]),
            ("lots 12 et 13 absents", sans("12", "13"), {}, ["avertissement", "ok", "ok"]),
            ("lots 9 et 13 absents", sans("9", "13"), {}, ["bloquant", "ok", "ok"]),
            ("valeur égale au seuil", pleins, {"ic_construction": 740}, ["ok", "ok", "ok"]),
            ("Ic construction dépassé", pleins, {"ic_construction": 741}, ["ok", "bloquant", "ok"]),
            ("Ic énergie dépassé", pleins, {"ic_energie": 161}, ["ok", "ok", "bloquant"]),
            ("seuil 2022 donné, plus haut que celui du PC", pleins,
             {"jalon_pc": 2025, "ic_construction_max": 650, "ic_construction_max_2022": 740}, ["ok", "ok", "ok"]),
            ("PC 2025 sans seuil 2022, dépassé", pleins, {"jalon_pc": 2025, "ic_construction_max": 650}, ["ok", "avertissement", "ok"]),
            ("PC 2025, seuil du RSEE reconnu comme celui de 2022", pleins,
             {"jalon_pc": 2025, "ic_construction": 741, "ic_construction_max_estime": {"jalon_rsee": 2022}}, ["ok", "bloquant", "ok"]),
            ("Ic énergie absent", pleins, {"ic_energie": None}, ["ok", "ok", "avertissement"]),
            ("seuil à 0", pleins, {"ic_energie_max": 0}, ["ok", "ok", "avertissement"]),
        ]
        for nom, lots, modif, attendu_e in cas_eligibilite:
            lu = page.evaluate("b => Eligibilite.filtresBatiment(b).map(f => f.niveau)", {"impacts_lots": lots, "indicateurs": {**ind_ok, **modif}})
            verifier(lu == attendu_e, f"éligibilité, {nom} : {lu}, attendu {attendu_e}")
        for type_fichier, attendu_e in (("RSEE", "ok"), ("RSET", "bloquant"), ("RSEnv", "bloquant")):
            lu = page.evaluate("t => Eligibilite.bilan(Eligibilite.filtresFichier({ type_fichier: t, fichier: 'x.xml' }))", type_fichier)
            verifier(lu == attendu_e, f"éligibilité d'un {type_fichier} : {lu}")

        print("2 octies. RSEE synthétique : structure inattendue, ouvertures rapprochées")
        msg = page.evaluate("REGLAGES.messages")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            for nom in ("mini.xml", "plante.xml", "lent.xml", "rapide.xml"):
                (tmp / nom).write_text(mini_rsee(nom), encoding="utf-8")
            # Sous-lot sans attribut ref : lu, et signalé par le contrôle de cohérence
            page.set_input_files("#selecteur", str(tmp / "mini.xml"))
            page.wait_for_selector(".noeud[data-type=batiment]")
            alertes = page.evaluate("Etat.modele.alertes")
            verifier(any("sous-lot sans référence" in a for a in alertes), f"sous-lot sans référence non signalé : {alertes}")
            # Erreur pendant la lecture : message, et l'ancien fichier ne reste pas affiché
            page.evaluate("() => { window.analyserOrigine = LectureRSEE.analyser; LectureRSEE.analyser = () => { throw new Error('test'); }; }")
            page.set_input_files("#selecteur", str(tmp / "plante.xml"))
            page.wait_for_selector("#message:not([hidden])")
            verifier(page.is_visible("#message") and page.inner_text("#message") == msg["lecture"], "erreur de lecture : message absent ou inattendu")
            verifier(page.locator(".noeud").count() == 0, "erreur de lecture : ancienne arborescence encore affichée")
            verifier("Lecture locale" in page.inner_text("#info-fichier"), "erreur de lecture : ancien fichier encore annoncé")
            page.evaluate("() => { LectureRSEE.analyser = window.analyserOrigine; }")
            # Un fichier lent à lire, ouvert juste avant un autre, ne le remplace pas
            page.evaluate("""() => { File.prototype.arrayBuffer = function () {
                const lecture = Blob.prototype.arrayBuffer.call(this);
                return this.name === 'lent.xml' ? lecture.then((o) => new Promise((r) => setTimeout(() => r(o), 400))) : lecture;
            }; }""")
            page.set_input_files("#selecteur", str(tmp / "lent.xml"))
            page.set_input_files("#selecteur", str(tmp / "rapide.xml"))
            page.wait_for_timeout(800)
            verifier(page.evaluate("Etat.modele && Etat.modele.fichier") == "rapide.xml", "ouvertures rapprochées : le fichier lent a remplacé le dernier ouvert")
            verifier(page.inner_text("#texte-depot") == "rapide.xml", "ouvertures rapprochées : nom affiché")
            page.evaluate("() => { delete File.prototype.arrayBuffer; }")

        print("2 nonies. DH par groupe : contrôles, verdict et groupe retenu")
        # Groupes 5 et 6 dans la zone 1, 7 dans la zone 2 : l'index du groupe n'est pas celui de la zone
        entrees_dh = [(1, 1, 5), (1, 1, 6), (1, 2, 7)]
        sorties_dh = [(1, 1, 5, 300, 1000), (1, 1, 6, 400, 1250), (1, 2, 7, 900, 1250)]
        SANS_DH = "Groupe 6 (G6), zone 1 : décrit dans les entrées du RSET, mais sans DH."
        cas_dh = [  # nom, fichier, alertes attendues sur les DH, verdict du bâtiment, groupe retenu
            ("tout renseigné", rsee_dh(entrees_dh, sorties_dh), [], "conforme", "7"),
            ("groupe des entrées sans DH", rsee_dh(entrees_dh, [sorties_dh[0], sorties_dh[2]]), [SANS_DH], "absent", None),
            ("DH max vide", rsee_dh(entrees_dh, [sorties_dh[0], (1, 1, 6, 400, None), sorties_dh[2]]),
             ["Groupe 6 (G6), zone 1 : DH max absent, conformité non vérifiable."], "absent", None),
            ("DH et DH max vides", rsee_dh(entrees_dh, [sorties_dh[0], (1, 1, 6, None, None), sorties_dh[2]]),
             ["Groupe 6 (G6), zone 1 : DH et DH max absents, conformité non vérifiable."], "absent", None),
            ("groupe sans DH, dépassement ailleurs", rsee_dh(entrees_dh, [sorties_dh[0], (1, 2, 7, 1300, 1250)]), [SANS_DH], "depasse", "7"),
            ("groupe absent des entrées", rsee_dh(entrees_dh[:2], sorties_dh),
             ["Groupe 7 (G7), zone 2 : DH lu, mais groupe absent des entrées du RSET."], "conforme", "7"),
            ("zone différente", rsee_dh([(1, 1, 5), (1, 2, 6), (1, 2, 7)], sorties_dh),
             ["Groupe 6 (G6) : placé dans la zone 1 du bâtiment 1 par les sorties du RSET, mais dans la zone 2 du bâtiment 1 par ses entrées. "
              "Rattachement à la zone 1 à vérifier."], "conforme", "7"),
            ("bâtiment différent", rsee_dh([(1, 1, 5), (1, 1, 6), (2, 2, 7)], sorties_dh),
             ["Groupe 7 (G7) : placé dans la zone 2 du bâtiment 1 par les sorties du RSET, mais dans la zone 2 du bâtiment 2 par ses entrées. "
              "Rattachement à la zone 2 à vérifier."], "conforme", "7"),
            ("aucun DH", rsee_dh(entrees_dh, []), ["Aucun DH dans le RSET : confort d'été non vérifiable."], "absent", None),
            ("RT2012", rsee_dh(entrees_dh, [], tic=True),
             ["RSET RT2012 : pas de DH dans ce fichier, le confort d'été y est exprimé par la Tic."], "absent", None),
            ("Sref à 1 %", rsee_dh(entrees_dh, sorties_dh, sref_rsenv=100.9), [], "conforme", "7"),
            ("Sref à 25 %", rsee_dh(entrees_dh, sorties_dh, sref_rsenv=80),
             [f"Zone {i} : Sref de 80,0 m² dans le RSEnv et de 100,0 m² dans le RSET (+25,0 %). Les DH peuvent venir d'une autre version de l'étude."
              for i in (1, 2)], "conforme", "7"),
        ]
        for nom, xml, alertes_attendues, verdict, retenu in cas_dh:
            lu = page.evaluate("""([xml, dh]) => {
                const { modele } = LectureRSEE.analyser(xml, "dh.xml");
                const ind = modele.batiments[0].indicateurs;
                const ev = EvaluationIndicateurs.evaluerTout(ind).find((e) => e.def.cle === "dh");
                const ecart = CalculsGraphiques.ecartsSeuils(ind).find((e) => e.cle === "dh");
                return { alertes: modele.alertes.filter((a) => new RegExp(dh).test(a)), verdict: ev.statut,
                         retenu: ecart.groupe && ecart.groupe.index, niveau: CalculsGraphiques.niveauMarge(ecart) };
            }""", [xml, "DH|^Groupe|Sref"])
            verifier(lu["alertes"] == alertes_attendues, f"DH, {nom} : alertes {lu['alertes']}")
            verifier(lu["verdict"] == verdict and lu["retenu"] == retenu, f"DH, {nom} : verdict {lu['verdict']}, groupe {lu['retenu']}")
            verifier((lu["niveau"] == "absent") == (verdict == "absent"), f"DH, {nom} : niveau {lu['niveau']} pour un verdict {verdict}")
        # Affichage : zone et groupe nommés, groupes non renseignés, raison de l'absence de DH
        with tempfile.TemporaryDirectory() as tmp:
            attendus_dh = {
                "tout renseigné": ("Zone B / G7 : 900 / 1 250 °C.h", "3 groupes, de 300 à 900 °C.h. Valeur retenue",
                                   ([300, 400, 900], ["sous le seuil bas", "entre les deux seuils", "entre les deux seuils"])),
                "groupe des entrées sans DH": (None, "3 groupes, de 300 à 900 °C.h. Aucune valeur retenue",
                                               ([300, 900], ["sous le seuil bas", "entre les deux seuils", "non vérifiable"])),
                "groupe sans DH, dépassement ailleurs": ("Zone B / G7 : 1 300 / 1 250 °C.h", "3 groupes, de 300 à 1 300 °C.h. Valeur retenue",
                                                         ([300, 1300], ["sous le seuil bas", "au-dessus du seuil haut", "non vérifiable"])),
                "RT2012": (None, "exprimé par la Tic", (None, [])),
            }
            for k, (nom, xml, *_) in enumerate(cas_dh):
                if nom not in attendus_dh:
                    continue
                fichier = Path(tmp) / f"dh_{k}.xml"  # un nom par cas : l'attente ne se contente pas du fichier précédent
                fichier.write_text(xml, encoding="utf-8")
                page.set_input_files("#selecteur", str(fichier))
                attendre(page, f"document.querySelector('.noeud[data-type=batiment]') && Etat.modele.fichier === '{fichier.name}'")
                retenu, carte, graphique_dh = attendus_dh[nom]
                lire = lambda sel: [re.sub(r"\s", " ", t) for t in page.eval_on_selector_all(sel, "l => l.map(x => x.textContent)")]
                page.click("[data-onglet=synthese]")
                verifier(lire(".groupe-ecart") == ([retenu] if retenu else []), f"DH, {nom} : groupe de la Synthèse {lire('.groupe-ecart')}")
                page.click("[data-onglet=indicateurs]")
                verifier(lire(".groupe-cellule") == (["Zone B / G7"] if retenu else []), f"DH, {nom} : groupe du tableau du projet")
                page.locator(".noeud[data-type=batiment]").first.click()
                texte_carte = lire(".exigence[data-famille=confort]")[0]
                verifier(carte in texte_carte, f"DH, {nom} : carte {texte_carte!r}")
                page.locator(".noeud[data-type=zone]").first.click()
                if nom != "RT2012":
                    verifier(lire(".nom-groupe") == ["G5", "G6"], f"DH, {nom} : groupes de la zone {lire('.nom-groupe')}")
                # Graphique du HUB : dépassement marqué, groupe sans DH au tableau mais sans barre, raison de l'absence
                page.locator(".noeud[data-type=batiment]").first.click()
                page.click("[data-onglet=graphiques]")
                attendre(page, "typeof Plotly !== 'undefined' && document.querySelector('[data-graphique=dh] .note')")
                page.locator("[data-graphique=dh]").screenshot(path=str(DOSSIER_CAPTURES / f"_dh_{k}.png"))
                lu_dh = lire_dh(page)
                barres, situations = graphique_dh
                verifier(lu_dh["barres"] == barres and [l[-1] for l in lu_dh["lignes"]] == situations, f"DH, {nom} : graphique {lu_dh}")
                if "dépassement" in nom:
                    verifier(lu_dh["couleurs"] == ["#FDB80B", "#A51C00"], f"DH, {nom} : couleurs {lu_dh['couleurs']}")
                if barres is None:
                    verifier("exprimé par la Tic" in lu_dh["note"], f"DH, {nom} : raison absente du graphique")
                else:
                    verifier(["✕" in t for t in lu_dh["textes"]] == [b > m for b, m in zip(barres, (1000, 1250))] if "dépassement" in nom
                             else not any("✕" in t for t in lu_dh["textes"]), f"DH, {nom} : dépassement mal marqué {lu_dh['textes']}")
                page.click("[data-onglet=synthese]")

        if rsee:
            print("3. RSEE")
            for chemin in rsee:
                print(" -", chemin.name)
                attendu = reference(chemin, nomenclature)
                octets = base64.b64encode(chemin.read_bytes()).decode("ascii")
                modele = page.evaluate("""([b64, nom]) => {
                    const bin = atob(b64), o = new Uint8Array(bin.length);
                    for (let i = 0; i < bin.length; i++) o[i] = bin.charCodeAt(i);
                    const r = LectureRSEE.analyser(LectureRSEE.decoder(o.buffer), nom);
                    return r.erreur ? { erreur: r.erreur } : r.modele;
                }""", [octets, chemin.name])
                verifier("erreur" not in modele, f"{chemin.name} refusé : {modele.get('erreur')}")
                if "erreur" in modele:
                    continue
                refs = attendu.pop("refs_inconnues")
                statuts_attendus = attendu.pop("statuts")
                niveaux_attendus = attendu.pop("niveaux_jalons")
                lignes_attendues = attendu.pop("lignes")
                lignes_parcelles = attendu.pop("lignes_parcelles")
                comparer(modele, attendu, chemin.name)
                # DH : tous les groupes des RSEE de test sont renseignés, seules les Sref différentes sont signalées
                alertes_dh = [a for a in modele["alertes"] if re.search(r"DH|^Groupe|Sref", a)]
                zones_sref = ecarts_sref_reference(ET.parse(chemin).getroot())
                verifier([a.split(" :")[0] for a in alertes_dh] == [f"Zone {i}" for i in zones_sref] and all("Sref de" in a for a in alertes_dh),
                         f"{chemin.name} : alertes DH {alertes_dh}, Sref différentes en zones {zones_sref}")
                alerte_refs = [a for a in modele["alertes"] if "hors nomenclature" in a]
                verifier(bool(refs) == bool(alerte_refs), f"{chemin.name} : alerte nomenclature incohérente")

                # Indicateurs d'enveloppe (entrées du RSET) : JS (js/enveloppe.js) = référence Python
                env = enveloppe_reference(chemin)
                for b in modele["batiments"]:
                    comparer_enveloppe(b.get("enveloppe"), env["batiments"].get(b["index"], {}), f"{chemin.name} bâtiment {b['index']}")
                    for z in b["zones"]:
                        comparer_enveloppe(z.get("enveloppe"), env["zones"].get(z["index"], {}), f"{chemin.name} zone {z['index']}")

                # Verdicts des 6 exigences par bâtiment : JS (js/indicateurs.js) = référence Python
                for b in modele["batiments"]:
                    statuts_js = page.evaluate(
                        "ind => EvaluationIndicateurs.evaluerTout(ind).map(e => e.statut)", b["indicateurs"])
                    verifier(statuts_js == statuts_attendus[b["index"]],
                             f"{chemin.name} bâtiment {b['index']} : statuts JS={statuts_js} référence={statuts_attendus[b['index']]}")

                # Jalons RE2020 atteints par bâtiment : JS = référence Python
                for b in modele["batiments"]:
                    n = page.evaluate("""ind => { const n = EvaluationIndicateurs.niveauJalons(ind);
                        return { disponible: n.disponible, atteint: n.atteint, respecte: n.jalons.map(j => j.respecte), estime: n.estime }; }""", b["indicateurs"])
                    attendu_n = dict(niveaux_attendus[b["index"]])
                    seuils_ref = attendu_n.pop("seuils_estimes")
                    verifier(n == attendu_n, f"{chemin.name} bâtiment {b['index']} : jalons JS={n} référence={attendu_n}")
                    # Seuils estimés (RSEE sans seuils de jalons) : JS (js/seuils.js) = référence Python
                    seuils_js = (b["indicateurs"].get("ic_construction_max_estime") or {}).get("seuils")
                    if seuils_ref is None or seuils_js is None:
                        verifier(seuils_ref is None and seuils_js is None,
                                 f"{chemin.name} bâtiment {b['index']} : estimation JS={seuils_js} référence={seuils_ref}")
                    else:
                        for a, v in seuils_ref.items():
                            lu = seuils_js.get(str(a))
                            verifier((v is None and lu is None) or (v is not None and lu is not None and abs(lu - v) <= 1e-6 * max(1, abs(v))),
                                     f"{chemin.name} bâtiment {b['index']} : seuil estimé {a} JS={lu} référence={v}")

                # Lignes de composants et services : JS (parcours descendant) = référence (ancêtres)
                def cle_ligne(l):
                    q = l["quantite"]
                    return (l["contributeur"] or "", l["lot"] or "", l["sous_lot"] or "", l["sous_contributeur"] or "",
                            l["id_fiche"] or "", l["type_donnees"] or "", l["unite_uf"] or "",
                            round(q, 9) if q is not None else None)
                tri = lambda t: tuple("" if x is None else str(x) for x in t)
                for b in modele["batiments"]:
                    for z in b["zones"]:
                        js = sorted((cle_ligne(l) for l in z["lignes"]), key=tri)
                        verifier(js == lignes_attendues[z["index"]], f"{chemin.name} zone {z['index']} : lignes JS ≠ référence")
                        verifier(sum(1 for l in z["lignes"] if l["contributeur"] == "composant") == z["nb_composants"],
                                 f"{chemin.name} zone {z['index']} : composants lus ≠ nombre de <donnees_composant>")
                for i, pa in enumerate(modele["parcelles"]):
                    js = sorted((cle_ligne(l) for l in pa["lignes"]), key=tri)
                    verifier(js == lignes_parcelles[i], f"{chemin.name} parcelle {i + 1} : lignes JS ≠ référence")

                # Regroupement par bâtiment : quantités totales conservées, jamais deux lignes d'une même zone
                for b in modele["batiments"]:
                    bilan = page.evaluate("""lignes => {
                        const g = Composants.regrouper(lignes);
                        return {
                            n: g.length,
                            meme_zone: g.filter(x => x.nb_lignes !== x.zones.size).length,
                            total: g.reduce((s, x) => s + (x.quantite || 0), 0),
                        };
                    }""", [l for z in b["zones"] for l in z["lignes"]])
                    total_ref = sum(t[7] or 0 for z in b["zones"] for t in lignes_attendues[z["index"]])
                    verifier(abs(bilan["total"] - total_ref) <= 1e-6 * max(1, total_ref),
                             f"{chemin.name} bâtiment {b['index']} : quantités regroupées {bilan['total']} ≠ {total_ref}")
                    verifier(bilan["meme_zone"] == 0, f"{chemin.name} bâtiment {b['index']} : lignes d'une même zone fusionnées")
                    max_zone = max(len(z["lignes"]) for z in b["zones"])
                    verifier(max_zone <= bilan["n"] <= sum(len(z["lignes"]) for z in b["zones"]),
                             f"{chemin.name} bâtiment {b['index']} : nombre de lignes regroupées incohérent")
                    b["_nb_regroupees"] = bilan["n"]

                # Filtres et tri : contrôles simples sur les lignes de la première zone
                z0 = modele["batiments"][0]["zones"][0]["lignes"]
                n_energie = page.evaluate("l => Composants.filtrer(l, {contributeur: 'energie'}).length", z0)
                verifier(n_energie == sum(1 for l in z0 if l["contributeur"] == "energie"), f"{chemin.name} : filtre contributeur")
                premiere = page.evaluate("l => Composants.trier(l, 'quantite', -1)[0].quantite", z0)
                verifier(premiere == max(l["quantite"] for l in z0 if l["quantite"] is not None), f"{chemin.name} : tri par quantité")

                # Affichage : import par le sélecteur de fichier, comme un utilisateur
                page.set_input_files("#selecteur", str(chemin))
                nb_attendu = 1 + len(attendu["batiments"]) + sum(len(b["zones"]) for b in attendu["batiments"]) + len(attendu["parcelles"])
                attendre(page, f"document.querySelectorAll('.noeud').length === {nb_attendu}")
                verifier(page.is_hidden("#message"), f"{chemin.name} : message d'erreur affiché")
                page.screenshot(path=str(DOSSIER_CAPTURES / (chemin.stem + ".png")), full_page=True)

                # Arborescence : un cadre par bâtiment, ses zones dedans, trait arrêté à la dernière zone
                zones_par_cadre = page.evaluate("""() => [...document.querySelectorAll('#arbre > .groupe-batiment')]
                    .map((g) => g.querySelectorAll('.noeud[data-type=zone]').length)""")
                verifier(zones_par_cadre == [len(b["zones"]) for b in attendu["batiments"]], f"{chemin.name} : zones par cadre de bâtiment")
                traits = page.evaluate("""() => [...document.querySelectorAll('#arbre ul > li')].map((li) => [
                    getComputedStyle(li, '::before').content !== 'none',
                    getComputedStyle(li, '::after').content !== 'none',
                    li.nextElementSibling !== null])""")
                verifier(all(avant and apres == suivante for avant, apres, suivante in traits), f"{chemin.name} : traits de l'arborescence")

                # Onglet Indicateurs : tableau du projet puis détail de chaque bâtiment
                page.click("[data-onglet=indicateurs]")
                nb_bat = len(attendu["batiments"])
                verifier(page.locator(".synthese tbody tr").count() == nb_bat, f"{chemin.name} : lignes du tableau de synthèse")
                # Écarts du projet : une cellule par exigence, niveaux de la Synthèse, risques classés
                niveaux_projet = page.evaluate("""bs => bs.flatMap(b => CalculsGraphiques.ecartsSeuils(b.indicateurs).map(CalculsGraphiques.niveauMarge))""", modele["batiments"])
                verifier(page.eval_on_selector_all(".cellule-ecart", "l => l.map(x => x.dataset.niveau)") == niveaux_projet,
                         f"{chemin.name} : niveaux du tableau des écarts")
                debords = page.eval_on_selector_all(".groupe-cellule", "l => l.filter(x => x.getBoundingClientRect().right > x.closest('td').getBoundingClientRect().right).length")
                verifier(debords == 0, f"{chemin.name} : nom de groupe DH qui déborde de sa cellule")
                a_risque = [n for n in niveaux_projet if n in ("alerte", "forte", "depasse")]
                verifier(page.locator(".risque").count() == len(a_risque), f"{chemin.name} : nombre de risques")
                rangs = {"depasse": 0, "forte": 1, "alerte": 2}
                lus = [rangs[n] for n in page.eval_on_selector_all(".risque", "l => l.map(x => x.dataset.niveau)")]
                verifier(lus == sorted(lus), f"{chemin.name} : risques non classés {lus}")
                depasse_projet = "depasse" in niveaux_projet
                verifier(page.locator(".verdict-depasse").count() == (1 if depasse_projet else 0), f"{chemin.name} : bandeau du projet")
                if not depasse_projet:
                    verifier(page.locator(".verdict-forte").count() == (1 if "forte" in niveaux_projet else 0), f"{chemin.name} : bandeau en avertissement")

                # Jalons RE2020 puis calcul des seuils : une entrée par zone, avant les écarts, formule recalculée ici
                zones = [z for b in modele["batiments"] for z in b["zones"]]
                verifier(page.locator(".calcul-zone").count() == len(zones), f"{chemin.name} : calcul des seuils par zone")
                titres = page.eval_on_selector_all(".titre-bloc", "l => l.map(x => x.textContent)")
                verifier(titres[:3] == ["Jalons RE2020", "Calcul des seuils", "Écarts aux seuils"], f"{chemin.name} : ordre des blocs {titres}")
                for z in zones:
                    eq = page.evaluate("z => CalculSeuils.equations(z)", z)
                    ci = z["coefficients"]["ic_construction"]
                    ce = z["coefficients"]["ic_energie"]
                    produit = sum(ci.get(k) or 0 for k in ("micombles", "misurf", "misurf_moy", "misurf_tot"))
                    ajout = sum(ci.get(k) or 0 for k in ("migeo", "miinfra", "mivrd", "mipv", "mided"))
                    attendu_ic = ci["ic_construction_maxmoyen"] * (1 + produit) + ajout
                    attendu_en = ce["ic_energie_maxmoyen"] * (1 + sum(ce.get(k) or 0 for k in ("mcgeo", "mccombles", "mcsurf_moy", "mcsurf_tot", "mccat")))
                    verifier(abs(eq[0]["calcule"] - attendu_ic) < 1e-6, f"{chemin.name} : calcul Ic construction {z['nom']}")
                    verifier(abs(eq[1]["calcule"] - attendu_en) < 1e-6, f"{chemin.name} : calcul Ic énergie {z['nom']}")
                    # Écart au seuil du RSEE : moins de 0,5 % sur tous les RSEE de test
                    for e in eq[:2]:
                        verifier(abs(e["ecart"]) < 0.005, f"{chemin.name} : {e['cle']} s'écarte du RSEE ({e['ecart']})")
                    # Bbio, Cep, Cep,nr : la valeur moyenne déduite retrouve le seuil à l'arrondi près
                    for e in eq[2:]:
                        verifier(abs(e["calcule"] - e["seuil"]) <= 0.15, f"{chemin.name} : {e['cle']} {e['calcule']} / {e['seuil']}")
                # Bâtiment à plusieurs zones : seuil = moyenne pondérée par la Sref
                for b in modele["batiments"]:
                    if len(b["zones"]) > 1:
                        s = sum(z["sref"] for z in b["zones"])
                        moyenne = sum(z["sref"] * z["indicateurs"]["ic_energie_max"] for z in b["zones"]) / s
                        verifier(abs(moyenne - b["indicateurs"]["ic_energie_max"]) < 0.01, f"{chemin.name} : seuil pondéré {b['nom']}")

                # Lien vers l'outil : aucun nom, valeurs dans les bornes
                liens = page.eval_on_selector_all(".lien-outil", "l => l.map(x => [x.href, x.target, x.rel])")
                verifier(len(liens) == len(zones), f"{chemin.name} : un lien par zone")
                for href, cible, rel in liens:
                    verifier(href.startswith("https://seuils-re2020.streamlit.app/?v="), f"{chemin.name} : adresse du lien {href}")
                    verifier(cible == "_blank" and "noopener" in rel, f"{chemin.name} : ouverture du lien")
                    decode = unquote(href)
                    for nom in [modele["projet"]["nom"]] + [b["nom"] for b in modele["batiments"]] + [modele["projet"].get("commune")]:
                        verifier(not nom or nom not in decode, f"{chemin.name} : nom transmis par le lien")
                for i, b in enumerate(modele["batiments"]):
                    page.locator(".noeud[data-type=batiment]").nth(i).click()
                    verifier(page.locator(".exigence").count() == 6, f"{chemin.name} bâtiment {b['index']} : 6 exigences attendues")
                    # Une famille de couleur par exigence ; carte de la famille carbone en orange
                    familles = page.eval_on_selector_all(".exigence", "l => l.map(x => x.dataset.famille)")
                    verifier(familles == ["carbone", "carbone", "bioclimatique", "energie", "energie", "confort"], f"{chemin.name} : familles {familles}")
                    fond_carte = page.evaluate("getComputedStyle(document.querySelector('.exigence')).backgroundColor")
                    verifier(fond_carte == "rgb(255, 154, 87)", f"{chemin.name} : fond de la carte carbone {fond_carte}")
                    # Contour : épais pour une exigence à risque, fin pour une marge confortable
                    bords = page.eval_on_selector_all(".exigence", "l => l.map(x => [x.dataset.niveau, getComputedStyle(x).borderTopWidth])")
                    verifier(all((w == "6px") == (n in ("alerte", "forte", "depasse")) for n, w in bords), f"{chemin.name} : contours {bords}")
                    # Heures d'inconfort : une ligne par groupe, valeurs du RSET
                    groupes_b = b["indicateurs"]["groupes_dh"]
                    # Carte DH : groupes nommés avec leur zone s'il y en a plusieurs, badge d'inconfort sans l'aspect d'un dépassement
                    nom_zone = {z["index"]: z["nom"] for z in b["zones"]} if len(b["zones"]) > 1 else {}
                    noms_dh = [" / ".join(filter(None, [nom_zone.get(g["zone"]), g["nom"]])) for g in groupes_b]
                    verifier(page.eval_on_selector_all(".nom-groupe", "l => l.map(x => x.textContent)") == noms_dh, f"{chemin.name} : noms des groupes DH")
                    badges_dh = page.eval_on_selector_all(".groupes-dh .badge-alerte", "l => l.map(x => x.textContent)")
                    verifier(len(badges_dh) == sum(g["inconfort"] for g in groupes_b) and all("n'est pas un dépassement" in t for t in badges_dh),
                             f"{chemin.name} : badges d'inconfort {badges_dh}")
                    lignes_h = page.eval_on_selector_all(".tableau-inconfort tbody tr", "l => l.map(r => [...r.querySelectorAll('td')].map(c => c.textContent))")
                    verifier(len(lignes_h) == len(groupes_b), f"{chemin.name} bâtiment {b['index']} : lignes d'heures d'inconfort")
                    for g, cellules in zip(groupes_b, lignes_h):
                        for cle, texte_h in zip(("nb_h_inconf", "nb_h_inconf_1", "nb_h_inconf_2"), cellules[1:]):
                            verifier(lire_nombre(texte_h) == g[cle], f"{chemin.name} : {cle} du groupe {g['index']} = {texte_h}")
                    # Consommation d'énergie finale : 7 postes = Cef, mobilier à part ; écart signalé seulement au-delà des arrondis
                    ind = b["indicateurs"]
                    postes = ind.get("cef_postes") or {}
                    if ind.get("cef") is not None:
                        termes_cef = page.eval_on_selector_all(".ligne-cef >> nth=0 >> .terme-calcul",
                            "l => l.map(t => [t.querySelector('.valeur-terme').textContent, t.className])")
                        attendus_cef = [postes.get(c) for c in ("ch", "fr", "ecs", "ecl", "auxvent", "auxdist", "deplacement")] + [ind["cef"]]
                        lus_cef = [None if v == "–" else lire_nombre(v) for v, _ in termes_cef[:8]]
                        verifier(lus_cef == [None if v is None else round(v, 1) for v in attendus_cef], f"{chemin.name} bâtiment {b['index']} : Cef {lus_cef}")
                        if postes.get("mobilier") is not None:
                            verifier(len(termes_cef) == 9 and "terme-information" in termes_cef[8][1], f"{chemin.name} bâtiment {b['index']} : mobilier pour information")
                        somme_cef = sum(v or 0 for v in attendus_cef[:7])
                        verifier((page.locator(".ligne-cef >> nth=0 >> .ecart-calcul").count() == 1) == (abs(somme_cef - ind["cef"]) > 0.4),
                                 f"{chemin.name} bâtiment {b['index']} : écart du Cef ({somme_cef:.2f} / {ind['cef']})")
                    # Composition : les sommes du schéma tombent juste
                    verifier(page.locator(".bloc-ic").count() == 4, f"{chemin.name} bâtiment {b['index']} : blocs de la composition")
                    verifier(page.locator(".plus-bloc").count() == 2, f"{chemin.name} bâtiment {b['index']} : signes + de la composition")
                    for total, termes in (("ic_construction", ("ic_composant", "ic_chantier")),
                                          ("ic_batiment", ("ic_construction", "ic_eau", "ic_energie")),
                                          ("ic_projet", ("ic_batiment", "ic_parcelle"))):
                        somme = sum(ind[t] for t in termes)
                        verifier(abs(somme - ind[total]) <= max(0.5, abs(ind[total]) * 0.002), f"{chemin.name} bâtiment {b['index']} : somme {total}")
                        verifier(page.locator(f".total-ic[data-indicateur={total}]").count() >= 1,
                                 f"{chemin.name} bâtiment {b['index']} : boîte {total}")
                    verifier(page.locator(".composition + .note").count() == 0, f"{chemin.name} bâtiment {b['index']} : somme signalée fausse")
                    verifier(page.locator(".boite-ic.avec-seuil").count() == 2, f"{chemin.name} bâtiment {b['index']} : deux indicateurs Ic avec seuil")
                    attendu_depasse = "depasse" in statuts_attendus[b["index"]]
                    verifier(page.locator(".verdict-depasse").count() == (1 if attendu_depasse else 0),
                             f"{chemin.name} bâtiment {b['index']} : bandeau de verdict incohérent")
                    if i == 0:
                        page.screenshot(path=str(DOSSIER_CAPTURES / (chemin.stem + "_indicateurs.png")), full_page=True)

                # Zone : mêmes blocs, libellé Ic zone
                page.locator(".noeud[data-type=zone]").first.click()
                verifier(page.locator(".exigence").count() == 6, f"{chemin.name} : 6 valeurs pour la zone")
                verifier(page.locator(".total-ic[data-indicateur=ic_zone]").count() == 1, f"{chemin.name} : Ic zone dans la composition")

                # Onglet Informations : une vue sans erreur pour chaque type de nœud
                page.click("[data-onglet=informations]")
                # Arborescence : nombre de groupes sur chaque zone, et seulement là
                badges_g = page.eval_on_selector_all(".noeud[data-type=zone]", "l => l.map(n => n.querySelector('.badge-groupes')?.textContent ?? null)")
                nb_groupes = [len(z["groupes"]) for b in modele["batiments"] for z in b["zones"]]
                verifier(badges_g == [f"{n} groupe{'s' if n > 1 else ''}" for n in nb_groupes], f"{chemin.name} : nombre de groupes {badges_g}")
                verifier(page.locator(".badge-groupes").count() == len(nb_groupes), f"{chemin.name} : nombre de groupes hors des zones")
                # Schéma de l'organisation : bâtiment > zone > groupe du RSET, sous les fiches
                groupes_ref = groupes_zones_reference(ET.parse(chemin).getroot())
                arbo_attendue = []
                for b in modele["batiments"]:
                    arbo_attendue.append([b["nom"], [[z["nom"], [g["nom"] for g in groupes_ref[z["index"]]]] for z in b["zones"]]])
                    for z in b["zones"]:
                        comparer(z["groupes"], groupes_ref[z["index"]], f"{chemin.name} : groupes de la zone {z['index']}")
                for type_noeud, attendue in [("projet", arbo_attendue), ("batiment", arbo_attendue[:1]), ("zone", arbo_attendue[0][1][:1])]:
                    page.locator(f".noeud[data-type={type_noeud}]").first.click()
                    lue = page.evaluate("""() => {
                        const lire = (ul) => [...ul.children].map((li) => {
                            const nom = li.querySelector(".nom-niveau").textContent, sous = li.querySelector(":scope > ul");
                            return sous ? [nom, lire(sous)] : nom; });
                        return lire(document.querySelector(".schema")); }""")
                    verifier(lue == attendue, f"{chemin.name}, {type_noeud} : schéma {lue}, attendu {attendue}")
                    verifier(page.evaluate("document.getElementById('detail').lastElementChild.classList.contains('carte-organisation')"),
                             f"{chemin.name}, {type_noeud} : schéma ailleurs que sous les fiches")
                    verifier(page.locator(".carte-organisation > .note").count() == 0, f"{chemin.name}, {type_noeud} : note de groupe absent à tort")
                page.locator(".noeud[data-type=batiment]").first.click()
                page.locator(".carte-organisation").screenshot(path=str(DOSSIER_CAPTURES / (chemin.stem + "_organisation.png")))
                # Bâtiment : logements pour le logement, occupants pour le reste, ascenseurs du RSET
                for i, b in enumerate(modele["batiments"]):
                    page.locator(".noeud[data-type=batiment]").nth(i).click()
                    infos = page.inner_text("#detail")
                    tout_logement = all(z["logement"] for z in b["zones"])
                    verifier(("Nombre de logements" in infos) == (b["nb_logement"] is not None), f"{chemin.name} bâtiment {b['index']} : ligne des logements")
                    verifier(("Occupants" in infos) != tout_logement, f"{chemin.name} bâtiment {b['index']} : ligne des occupants")
                    for libelle in ("Type de construction", "Construction neuve", "Nombre de niveaux en sous-sol", "Nombre de niveaux en surface"):
                        verifier(libelle in infos, f"{chemin.name} bâtiment {b['index']} : {libelle} absent")
                    ascenseurs = page.evaluate("""() => {
                        const dt = [...document.querySelectorAll('#detail dt')].find((d) => d.textContent === "Nombre d'ascenseurs");
                        return dt ? dt.nextElementSibling.textContent : null; }""")
                    verifier(ascenseurs is not None and lire_nombre(ascenseurs) == b["nb_ascenseurs"], f"{chemin.name} bâtiment {b['index']} : ascenseurs {ascenseurs}")
                    # Zones de logement : traversante ou non, d'après le RSET
                    for z in b["zones"]:
                        if z["logement"] and z["traversant"] is not None:
                            verifier(("Traversante" if z["traversant"] else "Non traversante") in infos, f"{chemin.name} zone {z['index']} : caractère traversant absent")
                # Projet : dates au format long, département avec son nom
                page.locator(".noeud[data-type=projet]").first.click()
                infos = page.inner_text("#detail")
                verifier(not re.search(r"\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4}", infos), f"{chemin.name} : date au format court")
                code_dep = modele["informations"]["localisation"]["departement"]
                if code_dep:
                    cle_dep = code_dep.zfill(2) if code_dep.isdigit() else code_dep
                    verifier(f"{cle_dep} – {departements[cle_dep]}" in infos, f"{chemin.name} : département {code_dep}")
                # Localisation : note sur la zone sismique ; note d'altitude seulement si Datas_Comp contredit le RSET
                loc = attendu["informations"]["localisation"]
                if loc["zone_sismique"]:
                    verifier("souvent laissée à sa valeur par défaut" in infos, f"{chemin.name} : note zone sismique absente")
                ecart_alt = loc["altitude_datas_comp"] is not None and loc["altitude"] != loc["altitude_datas_comp"]
                verifier(("probablement mal saisie" in infos) == ecart_alt, f"{chemin.name} : note d'altitude (écart {ecart_alt})")
                # Composants : identifiants INIES en lien vers base-inies.fr, nouvel onglet
                page.click("[data-onglet=composants]")
                liens_inies = page.eval_on_selector_all("a[href*='base-inies.fr']", "l => l.map(a => [a.href, a.target, a.rel])")
                verifier(len(liens_inies) > 0, f"{chemin.name} : aucun lien INIES")
                verifier(all(re.fullmatch(r"https://www\.base-inies\.fr/consultation/infos-produit/\d+", h) and t == "_blank" and "noopener" in r
                             for h, t, r in liens_inies), f"{chemin.name} : liens INIES mal formés")
                page.click("[data-onglet=informations]")
                for type_noeud in ("projet", "batiment", "zone", "parcelle"):
                    noeuds = page.locator(f".noeud[data-type={type_noeud}]")
                    if noeuds.count():
                        noeuds.first.click()
                        verifier(page.locator("#detail .infos").count() > 0, f"{chemin.name} : Informations vide ({type_noeud})")
                        for rel in page.eval_on_selector_all("a[href*='openstreetmap']", "l => l.map(a => a.rel)"):
                            verifier("noreferrer" in rel, f"{chemin.name} : lien OpenStreetMap sans noreferrer")
                            verifier("OpenStreetMap" in page.inner_text("#detail"), f"{chemin.name} : note OpenStreetMap absente")
                page.locator(".noeud[data-type=projet]").click()
                libelle_phase = {"1": "Programmation", "2": "Conception", "3": "Réalisation", "4": "Exploitation"}.get(modele["projet"]["phase"])
                attendu_phase = f"{libelle_phase} code {modele['projet']['phase']}" if libelle_phase else f"code {modele['projet']['phase']}"
                verifier(attendu_phase in page.inner_text("#detail").replace("\n", " "), f"{chemin.name} : phase du projet, attendu {attendu_phase}")
                page.screenshot(path=str(DOSSIER_CAPTURES / (chemin.stem + "_informations.png")), full_page=True)

                # Onglet Composants : nombre de lignes affichées et tableau des lots
                page.click("[data-onglet=composants]")
                for i, b in enumerate(modele["batiments"]):
                    page.locator(".noeud[data-type=batiment]").nth(i).click()
                    verifier(page.locator(".tableau-composants tbody tr").count() == b["_nb_regroupees"],
                             f"{chemin.name} bâtiment {b['index']} : lignes affichées ≠ lignes regroupées")
                    nb_lots = len(b["impacts_lots"]) + sum(len(l["sous_lots"]) for l in b["impacts_lots"].values())
                    verifier(page.locator(".tableau-lots tbody tr").count() == nb_lots,
                             f"{chemin.name} bâtiment {b['index']} : lignes du tableau des lots")
                    # Lots à 0 dans le RSEE : Ic = somme des phases de la référence Python
                    lots_nuls = not any(l["ic"] for l in b["impacts_lots"].values())
                    verifier(("somme des phases" in page.inner_text("#detail")) == lots_nuls, f"{chemin.name} : note sur la somme des phases")
                    if lots_nuls:
                        nb_lots_nuls += 1
                        phases_ref = graphiques_reference(chemin)[b["index"]]["lots"]
                        lignes_lots = lire_ic_lots(page)
                        for ref_lot, ic_lu, ded_lu, udd_lu, stock_lu in lignes_lots:
                            verifier(abs(lire_nombre(ic_lu) - phases_ref[ref_lot]) <= 0.051, f"{chemin.name} lot {ref_lot} : Ic ≠ somme des phases")
                            verifier(abs(lire_nombre(ded_lu) - b["impacts_lots"][ref_lot]["ic_ded"]) <= 0.051, f"{chemin.name} lot {ref_lot} : Ic DED")
                            verifier(udd_lu == "–" and stock_lu == "–", f"{chemin.name} lot {ref_lot} : UDD ou StockC affiché")
                        ic_lus = [lire_nombre(l[1]) for l in lignes_lots]
                        verifier(ic_lus == sorted(ic_lus, reverse=True), f"{chemin.name} : lots non triés par impact")
                    if i == 0:
                        # L'arborescence reste dans sa colonne, même avec un nom long
                        bord_arbre, bord_detail = page.evaluate("""() => [
                            Math.max(...[...document.querySelectorAll('.noeud')].map(n => n.getBoundingClientRect().right)),
                            document.querySelector('#detail').getBoundingClientRect().left]""")
                        verifier(bord_arbre <= bord_detail, f"{chemin.name} : l'arborescence déborde sur le détail")
                        page.screenshot(path=str(DOSSIER_CAPTURES / (chemin.stem + "_composants.png")), full_page=True)
                z = modele["batiments"][0]["zones"][0]
                page.locator(".noeud[data-type=zone]").first.click()
                verifier(page.locator(".tableau-composants tbody tr").count() == len(z["lignes"]), f"{chemin.name} : lignes de la zone")
                # Filtre « Énergie » appliqué depuis l'interface
                page.select_option(".filtre select >> nth=0", "energie")
                verifier(page.locator(".tableau-composants tbody tr").count() == sum(1 for l in z["lignes"] if l["contributeur"] == "energie"),
                         f"{chemin.name} : filtre Énergie dans l'interface")
                page.select_option(".filtre select >> nth=0", "")

                # Graphiques : calculs JS = référence Python, puis tracé de chaque vue
                attendu_g = graphiques_reference(chemin)
                for b in modele["batiments"]:
                    ref_g = attendu_g[b["index"]]
                    calc = page.evaluate("""b => {
                        const lots = CalculsGraphiques.lots(b.impacts_lots, b.indicateurs.ic_composant);
                        const lignes = b.zones.flatMap(z => z.lignes).filter(l => l.contributeur === 'composant');
                        const natures = {};
                        for (const l of lignes) {
                            const n = CalculsGraphiques.natureFiche(l);
                            natures[n] = (natures[n] || 0) + 1;
                        }
                        return {
                            contributeurs: CalculsGraphiques.contributeurs(b.indicateurs),
                            lots,
                            ecarts: CalculsGraphiques.ecartsSeuils(b.indicateurs),
                            stock: CalculsGraphiques.stockC(b.indicateurs),
                            natures,
                            top: CalculsGraphiques.topSousLots(b.impacts_lots, 1000),
                        };
                    }""", b)
                    nom_b = f"{chemin.name} bâtiment {b['index']}"
                    verifier(calc["contributeurs"]["valeurs"] == ref_g["valeurs"], f"{nom_b} : contributeurs")
                    for r, v in ref_g["lots"].items():
                        verifier(abs(calc["lots"]["valeurs"][r] - v) < 1e-6, f"{nom_b} : lot {r}")
                    parts_macro = [m["part"] for m in calc["lots"]["macro_lots"]]
                    for part, cle in zip(parts_macro, ("gros", "second", "techniques")):
                        verifier(abs(part - ref_g["macro"][cle]) < 1e-9, f"{nom_b} : macro-lot {cle}")
                    verifier(abs(sum(parts_macro) - 1) < 1e-9, f"{nom_b} : macro-lots ≠ 100 %")
                    verifier(calc["contributeurs"]["seuil_construction"] == ref_g["seuil_construction"], f"{nom_b} : seuil Ic construction")
                    verifier(calc["natures"] == ref_g["natures_lignes"], f"{nom_b} : natures {calc['natures']} ≠ {ref_g['natures_lignes']}")
                    verifier(calc["stock"] == ref_g["stock_c"], f"{nom_b} : StockC")
                    # Écart : même signe que le verdict de l'onglet Indicateurs
                    for e in calc["ecarts"]:
                        if e["ecart"] is not None:
                            verifier((e["ecart"] > 0) == (e["statut"] == "depasse"), f"{nom_b} : écart {e['cle']} incohérent avec le verdict")
                    # Sous-lots + reste non détaillé = somme des lots, aux restes ignorés près (moins de 0,5 par lot)
                    somme_top = sum(l["valeur"] for l in calc["top"]["lignes"])
                    verifier(somme_top >= calc["lots"]["somme"] - 13 * 0.5, f"{nom_b} : sous-lots + restes < somme des lots")

                page.click("[data-onglet=graphiques]")
                page.locator(".noeud[data-type=projet]").click()
                attendre(page, "typeof Plotly !== 'undefined' && document.querySelector('.carte-graphique')")
                nb_proj = 8 if len(modele["batiments"]) > 1 else 9  # un seul bâtiment : mêmes graphiques que sa vue
                verifier(page.locator(".carte-graphique").count() == nb_proj, f"{chemin.name} : graphiques du projet")
                attendre(page, "document.querySelectorAll('.graphique.avec-trace .main-svg').length > 0")
                # DH du projet : barres serrées dans un bâtiment, espace avant le bâtiment suivant
                lu_dh = lire_dh(page)
                pas_attendus = [p for k, b in enumerate(modele["batiments"]) for p in ([1.8] if k else []) + [1] * (len(b["indicateurs"]["groupes_dh"]) - 1)]
                pas_lus = [round(b - a, 6) for a, b in zip(lu_dh["positions"], lu_dh["positions"][1:])]
                verifier(pas_lus == pas_attendus, f"{chemin.name} : espacement des barres DH {pas_lus}, attendu {pas_attendus}")
                page.screenshot(path=str(DOSSIER_CAPTURES / (chemin.stem + "_graphiques_projet.png")), full_page=True)
                for i, b in enumerate(modele["batiments"]):
                    page.locator(".noeud[data-type=batiment]").nth(i).click()
                    verifier(page.locator(".carte-graphique").count() == 9, f"{chemin.name} bâtiment {b['index']} : 9 graphiques attendus")
                    verifier(page.locator(".graphique.avec-trace").count() >= 6, f"{chemin.name} bâtiment {b['index']} : graphiques tracés")
                    ordre = page.eval_on_selector_all(".carte-graphique", "c => c.map(x => x.dataset.graphique)")
                    verifier(ordre == ["contributeurs", "lots", "ecarts", "dh", "sous_lots", "types", "natures", "stock", "enveloppe"],
                             f"{chemin.name} bâtiment {b['index']} : ordre des graphiques {ordre}")
                    # DH : une barre par groupe, le seuil bas, et un trait par seuil haut (un seul s'il est commun)
                    g_dh = b["indicateurs"]["groupes_dh"]
                    lu_dh = lire_dh(page)
                    hauts = [g["dh_max"] for g in g_dh]
                    verifier(lu_dh["barres"] == [g["dh"] for g in g_dh], f"{chemin.name} bâtiment {b['index']} : barres DH {lu_dh['barres']}")
                    verifier(lu_dh["traits"] == [350] + (hauts if len(set(hauts)) > 1 else hauts[:1]), f"{chemin.name} bâtiment {b['index']} : seuils DH {lu_dh['traits']}")
                    verifier(len(lu_dh["lignes"]) == len(g_dh), f"{chemin.name} bâtiment {b['index']} : tableau DH")
                    # Couleurs : jaune du HUB au moins chaud, orange foncé au plus chaud, une teinte par valeur de DH
                    teintes = dict(zip([g["dh"] for g in g_dh], lu_dh["couleurs"]))
                    attendu_t = {min(teintes): "#FDB80B", max(teintes): "#C25010"} if len(teintes) > 1 else {k: "#FDB80B" if k <= 350 else "#C25010" for k in teintes}
                    verifier(all(teintes[k] == c for k, c in attendu_t.items()) and len(set(teintes.values())) == len(teintes),
                             f"{chemin.name} bâtiment {b['index']} : couleurs DH {teintes}")
                    cadre = page.text_content("[data-graphique=contributeurs] .legende-cadre")
                    verifier(all(t in cadre for t in ("composants + chantier", "Composants", "Chantier", "Seuil Ic construction")),
                             f"{chemin.name} bâtiment {b['index']} : cadre de la légende incomplet ({cadre})")
                    hors_cadre = page.text_content("[data-graphique=contributeurs] .legende-contributeurs").replace(cadre, "")
                    verifier("Énergie" in hors_cadre and "Eau" in hors_cadre, f"{chemin.name} bâtiment {b['index']} : énergie et eau hors du cadre")
                    nb_traits = page.evaluate("""() => document.querySelector('[data-graphique=contributeurs] .graphique').layout.shapes
                        .filter(s => s.line && s.line.color === REGLAGES_GRAPHIQUES.couleur_seuil).length""")
                    verifier(nb_traits == 1,
                             f"{chemin.name} bâtiment {b['index']} : trait du seuil Ic construction absent")
                    verifier(page.locator(".carte-macro").count() == 3, f"{chemin.name} bâtiment {b['index']} : cartes des macro-lots")
                    # Enveloppe : tableau ouvert, une ligne par indicateur et les baies par orientation ;
                    # une réglette par indicateur classé (bâtiment de logement seulement)
                    if b.get("enveloppe"):
                        nb_lignes = page.evaluate("CLASSEMENT_ENVELOPPE.length") + 1
                        verifier(page.locator("[data-graphique=enveloppe] tbody tr").count() == nb_lignes,
                                 f"{chemin.name} bâtiment {b['index']} : lignes du tableau d'enveloppe")
                        verifier(page.evaluate("document.querySelector('[data-graphique=enveloppe] details').open"),
                                 f"{chemin.name} bâtiment {b['index']} : tableau d'enveloppe fermé")
                        logement = bool(b["zones"]) and all(z["logement"] for z in b["zones"])
                        attendues = page.evaluate("""([b, logement]) => logement ? CLASSEMENT_ENVELOPPE.filter(l =>
                            EnveloppeRSET.classer(b.enveloppe.valeurs[l.cle] ?? null, l)).length : 0""", [b, logement])
                        tracees = page.evaluate("""() => { const g = document.querySelector('[data-graphique=enveloppe] .graphique');
                            return g.data && g.data.length ? g.data[0].y.length : 0; }""")
                        verifier(tracees == attendues, f"{chemin.name} bâtiment {b['index']} : réglettes d'enveloppe {tracees} ≠ {attendues}")
                    if i == 0:
                        page.screenshot(path=str(DOSSIER_CAPTURES / (chemin.stem + "_graphiques.png")), full_page=True)
                # Top N réglable
                page.locator(".noeud[data-type=batiment]").first.click()
                champ_n = page.locator("[data-graphique=sous_lots] input")
                champ_n.fill("3")
                champ_n.dispatch_event("change")
                verifier(page.locator("[data-graphique=sous_lots] tbody tr").count() == 3, f"{chemin.name} : top N")
                champ_n.fill("10")
                champ_n.dispatch_event("change")
                page.locator(".noeud[data-type=zone]").first.click()
                verifier(page.locator(".carte-graphique").count() == 9, f"{chemin.name} : graphiques de la zone")
                verifier(lire_dh(page)["barres"] == [g["dh"] for g in page.evaluate("Etat.modele.batiments[0].zones[0].indicateurs.groupes_dh")], f"{chemin.name} : DH de la zone")
                page.locator(".noeud[data-type=parcelle]").first.click()
                verifier(page.locator(".carte-graphique").count() == 0, f"{chemin.name} : pas de graphique pour la parcelle")
                page.click("[data-onglet=synthese]")

                # Synthèse : écart aux seuils en tête, 6 lignes par bâtiment, niveaux = calcul JS
                page.locator(".noeud[data-type=projet]").click()
                verifier(page.locator("#detail > .carte").first.get_attribute("class").find("carte-ecarts") >= 0,
                         f"{chemin.name} : écart aux seuils absent de la tête de la Synthèse")
                verifier(page.locator(".ligne-ecart").count() == 6 * len(modele["batiments"]), f"{chemin.name} : lignes d'écart du projet")
                # DH : le groupe retenu est celui dont le rapport DH / DH max est le plus élevé
                pires = [max(b["indicateurs"]["groupes_dh"], key=lambda g: g["dh"] / g["dh_max"])["nom"] for b in modele["batiments"]]
                lus_dh = page.eval_on_selector_all(".groupe-ecart", "l => l.map(x => x.textContent)")
                verifier(len(lus_dh) == len(pires) and all(n in t for n, t in zip(pires, lus_dh)), f"{chemin.name} : groupes DH retenus {lus_dh}, attendu {pires}")
                niveaux_attendus = page.evaluate("""bs => bs.flatMap(b => CalculsGraphiques.ecartsSeuils(b.indicateurs).map(CalculsGraphiques.niveauMarge))""", modele["batiments"])
                niveaux_lus = page.eval_on_selector_all(".ligne-ecart", "l => l.map(x => x.dataset.niveau)")
                verifier(niveaux_lus == niveaux_attendus, f"{chemin.name} : niveaux d'avertissement affichés")
                page.locator(".noeud[data-type=zone]").first.click()
                verifier(page.locator(".ligne-ecart").count() == 6, f"{chemin.name} : lignes d'écart de la zone")
                page.locator(".noeud[data-type=parcelle]").first.click()
                verifier(page.locator(".ligne-ecart").count() == 0, f"{chemin.name} : pas d'écart pour la parcelle")
                page.locator(".noeud[data-type=projet]").click()
                page.screenshot(path=str(DOSSIER_CAPTURES / (chemin.stem + "_synthese.png")), full_page=True)

                # Éligibilité à la base du HUB : page ouverte depuis les graphiques, puis retour
                page.click("[data-onglet=graphiques]")
                page.locator(".bouton-eligibilite").click()
                nb_bat = page.evaluate("Etat.modele.batiments.length")
                verifier(page.locator(".critere").count() == 2 + 3 * nb_bat + 1, f"{chemin.name} : filtres d'éligibilité affichés")
                verifier(page.locator(".verdict-eligibilite").count() == nb_bat, f"{chemin.name} : verdict par bâtiment")
                verifier(page.locator(".tableau-doublons tbody tr").count() == 19, f"{chemin.name} : champs des doublons")
                verifier(page.locator(".carte-graphique").count() == 0, f"{chemin.name} : graphiques encore affichés sous l'éligibilité")
                page.screenshot(path=str(DOSSIER_CAPTURES / (chemin.stem + "_eligibilite.png")), full_page=True)
                page.get_by_text("Voir les graphiques").click()
                attendre(page, "document.activeElement.classList.contains('bouton-eligibilite')")
                verifier(page.locator(".carte-graphique").count() > 0, f"{chemin.name} : retour aux graphiques")
                page.click("[data-onglet=synthese]")

            print("3 ter. Ic énergie absent : champ de saisie")
            with tempfile.TemporaryDirectory() as tmp:
                arbre = ET.parse(rsee[0])
                perf = arbre.getroot().find("RSEnv/sortie_projet/batiment/indicateur_perf_env")
                perf.remove(perf.find("ic_energie"))
                fichier = Path(tmp) / "sans_energie.xml"
                arbre.write(fichier, encoding="utf-8", xml_declaration=True)
                ouvrir_rsee(page, fichier)
                page.click("[data-onglet=graphiques]")
                page.locator(".noeud[data-type=batiment]").first.click()
                # Logo du HUB (fichier local) sur chaque graphique ; titres et données aux couleurs du HUB
                nb_cartes = page.locator(".carte-graphique").count()
                verifier(nb_cartes > 0 and page.locator(".carte-graphique > img.logo-hub").count() == nb_cartes, "logo du HUB absent d'un graphique")
                attendre(page, "[...document.querySelectorAll('.logo-hub')].every(i => i.complete)")
                verifier(page.evaluate("[...document.querySelectorAll('.logo-hub')].every(i => i.naturalWidth > 0 && i.clientHeight === 86 && getComputedStyle(i).zIndex === '5')"), "logo du HUB non chargé ou mauvaise taille")
                couleurs = page.evaluate("""() => {
                    const style = (s) => getComputedStyle(document.querySelector(s));
                    return [style('.carte-graphique > h3').color, style('.donnees-graphique summary').color,
                            style('.donnees-graphique thead th').backgroundColor, style('.donnees-graphique thead th').color];
                }""")
                verifier(couleurs == ["rgb(0, 0, 0)", "rgb(0, 0, 0)", "rgb(255, 192, 0)", "rgb(0, 0, 0)"], f"couleurs du HUB : {couleurs}")
                # Seul le logo du HUB (0.9.9) est un lien dans l'en-tête ; titre et logo de l'appli ne le sont pas
                verifier(page.locator(".entete a:not(.logo-hub-entete)").count() == 0, "logo ou titre cliquable dans l'en-tête")
                lien_hub = page.locator(".pied a", has_text="HUB Bas Carbone")
                verifier(lien_hub.get_attribute("href") == "https://www.ifpeb.fr/travaux/le-hub-des-prescripteurs-bas-carbone/", "lien du HUB dans le pied de page")
                champ = page.locator("[data-graphique=contributeurs] .parametre-graphique input")
                verifier(champ.count() == 1, "pas de champ de saisie quand l'Ic énergie manque")
                champ.fill("123")
                champ.dispatch_event("change")
                texte_carte = page.inner_text("[data-graphique=contributeurs]")
                verifier("saisi à la main" in texte_carte, "mention de la valeur saisie absente")
                verifier("123" in page.text_content("[data-graphique=contributeurs] table"), "valeur saisie absente du tableau")

                # Export (0.9.22) : un bouton PNG par graphique tracé, un bouton CSV par tableau
                nb_traces = page.locator(".graphique.avec-trace").count()
                nb_tableaux = page.locator(".donnees-graphique").count()
                verifier(page.locator(".bouton-export:visible", has_text="PNG").count() == nb_traces, "boutons d'export PNG")
                verifier(page.locator(".bouton-export:visible", has_text="CSV").count() == nb_tableaux, "boutons d'export CSV")
                with page.expect_download() as telechargement:
                    page.locator("[data-graphique=contributeurs] .bouton-export", has_text="CSV").click()
                dl = telechargement.value
                texte = Path(dl.path()).read_bytes().decode("utf-8")
                verifier(dl.suggested_filename == "sans_energie_contributeurs_" + page.evaluate("ExportGraphiques.nomFichier([Etat.modele.batiments[0].nom], 'csv')"),
                         f"nom du CSV exporté : {dl.suggested_filename}")
                verifier(texte.startswith("\ufeffGraphique;Répartition de l'impact carbone par contributeur"), "en-tête du CSV exporté")
                lignes_csv = texte.split("\r\n")
                entete = lignes_csv.index(";" + ";".join(page.eval_on_selector_all("[data-graphique=contributeurs] thead th", "t => t.map(x => x.textContent)")[1:]))
                ligne_bat = lignes_csv[entete + 1].split(";")
                verifier(ligne_bat[3] == "123", f"Ic énergie saisi dans le CSV : {ligne_bat}")
                verifier(all(re.fullmatch(r"-?\d+(,\d+)?%?|", c) for c in ligne_bat[1:]), f"nombres du CSV illisibles par Excel : {ligne_bat}")
                # Cellules : séparateurs de milliers retirés, « – » vide, point-virgule protégé
                cellules = page.evaluate(r"""() => ExportGraphiques.texteCSV({ titre: 'T', id: 'x' },
                    { tableau: { colonnes: ['a', 'b', 'c', 'd'], lignes: [['1\u202f234,5', '\u2212 12 %', '\u2013', 'x;y']] } },
                    { vue: 'V', fichier: 'F' }).split('\r\n')[5]""")
                verifier(cellules == '1234,5;-12%;;"x;y"', f"cellules du CSV : {cellules}")
                with page.expect_download() as telechargement:
                    page.locator("[data-graphique=natures] .bouton-export", has_text="PNG").click()
                png = Path(telechargement.value.path()).read_bytes()
                largeur_png, hauteur_png = int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big")
                largeur_ecran = page.evaluate("document.querySelector('[data-graphique=natures] .graphique').clientWidth")
                verifier(png[:8] == b"\x89PNG\r\n\x1a\n" and largeur_png == 2 * (largeur_ecran + 2 * 24) and hauteur_png > 2 * 600,
                         f"image PNG exportée : {largeur_png} × {hauteur_png}")
                verifier(page.locator(".erreur-export").count() == 0, "erreur pendant l'export")
                page.click("[data-onglet=synthese]")

            print("3 quater. Lots à 0 : non renseigné sans phases")
            verifier(nb_lots_nuls > 0, "aucun RSEE de test avec tous les lots à 0")
            with tempfile.TemporaryDirectory() as tmp:
                arbre = ET.parse(rsee[0])
                for lot in arbre.getroot().findall("RSEnv/sortie_projet/batiment/contributeur/composant/lot"):
                    for el in [lot, *lot.findall("sous_lot")]:
                        el.find("ic").text = "0"
                        el.remove(el.find("indicateur_co2_dynamique"))
                fichier = Path(tmp) / "sans_phases.xml"
                arbre.write(fichier, encoding="utf-8", xml_declaration=True)
                ouvrir_rsee(page, fichier)
                page.click("[data-onglet=composants]")
                page.locator(".noeud[data-type=batiment]").first.click()
                verifier("n'est pas renseigné" in page.inner_text("#detail"), "sans phases : mention « non renseigné » absente")
                verifier(all(l[1] == "–" and l[2] == "–" for l in lire_ic_lots(page)), "sans phases : une valeur est affichée")
                page.click("[data-onglet=synthese]")

            print("3 quater bis. Estimation des seuils des jalons : précision annoncée")
            precision = page.evaluate("REGLAGES_SEUILS.precision_estimation")
            ecarts_estimation = []
            for chemin in rsee:
                if b"<ic_construction_max_2025>" not in chemin.read_bytes():
                    continue
                ouvrir_rsee(page, chemin)
                ecarts_estimation += page.evaluate("""() => Etat.modele.batiments.flatMap(b => b.zones.map(z => [z, b.zones])).flatMap(([z, zones]) => {
                    const e = CalculSeuils.estimerJalonsZone(z, zones);
                    return e ? INDICATEURS.jalons.map(a => (e.seuils[a] / z.indicateurs["ic_construction_max_" + a] - 1) * 100) : [];
                })""")
            verifier(bool(ecarts_estimation), "aucune zone de test pour mesurer la précision de l'estimation")
            if ecarts_estimation:
                print(f"   écarts de l'estimation : {min(ecarts_estimation):+.1f} % à {max(ecarts_estimation):+.1f} % sur {len(ecarts_estimation)} seuils")
                verifier(precision["ecart_min"] <= min(ecarts_estimation) and max(ecarts_estimation) <= precision["ecart_max"],
                         f"précision annoncée ({precision['ecart_min']} à {precision['ecart_max']} %) dépassée : "
                         f"{min(ecarts_estimation):+.1f} à {max(ecarts_estimation):+.1f} %")

            print("   affichage de l'estimation")
            estimables = [c for c in rsee if b"<ic_construction_max_2025>" not in c.read_bytes()]
            if estimables:
                ouvrir_rsee(page, estimables[0])
                page.click("[data-onglet=indicateurs]")
                page.locator(".noeud[data-type=batiment]").first.click()
                ind0 = page.evaluate("Etat.modele.batiments[0].indicateurs")
                if page.evaluate("ind => EvaluationIndicateurs.niveauJalons(ind).estime", ind0):
                    note = page.locator(".note-estimation")
                    verifier(note.count() == 1 and not note.evaluate("d => d.open") and "relève le seuil" not in page.inner_text("#detail"),
                             f"{estimables[0].name} : note d'estimation non repliée par défaut")
                    note.locator("summary").click()
                    verifier("relève le seuil" in note.inner_text(), f"{estimables[0].name} : note d'estimation vide une fois dépliée")
                    texte_e = page.inner_text("#detail")
                    verifier("Seuils des jalons estimés : le RSEE ne les donne pas" in texte_e and "Mi DED" in texte_e and "(estimation)" in texte_e,
                             f"{estimables[0].name} : estimation non signalée")
                    jalon_rsee = ind0["ic_construction_max_estime"]["jalon_rsee"]
                    for k in range(page.locator(".marche").count()):
                        m = page.locator(".marche").nth(k)
                        est_rsee = m.locator(".marche-jalon").inner_text().startswith(f"RE{jalon_rsee}")
                        verifier(("≈" in m.inner_text()) != est_rsee, f"{estimables[0].name} : marche {k} mal marquée (estimée ou RSEE)")
                page.click("[data-onglet=synthese]")

            print("3 quater ter. Jalon du PC après 2024 : seuils Ic du jalon")
            avec_jalons = [c for c in rsee if b"<ic_construction_max_2025>" in c.read_bytes()]
            sans_jalons = [c for c in rsee if b"<ic_construction_max_2025>" not in c.read_bytes()]
            verifier(bool(avec_jalons) and bool(sans_jalons), "RSEE de test avec et sans seuils par jalon")
            with tempfile.TemporaryDirectory() as tmp:
                cas_jalons = [(avec_jalons[0], "2026-03-15", 2025), (avec_jalons[0], "2032-09-01", 2031), (sans_jalons[0], "2029-06-01", 2028)]
                for source, date_pc, jalon in cas_jalons if avec_jalons and sans_jalons else []:
                    arbre = ET.parse(source)
                    op = arbre.getroot().find("Datas_Comp/donnees_generales/operation")
                    (op.find("date_depot_PC") if op.find("date_depot_PC") is not None else ET.SubElement(op, "date_depot_PC")).text = date_pc
                    fichier = Path(tmp) / f"pc_{jalon}_{source.name}"
                    print(" -", fichier.name)
                    arbre.write(fichier, encoding="utf-8", xml_declaration=True)
                    ouvrir_rsee(page, fichier)
                    verifier(page.evaluate("Etat.modele.jalon.annee") == jalon, f"{fichier.name} : jalon {page.evaluate('Etat.modele.jalon.annee')}")
                    for b in page.evaluate("Etat.modele.batiments.map(b => b.indicateurs)"):
                        ev = page.evaluate("ind => EvaluationIndicateurs.evaluerTout(ind).slice(0, 2).map(e => [e.seuil, e.seuil_jalon, e.jalon_absent])", b)
                        if source in avec_jalons:
                            attendu_s = [[b[f"ic_construction_max_{jalon}"], jalon, False], [b[f"ic_energie_max_{min(jalon, 2028)}"], jalon, False]]
                        else:
                            attendu_s = [[b.get("ic_construction_max"), None, True], [b.get("ic_energie_max"), None, True]]
                        verifier(ev == attendu_s, f"{fichier.name} : seuils Ic {ev}, attendu {attendu_s}")
                    page.click("[data-onglet=indicateurs]")
                    page.locator(".noeud[data-type=batiment]").first.click()
                    texte_i = page.inner_text("#detail")
                    verifier(f"Jalon applicable : RE{jalon}" in texte_i, f"{fichier.name} : jalon applicable absent de l'onglet Indicateurs")
                    titres = page.eval_on_selector_all("#detail .titre-bloc", "t => t.map(e => e.textContent)")
                    verifier(titres.index("Jalons RE2020") < titres.index("Calcul des seuils") if "Jalons RE2020" in titres else False,
                             f"{fichier.name} : section des jalons absente ou après le calcul des seuils ({titres})")
                    if source in avec_jalons:
                        verifier(f"(RE{jalon})" in texte_i and "Niveau atteint" in texte_i, f"{fichier.name} : seuil du jalon ou niveau atteint absent")
                        verifier(page.locator(".marches-jalons .marche").count() == 4, f"{fichier.name} : échelle des jalons incomplète")
                        b0 = page.evaluate("Etat.modele.batiments[0].indicateurs")
                        atteint = page.evaluate("ind => EvaluationIndicateurs.niveauJalons(ind).atteint", b0)
                        marque = page.locator(".marche.atteint .marche-jalon")
                        verifier((marque.count() == 0) if atteint is None else marque.inner_text().startswith(f"RE{atteint}"),
                                 f"{fichier.name} : marche du niveau atteint ({atteint})")
                    else:
                        verifier(f"Seuil de RE{jalon} absent du RSEE" in texte_i, f"{fichier.name} : absence du seuil du jalon non signalée")
                    verifier(f"RE{jalon}" in page.inner_text(".noeud[data-type=projet]"), f"{fichier.name} : jalon absent du bloc du projet dans l'arborescence")
                    page.screenshot(path=str(DOSSIER_CAPTURES / f"_jalon_{jalon}.png"), full_page=True)
                    page.click("[data-onglet=informations]")
                    page.locator(".noeud[data-type=projet]").click()
                    verifier(re.search(rf"Jalon RE2020 applicable\s+RE{jalon}", page.inner_text("#detail")) is not None,
                             f"{fichier.name} : jalon absent de l'onglet Informations")
                    page.click("[data-onglet=synthese]")

            print("3 quinquies. RSET seul : bâtiments, zones et DH lus dans le RSET")
            with tempfile.TemporaryDirectory() as tmp:
                for chemin in rsee:
                    arbre = ET.parse(chemin)
                    racine_xml = arbre.getroot()
                    if racine_xml.find("RSET/Entree_Projet/Batiment_Collection/Batiment") is None:
                        continue
                    _, _, groupes_ref = indicateurs_reference(racine_xml)
                    racine_xml.remove(racine_xml.find("RSEnv"))
                    fichier = Path(tmp) / ("rset_" + chemin.name)
                    print(" -", fichier.name)
                    arbre.write(fichier, encoding="utf-8", xml_declaration=True)
                    ouvrir_rsee(page, fichier)
                    m = page.evaluate("""() => ({ rset: Etat.modele.rset_seul, alertes: Etat.modele.alertes,
                        zones_rset: [...Etat.modele.batiments.flatMap(b => b.zones.map(z => z.index))],
                        groupes: Etat.modele.batiments.flatMap(b => b.zones.flatMap(z => z.indicateurs.groupes_dh.map(g =>
                            ({ index: g.index, batiment: g.batiment, zone: g.zone, dh: g.dh, dh_max: g.dh_max })))) })""")
                    verifier(m["rset"] is True, f"{chemin.name} sans RSEnv : non reconnu comme RSET seul")
                    verifier(page.inner_text("#info-fichier").startswith("RSET · "), f"{chemin.name} sans RSEnv : type absent de la ligne du fichier")
                    verifier(page.text_content("#titre-arbre") == "Arborescence du RSET", f"{chemin.name} sans RSEnv : titre de l'arborescence")
                    zones_entree = [z.findtext("Index") for z in racine_xml.findall("RSET/Entree_Projet/Batiment_Collection/Batiment/Zone_Collection/Zone")]
                    verifier(m["zones_rset"] == zones_entree, f"{chemin.name} sans RSEnv : zones {m['zones_rset']} au lieu de {zones_entree}")
                    attendus = [{k: g[k] for k in ("index", "batiment", "zone", "dh", "dh_max")} for g in groupes_ref if g["zone"] in zones_entree]
                    comparer(m["groupes"], attendus, f"{chemin.name} sans RSEnv : groupes DH")
                    verifier(any(a.startswith("RSET seul") for a in m["alertes"]), f"{chemin.name} sans RSEnv : alerte RSET seul absente")
                    # Entrées et sorties du RSET concordent dans tous les RSEE de test : aucun rattachement à vérifier
                    verifier(not any("rattachés aux zones" in a for a in m["alertes"]), f"{chemin.name} sans RSEnv : alerte de rattachement inutile")
                    page.click("[data-onglet=informations]")
                    verifier(page.locator(".niveau-groupe").count() == sum(len(g) for g in groupes_zones_reference(racine_xml).values()),
                             f"{chemin.name} sans RSEnv : groupes du schéma")
                    for onglet in ("synthese", "informations", "indicateurs", "composants", "graphiques"):
                        page.click(f"[data-onglet={onglet}]")
                        for k in range(page.locator(".noeud").count()):
                            page.locator(".noeud").nth(k).click()
                    page.click("[data-onglet=synthese]")
                    page.locator(".noeud[data-type=projet]").click()
                page.screenshot(path=str(DOSSIER_CAPTURES / "_rset_seul.png"), full_page=True)

                # RSEE complet, puis RSEnv seul (RSEE privé de son RSET) : type annoncé
                ouvrir_rsee(page, rsee[0])
                verifier(page.inner_text("#info-fichier").startswith("RSEE · "), "RSEE : type absent de la ligne du fichier")
                verifier(page.text_content("#titre-arbre") == "Arborescence du RSEE", "RSEE : titre de l'arborescence")
                arbre = ET.parse(rsee[0])
                arbre.getroot().remove(arbre.getroot().find("RSET"))
                fichier = Path(tmp) / "rsenv_seul.xml"
                arbre.write(fichier, encoding="utf-8", xml_declaration=True)
                ouvrir_rsee(page, fichier)
                verifier(page.evaluate("Etat.modele.type_fichier") == "RSEnv", "RSEnv seul : type du fichier")
                verifier(page.inner_text("#info-fichier").startswith("RSEnv · "), "RSEnv seul : type absent de la ligne du fichier")
                verifier(page.text_content("#titre-arbre") == "Arborescence du RSEnv", "RSEnv seul : titre de l'arborescence")
                page.click("[data-onglet=informations]")
                verifier(page.locator(".niveau-zone").count() > 0 and page.locator(".niveau-groupe").count() == 0
                         and "Zone sans groupe" in page.inner_text(".carte-organisation"), "RSEnv seul : schéma sans groupe, avec sa note")
                verifier(page.locator(".badge-groupes").count() == 0, "RSEnv seul : nombre de groupes affiché à tort")
                page.click("[data-onglet=synthese]")

        print("4. Messages d'erreur")
        msg = page.evaluate("REGLAGES.messages")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            cas = {
                "pas_xml.xml": (b"ceci n'est pas du XML", msg["xml_invalide"]),
                "autre.xml": (b"<?xml version='1.0'?><racine/>", msg["racine"]),
                "rset_seul.xml": (b"<projet><Datas_Comp/><RSET/></projet>", msg["rset_seul"]),
                "notes.txt": (b"<projet><RSEnv><entree_projet/></RSEnv></projet>", msg["extension"]),
            }
            tampon = io.BytesIO()
            with zipfile.ZipFile(tampon, "w") as z:
                z.writestr("rsee.xml", "<projet/>")
            cas["archive.xml"] = (tampon.getvalue(), msg["zip"])  # zip renommé : détecté par signature
            cas["archive.zip"] = (tampon.getvalue(), msg["zip"])
            for nom, (contenu, attendu) in cas.items():
                (tmp / nom).write_bytes(contenu)
                page.set_input_files("#selecteur", str(tmp / nom))
                page.wait_for_selector("#message:not([hidden])")
                verifier(page.inner_text("#message") == attendu, f"{nom} : message inattendu")
                verifier(page.locator(".noeud").count() == 0, f"{nom} : arborescence non vidée")
                verifier("Lecture locale" in page.inner_text("#info-fichier"), f"{nom} : ancien fichier encore affiché")
                verifier(page.text_content("#titre-arbre") == "Arborescence", f"{nom} : titre de l'arborescence non réinitialisé")
            page.screenshot(path=str(DOSSIER_CAPTURES / "_erreur.png"))

        print("4 bis. Accès direct à l'éligibilité (index.html?eligibilite)")
        directe = navigateur.new_page(viewport={"width": LARGEUR_ECRAN, "height": 900})
        directe.on("pageerror", lambda e: messages_console.append(str(e)))
        directe.goto((RACINE / "index.html").as_uri() + "?eligibilite")
        verifier(directe.evaluate("document.getElementById('selecteur').accept") == "", "accès direct : sélection limitée aux .xml")
        complet = rsee_dh(entrees_dh, sorties_dh).encode()
        with tempfile.TemporaryDirectory() as tmp:
            for nom, contenu, verdict, raison in [
                ("etude.pdf", b"%PDF-1.7", "Fichier non chargé", msg["extension"]),
                ("complet.xml", complet, None, "Les deux parties sont dans le fichier."),
                ("pdf_renomme.xml", b"%PDF-1.7", "Fichier non chargé", msg["xml_invalide"]),
                ("archive.zip", b"PK\x03\x04", "Fichier non chargé", msg["zip"]),
                ("rsenv_seul.xml", mini_rsee("x").encode(), "Fichier non chargé", "RSET absent"),
                ("complet_2.xml", complet, None, "Les deux parties sont dans le fichier."),
            ]:
                (Path(tmp) / nom).write_bytes(contenu)
                directe.set_input_files("#selecteur", str(Path(tmp) / nom))
                attendre(directe, f"document.querySelector('#detail .critere-detail')?.textContent.startsWith('{nom}')")
                verifier(raison in directe.inner_text("#detail"), f"accès direct, {nom} : raison absente")
                verifier((directe.locator(".verdict-eligibilite").first.inner_text() == "Fichier non chargé") == (verdict is not None),
                         f"accès direct, {nom} : verdict")
                verifier(directe.text_content("#titre-detail") == "Éligibilité" and directe.is_hidden("#message"), f"accès direct, {nom} : titre ou message")
                if nom == "etude.pdf":
                    directe.screenshot(path=str(DOSSIER_CAPTURES / "_eligibilite_refus.png"))
            directe.get_by_text("Voir les graphiques").click()
            attendre(directe, "document.querySelector('.carte-graphique')")
            verifier(directe.get_attribute("[data-onglet=graphiques]", "aria-current") == "page", "accès direct : onglet HUB non activé")
            verifier("eligibilite" not in directe.url, f"accès direct : adresse gardée après « Voir les graphiques » ({directe.url})")
            # Un onglet choisi fait quitter l'accès direct : adresse, zone d'import et fichier suivant
            for fichier_ouvert in (False, True):
                directe.goto((RACINE / "index.html").as_uri() + "?eligibilite")
                if fichier_ouvert:
                    directe.set_input_files("#selecteur", str(Path(tmp) / "complet.xml"))
                    attendre(directe, "document.querySelector('.critere')")
                directe.click("[data-onglet=synthese]")
                verifier(directe.url == (RACINE / "index.html").as_uri(), f"accès direct quitté : adresse {directe.url}")
                verifier(directe.locator(".critere").count() == 0, "accès direct quitté : éligibilité encore affichée")
                verifier(directe.evaluate("document.getElementById('selecteur').accept").startswith(".xml")
                         and directe.text_content("#bouton-ouvrir") == "Ouvrir un RSEE", "accès direct quitté : zone d'import non rétablie")
                verifier(directe.text_content("#texte-depot").strip() == ("complet.xml" if fichier_ouvert else "Glissez ici un fichier RSEE (.xml)…"),
                         "accès direct quitté : texte de la zone de dépôt")
                directe.set_input_files("#selecteur", str(Path(tmp) / "complet_2.xml"))
                attendre(directe, "Etat.modele?.fichier === 'complet_2.xml'")
                verifier(directe.text_content("#titre-detail") == "Synthèse", "accès direct quitté : le fichier suivant revient à l'éligibilité")
        directe.close()

        if rsee:
            # Capture en largeur téléphone
            page.set_viewport_size({"width": 390, "height": 844})
            page.set_input_files("#selecteur", str(rsee[0]))
            page.wait_for_selector(".noeud")
            page.locator(".noeud[data-type=batiment]").first.click()
            page.screenshot(path=str(DOSSIER_CAPTURES / "_telephone.png"), full_page=True)
            largeur = page.evaluate("document.documentElement.scrollWidth")
            verifier(largeur <= 390, f"défilement horizontal en largeur téléphone ({largeur}px)")
            # Une seule colonne sur téléphone, quel que soit l'onglet (le détail occupe toute la largeur)
            for onglet in ("synthese", "informations", "indicateurs", "composants", "graphiques"):
                page.click(f"[data-onglet={onglet}]")
                largeur_detail = page.evaluate("document.getElementById('detail').getBoundingClientRect().width")
                if onglet == "informations":
                    page.locator(".carte-organisation").screenshot(path=str(DOSSIER_CAPTURES / "_telephone_organisation.png"))
                    largeur = page.evaluate("document.documentElement.scrollWidth")
                    verifier(largeur <= 390, f"défilement horizontal du schéma sur téléphone ({largeur}px)")
                verifier(largeur_detail >= 300, f"onglet {onglet} : panneau de détail trop étroit sur téléphone ({largeur_detail:.0f}px)")
            page.screenshot(path=str(DOSSIER_CAPTURES / "_telephone_graphiques_projet.png"), full_page=True)
            page.locator(".noeud[data-type=batiment]").first.click()
            page.screenshot(path=str(DOSSIER_CAPTURES / "_telephone_graphiques.png"), full_page=True)
            largeur = page.evaluate("document.documentElement.scrollWidth")
            verifier(largeur <= 390, f"défilement horizontal dans les graphiques sur téléphone ({largeur}px)")

        verifier(not messages_console, "erreurs JavaScript : " + " | ".join(messages_console))

        print("6. CSP : la page ne peut rien envoyer")
        directive = page.evaluate("""() => new Promise((fin) => {
            document.addEventListener('securitypolicyviolation', (e) => fin(e.effectiveDirective), { once: true });
            fetch('https://exemple.invalid/').catch(() => {});
        })""")
        verifier(directive == "connect-src", f"connexion non bloquée par la CSP ({directive})")
        navigateur.close()

    print()
    print(f"{nb_controles} contrôles :", "OK" if not erreurs else f"{len(erreurs)} échec(s)")
    sys.exit(1 if erreurs else 0)


if __name__ == "__main__":
    main()
