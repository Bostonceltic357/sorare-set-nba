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
