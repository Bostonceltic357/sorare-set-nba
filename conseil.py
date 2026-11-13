"""Conseil du soir pour un compte : résoudre cette nuit, équipe sur plusieurs soirs, attendre ou brûler.

Usage :
    python conseil.py <identifiant-public>             # ou variable SORARE_SLUG
    python conseil.py --depuis tests/donnees/galerie.json

Options :
    --gemme 0.02,0.05,0.20  valeurs de la gemme en euros à comparer (par défaut : celle de config.yaml)
    --essence 0             valeur d'une essence en euros
    --palier P --vies V     état à conseiller (par défaut : celui lu dans Sorare)

L'outil suppose toutes les cartes libres : il ne voit pas celles déjà engagées.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

import yaml

import historique
import modele
import strategie
from faisabilite import CIBLES, heure_paris

SOIRS_CONNUS = 4   # soirs détaillés pour la valeur du jeu et le journal ; le plan des vies, lui, voit 8 soirs
from lineups import collecter, palier_en_cours, pct

RACINE = os.path.dirname(os.path.abspath(__file__))
EDITIONS = 10_000
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def config() -> dict:
    with open(os.path.join(RACINE, "config.yaml"), encoding="utf-8") as f:
        return yaml.safe_load(f)


def nom_du_soir(soir: str) -> str:
    from datetime import date
    return "%s %s" % (JOURS[date.fromisoformat(soir).weekday()], int(soir[8:]))


def preparer(d: dict, h: dict, par_jour: float = modele.PROBA_ABSENCE_PAR_JOUR) -> dict:
    """Offres des soirs à venir et des soirs passés pour ce compte, et nombre de soirs restants."""
    residus = modele.banque_residus(h["lignes"], h["scores15"])
    soirs = sorted({modele.soir_de(m["date"]) for m in d["matchs"] if m["date"] > d["lu_le"]})[:SOIRS_CONNUS]
    liste, lineups, mixtes = [], {}, {}
    for i, soir in enumerate(soirs):
        apres = d["lu_le"] if i == 0 else soir + "T11:00:00Z"
        o, nuit, mix, _ = strategie.offres_du_soir(d["cartes"], d["joueurs"], d["matchs"], soirs, i, apres,
                                                    residus, par_jour, avec_lineups=True)
        liste.append(o)
        lineups[soir], mixtes[soir] = nuit, mix
    connues = strategie.Offres.empiler(liste)
    passees = strategie.offres_passees(d["cartes"], d["joueurs"], h["lignes"], h["scores15"], par_jour)
    tirage = strategie.Offres.empiler([passees, connues])
    nb_soirs = sum(1 for j in d["jours_de_match"] if j >= soirs[0])
    return {"soirs": soirs, "lineups": lineups, "mixtes": mixtes,
            "connues": strategie.decoter(connues, par_jour), "tirage": tirage,
            "nb_soirs": nb_soirs, "nb_soirs_observes": len(tirage)}


def lineup_retenue(dec: dict, p: dict, palier: int) -> list[dict]:
    """Les lineups correspondant à la décision de ce soir."""
    ce_soir = p["soirs"][0]
    if dec["type"] == "mixte":
        return p["mixtes"][ce_soir][dec["fenetre"]][palier][:1]
    return p["lineups"][ce_soir][palier][:dec["n"]]


def raison(dec: dict, p: dict, palier: int) -> str:
    if dec["type"] == "mixte":
        fin = p["soirs"][dec["duree"] - 1]
        return "équipe résolue %s soir : %s, risque d'absence compris, contre %s en la résolvant cette nuit" % (
            nom_du_soir(fin), pct(dec["passe"]), pct(dec["q1"]))
    if dec["libelle"] == "Attendre":
        q_futurs = p["connues"].nuit[1:, palier - 1, 0]
        if len(q_futurs) and q_futurs.max() > dec["q1"]:
            k = int(q_futurs.argmax()) + 1
            return "meilleur soir en vue %s : %s, contre %s ce soir" % (
                nom_du_soir(p["soirs"][k]), pct(float(q_futurs[k - 1])), pct(dec["q1"]))
        return "%s ce soir, sous le seuil de %s : un meilleur soir est attendu" % (pct(dec["q1"]), pct(dec["seuil"]))
    if dec["libelle"] == "Brûler les vies":
        return "rester à ce palier rapporte moins que repartir du palier 1"
    return "%s cette nuit, au-dessus du seuil de %s" % (pct(dec["q1"]), pct(dec["seuil"]))


def titre(dec: dict, p: dict) -> str:
    if dec["type"] == "mixte":
        return "ÉQUIPE SUR %d SOIRS, résultat %s" % (dec["duree"], nom_du_soir(p["soirs"][dec["duree"] - 1]))
    if dec["n"] == 0:
        return "ATTENDRE"
    return "%s : %d lineup%s cette nuit, %s de passer" % (
        dec["libelle"].upper(), dec["n"], "s" if dec["n"] > 1 else "", pct(dec["passe"]))


def main() -> int:
    ap = argparse.ArgumentParser(description="Conseil du soir (Sorare Set NBA)")
    ap.add_argument("slug", nargs="?", default=os.environ.get("SORARE_SLUG"))
    ap.add_argument("--depuis", help="rejouer un fichier de données enregistrées")
    ap.add_argument("--gemme", help="valeurs de la gemme en euros, séparées par des virgules")
    ap.add_argument("--essence", type=float)
    ap.add_argument("--palier", type=int, choices=range(1, 7))
    ap.add_argument("--vies", type=int, choices=range(1, 5))
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    cfg = config()
    if args.depuis:
        with open(args.depuis, encoding="utf-8") as f:
            d = json.load(f)
    elif args.slug:
        d = collecter(args.slug)
    else:
        ap.error("identifiant public manquant (ou --depuis)")
    h = historique.charger()
    if h is None:
        print("Relevé historique absent : lancer d'abord python passage.py ou python historique.py.", file=sys.stderr)
        return 2

    lu = palier_en_cours(d["tableau"]) or (1, 4)
    palier, vies = args.palier or lu[0], args.vies or lu[1]
    absence, origine = historique.risque_absence(h, cfg["absence_par_jour"])
    p = preparer(d, h, absence)
    valeurs_gemme = [float(x) for x in args.gemme.split(",")] if args.gemme else [cfg["valeur_gemme"]]
    essence = cfg["valeur_essence"] if args.essence is None else args.essence

    print()
    print("Palier %d (cible %d), %d vie%s.   %d soirs de match restants." % (
        palier, CIBLES[palier], vies, "s" if vies > 1 else "", p["nb_soirs"]))
    for vg in valeurs_gemme:
        r = strategie.recompenses(vg, essence)
        v = strategie.calculer(p["connues"], p["tirage"], p["nb_soirs"], r)
        dec = strategie.decision(p["connues"], v, r, palier, vies)
        sim = strategie.simuler(p["connues"], p["tirage"], p["nb_soirs"], r, v, palier, vies, EDITIONS)
        print()
        print("  >> %s" % titre(dec, p) + ("   (gemme à %.2f €)" % vg if len(valeurs_gemme) > 1 else ""))
        print("     %s." % raison(dec, p, palier).capitalize())
        for rang, l in enumerate(lineup_retenue(dec, p, palier), 1):
            print()
            print("     Lineup %d   %s   %.1f points projetés, %.1f étoiles" % (rang, pct(l["q"]), l["total"], l["etoiles"]))
            for c in l["cartes"]:
                print("       - %-24s %4.1f pts   %s" % (c["nom"][:24], c["mu"], heure_paris(c["date"])))
        print()
        print("     D'ici la fin du set : %.0f gemmes, %.0f essences, %.2f € espérés ; palier 5 au moins une fois : %s." % (
            sim["gemmes"], sim["essences"], sim["euros"], pct(sim["palier5"])))
    print()
    print("  Risque d'absence : %.1f %% par jour et par joueur, %s." % (100 * absence, origine))
    print("  Rappel : l'outil ne voit pas les cartes déjà engagées dans une lineup.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
