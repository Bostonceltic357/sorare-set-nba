"""Un passage complet : relevé des matchs joués, lecture des comptes, calcul, journal, sortie pour la page.

Usage :
    SORARE_SLUGS="identifiant1,identifiant2,identifiant3" python passage.py
    python passage.py identifiant1 identifiant2

Les comptes portent les alias de config.yaml, dans l'ordre des identifiants.
Les identifiants ne sont écrits dans aucun fichier.
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import numpy as np
import yaml

import conseil
import engages
import equipes
import faisabilite
import fiche
import historique
import journal
import modele
import planificateur
import strategie
from faisabilite import CIBLES, Client, iso, lire_etat, lire_galerie, lire_joueurs, lire_matchs
from lineups import engagees, palier_en_cours

RACINE = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(RACINE, "site", "donnees.json")
EDITIONS_PAR_ETAT = 3000

Q_JOURS = '{ cardSet { currentSet(sport: NBA) { gameDays(timeZone: "America/New_York") { date } } } }'


def lire_config() -> dict:
    with open(os.path.join(RACINE, "config.yaml"), encoding="utf-8") as f:
        return yaml.safe_load(f)


def debut_du_soir(maintenant: datetime) -> datetime:
    """Dernier 11:00 UTC passé : début du soir NBA en cours."""
    borne = maintenant.replace(hour=11, minute=0, second=0, microsecond=0)
    return borne if borne <= maintenant else borne - timedelta(days=1)


def nom_equipe(slug: str | None) -> str:
    return " ".join("LA" if m == "la" else m.capitalize() for m in (slug or "").split("-"))


def carte_pour_la_page(c: dict, joueurs: dict, matchs_par_id: dict) -> dict:
    m = matchs_par_id[c["match"]]
    a_domicile = joueurs[c["joueur"]].get("equipe") == m["domicile"]
    return {
        "nom": c["nom"], "etoiles": c["etoiles"], "points": round(c["mu"], 1),
        "edition": c["edition"].replace("_base", "").replace("_", " "),
        "bonus": round(100 * (c["bonus"] - 1)), "date": c["date"],
        "adversaire": ("vs " if a_domicile else "@ ") + nom_equipe(m["exterieur"] if a_domicile else m["domicile"]),
        "statut": c["statut"], "photo": c.get("photo"),
        "joueur": c["joueur"], "edition_brute": c["edition"], "bonus_brut": c["bonus"],
    }


def lineup_pour_la_page(l: dict, joueurs: dict, matchs_par_id: dict) -> dict:
    return {"q": l["q"], "total": round(l["total"], 1), "etoiles": l["etoiles"],
            "cartes": [carte_pour_la_page(c, joueurs, matchs_par_id) for c in l["cartes"]]}


PLAN_B_GAIN_RELATIF = 1.10    # un plan B n'est montré que s'il relève q d'au moins 10 %…
PLAN_B_GAIN_ABSOLU = 0.003    # … et d'au moins 0,3 point
PLAN_B_DOUTEUX_MAX = 6


def plans_b(base: list[dict], douteux: list[dict], reference: dict | None, cible: float, residus) -> list[dict]:
    """Pour chaque joueur douteux, la meilleure équipe s'il est confirmé, quand elle change vraiment la donne.

    `base` : candidats sans les douteux ; `douteux` : joueurs au statut incertain (pas OUT), jouables ;
    `reference` : l'équipe conseillée sans eux. Le joueur confirmé est supposé jouer à coup sûr.
    """
    if reference is None:
        return []
    actuels = {c["joueur"] for c in reference["cartes"]}
    plans = []
    for x in sorted(douteux, key=lambda c: -c["mu"])[:PLAN_B_DOUTEUX_MAX]:
        confirme = {**x, "absence": 0.0}
        meilleures = modele.meilleures_lineups(base + [confirme], cible, residus, nombre=1)
        if not meilleures:
            continue
        l = meilleures[0]
        nouveaux = {c["joueur"] for c in l["cartes"]}
        if (x["joueur"] in nouveaux and l["q"] >= PLAN_B_GAIN_RELATIF * reference["q"]
                and l["q"] - reference["q"] >= PLAN_B_GAIN_ABSOLU):
            plans.append({
                "joueur": x["nom"], "statut": x["statut"], "q": l["q"], "q_sans": reference["q"],
                "sortants": [c["nom"] for c in reference["cartes"] if c["joueur"] not in nouveaux],
                "entrants": [c["nom"] for c in l["cartes"] if c["joueur"] not in actuels],
                "lineup": l,
            })
    return plans


def sortie_compte(alias: str, tableau: list[dict], cartes: list[dict], joueurs: dict, matchs: list[dict],
                  jours_de_match: list[str], lu_le: str, h: dict, cfg: dict, entrees_engages: dict | None = None,
                  equipes_saisies: list[dict] | None = None) -> dict:
    """Tout ce que la page affiche pour un compte, pour les 24 états. Ni identifiant de compte, ni identifiant de carte.

    `entrees_engages` : joueurs signalés dans engages.yaml, écartés du Hot Streak seulement.
    """
    exclus, engages_reconnus, engages_inconnus = engages.exclus(entrees_engages, joueurs, modele.soir_de(lu_le))
    toutes_cartes = cartes
    # Équipes saisies dans la page : où elles en sont, et leurs cartes retirées du Hot Streak
    residus = modele.banque_residus(h["lignes"], h["scores15"])
    photos = {(c["joueur"], c["edition"]): c.get("photo") for c in toutes_cartes}
    saisies = [{**e, "cartes": [{**c, "photo": photos.get((c["joueur"], c["edition"]))} for c in e["cartes"]]}
               for e in (equipes_saisies or [])]
    suivies = equipes.suivre(saisies, h["lignes"], matchs, joueurs, lu_le, residus, cfg["absence_par_jour"])
    cartes_libres = [c for c in cartes if c["joueur"] not in exclus]
    cartes = equipes.retirer(cartes, equipes.cartes_engagees(suivies))
    cartes = [c for c in cartes if c["joueur"] not in exclus]          # Hot Streak : sans les joueurs engagés
    d = {"cartes": cartes, "joueurs": joueurs, "matchs": matchs, "lu_le": lu_le, "jours_de_match": jours_de_match}
    p = conseil.preparer(d, h, cfg["absence_par_jour"])
    r = strategie.recompenses(cfg["valeur_gemme"], cfg["valeur_essence"])
    v = strategie.calculer(p["connues"], p["tirage"], p["nb_soirs"], r)
    matchs_par_id = {m["id"]: m for m in matchs}
    ce_soir = p["soirs"][0]

    etats = {}
    for palier in CIBLES:
        for vies in range(1, 5):
            dec = strategie.decision(p["connues"], v, r, palier, vies)
            sim = strategie.simuler(p["connues"], p["tirage"], p["nb_soirs"], r, v, palier, vies,
                                    EDITIONS_PAR_ETAT, graine=palier * 10 + vies)
            etats["%d-%d" % (palier, vies)] = {
                "type": dec["type"], "fenetre": dec.get("fenetre"), "duree": dec.get("duree"),
                "fin": p["soirs"][dec["duree"] - 1] if dec["type"] == "mixte" else ce_soir,
                "n": dec["n"], "libelle": dec["libelle"], "seuil": dec["seuil"], "passe": dec["passe"],
                "q1": dec["q1"],
                "raison": conseil.raison(dec, p, palier),
                "gain": float(v[0, palier - 1, vies]),
                "euros": sim["euros"], "gemmes": sim["gemmes"], "essences": sim["essences"],
                "tours": sim["tours"], "palier5": sim["palier5"], "palier6": sim["palier6"],
            }

    # Joueurs douteux de ce soir, et ce que deviendrait la meilleure lineup s'ils jouaient
    residus = modele.banque_residus(h["lignes"], h["scores15"])
    cands, ecartes = modele.candidats_du_soir(cartes, joueurs, matchs, ce_soir, apres=lu_le)
    avec, _ = modele.candidats_du_soir(cartes, joueurs, matchs, ce_soir, apres=lu_le, inclure_douteux=True)
    douteux = sorted((c for c in ecartes if c["statut"] and c["statut"] != "OUT" and c["projection"]), key=lambda c: -c["mu"])
    q_avec = {}
    if douteux:
        for palier, cible in CIBLES.items():
            meilleures = modele.meilleures_lineups(avec, cible, residus, nombre=1)
            q_avec[str(palier)] = meilleures[0]["q"] if meilleures else 0.0

    lu = palier_en_cours(tableau)

    # Le plan des vies libres sur les prochains soirs (état lu dans Sorare), et le plafond de chance pour comparer
    plan = None
    if lu and lu[1] >= 1:
        # Cartes des équipes en jeu : bloquées jusqu'à leur résultat seulement ; ces équipes comptent dans la chance
        en_jeu = [e for e in suivies if e["etat"] != "terminee"]
        args = (cartes_libres, joueurs, matchs, lu_le, lu[0], CIBLES[lu[0]], lu[1], v, r, residus, cfg["absence_par_jour"])
        meilleur = planificateur.planifier(*args, critere="valeur", en_jeu=en_jeu)
        plafond = planificateur.planifier(*args, critere="chance", en_jeu=en_jeu, variantes=1)   # repère : recherche simple
        soirs_plan = meilleur["soirs"]
        plan = {
            "palier": lu[0], "vies": lu[1], "soirs": soirs_plan,
            "chance": meilleur["chance"], "valeur": meilleur["valeur"], "attendre": meilleur["attendre"],
            "chance_en_jeu": meilleur["chance_en_jeu"], "nb_en_jeu": len(en_jeu),
            "plafond": plafond["chance"], "plafond_equipes": len(plafond["equipes"]),
            "vies_gardees": lu[1] - len(meilleur["equipes"]),
            "equipes": [{**lineup_pour_la_page(e.lineup, joueurs, matchs_par_id), "q": e.q,
                         "debut": soirs_plan[e.debut], "fin": soirs_plan[e.fin], "ce_soir": e.debut == 0}
                        for e in meilleur["equipes"]],
        }

    # Plans B pour l'état lu : l'équipe si tel douteux est confirmé, quand elle change la donne
    plans = []
    if lu:
        palier = lu[0]
        e = etats["%d-%d" % (palier, max(1, lu[1]))]
        cible = CIBLES[palier]
        if e["type"] == "mixte":
            fen = p["soirs"][:e["fenetre"]]
            base, _ = modele.candidats_fenetre(cartes, joueurs, matchs, fen, apres=lu_le, par_jour=cfg["absence_par_jour"])
            tous, _ = modele.candidats_fenetre(cartes, joueurs, matchs, fen, apres=lu_le, inclure_douteux=True,
                                               par_jour=cfg["absence_par_jour"])
            ref = (p["mixtes"][ce_soir].get(e["fenetre"], {}).get(palier) or [None])[0]
        else:
            base, tous = cands, avec
            ref = (p["lineups"][ce_soir][palier] or [None])[0]
        douteux_ici = [x for x in tous if x["statut"] and x["statut"] != "OUT"]
        plans = [{**pl, "lineup": lineup_pour_la_page(pl["lineup"], joueurs, matchs_par_id)}
                 for pl in plans_b(base, douteux_ici, ref, cible, residus)]

    # Mode Squad : indépendant du Hot Streak, mêmes cartes possibles, meilleur total attendu de la journée
    squad = None
    jour = modele.journee_squad(matchs, lu_le)
    if jour:
        cands_squad, _ = modele.candidats_du_soir(toutes_cartes, joueurs, matchs, jour, apres=lu_le)
        l = modele.meilleure_moyenne(cands_squad, residus)
        if l:
            squad = {"journee": jour, "total": l["total"], "ecart_type": l["ecart_type"], "etoiles": l["etoiles"],
                     "cartes": [carte_pour_la_page(c, joueurs, matchs_par_id) for c in l["cartes"]]}

    # Défi « +7 » de la journée : le joueur le plus susceptible de faire L10 + 7 et au moins 20 points
    defi = []
    if jour:
        for x in modele.candidats_defi(cands_squad, joueurs, residus)[:4]:
            m = matchs_par_id[x["match"]]
            defi.append({"nom": x["nom"], "l10": x["l10"], "seuil": x["seuil"], "projection": round(x["projection"], 1),
                         "proba": x["proba"], "date": x["date"],
                         "adversaire": carte_pour_la_page(x, joueurs, matchs_par_id)["adversaire"], "photo": x.get("photo")})

    galerie = {}
    for c in toutes_cartes:
        cle = (c["joueur"], c["edition"])
        if cle not in galerie and joueurs.get(c["joueur"], {}).get("etoiles"):
            j = joueurs[c["joueur"]]
            galerie[cle] = {"joueur": c["joueur"], "nom": j["nom"], "edition": c["edition"], "bonus": c["bonus"],
                            "etoiles": j["etoiles"], "photo": c.get("photo"), "l10": j.get("l10"), "nombre": 0}
        if cle in galerie:
            galerie[cle]["nombre"] += 1
    # Arbitrage des équipes en jeu : garder, annuler ou refaire, pour le palier en cours
    arbitrage = None
    if lu and suivies:
        arb = equipes.arbitrer(suivies, cartes_libres, joueurs, matchs, lu_le, CIBLES[lu[0]], lu[1], residus,
                               cfg["absence_par_jour"])
        if arb:
            noms = {e["id"]: ", ".join(c["nom"].split(" ")[-1] for c in e["cartes"]) for e in suivies}
            def pour_la_page(o):
                return None if not o else {
                    "annuler": o["annuler"], "chance": o["chance"],
                    "nouvelles": [{"q": l["q"], "soirs": l["soirs"], "total": l["total"], "etoiles": l["etoiles"],
                                   "cartes": [carte_pour_la_page(c, joueurs, matchs_par_id) for c in l["cartes"]]}
                                  for l in o["nouvelles"]]}
            conseil_arb = pour_la_page(arb["conseil"])
            arbitrage = {"actuel": arb["actuel"], "places": arb["places"], "en_attente": arb["en_attente"],
                         "sans_annuler": arb["sans_annuler"], "conseil": conseil_arb, "rapide": pour_la_page(arb["rapide"]),
                         "noms": noms,
                         "options": arb["options"][:6]}

    return {
        "arbitrage": arbitrage,
        "plan": plan,
        "galerie": sorted(galerie.values(), key=lambda g: (-g["etoiles"], g["nom"], -g["bonus"])),
        "equipes": suivies,
        "tableau": [{"palier": s["level"] + 1, "cible": s["target"], "etat": s["state"],
                     "restantes": s.get("remainingLineupsCount", 0), "en_jeu": s.get("pendingLineupsCount", 0),
                     "max": s.get("maxLineupsCount", 4)} for s in tableau],
        "engages": {"reconnus": engages_reconnus, "inconnus": engages_inconnus},
        "defi": defi,
        "squad": squad,
        "plans_b": plans,
        "alias": alias,
        "etat_lu": {"palier": lu[0], "vies": lu[1], "engagees": engagees(tableau)} if lu else None,
        "nb_cartes": len(cartes),
        "ce_soir": ce_soir,
        "nb_matchs": len({c["match"] for c in cands}), "nb_jouables": len(cands),
        "lineups": {str(palier): [lineup_pour_la_page(l, joueurs, matchs_par_id) for l in p["lineups"][ce_soir][palier]]
                    for palier in CIBLES},
        "mixtes": {str(f): {str(palier): [lineup_pour_la_page(l, joueurs, matchs_par_id) for l in par_palier[palier]]
                            for palier in CIBLES}
                   for f, par_palier in p["mixtes"][ce_soir].items()},
        "etats": etats,
        "soirs": [{"soir": s, "nb_matchs": len({m["id"] for m in matchs if modele.soir_de(m["date"]) == s and m["date"] > lu_le}),
                   "q": [float(x) for x in p["connues"].nuit[i, :, 0]]} for i, s in enumerate(p["soirs"])],
        "douteux": [{"nom": c["nom"], "etoiles": c["etoiles"], "points": round(c["mu"], 1), "statut": c["statut"]}
                    for c in douteux[:12]],
        "q_avec_douteux": q_avec,
        "nb_soirs_observes": p["nb_soirs_observes"],
        "absence_par_jour": cfg["absence_par_jour"],
    }, p


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    slugs = sys.argv[1:] or [s.strip() for s in os.environ.get("SORARE_SLUGS", "").split(",") if s.strip()]
    if not slugs:
        print("Identifiants manquants : arguments ou variable SORARE_SLUGS.", file=sys.stderr)
        return 2
    cfg = lire_config()
    faisabilite.HORIZON_JOURS = int(cfg["horizon_jours"])      # l'horizon du fichier de configuration fait foi
    alias = list(cfg["comptes"]) + ["Compte %d" % (i + 1) for i in range(len(cfg["comptes"]), len(slugs))]

    debut = time.time()
    c = Client()
    maintenant = datetime.now(timezone.utc)
    lu_le = iso(maintenant)

    h = historique.mettre_a_jour(c, maintenant=maintenant)
    residus = modele.banque_residus(h["lignes"], h["scores15"])
    print("Relevé historique : %d nouveaux matchs, %d écarts réels en banque." % (h["nouveaux_matchs"], len(residus)))
    cfg["absence_par_jour"], origine = historique.risque_absence(h, cfg["absence_par_jour"])
    print("Risque d'absence : %.1f %% par jour, %s." % (100 * cfg["absence_par_jour"], origine))

    # Communs à tous les comptes : matchs depuis le début du soir en cours, et calendrier du set
    matchs = lire_matchs(c, debut_du_soir(maintenant))
    jours_de_match = [j["date"] for j in c.appel(Q_JOURS)["cardSet"]["currentSet"]["gameDays"]]

    tous_engages = engages.lire()
    toutes_saisies = equipes.charger()
    lignes = journal.lire()
    comptes, fin_edition = [], None
    # Recalcul d'un seul compte (déclenché par la page après un enregistrement) : les autres sont repris tels quels
    seul = os.environ.get("COMPTE_SEUL", "").strip()
    precedent = {}
    if seul and seul in alias[:len(slugs)] and os.path.exists(SORTIE):
        with open(SORTIE, encoding="utf-8") as f:
            precedent = {x["alias"]: x for x in json.load(f).get("comptes", [])}
        print("Recalcul du seul compte %s ; les autres sont repris du dernier passage." % seul)
    else:
        seul = ""
    for rang, slug in enumerate(slugs):
        if seul and alias[rang] != seul and alias[rang] in precedent:
            comptes.append(precedent[alias[rang]])
            continue
        etat = lire_etat(c, slug)
        fin_edition = etat["set"]["endDate"]
        cartes = lire_galerie(c, slug, etat["set"]["slug"])
        joueurs = lire_joueurs(c, sorted({x["joueur"] for x in cartes}))
        changements = journal.noter_etoiles(joueurs, lu_le)
        sortie, p = sortie_compte(alias[rang], etat["compte"]["setBoard"]["steps"],
                                  [{"joueur": x["joueur"], "edition": x["edition"], "bonus": x["bonus"], "photo": x.get("photo")} for x in cartes],
                                  joueurs, matchs, jours_de_match, lu_le, h, cfg, tous_engages.get(alias[rang]),
                                  toutes_saisies.get(alias[rang]))
        comptes.append(sortie)
        ecrites = 0
        for i, soir in enumerate(p["soirs"]):
            du_soir = [m for m in matchs if modele.soir_de(m["date"]) == soir]
            par_palier = {pal: (cible, p["lineups"][soir][pal]) for pal, cible in CIBLES.items()}
            mixtes = {f: {pal: (CIBLES[pal], l) for pal, l in mp.items()} for f, mp in p["mixtes"][soir].items()} if i == 0 else {}
            ecrites += journal.inscrire_soir(lignes, alias[rang], soir, lu_le, min(m["date"] for m in du_soir), par_palier,
                                             len({m["id"] for m in du_soir}), 0, mixtes)
        print("%s : %d cartes, %d lignes de journal écrites, %d changements d'étoiles." % (
            alias[rang], len(cartes), ecrites, changements))

    resolues = journal.resoudre(lignes, h["lignes"], lu_le)
    journal.ecrire(lignes)
    print("Journal : %d lignes, dont %d résolues à ce passage et %d en attente de résultat." % (
        len(lignes), resolues, sum(1 for l in lignes if l["score_reel"] == "")))

    # Valeur des cartes manquantes et des packs (valeur_cartes.py, une fois par semaine) : jointe telle quelle,
    # sans les joueurs obtenus depuis
    chemin_valeurs = os.path.join(RACINE, "donnees", "valeur_cartes.json")
    if os.path.exists(chemin_valeurs):
        with open(chemin_valeurs, encoding="utf-8") as f:
            valeurs = json.load(f).get("comptes", {})
        for x in comptes:
            val = valeurs.get(x["alias"])
            if val:
                possedes = {g["joueur"] for g in x.get("galerie", [])}
                x["valeur_cartes"] = {**val, "cartes": [k for k in val["cartes"] if k["joueur"] not in possedes]}

    os.makedirs(os.path.dirname(SORTIE), exist_ok=True)
    with open(SORTIE, "w", encoding="utf-8") as f:
        json.dump({
            "calcule_le": lu_le, "fin_edition": fin_edition,
            "soirs_restants": sum(1 for j in jours_de_match if j >= modele.soir_de(lu_le)),
            "valeur_gemme": cfg["valeur_gemme"], "cibles": CIBLES,
            "absence_par_jour": cfg["absence_par_jour"], "absence_origine": origine,
            "recompenses": {str(p): {"euros": e, "gemmes": g, "essences": s} for p, (e, g, s) in strategie.RECOMPENSES.items()},
            "comptes": comptes,
        }, f, ensure_ascii=False)
    print("Page : %s écrit pour %d compte(s)." % (os.path.relpath(SORTIE, RACINE), len(comptes)))
    with open(SORTIE, encoding="utf-8") as f:
        texte = fiche.ecrire(json.load(f))
    with open(os.path.join(RACINE, "CONSEIL.md"), "w", encoding="utf-8") as f:
        f.write(texte)
    print("Fiche : CONSEIL.md écrite.")
    print("Passage : %d requêtes, %.0f s, erreurs 429 : %d." % (c.requetes, time.time() - debut, c.tentatives_429))
    return 0


if __name__ == "__main__":
    sys.exit(main())
