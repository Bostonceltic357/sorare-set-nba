"""Relevé des matchs déjà joués du set : projection Sorare d'avant-match et score réel.

Sert à mesurer comment les scores réels s'écartent des projections (étape 2),
à résoudre le journal et au calibrage (étape 4). Données publiques, sans rapport avec un compte.

Le relevé est incrémental : seuls les matchs pas encore enregistrés sont interrogés.

Usage :
    python historique.py [--sortie donnees/historique.json]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone

from faisabilite import Client, date_utc, iso

RACINE = os.path.dirname(os.path.abspath(__file__))
CHEMIN = os.path.join(RACINE, "donnees", "historique.json")

Q_SET = "{ cardSet { currentSet(sport: NBA) { slug startDate } } }"

Q_CALENDRIER = """
query($du: ISO8601DateTime, $au: ISO8601DateTime) { cardSet { currentSet(sport: NBA) {
  competitionGames(fromDate: $du, toDate: $au) { games { id date } } } } }
"""

Q_MATCH = """
query($id: ID!) { anyGame(id: $id) { id date statusTyped
  playerGameScores { score projectedScore anyPlayer { slug }
    anyPlayerGameStats { playedInGame anyTeam { slug } } } } }
"""

Q_SCORES = """
query($slugs: [String!]) { players(slugs: $slugs) { slug
  ... on NBAPlayer { rawPlayerGameScores(last: 15) } } }
"""

PROJECTION_MIN = 10.0   # on ne garde les 15 derniers scores que des joueurs projetés au moins une fois à ce niveau
LOT = 100
RECUL_JOURS = 3         # à chaque mise à jour, on reparcourt le calendrier des derniers jours


def charger(chemin: str = CHEMIN) -> dict | None:
    if not os.path.exists(chemin):
        return None
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def mettre_a_jour(c: Client, chemin: str = CHEMIN, maintenant: datetime | None = None) -> dict:
    """Ajoute au relevé les matchs joués depuis la dernière fois, et rafraîchit les 15 derniers scores."""
    maintenant = maintenant or datetime.now(timezone.utc)
    h = charger(chemin)
    if h is None:
        debut = date_utc(c.appel(Q_SET)["cardSet"]["currentSet"]["startDate"])
        h = {"depuis": iso(debut), "lignes": [], "scores15": {}}
        d = debut
    else:
        d = max(date_utc(h["depuis"]), date_utc(h["lu_le"]) - timedelta(days=RECUL_JOURS))
    connus = {l["match"] for l in h["lignes"]}

    ids = {}
    while d < maintenant:  # fenêtres de 2 jours, limite de l'API
        rep = c.appel(Q_CALENDRIER, {"du": iso(d), "au": iso(min(d + timedelta(days=2), maintenant))})
        for comp in rep["cardSet"]["currentSet"]["competitionGames"]:
            for g in comp["games"]:
                if g["id"] not in connus:
                    ids[g["id"]] = g["date"]
        d += timedelta(days=2)

    nouveaux = 0
    for gid in sorted(ids, key=ids.get):
        g = c.appel(Q_MATCH, {"id": gid})["anyGame"]
        if g["statusTyped"] != "played":
            continue
        nouveaux += 1
        for p in g["playerGameScores"]:
            h["lignes"].append({
                "match": g["id"], "date": g["date"],
                "joueur": p["anyPlayer"]["slug"],
                "equipe": p["anyPlayerGameStats"]["anyTeam"]["slug"],
                "projection": p["projectedScore"],
                "score": p["score"],
                "a_joue": p["anyPlayerGameStats"]["playedInGame"],
            })

    slugs = sorted({l["joueur"] for l in h["lignes"] if l["projection"] >= PROJECTION_MIN})
    for i in range(0, len(slugs), LOT):
        for j in c.appel(Q_SCORES, {"slugs": slugs[i:i + LOT]})["players"]:
            h["scores15"][j["slug"]] = [s for s in (j.get("rawPlayerGameScores") or []) if s is not None]

    h["lu_le"] = iso(maintenant)
    h["nouveaux_matchs"] = nouveaux
    os.makedirs(os.path.dirname(chemin) or ".", exist_ok=True)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(h, f, ensure_ascii=False)
    return h


ABSENCE_MINIMUM_CAS = 300     # en dessous, la mesure est trop bruitée : on garde la valeur de config.yaml
ABSENCE_PROJECTION_MIN = 15.0
ABSENCE_ECART_MAX_JOURS = 4.0   # au-delà (pause du calendrier), l'écart n'est pas représentatif


def mesurer_absence(lignes: list[dict]) -> dict:
    """Risque d'absence par jour, mesuré sur les matchs joués du set.

    Parmi les joueurs projetés à 15 points ou plus qui ont joué un match, part de ceux qui n'ont pas joué
    le suivant, rapportée au nombre de jours entre les deux. Majore un peu le vrai risque : certaines de
    ces absences étaient annoncées à l'avance (statut douteux), et l'outil écarte déjà ces joueurs.
    """
    from collections import defaultdict
    par_joueur = defaultdict(list)
    for l in lignes:
        par_joueur[l["joueur"]].append(l)
    cas = absents = 0
    jours = 0.0
    for suite in par_joueur.values():
        suite.sort(key=lambda l: l["date"])
        for a, b in zip(suite, suite[1:]):
            ecart = (date_utc(b["date"]) - date_utc(a["date"])).total_seconds() / 86400
            if a["a_joue"] and a["projection"] >= ABSENCE_PROJECTION_MIN and 0 < ecart <= ABSENCE_ECART_MAX_JOURS:
                cas += 1
                absents += not b["a_joue"]
                jours += ecart
    if not cas:
        return {"par_jour": None, "cas": 0, "absents": 0, "par_match": None, "ecart_moyen": None, "surprise": None}
    par_match = absents / cas
    ecart_moyen = jours / cas
    # Absences « surprises » : joueur encore projeté au moment du match, qui ne joue pas. Elles sont déjà dans la
    # banque d'écarts (score 0) : on ne les compte pas une seconde fois dans le risque par jour.
    projetes = [l for l in lignes if l["projection"] >= ABSENCE_PROJECTION_MIN]
    surprise = sum(not l["a_joue"] for l in projetes) / len(projetes) if projetes else 0.0
    net = max(0.0, 1 - (1 - par_match) / (1 - surprise))
    # par jour : p tel que (1 - p) ** ecart_moyen = 1 - net
    return {"par_jour": 1 - (1 - net) ** (1 / ecart_moyen), "cas": cas, "absents": absents,
            "par_match": par_match, "ecart_moyen": ecart_moyen, "surprise": surprise}


def risque_absence(h: dict, valeur_config) -> tuple[float, str]:
    """Risque d'absence à utiliser : la mesure si elle repose sur assez de cas, sinon la valeur de config.yaml.

    `valeur_config` : un nombre pour l'imposer, ou « mesure » pour mesurer (2 % si la mesure manque).
    """
    if isinstance(valeur_config, (int, float)):
        return float(valeur_config), "imposé dans config.yaml"
    m = mesurer_absence(h["lignes"])
    if m["cas"] >= ABSENCE_MINIMUM_CAS:
        return m["par_jour"], "mesuré sur %d cas (%d absences au match suivant, hors %.1f %% d'absences surprises déjà comptées)" % (
            m["cas"], m["absents"], 100 * m["surprise"])
    return 0.02, "valeur par défaut, mesure trop courte (%d cas)" % m["cas"]


def main() -> int:
    ap = argparse.ArgumentParser(description="Relevé projections / scores réels des matchs joués")
    ap.add_argument("--sortie", default=CHEMIN)
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    c = Client()
    h = mettre_a_jour(c, args.sortie)
    print("%d nouveaux matchs ; au total %d matchs joués, %d lignes joueur-match, %d joueurs avec leurs 15 derniers scores" % (
        h["nouveaux_matchs"], len({l["match"] for l in h["lignes"]}), len(h["lignes"]), len(h["scores15"])))
    print("%d requêtes, complexité maximale %d, erreurs 429 : %d" % (c.requetes, c.complexite_max, c.tentatives_429))
    print("Enregistré dans", args.sortie)
    return 0


if __name__ == "__main__":
    sys.exit(main())
