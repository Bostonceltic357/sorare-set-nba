"""Projections lues à l'avance : de combien bougent-elles jusqu'au match ?

Une équipe sur plusieurs soirs est choisie avec des projections lues 1 à 3 jours avant le match. Elles bougent
encore (temps de jeu, rotation, retour d'un coéquipier). Ce module le mesure, passage après passage :
  - `noter` : à chaque passage, la projection de chaque joueur pour les matchs des soirs suivants, la première
    lue pour chaque jour d'avance ;
  - `resoudre` : une fois le match joué (relevé historique), chaque lecture devient une paire
    [jours d'avance, projection lue, projection finale] ;
  - `mesure` : par jour d'avance, écart moyen et écart-type de (finale - lue). Appliqués au modèle
    (modele.DERIVE_AVANCE) à partir de PAIRES_MINIMUM paires.

Un joueur dont la projection finale est nulle (déclaré absent entre-temps) est exclu : c'est le risque
d'absence, compté à part. Données publiques, sans rapport avec un compte.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta

import numpy as np

import modele

RACINE = os.path.dirname(os.path.abspath(__file__))
CHEMIN = os.path.join(RACINE, "donnees", "projections_avance.json")
PROJECTION_MIN = 10.0
PAIRES_MINIMUM = 300
JOURS_MAX = 7                 # mesure jour par jour, de 1 à 7 jours d'avance (le plan voit 8 soirs)
OUBLI_JOURS = 7               # une lecture dont le match n'est jamais apparu dans le relevé est oubliée


def charger(chemin: str = CHEMIN) -> dict:
    if not os.path.exists(chemin):
        return {"en_attente": {}, "paires": []}
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def ecrire(a: dict, chemin: str = CHEMIN) -> None:
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(a, f, ensure_ascii=False, separators=(",", ":"))


def noter(a: dict, matchs: list[dict], lu_le: str) -> int:
    """Garde, pour chaque match des soirs suivants, la première projection lue pour chaque jour d'avance."""
    aujourd_hui, n = modele.soir_de(lu_le), 0
    for m in matchs:
        jours = modele.ecart_jours(aujourd_hui, modele.soir_de(m["date"]))
        if jours < 1 or m["date"] <= lu_le:
            continue
        e = a["en_attente"].setdefault(m["id"], {"date": m["date"], "lectures": {}})
        for joueur, p in m["projections"].items():
            if p and p >= PROJECTION_MIN:
                lectures = e["lectures"].setdefault(joueur, {})
                if str(jours) not in lectures:
                    lectures[str(jours)] = round(float(p), 2)
                    n += 1
    return n


def resoudre(a: dict, lignes: list[dict], lu_le: str) -> int:
    """Transforme en paires les lectures des matchs désormais dans le relevé ; oublie les trop vieilles."""
    finales = {(l["match"], l["joueur"]): l["projection"] for l in lignes}
    joues = {l["match"] for l in lignes}
    limite = (datetime.fromisoformat(lu_le.replace("Z", "+00:00")) - timedelta(days=OUBLI_JOURS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    n = 0
    for match in list(a["en_attente"]):
        e = a["en_attente"][match]
        if match in joues:
            for joueur, lectures in e["lectures"].items():
                finale = finales.get((match, joueur))
                if not finale:
                    continue
                for jours, p in lectures.items():
                    a["paires"].append([int(jours), p, round(float(finale), 2)])
                    n += 1
            del a["en_attente"][match]
        elif e["date"] < limite:
            del a["en_attente"][match]
    return n


def mesure(a: dict) -> dict:
    """Par jour d'avance (1 à 7) : nombre de paires, biais et écart-type de (finale - lue), en points."""
    par_jour: dict[int, list[float]] = {}
    for jours, lue, finale in a["paires"]:
        par_jour.setdefault(min(int(jours), JOURS_MAX), []).append(finale - lue)
    sortie = {}
    for jours, d in sorted(par_jour.items()):
        d = np.asarray(d, dtype=float)
        sortie[jours] = {"paires": int(len(d)), "biais": float(d.mean()), "ecart": float(d.std()),
                         "applique": len(d) >= PAIRES_MINIMUM}
    return sortie


def appliquer(m: dict) -> None:
    """Branche dans le modèle les jours d'avance assez mesurés."""
    modele.DERIVE_AVANCE = {int(j): (v["biais"], v["ecart"]) for j, v in m.items() if v["applique"]}
