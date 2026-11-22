"""Joueurs conditionnels : statuts de tous les joueurs, opportunités du soir et journal pour recaler les chances.

- `lire_statuts` : statut de blessure de tous les joueurs des matchs à venir (titulaires adverses et coéquipiers
  compris, pas seulement les cartes des comptes), branché dans modele.STATUTS ;
- `opportunites` : cartes à 1 ou 1,5 étoile d'un compte dont la projection du soir monte parce qu'un titulaire de leur
  équipe est forfait ou incertain et projeté absent (le levier « 1 étoile à 30 points ») ;
- journal `donnees/conditionnels.csv` : chaque remplaçant gonflé par un titulaire incertain, la dernière lecture
  d'avant-match, puis si le titulaire a joué et le score du remplaçant. Sert à recaler
  modele.ABSENCE_TITULAIRE_INCERTAIN (hypothèse de départ : 50 %).
Aucun identifiant de compte dans ce fichier ni dans le journal.
"""

from __future__ import annotations

import csv
import os

import modele

RACINE = os.path.dirname(os.path.abspath(__file__))
CHEMIN = os.path.join(RACINE, "donnees", "conditionnels.csv")
COLONNES = ["soir", "match", "date", "remplacant", "nom_remplacant", "equipe", "l10_remplacant", "projection",
            "titulaire", "nom_titulaire", "statut", "l10_titulaire", "projection_titulaire", "lu_le",
            "titulaire_a_joue", "score_remplacant"]
ETOILES_MAX_OPPORTUNITE = 1.5
PROJECTION_MIN_OPPORTUNITE = 18.0   # en dessous, pas utile pour une équipe (bonus d'édition compris)
RECALAGE_MINIMUM = 20          # cas résolus avant de remplacer l'hypothèse de 50 %
RECALAGE_PRIOR = 10            # poids de l'hypothèse de départ dans le recalage


def lire_statuts(client, matchs: list[dict], lire_joueurs) -> dict[str, dict]:
    """slug -> {nom, equipe, statut, l10} pour tous les joueurs des matchs (une requête par lot de 40 joueurs)."""
    slugs = sorted({s for m in matchs for s in m["projections"]})
    return {s: {"nom": j["nom"], "equipe": j.get("equipe"), "l10": j.get("l10"),
                "statut": (j.get("blessures") or [{}])[0].get("status")}
            for s, j in lire_joueurs(client, slugs).items()}


def titulaires_absents(slug: str, j: dict, projection: float | None, m: dict) -> list[dict]:
    """Titulaires de l'équipe de `slug` absents (OUT) ou incertains et projetés absents, si sa projection a sauté."""
    l10, equipe = j.get("l10"), j.get("equipe")
    if not projection or not l10 or not equipe:
        return []
    if projection < modele.SAUT_RAPPORT * l10 or projection - l10 < modele.SAUT_POINTS:
        return []
    sortie = []
    for s, p in m["projections"].items():
        t = modele.STATUTS.get(s)
        if s == slug or not t or t.get("equipe") != equipe:
            continue
        lt = float(t.get("l10") or 0)
        if lt < max(modele.L10_TITULAIRE, l10):
            continue
        if t.get("statut") == "OUT" or (t.get("statut") in modele.INCERTAINS and (p or 0) < modele.PROJETE_ABSENT * lt):
            sortie.append({"nom": t.get("nom", s), "statut": t["statut"], "l10": lt})
    return sorted(sortie, key=lambda x: -x["l10"])


def opportunites(cartes: list[dict], joueurs: dict, matchs: list[dict], soir: str, lu_le: str,
                 dans_le_plan: set[str] = frozenset()) -> list[dict]:
    """Cartes à 1 ou 1,5 étoile dont la projection du soir est gonflée par l'absence d'un titulaire."""
    meilleure: dict[str, dict] = {}
    for c in cartes:
        if c["joueur"] not in meilleure or c["bonus"] > meilleure[c["joueur"]]["bonus"]:
            meilleure[c["joueur"]] = c
    sortie = []
    for m in matchs:
        if modele.soir_de(m["date"]) != soir or m["date"] <= lu_le:
            continue
        for slug, projection in m["projections"].items():
            c, j = meilleure.get(slug), joueurs.get(slug)
            if c is None or j is None or not j.get("etoiles") or j["etoiles"] > ETOILES_MAX_OPPORTUNITE:
                continue
            if (j.get("blessures") or [{}])[0].get("status"):
                continue
            absents = titulaires_absents(slug, j, projection, m)
            if not absents or projection * c["bonus"] < PROJECTION_MIN_OPPORTUNITE:
                continue
            sortie.append({"joueur": slug, "nom": j["nom"], "etoiles": j["etoiles"], "bonus": round(100 * (c["bonus"] - 1)),
                           "projection": round(projection * c["bonus"], 1), "l10": j["l10"], "date": m["date"],
                           "absents": absents, "certain": all(a["statut"] == "OUT" for a in absents),
                           "dans_le_plan": slug in dans_le_plan, "photo": c.get("photo")})
    return sorted(sortie, key=lambda x: -(x["projection"] - x["l10"]))


# --------------------------------------------------------------------------
# Journal
# --------------------------------------------------------------------------

def charger(chemin: str = CHEMIN) -> list[dict]:
    if not os.path.exists(chemin):
        return []
    with open(chemin, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def ecrire(lignes: list[dict], chemin: str = CHEMIN) -> None:
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLONNES, delimiter=";")
        w.writeheader()
        w.writerows(sorted(lignes, key=lambda l: (l["date"], l["match"], l["remplacant"])))


def noter(lignes: list[dict], matchs: list[dict], lu_le: str) -> int:
    """Note (ou remplace par la plus récente) chaque remplaçant gonflé par un titulaire incertain, avant son match."""
    notees = 0
    for m in matchs:
        if m["date"] <= lu_le:
            continue
        for slug, projection in m["projections"].items():
            j = modele.STATUTS.get(slug)
            if not j or j.get("statut"):
                continue
            dep = modele.titulaire_incertain(slug, j, projection, m)
            if not dep:
                continue
            ligne = {"soir": modele.soir_de(m["date"]), "match": m["id"], "date": m["date"], "remplacant": slug,
                     "nom_remplacant": j["nom"], "equipe": j["equipe"], "l10_remplacant": j["l10"],
                     "projection": round(projection, 2), "titulaire": dep["joueur"], "nom_titulaire": dep["nom"],
                     "statut": dep["statut"], "l10_titulaire": dep["l10"],
                     "projection_titulaire": round(m["projections"].get(dep["joueur"]) or 0.0, 2), "lu_le": lu_le,
                     "titulaire_a_joue": "", "score_remplacant": ""}
            lignes[:] = [l for l in lignes if not (l["match"] == m["id"] and l["remplacant"] == slug)]
            lignes.append(ligne)
            notees += 1
    # Un cas noté plus tôt qui ne l'est plus avant le match (statut tombé, projections revues) : retiré, la dernière
    # lecture d'avant-match fait foi
    vus = {(m["id"], s) for m in matchs if m["date"] > lu_le for s in m["projections"]
           if modele.STATUTS.get(s) and modele.titulaire_incertain(s, modele.STATUTS[s], m["projections"][s], m)}
    a_venir = {m["id"] for m in matchs if m["date"] > lu_le}
    lignes[:] = [l for l in lignes if l["match"] not in a_venir or (l["match"], l["remplacant"]) in vus]
    return notees


def resoudre(lignes: list[dict], historique_lignes: list[dict]) -> int:
    """Complète les cas dont le match est relevé : le titulaire a-t-il joué, et le score du remplaçant."""
    index = {(l["match"], l["joueur"]): l for l in historique_lignes}
    resolues = 0
    for l in lignes:
        if l["titulaire_a_joue"] != "":
            continue
        t, r = index.get((l["match"], l["titulaire"])), index.get((l["match"], l["remplacant"]))
        if t is None and r is None:
            continue
        l["titulaire_a_joue"] = "1" if t and t.get("a_joue") else "0"
        l["score_remplacant"] = "%.1f" % r["score"] if r and r.get("a_joue") else "0"
        resolues += 1
    return resolues


def mesure(lignes: list[dict]) -> dict:
    """Part des titulaires incertains (projetés absents) vraiment absents, et chance retenue pour la décote."""
    # un titulaire compte une fois par match, même s'il gonfle plusieurs remplaçants
    faites = {(l["match"], l["titulaire"]): l["titulaire_a_joue"] for l in lignes if l["titulaire_a_joue"] != ""}
    absents = sum(1 for v in faites.values() if v == "0")
    n = len(faites)
    if n >= RECALAGE_MINIMUM:
        p = (absents + RECALAGE_PRIOR * 0.5) / (n + RECALAGE_PRIOR)
        return {"cas": n, "absents": absents, "retenue": p, "applique": True}
    return {"cas": n, "absents": absents, "retenue": modele.ABSENCE_TITULAIRE_INCERTAIN, "applique": False}
