"""Conseil du soir pour un compte : jouer, attendre ou brûler les vies (étape 5).

Usage :
    python conseil.py <identifiant-public>             # ou variable SORARE_SLUG
    python conseil.py --depuis tests/donnees/galerie.json

Options :
    --gemme 0.05,0.20,1    valeurs de la gemme en euros à comparer
    --essence 0            valeur d'une essence en euros
    --palier P --vies V    état à conseiller (par défaut : celui lu dans Sorare)

L'outil suppose toutes les cartes libres : il ne voit pas celles déjà engagées.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np

import historique
import modele
import strategie
from faisabilite import CIBLES, HORIZON_JOURS, heure_paris
from lineups import collecter, palier_en_cours, pct

EDITIONS = 10_000


def preparer(d: dict, h: dict, decote: float = strategie.DECOTE_PAR_JOUR) -> dict:
    """Offres des soirs à venir et des soirs passés pour ce compte, et nombre de soirs restants."""
    residus = modele.banque_residus(h["lignes"], h["scores15"])
    soirs = sorted({modele.soir_de(m["date"]) for m in d["matchs"] if m["date"] > d["lu_le"]})[:HORIZON_JOURS]
    lineups = {}
    for soir in soirs:
        cands, _ = modele.candidats_du_soir(d["cartes"], d["joueurs"], d["matchs"], soir, apres=d["lu_le"])
        lineups[soir] = {p: modele.meilleures_lineups(cands, cible, residus) for p, cible in CIBLES.items()}
    connues = np.array([strategie.offre(lineups[s]) for s in soirs])
    passees = strategie.offres_passees(d["cartes"], d["joueurs"], h["lignes"], h["scores15"])
    tirage = np.concatenate([np.array(list(passees.values())).reshape(-1, 6, 4), connues])
    nb_soirs = sum(1 for j in d["jours_de_match"] if j >= soirs[0])
    return {"soirs": soirs, "lineups": lineups, "connues": strategie.decoter(connues, decote), "tirage": tirage,
            "nb_soirs": nb_soirs, "nb_soirs_observes": len(tirage)}


def raison(dec: dict, p: dict, palier: int) -> str:
    if dec["libelle"] == "Attendre":
        q_futurs = p["connues"][1:, palier - 1, 0]
        if len(q_futurs) and q_futurs.max() > dec["q1"]:
            k = int(np.argmax(q_futurs)) + 1
            return "meilleur soir en vue le %s : %s après décote, contre %s ce soir" % (
                "%s/%s" % (p["soirs"][k][8:], p["soirs"][k][5:7]), pct(float(q_futurs[k - 1])), pct(dec["q1"]))
        return "%s ce soir, sous le seuil de %s : un meilleur soir est attendu" % (pct(dec["q1"]), pct(dec["seuil"]))
    if dec["libelle"] == "Brûler les vies":
        return "rester à ce palier rapporte moins que repartir du palier 1"
    return "%s ce soir, au-dessus du seuil de %s" % (pct(dec["q1"]), pct(dec["seuil"]))


def main() -> int:
    ap = argparse.ArgumentParser(description="Conseil du soir (Sorare Set NBA)")
    ap.add_argument("slug", nargs="?", default=os.environ.get("SORARE_SLUG"))
    ap.add_argument("--depuis", help="rejouer un fichier de données enregistrées")
    ap.add_argument("--gemme", default="0.02,0.05,0.20", help="valeurs de la gemme en euros, séparées par des virgules")
    ap.add_argument("--essence", type=float, default=0.0, help="valeur d'une essence en euros")
    ap.add_argument("--palier", type=int, choices=range(1, 7))
    ap.add_argument("--vies", type=int, choices=range(1, 5))
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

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
    p = preparer(d, h)
    valeurs_gemme = [float(x) for x in args.gemme.split(",")]

    print("Données lues le %s. Compte au palier %d avec %d vie(s). Conseil pour : palier %d, %d vie(s)." % (
        d["lu_le"], lu[0], lu[1], palier, vies))
    print("Soirs de match restants : %d. Stratégie calculée sur ce que %d soirs observés ont offert à cette galerie." % (
        p["nb_soirs"], p["nb_soirs_observes"]))
    print()

    print("=== Ce soir (%s), palier %d (cible %d) ===" % (p["soirs"][0], palier, CIBLES[palier]))
    resultats = {}
    for vg in valeurs_gemme:
        r = strategie.recompenses(vg, args.essence)
        v = strategie.calculer(p["connues"], p["tirage"], p["nb_soirs"], r)
        dec = strategie.decision(p["connues"][0], v[1], r, palier, vies)
        sim = strategie.simuler(p["connues"], p["tirage"], p["nb_soirs"], r, v, palier, vies, EDITIONS)
        resultats[vg] = (r, v, dec, sim)
        action = dec["libelle"].upper() if dec["n"] == 0 else "%s : %d lineup(s), %s de passer ce soir" % (
            dec["libelle"].upper(), dec["n"], pct(dec["passe"]))
        print("   Gemme à %.2f € -> %s" % (vg, action))
        print("        %s." % raison(dec, p, palier))

    n_max = max(dec["n"] for _, _, dec, _ in resultats.values())
    for rang, l in enumerate(p["lineups"][p["soirs"][0]][palier][:max(n_max, 1)], 1):
        print("   lineup %d : q = %s   total projeté %.1f   %.1f étoiles" % (rang, pct(l["q"]), l["total"], l["etoiles"]))
        for c in l["cartes"]:
            print("       %-24s %.1f★  %5.1f pts  %-15s %s" % (c["nom"][:24], c["etoiles"], c["mu"], c["edition"], heure_paris(c["date"])))

    print()
    print("=== Ce que la stratégie rapporte d'ici la fin de l'édition (moyenne de %d éditions simulées) ===" % EDITIONS)
    print("   gemme     gain espéré   dont euros   gemmes   essences   paliers 4 franchis   au moins un palier 5   palier 6   écart calcul / simulation")
    for vg, (r, v, dec, sim) in resultats.items():
        calcule = v[0, palier - 1, vies]
        print("   %.2f €    %7.2f €     %6.2f €    %5.1f    %6.0f         %5.2f               %s             %s        %+.1f %%" % (
            vg, calcule, sim["euros"], sim["gemmes"], sim["essences"], sim["tours"],
            pct(sim["palier5"]), pct(sim["palier6"]), 100 * (sim["gain"] - calcule) / calcule if calcule else 0.0))

    vg = valeurs_gemme[len(valeurs_gemme) // 2]
    r, v, _, _ = resultats[vg]
    print()
    print("=== Les 24 états ce soir, gemme à %.2f € : lineups à engager (seuil de réserve) ===" % vg)
    print("   palier  cible  q lineup 1   " + "   ".join("%d vie(s)        " % x for x in range(1, 5)))
    for k in range(1, 7):
        cases = []
        for x in range(1, 5):
            dec = strategie.decision(p["connues"][0], v[1], r, k, x)
            mot = {"Attendre": "attendre", "Jouer": "jouer", "Brûler les vies": "brûler"}[dec["libelle"]]
            cases.append("%d %-8s (%s)" % (dec["n"], mot, pct(dec["seuil"])))
        print("   %d       %d    %-10s   %s" % (k, CIBLES[k], pct(float(p["connues"][0, k - 1, 0])), "   ".join("%-18s" % c for c in cases)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
