"""Scores longs : les 82 derniers matchs officiels de chaque joueur, pour un écart-type plus fiable.

L'écart-type d'un joueur (modele.dispersion_brute) mélange ses 15 derniers scores, frais à chaque passage,
et ses 82 derniers matchs officiels, relus une fois par semaine ici :
    variance = (n15 * var(15 derniers) + POIDS_LONG * var(82 derniers)) / (n15 + POIDS_LONG)
Rejeu du 12 novembre 2026 (11 347 matchs depuis janvier 2026, 295 joueurs) : mieux que les 15 derniers seuls,
dans toutes les tranches de projection. Voir le cahier des charges, section 3.1.

Les matchs sans journée Sorare (présaison, All-Star Game) ne comptent pas. Les 15 derniers scores du passage
(rawPlayerGameScores) n'ont pas de date : on en retire les scores de présaison de la saison en cours, relevés ici.

Usage (une fois par semaine, avant valeur_cartes.py) :
    python scores_longs.py
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone

import modele

RACINE = os.path.dirname(os.path.abspath(__file__))
CHEMIN = os.path.join(RACINE, "donnees", "scores_longs.json")
LONGUEUR = 82                 # une saison régulière
PROJECTION_MIN = 10.0         # joueurs relus : projetés au moins une fois à ce niveau dans le relevé du set
PAGE = 50                     # limite de complexité de l'API anonyme
DEBUT_ECARTS = "2025-10-15"   # écarts projection -> score gardés depuis le début de la saison passée
PROJECTION_ECARTS = 15.0

Q = """query($s: String!, $a: String) { anyPlayer(slug: $s) { ... on NBAPlayer {
  allPlayerGameScores(first: %d, after: $a) { pageInfo { hasNextPage endCursor }
    nodes { score projectedScore anyGame { date so5Fixture { slug } } anyPlayerGameStats { playedInGame } } } } } }""" % PAGE


def relire_joueur(c, slug: str, debut_saison: str) -> dict:
    """82 derniers scores officiels joués (du plus récent au plus ancien), scores hors journée depuis `debut_saison`,
    et écarts [date, projection, score] des matchs officiels projetés à 15 ou plus depuis DEBUT_ECARTS
    (absent : score 0, comme dans la banque d'écarts)."""
    officiels, hors, ecarts, apres = [], [], [], None
    while True:
        page = c.appel(Q, {"s": slug, "a": apres})["anyPlayer"]["allPlayerGameScores"]
        for n in page["nodes"]:
            joue = (n.get("anyPlayerGameStats") or {}).get("playedInGame")
            date, p = n["anyGame"]["date"], n.get("projectedScore") or 0.0
            if n["anyGame"].get("so5Fixture") is not None and date >= DEBUT_ECARTS and p >= PROJECTION_ECARTS:
                ecarts.append([date, round(p, 2), (n["score"] or 0.0) if joue else 0.0])
            if n["score"] is None or not joue:
                continue
            if n["anyGame"].get("so5Fixture") is None:
                if n["anyGame"]["date"] >= debut_saison:
                    hors.append(n["score"])
            elif len(officiels) < LONGUEUR:
                officiels.append(n["score"])
        # 82 matchs officiels remontent avant le début de la saison en cours : la présaison est alors relevée
        dernier = page["nodes"][-1]["anyGame"]["date"] if page["nodes"] else ""
        if (len(officiels) >= LONGUEUR and dernier < DEBUT_ECARTS) or not page["pageInfo"]["hasNextPage"]:
            return {"scores": officiels, "hors_journee": hors, "ecarts": ecarts}
        apres = page["pageInfo"]["endCursor"]


def debut_de_saison(maintenant: datetime) -> str:
    """1er septembre de la saison NBA en cours."""
    annee = maintenant.year if maintenant.month >= 9 else maintenant.year - 1
    return "%d-09-01" % annee


def charger(chemin: str = CHEMIN) -> dict:
    if not os.path.exists(chemin):
        return {}
    with open(chemin, encoding="utf-8") as f:
        return json.load(f).get("joueurs", {})


def sans_hors_journee(scores15: list[float], hors: list[float]) -> list[float]:
    """Retire des 15 derniers scores (sans date) ceux des matchs hors journée relevés, un pour un."""
    reste, a_retirer = [], list(hors)
    for s in scores15:
        if s in a_retirer:
            a_retirer.remove(s)
        else:
            reste.append(s)
    return reste


FORME_MATCHS = 30           # matchs joués pour le biais de projection d'un joueur
FORME_L10 = 10


def corrections_forme(longs: dict, h: dict) -> dict:
    """Par joueur : (biais moyen score - projection sur ses 30 derniers matchs joués, nombre de matchs, moyenne des 10
    derniers). Matchs officiels projetés à 15 ou plus : saison passée et début de saison (relevé du lundi), puis le set
    (relevé quotidien, prioritaire)."""
    par: dict[str, dict[str, tuple[float, float, bool]]] = {}
    for slug, v in longs.items():
        for d, p, sc in v.get("ecarts", ()):
            par.setdefault(slug, {})[d[:10]] = (p, sc, sc > 0)
    for l in h.get("lignes", ()):
        if (l.get("projection") or 0) >= PROJECTION_ECARTS:
            par.setdefault(l["joueur"], {})[l["date"][:10]] = (l["projection"], l["score"] or 0.0, bool(l.get("a_joue", (l["score"] or 0) > 0)))
    sortie = {}
    for slug, jours in par.items():
        joues = [(p, sc) for d, (p, sc, j) in sorted(jours.items(), reverse=True) if j and sc > 0]
        if len(joues) < 5:
            continue
        recents = joues[:FORME_MATCHS]
        biais = sum(sc - p for p, sc in recents) / len(recents)
        l10 = sum(sc for _, sc in joues[:FORME_L10]) / min(FORME_L10, len(joues)) if len(joues) >= 5 else None
        sortie[slug] = (round(biais, 2), len(recents), round(l10, 2) if l10 is not None else None)
    return sortie


def appliquer(longs: dict, h: dict | None = None, joueurs: dict | None = None) -> None:
    """Branche les scores longs dans le modèle et nettoie les 15 derniers scores du relevé et des joueurs lus.

    Avec le relevé `h` : les écarts projection -> score d'avant le set rejoignent la banque d'écarts (modele.ECARTS_LONGS) ;
    ceux du set y sont déjà, par le relevé.
    """
    modele.SCORES_LONGS = {s: v["scores"] for s, v in longs.items() if v.get("scores")}
    if h is not None:
        modele.CORRECTIONS = corrections_forme(longs, h)
        debut_set = h.get("depuis", "")
        modele.ECARTS_LONGS = [(s, p, sc) for s, v in longs.items() for d, p, sc in v.get("ecarts", ()) if d < debut_set]
    for slug, v in longs.items():
        if not v.get("hors_journee"):
            continue
        if h is not None and slug in h.get("scores15", {}):
            h["scores15"][slug] = sans_hors_journee(h["scores15"][slug], v["hors_journee"])
        if joueurs is not None and slug in joueurs and joueurs[slug].get("scores15"):
            joueurs[slug]["scores15"] = sans_hors_journee(joueurs[slug]["scores15"], v["hors_journee"])


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    import historique
    from faisabilite import Client, iso
    maintenant = datetime.now(timezone.utc)
    h = historique.charger() or {"lignes": []}
    slugs = {l["joueur"] for l in h["lignes"] if (l["projection"] or 0) >= PROJECTION_MIN}
    chemin_set = os.path.join(RACINE, "donnees", "joueurs_set.json")
    if os.path.exists(chemin_set):
        with open(chemin_set, encoding="utf-8") as f:
            slugs |= {s for s, j in json.load(f).items() if (j.get("l10") or 0) >= PROJECTION_MIN}
    c = Client()
    debut = debut_de_saison(maintenant)
    joueurs = {}
    for i, slug in enumerate(sorted(slugs)):
        try:
            joueurs[slug] = relire_joueur(c, slug, debut)
        except Exception as e:          # un joueur illisible ne bloque pas les autres
            print("  %s : %s" % (slug, str(e)[:120]))
        if i % 50 == 0:
            print("  %d / %d joueurs relus" % (i, len(slugs)), flush=True)
    os.makedirs(os.path.dirname(CHEMIN), exist_ok=True)
    with open(CHEMIN, "w", encoding="utf-8") as f:
        json.dump({"calcule_le": iso(maintenant), "joueurs": joueurs}, f, ensure_ascii=False)
    print("Scores longs : %d joueurs, %d avec au moins 15 matchs officiels." % (
        len(joueurs), sum(1 for v in joueurs.values() if len(v["scores"]) >= 15)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
