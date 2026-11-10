"""Étape 2 — comparaison chiffrée des méthodes de calcul de q.

1. Comment les scores réels s'écartent des projections Sorare (matchs joués du set).
2. Sur la lineup relevée à l'étape 1 : formule normale, simulation, distribution réelle.
3. Contrôle sur le passé : des lineups tirées au hasard parmi les joueurs bien projetés
   de chaque soir déjà joué ont-elles atteint les cibles aussi souvent que prévu ?

Usage : python comparaison_etape2.py     (lit donnees/historique.json, sans réseau)
"""

from __future__ import annotations

import json
import math
import os
import sys
from collections import defaultdict
from datetime import timedelta

import numpy as np

import modele
from faisabilite import date_utc

RACINE = os.path.dirname(os.path.abspath(__file__))
CIBLES = [150, 180, 210, 240, 270, 290]


def pct(x: float) -> str:
    return "%6.2f %%" % (100 * x) if x >= 0.0995 else "%6.3f %%" % (100 * x)


def soir(date: str) -> str:
    """Un soir NBA va de 11:00 UTC à 11:00 UTC le lendemain."""
    return (date_utc(date) - timedelta(hours=11)).strftime("%Y-%m-%d")


def partie_1(h: dict) -> None:
    print("== 1. Écart entre score réel et projection (%d lignes joueur-match, du %s au %s)" % (
        len(h["lignes"]), h["depuis"][:10], h["lu_le"][:10]))
    print("   projection    lignes  n'a pas joué  écart moyen  écart-type")
    for bas, haut in ((15, 25), (25, 35), (35, 45), (45, 99)):
        l = [x for x in h["lignes"] if bas <= x["projection"] < haut]
        e = np.array([x["score"] - x["projection"] for x in l])
        print("   %2d à %2d      %5d     %5.1f %%       %+5.1f       %5.1f" % (
            bas, haut, len(l), 100 * np.mean([not x["a_joue"] for x in l]), e.mean(), e.std()))
    z = modele.banque_residus(h["lignes"], h["scores15"])
    print("   Écarts réduits z = (score - projection) / dispersion du modèle : %d valeurs, moyenne %+.2f, écart-type %.2f" % (
        len(z), z.mean(), z.std()))
    print("   seuil    P(z > seuil) réel   loi normale     P(z < -seuil) réel")
    for k in (1.0, 1.5, 2.0, 2.5, 3.0):
        print("   %.1f        %s        %s          %s" % (
            k, pct(np.mean(z > k)), pct(0.5 * math.erfc(k / math.sqrt(2))), pct(np.mean(z < -k))))


def partie_2(h: dict) -> None:
    with open(os.path.join(RACINE, "tests", "donnees", "lineup_etape1.json"), encoding="utf-8") as f:
        fixture = json.load(f)
    mus, sigmas = modele.parametres(fixture["cartes"])
    z = modele.banque_residus(h["lignes"], h["scores15"])
    print("== 2. %s" % fixture["origine"])
    print("   total projeté %.1f, écart-type %.1f" % (sum(mus), math.sqrt(sum(s * s for s in sigmas))))
    print("   cible   formule normale   simulation normale   distribution réelle   rapport réelle / normale")
    for cible in CIBLES:
        qn = modele.proba_normale(mus, sigmas, cible)
        qs = modele.proba_simulee_normale(mus, sigmas, cible, 1_000_000, graine=1)
        qe = modele.proba_empirique(mus, sigmas, cible, z)
        print("   %d       %s          %s            %s             x %.2f" % (
            cible, pct(qn), pct(qs), pct(qe), qe / qn))


def partie_3(h: dict, tirages: int = 4000, sous_echantillon: int = 150) -> None:
    """Lineups au hasard, 5 joueurs projetés à 28 ou plus le même soir, total projeté entre 185 et 215."""
    par_soir = defaultdict(list)
    for l in h["lignes"]:
        if l["projection"] >= 28 and len(h["scores15"].get(l["joueur"], ())) >= modele.SCORES_MINIMUM:
            par_soir[soir(l["date"])].append(l)
    rng = np.random.default_rng(3)
    cibles = [240, 270, 290]
    reel = {c: [] for c in cibles}
    normale = {c: [] for c in cibles}
    empirique = {c: [] for c in cibles}
    nb_soirs = 0
    for s, joueurs in sorted(par_soir.items()):
        if len(joueurs) < 12:
            continue
        nb_soirs += 1
        # banque de résidus construite sans ce soir-là : la prévision n'a pas vu le résultat
        z = modele.banque_residus([l for l in h["lignes"] if soir(l["date"]) != s], h["scores15"])
        proj = np.array([l["projection"] for l in joueurs])
        score = np.array([l["score"] for l in joueurs])
        sig = np.array([modele.dispersion_brute(h["scores15"][l["joueur"]], l["projection"]) for l in joueurs])
        gardees = 0
        for _ in range(tirages * 20):
            if gardees >= tirages:
                break
            i = rng.choice(len(joueurs), 5, replace=False)
            if not 185 <= proj[i].sum() <= 215:
                continue
            gardees += 1
            for c in cibles:
                reel[c].append(score[i].sum() >= c)
                normale[c].append(modele.proba_normale(proj[i], sig[i], c))
                if gardees <= sous_echantillon:
                    empirique[c].append(modele.proba_empirique(proj[i], sig[i], c, z))
    print("== 3. Contrôle sur le passé : %d lineups au hasard sur %d soirs joués" % (len(reel[240]), nb_soirs))
    print("   (5 joueurs projetés à 28 ou plus le même soir, total projeté entre 185 et 215, sans bonus)")
    print("   cible   atteinte en réalité   prévu formule normale   prévu distribution réelle")
    for c in cibles:
        print("   %d        %s              %s                 %s" % (
            c, pct(np.mean(reel[c])), pct(np.mean(normale[c])), pct(np.mean(empirique[c]))))
    print("   Les lineups d'un même soir partagent des joueurs : ces fréquences reposent sur %d soirs," % nb_soirs)
    print("   pas sur des milliers d'essais indépendants. Ordre de grandeur seulement.")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    with open(os.path.join(RACINE, "donnees", "historique.json"), encoding="utf-8") as f:
        h = json.load(f)
    partie_1(h)
    partie_2(h)
    partie_3(h)
    return 0


if __name__ == "__main__":
    sys.exit(main())
