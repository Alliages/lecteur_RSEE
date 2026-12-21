"""
lecteur_RSEE — valeurs de référence

Extraction indépendante (Python, bibliothèque standard) des valeurs que
l'interface doit afficher, pour comparaison avec js/lecture.js.
Écrit volontairement sans reprendre le code JS : deux lectures distinctes
du même fichier doivent donner le même résultat.

Usage : python tests/reference.py chemin/vers/fichier.xml
"""

import json
import re
import sys
import xml.etree.ElementTree as ET


def nombre(el, chemin):
    """Nombre au bout du chemin, ou None si absent / vide / non numérique."""
    t = el.findtext(chemin) if el is not None else None
    if t is None or t.strip() == "":
        return None
    try:
        return float(t.strip().replace(",", "."))
    except ValueError:
        return None


def entier(t):
    """Entier lu dans un texte, ou None."""
    return int(float(t)) if t else None


def texte(el, chemin):
    """Texte au bout du chemin, blancs internes réduits à une espace, ou None."""
    t = el.findtext(chemin) if el is not None else None
    t = " ".join(t.split()) if t else ""
    return t or None


def compter(el, balise):
    return 0 if el is None else sum(1 for _ in el.iter(balise))


def feuilles(el):
    """Feuilles directes d'un élément -> {balise: nombre ou None}."""
    if el is None:
        return {}
    res = {}
    for c in el:
        if len(c) == 0:
            res[c.tag] = nombre(c, ".")
    return res


def indicateurs_reference(racine):
    """Indicateurs par index de bâtiment et de zone (RSEnv + RSET) et DH par groupe."""
    bat, zon = {}, {}
    for b in racine.findall("RSEnv/sortie_projet/batiment"):
        bat.setdefault(texte(b, "index"), {}).update(feuilles(b.find("indicateur_perf_env")))
        for z in b.findall("zone"):
            zon.setdefault(texte(z, "index"), {}).update(feuilles(z.find("indicateur_perf_env")))

    sortie = "RSET/Sortie_Projet/"
    for b in racine.findall(sortie + "Sortie_Batiment_B_Collection/Sortie_Batiment_B"):
        bat.setdefault(texte(b, "Index"), {}).update(bbio=nombre(b, "O_Bbio_pts_annuel"), bbio_max=nombre(b, "O_Bbio_Max"))
        for z in b.findall("Sortie_Zone_B_Collection/Sortie_Zone_B"):
            zon.setdefault(texte(z, "Index"), {}).update(bbio=nombre(z, "O_Bbio_pts_annuel"), bbio_max=nombre(z, "O_Bbio_Max"))
    champs_c = {"cep": "O_Cep_annuel", "cep_max": "O_Cep_Max", "cep_nr": "O_Cep_nr_annuel", "cep_nr_max": "O_Cep_nr_Max",
                "cef": "O_Cef_annuel"}
    # Postes d'énergie finale (mobilier compris, hors Cef)
    postes_cef = ("ch", "fr", "ecs", "ecl", "auxvent", "auxdist", "deplacement", "mobilier")

    def valeurs_c(e):
        v = {k: nombre(e, b) for k, b in champs_c.items()}
        v["cef_postes"] = {p: nombre(e, f"O_Cef_imp_{p}_annuel") for p in postes_cef}
        return v

    for b in racine.findall(sortie + "Sortie_Batiment_C_Collection/Sortie_Batiment_C"):
        bat.setdefault(texte(b, "Index"), {}).update(valeurs_c(b))
        for z in b.findall("Sortie_Zone_C_Collection/Sortie_Zone_C"):
            zon.setdefault(texte(z, "Index"), {}).update(valeurs_c(z))

    inconfort = {texte(g, "Index") for g in racine.findall(sortie + "Groupe_Inconf_Collection/Sortie_Groupe_D")}
    groupes = []
    for b in racine.findall(sortie + "Sortie_Batiment_D_Collection/Sortie_Batiment_D"):
        for z in b.findall("Sortie_Zone_D_Collection/Sortie_Zone_D"):
            for g in z.findall("Sortie_Groupe_D_Collection/Sortie_Groupe_D"):
                groupes.append({
                    "index": texte(g, "Index"), "batiment": texte(b, "Index"), "zone": texte(z, "Index"),
                    "dh": nombre(g, "O_NbDegresHeures"), "dh_max": nombre(g, "O_NbDegresHeures_max"),
                    "inconfort": texte(g, "Index") in inconfort,
                    "nb_h_inconf": nombre(g, "O_Nb_h_inconf"),
                    "nb_h_inconf_1": nombre(g, "O_Nb_h_inconf_1"),
                    "nb_h_inconf_2": nombre(g, "O_Nb_h_inconf_2"),
                })
    return bat, zon, groupes


# Jalons RE2020 : année de dépôt du PC -> jalon ; Ic énergie sans jalon 2031 (seuil 2028 ensuite)
JALONS = (2022, 2025, 2028, 2031)
DERNIER_JALON_ENERGIE = 2028


def jalon_reference(date_pc):
    """Jalon applicable d'après la date de dépôt du PC, ou None."""
    if not date_pc or not date_pc[:4].isdigit():
        return None
    annee = int(date_pc[:4])
    jalon = max([j for j in JALONS if j <= annee], default=JALONS[0])
    return {"annee": jalon, "date": date_pc, "par_defaut": date_pc[:10] == "2022-01-01"}


def seuil_jalon_reference(ind, cle, annee):
    """Seuil Ic d'un jalon lu dans le RSEE (balise <cle>_max_<année>), None si absent ou nul."""
    if cle == "ic_energie":
        annee = min(annee, DERNIER_JALON_ENERGIE)
    s = ind.get(f"{cle}_max_{annee}")
    return s if s else None


# Ic construction max moyen par jalon (arrêté du 4 août 2021) : usages connus par leur code,
# les autres retrouvés par la valeur du RSEE (séries identiques regroupées)
MAXMOYEN_CODES = {"1": (640, 530, 475, 415), "2": (740, 650, 580, 490), "3": (980, 810, 710, 600)}
MAXMOYEN_SERIES = [(640, 530, 475, 415), (740, 650, 580, 490), (980, 810, 710, 600), (900, 770, 680, 590),
                   (None, 940, 785, 630), (None, 940, 790, 640), (None, 820, 680, 540), (None, 950, 780, 630),
                   (None, 800, 670, 540), (None, 1050, 900, 750), (None, 880, 760, 620), (None, 1120, 950, 780),
                   (None, 840, 695, 550), (None, 900, 760, 620)]
PRODUIT_IC = ("micombles", "misurf", "misurf_moy", "misurf_tot")
# Ic DED au-delà duquel Mi DED s'applique, par série de max moyens (usages qui ont un seuil RE2022)
SEUIL_DED = {MAXMOYEN_SERIES[0]: 370, MAXMOYEN_SERIES[1]: 250, MAXMOYEN_SERIES[2]: 275, MAXMOYEN_SERIES[3]: 300}


def estimation_zone_reference(zone, usage, sref_usage, logements_usage, ic_lot13):
    """Seuils estimés {année: seuil} d'une zone : max moyen, Mi DED, Mi PV et Mi surf (logement collectif)
    de chaque jalon, écrits à partir de l'annexe R. 172-4. Seulement si le RSEE donne le seuil RE2022 :
    les autres départs sont contrôlés sur des cas chiffrés (tests/test_lecture.py, 2 septies bis)."""
    seuil, ded = zone["indicateurs"].get("ic_construction_max"), zone["indicateurs"].get("ic_ded")
    coefs = zone["coefficients"]["ic_construction"]
    if not seuil or seuil <= 0 or ded is None:
        return None
    moyen = coefs.get("ic_construction_maxmoyen") or None
    serie = MAXMOYEN_CODES.get(usage)
    if serie is None or (moyen is not None and moyen != serie[0]):
        serie = next((x for x in MAXMOYEN_SERIES if moyen and x[0] == moyen), None)
        if serie is None:
            return None
    k = 1 + sum(coefs.get(c) or 0 for c in PRODUIT_IC)
    fixe = seuil - serie[0] * k - (coefs.get("mided") or 0) - (coefs.get("mipv") or 0)  # Mi géo, infra, VRD
    pv = coefs.get("mipv") or max(0, ic_lot13 - 20)
    if not coefs.get("mipv"):  # depuis RE2025, l'Ic DED ne compte plus le lot 13
        ded -= zone["impacts_lots"].get("13", {}).get("ic_ded") or 0
    surf_moy = 0
    if serie == MAXMOYEN_CODES["2"]:
        if sref_usage <= 1300:
            k += (-0.104 + 0.8 * sref_usage / 10000) - (-0.169 + 1.3 * sref_usage / 10000)
        if logements_usage and sref_usage / logements_usage <= 40:
            surf_moy = 100 - 2.5 * sref_usage / logements_usage
    penalite = 0.3 * max(0, ded - SEUIL_DED[serie])
    return {2022: seuil,
            2025: serie[1] * k + surf_moy + fixe + pv,
            2028: serie[2] * k + surf_moy + fixe + pv - penalite,
            2031: serie[3] * k + surf_moy + fixe + pv - penalite}


def estimations_reference(racine, batiments):
    """Pose ic_construction_max_estime (seuils seulement) sur les bâtiments et zones sans seuils de jalons."""
    usages = {texte(z, "index"): texte(z, "usage") for z in racine.findall("RSEnv/entree_projet/batiment/zone")}
    # Impact du lot 13 par zone : ic, ou somme des phases quand le logiciel écrit 0
    lots13 = {texte(z, "index"): nombre(l, "ic") or phases_ic(l) or 0
              for z in racine.findall("RSEnv/sortie_projet/batiment/zone")
              for l in z.findall("contributeur/composant/lot") if l.get("ref") == "13"}
    for b in batiments:
        est = []
        for z in b["zones"]:
            meme = [x for x in b["zones"] if usages.get(x["index"]) == usages.get(z["index"])]
            est.append(estimation_zone_reference(z, usages.get(z["index"]), sum(x["sref"] or 0 for x in meme),
                                                 sum(x["nb_logement"] or 0 for x in meme), lots13.get(z["index"], 0)))
        for z, e in zip(b["zones"], est):
            if e and not z["indicateurs"].get("ic_construction_max_2025"):
                z["indicateurs"]["_estime"] = e
        seuil = b["indicateurs"].get("ic_construction_max")
        if (b["indicateurs"].get("ic_construction_max_2025") or not seuil or not b["zones"] or None in est
                or any(not z["sref"] or z["sref"] <= 0 for z in b["zones"])):
            continue
        sref = sum(z["sref"] for z in b["zones"])
        b["indicateurs"]["_estime"] = {
            a: None if any(e[a] is None for e in est) else
            seuil + sum(z["sref"] * (e[a] - z["indicateurs"]["ic_construction_max"]) for z, e in zip(b["zones"], est)) / sref
            for a in JALONS}


def jalons_reference(ind):
    """Niveau atteint : dernier jalon dont l'Ic construction respecte le seuil (lu, sinon estimé), sans trou depuis 2022."""
    respects = []
    estime = not ind.get("ic_construction_max_2025") and "_estime" in ind
    for annee in JALONS:
        ok = []
        for cle in ("ic_construction",):
            s = seuil_jalon_reference(ind, cle, annee)
            if s is None and estime:
                s = ind["_estime"][annee]
            v = ind.get(cle)
            ok.append(None if v is None or s is None else v <= s)
        respects.append(None if None in ok else all(ok))
    disponible = None not in respects
    atteint = None
    if disponible:
        for annee, r in zip(JALONS, respects):
            if not r:
                break
            atteint = annee
    return {"disponible": disponible, "atteint": atteint, "respecte": respects, "estime": estime}


def statuts_reference(ind, groupes, jalon=None):
    """Verdict attendu pour les 6 exigences : 'conforme', 'depasse' ou 'absent'.
    Ic : seuil du jalon du PC quand il dépasse 2022 et que le RSEE le donne."""
    def st(v, s):
        if v is None or s is None:
            return "absent"
        return "conforme" if v <= s else "depasse"

    def seuil_ic(cle):
        if jalon and jalon > JALONS[0]:
            s = seuil_jalon_reference(ind, cle, jalon)
            if s is not None:
                return s
        return ind.get(cle + "_max")
    res = [st(ind.get("ic_construction"), seuil_ic("ic_construction")), st(ind.get("ic_energie"), seuil_ic("ic_energie"))]
    res += [st(ind.get(v), ind.get(s)) for v, s in (("bbio", "bbio_max"), ("cep", "cep_max"), ("cep_nr", "cep_nr_max"))]
    dh = [st(g["dh"], g["dh_max"]) for g in groupes]
    # Un groupe non renseigné empêche de conclure, sauf dépassement sur un autre groupe
    res.append("depasse" if "depasse" in dh else ("absent" if not dh or "absent" in dh else "conforme"))
    return res


def groupes_zones_reference(racine):
    """Groupes décrits par les entrées du RSET, par index de zone."""
    drapeau = lambda g, balise: None if texte(g, balise) is None else nombre(g, balise) == 1
    return {texte(z, "Index"): [{
        "index": texte(g, "Index"), "nom": texte(g, "Name"),
        "surface": nombre(g, "SHAB") or nombre(g, "SU") or None,
        "climatise": drapeau(g, "Is_Climatise"), "categorie": texte(g, "Categorie_CE"),
        "reseau_chaleur": drapeau(g, "Is_Reseau_Ch"),
    } for g in z.findall("Groupe_Collection/Groupe")]
        for z in racine.findall("RSET/Entree_Projet/Batiment_Collection/Batiment/Zone_Collection/Zone")}


def ecarts_sref_reference(racine, tolerance=0.01):
    """Index des zones dont la Sref diffère de plus de 1 % entre RSEnv et RSET (sorties D)."""
    sorties = {texte(z, "Index"): nombre(z, "O_SREF") for z in racine.iter("Sortie_Zone_D")}
    res = []
    for z in racine.findall("RSEnv/entree_projet/batiment/zone"):
        sref, sref_rset = nombre(z, "sref"), sorties.get(texte(z, "index"))
        if sref and sref_rset and abs(sref_rset - sref) / sref > tolerance:
            res.append(texte(z, "index"))
    return res


def lignes_reference(zone):
    """Lignes (composants et services) d'une zone ou d'une parcelle, retrouvées par
    remontée des ancêtres de chaque <donnees_composant> / <donnees_service>
    (méthode distincte du parcours descendant de js/lecture.js).
    Renvoie une liste triée de tuples comparables."""
    if zone is None:  # parcelle sans bloc <contributeur> (rsee.xml)
        return []
    parents = {c: p for p in zone.iter() for c in p}
    res = []
    for d in zone.iter():
        if d.tag not in ("donnees_composant", "donnees_service"):
            continue
        lot = sous_lot = sous_contrib = contrib = None
        e = parents.get(d)
        while e is not None:
            if e.tag == "lot" and lot is None:
                lot = e.get("ref")
            elif e.tag == "sous_lot" and sous_lot is None:
                sous_lot = e.get("ref")
            elif e.tag == "sous_contributeur" and sous_contrib is None:
                sous_contrib = e.get("ref")
            elif parents.get(e) is not None and parents[e].tag == "contributeur":
                contrib = e.tag
            e = parents.get(e)
        q = nombre(d, "quantite")
        res.append((contrib or "", lot or "", sous_lot or "", sous_contrib or "",
                    texte(d, "id_fiche") or "", texte(d, "type_donnees") or "", texte(d, "unite_uf") or "",
                    round(q, 9) if q is not None else None))
    return sorted(res, key=lambda t: tuple("" if x is None else str(x) for x in t))


def impacts_lots_reference(el):
    """{ref lot: {ic, sous_lots: {ref: ic}}} pour le contributeur composants."""
    res = {}
    if el is None:
        return res
    for lot in el.findall("contributeur/composant/lot"):
        res[lot.get("ref")] = {
            "ic": nombre(lot, "ic"),
            "ic_ded": nombre(lot, "ic_ded"),
            "sous_lots": {sl.get("ref"): {"ic": nombre(sl, "ic")} for sl in lot.findall("sous_lot")},
        }
    return res


def informations_reference(racine):
    """Informations générales attendues (onglet Informations)."""
    g = racine.find("Datas_Comp/donnees_generales")
    op = g.find("operation")
    acteurs = []
    for balise, role in (("maitre_ouvrage", "Maître d'ouvrage"), ("maitre_oeuvre", "Maître d'œuvre"), ("BET", "Bureau d'études")):
        for a in g.findall(balise):
            acteurs.append({"role": role, "nom": texte(a, "nom"), "siret": texte(a, "SIRET")})
    return {
        "operation": {
            "num_permis": texte(op, "num_permis"),
            "date_depot_pc": texte(op, "date_depot_PC"),
            "avancement": texte(op, "avancement"),
        },
        "localisation": {
            "cadastre": texte(op, "cadastre/reference_cadastrale"),
            "zone_climatique": texte(op, "zone_climatique"),
            "departement": texte(racine, "RSET/Sortie_Projet/Departement"),
            "zone_sismique": texte(op, "zone_sismique"),
            "altitude": entier(texte(racine, "RSET/Entree_Projet/Simu/Altitude") or texte(op, "altitude")),
            "altitude_datas_comp": entier(texte(op, "altitude")),
        },
        "acteurs": acteurs,
    }


def reference(chemin_fichier, nomenclature=None):
    """Renvoie le dictionnaire des valeurs attendues pour un RSEE."""
    racine = ET.parse(chemin_fichier).getroot()
    generales = racine.find("Datas_Comp/donnees_generales")
    rsenv = racine.find("RSEnv")
    entree = rsenv.find("entree_projet")

    # Noms RSET des bâtiments et des zones
    noms_bat, noms_zone, traversants = {}, {}, {}
    for b in racine.findall("RSET/Entree_Projet/Batiment_Collection/Batiment"):
        noms_bat[texte(b, "Index")] = texte(b, "Name")
        for z in b.findall("Zone_Collection/Zone"):
            noms_zone[texte(z, "Index")] = texte(z, "Name")
            traversants[texte(z, "Index")] = nombre(z, "Is_Traversant")

    logiciels = []
    for l in generales.findall("logiciel"):
        s = " ".join(x for x in (texte(l, "nom"), texte(l, "version")) if x)
        if s and s not in logiciels:
            logiciels.append(s)

    projet = {
        "nom": texte(generales, "operation/nom") or texte(racine, "RSET/Entree_Projet/Name"),
        "num_permis": texte(generales, "operation/num_permis"),
        "commune": texte(generales, "operation/adresse/city"),
        "date_etude": texte(entree, "date_etude"),
        "logiciels": logiciels,
        "version_rsenv": rsenv.get("version"),
        "phase": rsenv.get("phase"),
        "version_rset": texte(racine, "RSET/Entree_Projet/Version"),
    }

    ascenseurs = {texte(b, "Index"): len(b.findall("Ascenseur_Collection/Ascenseur"))
                  for b in racine.findall("RSET/Entree_Projet/Batiment_Collection/Batiment")}
    batiments, refs_inconnues = [], set()
    for b in entree.findall("batiment"):
        zones = []
        for z in b.findall("zone"):
            idx = texte(z, "index")
            contrib = z.find("contributeur")
            zones.append({
                "index": idx,
                "nom": noms_zone.get(idx) or "Zone " + idx,
                "sref": nombre(z, "sref"),
                "n_occ": nombre(z, "n_occ"),
                "nb_logement": nombre(z, "nb_logement"),
                "logement": texte(z, "usage") in ("1", "2"),
                "traversant": None if traversants.get(idx) is None else traversants[idx] == 1,
                "nb_composants": compter(contrib, "donnees_composant"),
                "nb_services": compter(contrib, "donnees_service"),
            })
            if nomenclature is not None:
                for l in z.iter("lot"):
                    if l.get("ref") not in nomenclature["lots"]:
                        refs_inconnues.add("lot " + str(l.get("ref")))
                for s in z.iter("sous_lot"):
                    if s.get("ref") not in nomenclature["sous_lots"]:
                        refs_inconnues.add("sous-lot " + str(s.get("ref")))
        idx = texte(b, "index")
        zones_logement = [z for z in zones if z["logement"]]
        batiments.append({
            "index": idx,
            "nom": texte(b, "nom") or noms_bat.get(idx) or "Bâtiment " + idx,
            "sref": nombre(b, "sref"),
            "nb_composants": sum(z["nb_composants"] for z in zones),
            "nb_services": sum(z["nb_services"] for z in zones),
            "nb_logement": sum(z["nb_logement"] or 0 for z in zones_logement) if zones_logement else None,
            "nb_ascenseurs": ascenseurs.get(idx),
            "zones": zones,
        })

    # Lignes de composants et services, par zone (comparées en multiensemble)
    lignes = {}
    for b in entree.findall("batiment"):
        for z in b.findall("zone"):
            lignes[texte(z, "index")] = lignes_reference(z.find("contributeur"))
    lignes_parcelles = [lignes_reference(p.find("contributeur")) for p in entree.findall("parcelle")]

    # Données administratives (Datas_Comp) et impacts par lot (sortie RSEnv)
    admin_bat = {texte(b, "Index"): b for b in racine.findall("Datas_Comp/batiment_collection/batiment")}
    sortie_bat = {texte(b, "index"): b for b in racine.findall("RSEnv/sortie_projet/batiment")}
    sortie_zone = {texte(z, "index"): z for b in sortie_bat.values() for z in b.findall("zone")}
    for b in batiments:
        a = admin_bat.get(b["index"])
        b["informations"] = {
            "usage_principal": texte(a, "usage_principal"),
            "n_occ": nombre(a, "n_occ"),
            "nb_niv_surface": nombre(a, "nb_niv_surface"),
            "parking_ext": nombre(a, "nb_place_parking_ext"),
        }
        b["impacts_lots"] = impacts_lots_reference(sortie_bat.get(b["index"]))
        for z in b["zones"]:
            z["impacts_lots"] = impacts_lots_reference(sortie_zone.get(z["index"]))
            perf = sortie_zone[z["index"]].find("indicateur_perf_env") if z["index"] in sortie_zone else None
            z["coefficients"] = {
                "ic_construction": feuilles(perf.find("coef_mod_icconstruction")) if perf is not None else {},
                "ic_energie": feuilles(perf.find("coef_mod_icenergie")) if perf is not None else {},
            }

    # Indicateurs : valeurs lues (comparées au modèle JS) et verdicts attendus
    ind_bat, ind_zone, groupes = indicateurs_reference(racine)
    informations = informations_reference(racine)
    jalon = jalon_reference(informations["operation"]["date_depot_pc"])
    statuts, niveaux_jalons = {}, {}
    for b in batiments:
        g_bat = [g for g in groupes if g["batiment"] == b["index"]]
        b["indicateurs"] = dict(ind_bat.get(b["index"], {}), groupes_dh=g_bat)
        statuts[b["index"]] = statuts_reference(b["indicateurs"], g_bat, jalon and jalon["annee"])
        for z in b["zones"]:
            g_zone = [g for g in groupes if g["zone"] == z["index"]]
            z["indicateurs"] = dict(ind_zone.get(z["index"], {}), groupes_dh=g_zone)
    # Niveau atteint (seuils lus, sinon estimés) ; les estimations ne sont pas comparées champ à champ
    estimations_reference(racine, batiments)
    for b in batiments:
        niveaux_jalons[b["index"]] = jalons_reference(b["indicateurs"])
        niveaux_jalons[b["index"]]["seuils_estimes"] = b["indicateurs"].pop("_estime", None)
        for z in b["zones"]:
            z["indicateurs"].pop("_estime", None)

    parcelles = [{
        "surface_parcelle": nombre(p, "surface_parcelle"),
        "surface_veg": nombre(p, "surface_veg"),
        "nb_services": compter(p.find("contributeur"), "donnees_service"),
    } for p in entree.findall("parcelle")]

    return {
        "projet": projet,
        "batiments": batiments,
        "parcelles": parcelles,
        "refs_inconnues": sorted(refs_inconnues),
        "statuts": statuts,
        "niveaux_jalons": niveaux_jalons,
        "jalon": jalon,
        "informations": informations,
        "lignes": lignes,
        "lignes_parcelles": lignes_parcelles,
    }


def phases_ic(el):
    """Somme des phases comptées dans l'Ic (Bexp exclu) d'un élément de sortie."""
    bloc = el.find("indicateur_co2_dynamique") if el is not None else None
    if bloc is None:
        return None
    return sum(float(v.text) for v in bloc.findall("valeur_phase_acv") if v.get("ref") != "Bexp")


def type_lu_reference(type_donnees, nom, id_produit):
    """Code corrigé quand l'identifiant ou le nom contredit le code du logiciel
    (Vizcab : 1/2 = individuelle/collective ; SustainEcho : forfaits en 3, fluides en 6)."""
    nom = (nom or "").lower()
    idp = (id_produit or "").strip()
    est_pep = re.match(r"[A-Z]{4}-[0-9]{5}-V[0-9]", idp) is not None
    est_fdes = idp.startswith("INIES_I") or idp.startswith("INIES_C")
    est_fluide = idp.startswith("INIES_DFLU") or "fluide frigorig" in nom
    # Format 2025 (Pleiades 6.26) : 11/12 = individuelle/collective, 13 = DED, 14 = conventionnelle
    if type_donnees in ("11", "12"):
        return "2" if est_pep else "1"
    if type_donnees == "13":
        return "6" if "forfaitaire" in nom else "3"
    if type_donnees == "14":
        return "5" if est_fluide else "6"
    if type_donnees == "1" and est_pep:
        return "2"
    if type_donnees == "2" and est_fdes:
        return "1"
    if type_donnees == "3" and "forfaitaire" in nom:
        return "6"
    if type_donnees == "6" and (idp.startswith("INIES_DFLU") or "fluide frigorig" in nom):
        return "5"
    return type_donnees


def nature_reference(type_donnees, nom, lot, id_produit=None):
    """Nature d'une fiche, écrite à partir des règles (pas du code JS)."""
    type_donnees = type_lu_reference(type_donnees, nom, id_produit)
    if type_donnees in ("5", "6"):
        return "forfaitaire"
    if type_donnees == "3":
        return "ded"
    if type_donnees == "1":
        return "fdes"
    if type_donnees == "2":
        return "pep"
    if type_donnees == "7":
        return "fdes_configuree" if int(lot) <= 7 else "fiche_configuree"
    return "autres"


def graphiques_reference(chemin_fichier):
    """Valeurs attendues dans les graphiques, par index de bâtiment.

    Lots : <ic>, ou somme des phases s'il vaut 0 ; macro-lots hors lot 1.
    Fiches comptées ligne à ligne, sans regroupement.
    """
    racine = ET.parse(chemin_fichier).getroot()
    sortie = racine.find("RSEnv/sortie_projet")
    entree = racine.find("RSEnv/entree_projet")
    resultat = {}
    for b in sortie.findall("batiment"):
        index = texte(b, "index")
        perf = b.find("indicateur_perf_env")
        lots = {l.get("ref"): nombre(l, "ic") or phases_ic(l) for l in b.findall("contributeur/composant/lot")}
        groupes = {"gros": [2, 3], "second": [4, 5, 6, 7], "techniques": list(range(8, 14))}
        hors_vrd = sum(v for r, v in lots.items() if int(r) >= 2)
        macro = {k: sum(lots.get(str(r), 0) for r in refs) / hors_vrd for k, refs in groupes.items()}
        valeurs = {c: round(nombre(perf, "ic_" + c) or 0) for c in ("composant", "chantier", "energie", "eau")}
        resultat[index] = {
            "valeurs": valeurs, "lots": lots, "macro": macro,
            "seuil_construction": nombre(perf, "ic_construction_max"),
            "stock_c": nombre(perf, "stock_c_batiment"),
        }
    # Fiches d'entrée : nature de chaque ligne, par bâtiment (zones additionnées)
    for b in entree.findall("batiment"):
        natures = {}
        composants = b.findall("zone/contributeur/composant")
        for c in composants:
            for parent, lot in [(c, None)] + [(l, l.get("ref")) for l in c.findall("lot")] + \
                    [(s, l.get("ref")) for l in c.findall("lot") for s in l.findall("sous_lot")]:
                for d in parent.findall("donnees_composant"):
                    n = nature_reference(d.findtext("type_donnees"), d.findtext("nom"), lot or 0, d.findtext("id_produit"))
                    natures[n] = natures.get(n, 0) + 1
        resultat[texte(b, "index")]["natures_lignes"] = natures
        resultat[texte(b, "index")]["nb_zones"] = len(b.findall("zone"))
    return resultat


# --- Enveloppe (entrées du RSET), lue sans reprendre js/enveloppe.js ---
CLASSES_INERTIE = ["très légère", "légère", "moyenne", "lourde", "très lourde"]
CMQ = [80, 110, 165, 220, 260, 310, 330, 350, 370, 500]
AMQ = [1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0]
TABLE_INERTIE = [[0, 0, 0, 0, 1, 1, 1, 1, 1, 1], [0, 0, 1, 2, 2, 2, 2, 2, 2, 2], [0, 1, 2, 2, 2, 2, 2, 3, 3, 3],
                 [0, 1, 2, 2, 3, 3, 3, 3, 3, 3], [0, 1, 2, 3, 3, 3, 3, 3, 3, 4], [0, 1, 2, 3, 3, 3, 3, 3, 4, 4],
                 [0, 1, 2, 3, 3, 3, 3, 4, 4, 4], [0, 1, 2, 3, 3, 3, 4, 4, 4, 4], [0, 1, 2, 3, 3, 4, 4, 4, 4, 4]]


def _groupe_enveloppe(g, b):
    """Grandeurs d'un groupe : listes (valeur, poids) et sommes, agrégées ensuite."""
    v = lambda el, t, d=None: d if nombre(el, t) is None else nombre(el, t)
    shab = v(g, "SHAB") or v(g, "SU") or 0.0
    d = {"shab": shab, "volume": v(g, "V", 0.0), "qv": v(g, "Qv_occ_BBIO", 0.0), "paires": {}, "a_parois": 0.0,
         "a_baies": 0.0, "ua": 0.0, "a_verticales": 0.0, "a_murs": 0.0, "inertie": None}

    def paire(cle, valeur, poids):
        if valeur is not None and poids:
            d["paires"].setdefault(cle, []).append((valeur, poids))
    paire("permeabilite_q4pa", nombre(g, "Permeabilite/Q4PaSurf"), shab)
    for p in g.findall("Paroi_opaque_Collection/Paroi_Opaque"):
        a, u = v(p, "Ak", 0.0), nombre(p, "Uk")
        d["a_parois"] += a
        d["ua"] += (u or 0) * a
        type_ = {"1": "u_mur", "2": "u_toiture", "3": "u_plancher_bas"}.get(texte(p, "Type_Paroi_Inclk"))
        if type_ == "u_mur":
            d["a_murs"] += a
        if type_:
            paire(type_, u, a)
    for baie in g.findall("Baie_Collection/Baie"):
        a = v(baie, "Ab", 0.0)
        d["a_baies"] += a
        d["ua"] += (nombre(baie, "Usp_Vert") or 0) * a
        if v(baie, "Beta", 90.0) >= 60:
            d["a_verticales"] += a
        paire("uw", nombre(baie, "Usp_Vert"), a)
        for cle, saison in (("sw_e", "e"), ("sw_c", "c")):
            if nombre(baie, f"Sw1_sp_{saison}") is not None:
                paire(cle, sum(v(baie, f"Sw{i}_sp_{saison}", 0.0) for i in (1, 2, 3)), a)
        paire("tl", nombre(baie, "Tli_sp"), a)
        if texte(baie, "Choix_PM_GPM") in ("1", "2", "3", "4", "5", "6"):
            paire("sw_protege", sum(v(baie, f"Sw{i}_ap", 0.0) for i in (1, 2, 3)), a)
            paire("uw_protege", nombre(baie, "Uap_Vert"), a)
        if texte(baie, "Baie_ouvrable") == "1" and v(baie, "Rouv_Max", 0.0) > 0:
            paire("ratio_ouverture_max", nombre(baie, "Rouv_Max"), a)
    for pt in g.findall("Lineaire_Collection/Lineaire"):
        l, psi = v(pt, "Ll", 0.0), nombre(pt, "Psil")
        d["ua"] += (psi or 0) * l
        et = texte(pt, "Id_Et")
        paire("psi_moyen", None if psi is None else psi * (b.get(et, 1.0) if et and et != "0" else 1.0), l)
    inertie = g.find("Inertie")
    if inertie is not None:
        code = texte(inertie, "Type_Inertie_Quotidienne")
        if code == "0" and nombre(inertie, "Amq_surf") is not None and nombre(inertie, "Cmq_surf") is not None:
            rang = lambda bornes, x: max(sum(1 for bo in bornes if bo <= x) - 1, 0)
            d["inertie"] = TABLE_INERTIE[rang(AMQ, nombre(inertie, "Amq_surf"))][rang(CMQ, nombre(inertie, "Cmq_surf"))]
        elif code in ("1", "2", "3", "4", "5"):
            d["inertie"] = int(code) - 1
    return d


def _agreger_enveloppe(groupes):
    """Valeurs d'une zone ou d'un bâtiment à partir de ses groupes."""
    tot = lambda cle: sum(g[cle] for g in groupes)
    shab, surface = tot("shab"), tot("a_parois") + tot("a_baies")
    res = {
        "shab": shab or None, "volume": tot("volume") or None, "surface_deperditive": surface or None,
        "compacite": surface / shab if shab else None,
        "baies_sur_shab": 100 * tot("a_baies") / shab if shab else None,
        "baies_sur_facades": 100 * tot("a_verticales") / (tot("a_verticales") + tot("a_murs"))
        if tot("a_verticales") + tot("a_murs") else None,
        "u_moyen": tot("ua") / surface if surface else None,
        "ventilation_m3h_m2": tot("qv") / shab if tot("qv") > 0 and shab else None,
    }
    for cle in ("uw", "sw_e", "sw_c", "tl", "sw_protege", "uw_protege", "ratio_ouverture_max", "u_mur", "u_toiture",
                "u_plancher_bas", "psi_moyen", "permeabilite_q4pa"):
        paires = [p for g in groupes for p in g["paires"].get(cle, [])]
        poids = sum(p for _, p in paires)
        res[cle] = sum(x * p for x, p in paires) / poids if poids else None
    classes = {}
    for g in groupes:
        if g["inertie"] is not None:
            classes[g["inertie"]] = classes.get(g["inertie"], 0) + g["shab"]
    res["inertie_quotidienne"] = CLASSES_INERTIE[max(classes, key=lambda c: (classes[c], c))] if classes else None
    return res


def enveloppe_reference(chemin_fichier):
    """Indicateurs d'enveloppe attendus : {"zones": {index: valeurs}, "batiments": {index: valeurs}}."""
    racine = ET.parse(chemin_fichier).getroot()
    res = {"zones": {}, "batiments": {}}
    for bat in racine.findall("RSET/Entree_Projet/Batiment_Collection/Batiment"):
        b = {texte(et, "Index"): 1.0 if nombre(et, "b_et_ns") is None else nombre(et, "b_et_ns")
             for et in bat.iter("Espace_Tampon_Non_Solarise")}
        tous = []
        for z in bat.findall("Zone_Collection/Zone"):
            groupes = [_groupe_enveloppe(g, b) for g in z.findall("Groupe_Collection/Groupe")]
            tous += groupes
            if groupes:
                res["zones"][texte(z, "Index")] = _agreger_enveloppe(groupes)
        if tous:
            res["batiments"][texte(bat, "Index")] = _agreger_enveloppe(tous)
    return res


if __name__ == "__main__":
    print(json.dumps(reference(sys.argv[1]), ensure_ascii=False, indent=2))
