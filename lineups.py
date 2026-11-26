"""Meilleures lineups du soir par palier, en ligne de commande (livraison intermédiaire de l'étape 3).

Usage :
    python lineups.py <identifiant-public>            # ou variable SORARE_SLUG
    python lineups.py --depuis tests/donnees/galerie.json   # rejoue des données enregistrées, sans réseau

Options utiles :
    --palier 4          détaille les 4 lineups de ce palier (par défaut : le palier en cours du compte)
    --douteux           inclut les joueurs au statut incertain (GTD)
    --enregistrer F     écrit les données lues dans F (sans identifiant de compte ni de carte)

L'outil ne sait pas quelles cartes sont déjà engagées dans une lineup : il les suppose toutes libres.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone

import modele
from faisabilite import (CIBLES, HORIZON_JOURS, Client, heure_paris, iso, lire_etat,
                         lire_galerie, lire_joueurs, lire_matchs)

RACINE = os.path.dirname(os.path.abspath(__file__))
HISTORIQUE = os.path.join(RACINE, "donnees", "historique.json")


def pct(q: float) -> str:
    if q < 0.0005:
        return "< 0,1 %"
    return ("%.1f %%" % (100 * q)).replace(".", ",")


def collecter(slug: str) -> dict:
    c = Client()
    maintenant = datetime.now(timezone.utc)
    etat = lire_etat(c, slug)
    cartes = lire_galerie(c, slug, etat["set"]["slug"])
    joueurs = lire_joueurs(c, sorted({x["joueur"] for x in cartes}))
    matchs = lire_matchs(c, maintenant)
    jours = c.appel('{ cardSet { currentSet(sport: NBA) { gameDays(timeZone: "America/New_York") { date } } } }')
    return {
        "lu_le": iso(maintenant),
        "jours_de_match": [j["date"] for j in jours["cardSet"]["currentSet"]["gameDays"]],
        "tableau": etat["compte"]["setBoard"]["steps"],
        # ni identifiant de compte, ni identifiant de carte
        "cartes": [{"joueur": x["joueur"], "edition": x["edition"], "bonus": x["bonus"]} for x in cartes],
        "joueurs": joueurs,
        "matchs": matchs,
        "requetes": c.requetes,
    }


def palier_en_cours(tableau: list[dict]) -> tuple[int, int] | None:
    """Palier et vies du compte, lus dans le tableau du Set.

    Un palier « FAILED » (4 échecs) : le compte repart du palier 1 avec 4 vies, même si le tableau n'est pas encore
    remis à zéro (Martin, 17/11/2026 : palier 4 FAILED, paliers 1 à 3 encore CLAIMED).
    """
    if any(s["state"] == "FAILED" for s in tableau):
        return 1, 4
    for s in tableau:
        if s["state"] not in ("CLAIMED", "LOCKED"):
            return s["level"] + 1, s["remainingLineupsCount"]
    return None


def engagees(tableau: list[dict]) -> int:
    """Équipes déjà engagées au palier en cours, pas encore résolues (l'outil ne voit pas leurs joueurs)."""
    if any(s["state"] == "FAILED" for s in tableau):
        return 0
    for s in tableau:
        if s["state"] not in ("CLAIMED", "LOCKED"):
            return s.get("pendingLineupsCount", 0)
    return 0


def afficher_lineup(rang: int, l: dict) -> None:
    print("   lineup %d : q = %s   total projeté %.1f   écart-type %.1f   %.1f étoiles" % (
        rang, pct(l["q"]), l["total"], l["ecart_type"], l["etoiles"]))
    for c in l["cartes"]:
        print("       %-24s %.1f★  %5.1f pts  %-15s %s  %s%s" % (
            c["nom"][:24], c["etoiles"], c["mu"], c["edition"], heure_paris(c["date"]), c["affiche"],
            "  [%s]" % c["statut"] if c["statut"] else ""))


def main() -> int:
    ap = argparse.ArgumentParser(description="Meilleures lineups du soir par palier (Sorare Set NBA)")
    ap.add_argument("slug", nargs="?", default=os.environ.get("SORARE_SLUG"))
    ap.add_argument("--depuis", help="rejouer un fichier de données enregistrées au lieu d'interroger Sorare")
    ap.add_argument("--enregistrer", help="écrire les données lues dans ce fichier")
    ap.add_argument("--palier", type=int, choices=range(1, 7), help="palier à détailler")
    ap.add_argument("--douteux", action="store_true", help="inclure les joueurs au statut incertain")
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
    if args.enregistrer:
        with open(args.enregistrer, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)

    residus = None
    if os.path.exists(HISTORIQUE):
        with open(HISTORIQUE, encoding="utf-8") as f:
            h = json.load(f)
        residus = modele.banque_residus(h["lignes"], h["scores15"])
        print("Écarts réels à la projection : %d valeurs, relevé du %s (python historique.py pour le rafraîchir)" % (
            len(residus), h["lu_le"][:10]))
    else:
        print("Pas de relevé historique : q calculé avec la formule normale, sans correction.")

    etat = palier_en_cours(d["tableau"])
    if etat:
        print("Compte : palier %d, %d vie(s) restante(s). Données lues le %s." % (etat[0], etat[1], d["lu_le"]))
    palier_detail = args.palier or (etat[0] if etat else 4)

    debut = time.time()
    soirs = sorted({modele.soir_de(m["date"]) for m in d["matchs"] if m["date"] > d["lu_le"]})[:HORIZON_JOURS]
    resultats = {}
    for soir in soirs:
        cands, ecartes = modele.candidats_du_soir(d["cartes"], d["joueurs"], d["matchs"], soir,
                                                  apres=d["lu_le"], inclure_douteux=args.douteux)
        nb_matchs = len({c["match"] for c in cands})
        resultats[soir] = (cands, ecartes, nb_matchs,
                           {p: modele.meilleures_lineups(cands, cible, residus, etoiles=modele.etoiles_max(soir))
                            for p, cible in CIBLES.items()})
    duree = time.time() - debut

    ce_soir = soirs[0]
    cands, ecartes, nb_matchs, par_palier = resultats[ce_soir]
    print()
    print("=== Ce soir (%s) : %d matchs, %d joueurs jouables, %d écartés ===" % (ce_soir, nb_matchs, len(cands), len(ecartes)))
    print("   palier  cible   lineup 1   lineup 2   lineup 3   lineup 4   au moins une sur 4")
    for p, cible in CIBLES.items():
        qs = [l["q"] for l in par_palier[p]]
        toutes = 1.0
        for q in qs:
            toutes *= 1 - q
        print("   %d       %d     %s" % (p, cible, "".join("%-11s" % pct(q) for q in qs + [None] * 0)) +
              " " * (11 * (4 - len(qs))) + pct(1 - toutes))
    print()
    print("=== Détail du palier %d (cible %d) ===" % (palier_detail, CIBLES[palier_detail]))
    for rang, l in enumerate(par_palier[palier_detail], 1):
        afficher_lineup(rang, l)
    douteux = sorted((c for c in ecartes if c["statut"] and c["statut"] != "OUT" and c["projection"]),
                     key=lambda c: -c["mu"])
    if douteux:
        print("   Joueurs douteux écartés : " + ", ".join(
            "%s (%.1f★, %.0f pts, %s)" % (c["nom"], c["etoiles"], c["mu"], c["statut"]) for c in douteux[:8]))

    print()
    print("=== Soirs suivants : q de la meilleure lineup (blessures à venir non connues) ===")
    print("   soir         matchs  joueurs   " + "   ".join("palier %d" % p for p in CIBLES))
    for soir in soirs:
        cands, _, nb_matchs, par_palier = resultats[soir]
        print("   %s   %3d     %3d      %s" % (soir, nb_matchs, len(cands), "  ".join(
            "%-9s" % (pct(par_palier[p][0]["q"]) if par_palier[p] else "—") for p in CIBLES)))
    print()
    print("Calcul : %.1f s pour %d soirs, 6 cibles et 4 lineups chacune." % (duree, len(soirs)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
