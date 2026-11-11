"""Équipes Hot Streak réellement engagées, saisies depuis la page (étape « comme Sorare »).

- La page enregistre les équipes dans Cloudflare KV, via functions/api/equipes.js.
- Le robot les récupère en début de passage (recuperer), écarte leurs cartes du conseil Hot Streak
  (cartes_engagees) et calcule où elles en sont (suivre) : score des joueurs qui ont joué, projection des
  autres, ce qu'il reste à faire et la chance de passer.

Une équipe saisie : {"id", "le": date ISO de l'engagement, "palier", "cible",
                     "cartes": [{"joueur": slug, "edition", "bonus", "nom"}]}.
Chaque carte compte sur le premier match de son joueur après « le ». Une équipe est terminée quand ses
5 matchs sont joués ; elle reste affichée un jour, puis disparaît.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import timedelta

import modele

RACINE = os.path.dirname(os.path.abspath(__file__))
CHEMIN = os.path.join(RACINE, "donnees", "equipes_saisies.json")
SEL_ECRITURE = b"set-nba-ecriture"
ITERATIONS_ECRITURE = 200_000


def jeton_ecriture(mot_de_passe: str) -> str:
    """Jeton envoyé par la page et le robot au service d'enregistrement (même calcul que dans index.html)."""
    return hashlib.pbkdf2_hmac("sha256", mot_de_passe.encode("utf-8"), SEL_ECRITURE, ITERATIONS_ECRITURE).hex()


def empreinte(jeton: str) -> str:
    """Ce que connaît le service : l'empreinte SHA-256 du jeton, jamais le jeton ni le mot de passe."""
    return hashlib.sha256(jeton.encode("ascii")).hexdigest()


def recuperer(adresse: str, jeton: str, chemin: str = CHEMIN) -> dict:
    """Lit toutes les équipes saisies et les garde dans donnees/equipes_saisies.json. En cas d'échec, garde l'ancienne copie."""
    req = urllib.request.Request(adresse.rstrip("/") + "/api/equipes",
                                 headers={"Authorization": "Bearer " + jeton, "User-Agent": "sorare-set-nba"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            equipes = json.load(r)
    except (urllib.error.URLError, ValueError) as e:
        print("Équipes saisies : lecture impossible (%s), dernière copie utilisée." % e)
        return charger(chemin)
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(equipes, f, ensure_ascii=False)
    return equipes


def charger(chemin: str = CHEMIN) -> dict:
    if not os.path.exists(chemin):
        return {}
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def match_compte(joueur: str, le: str, joues: dict, a_venir: list[dict]):
    """Premier match du joueur après l'engagement : (match joué, None) ou (None, match à venir) ou (None, None)."""
    passes = sorted((l for l in joues.get(joueur, []) if l["date"] > le), key=lambda l: l["date"])
    if passes:
        return passes[0], None
    for m in sorted(a_venir, key=lambda m: m["date"]):
        if m["date"] > le and joueur in m["projections"]:
            return None, m
    return None, None


def suivre(equipes: list[dict], historique_lignes: list[dict], matchs: list[dict], joueurs: dict, lu_le: str,
           residus, absence_par_jour: float) -> list[dict]:
    """Où en est chaque équipe saisie. Les équipes terminées depuis plus d'un jour sont retirées."""
    joues: dict[str, list[dict]] = {}
    for l in historique_lignes:
        joues.setdefault(l["joueur"], []).append(l)
    a_venir = [m for m in matchs if m["date"] > lu_le]
    soir = modele.soir_de(lu_le)
    resultat = []
    for e in equipes:
        cartes, total, mus, sigmas, absences, dernier = [], 0.0, [], [], [], ""
        for c in e["cartes"]:
            joue, prevu = match_compte(c["joueur"], max(e["le"], c.get("apres") or ""), joues, a_venir)
            j = joueurs.get(c["joueur"], {})
            ligne = {**c, "nom": j.get("nom", c.get("nom", c["joueur"])), "etoiles": j.get("etoiles"), "photo": c.get("photo")}
            if joue:
                points = joue["score"] * c["bonus"]
                total += points
                dernier = max(dernier, joue["date"])
                ligne.update({"joue": True, "points": round(points, 1), "date": joue["date"]})
            elif prevu:
                projection = prevu["projections"].get(c["joueur"]) or 0.0
                mus.append(projection * c["bonus"])
                sigmas.append(modele.dispersion_carte(j.get("scores15", ()), projection, c["bonus"]) if projection else 0.0)
                absences.append(modele.proba_absence(modele.ecart_jours(soir, modele.soir_de(prevu["date"])), absence_par_jour))
                dernier = max(dernier, prevu["date"])
                ligne.update({"joue": False, "points": round(projection * c["bonus"], 1), "date": prevu["date"]})
            else:
                ligne.update({"joue": False, "points": None, "date": None})
            cartes.append(ligne)
        cible = float(e.get("cible") or 0)
        reste = max(0.0, cible - total)
        termine = all(x["joue"] for x in cartes)
        if termine and dernier and dernier < modele.iso_moins(lu_le, timedelta(days=1)):
            continue                                       # terminée depuis plus d'un jour : on n'en parle plus
        if termine or reste <= 0:
            q = 1.0 if total >= cible else 0.0
        elif not mus:
            q = 0.0
        else:
            q = modele.proba_avec_absences(mus, sigmas, absences, reste, residus)
        etat = "terminee" if termine else ("en_cours" if any(x["joue"] for x in cartes) else "en_attente")
        resultat.append({"id": e["id"], "le": e["le"], "palier": e.get("palier"), "cible": cible,
                         "total": round(total, 1), "reste": round(reste, 1), "q": q, "etat": etat,
                         "reussie": termine and total >= cible, "fin": dernier or None, "cartes": cartes})
    return resultat


def cartes_engagees(suivies: list[dict]) -> list[tuple[str, str]]:
    """(joueur, édition) de chaque carte d'une équipe pas encore terminée : à retirer du conseil Hot Streak."""
    return [(c["joueur"], c["edition"]) for e in suivies if e["etat"] != "terminee" for c in e["cartes"]]


def retirer(cartes: list[dict], engagees: list[tuple[str, str]]) -> list[dict]:
    """Retire une carte de la galerie par carte engagée ; un second exemplaire de la même édition reste disponible."""
    a_retirer: dict[tuple[str, str], int] = {}
    for cle in engagees:
        a_retirer[cle] = a_retirer.get(cle, 0) + 1
    reste = []
    for c in cartes:
        cle = (c["joueur"], c["edition"])
        if a_retirer.get(cle, 0) > 0:
            a_retirer[cle] -= 1
            continue
        reste.append(c)
    return reste


def main() -> int:
    """python equipes.py <adresse du site> : récupère les équipes saisies (le mot de passe vient de PAGE_MOT_DE_PASSE)."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    mot_de_passe = os.environ.get("PAGE_MOT_DE_PASSE", "")
    if len(sys.argv) < 2 or not mot_de_passe:
        print("Usage : PAGE_MOT_DE_PASSE=... python equipes.py https://<site>.pages.dev", file=sys.stderr)
        return 2
    if sys.argv[1] == "--empreinte":
        print(empreinte(jeton_ecriture(mot_de_passe)))
        return 0
    equipes = recuperer(sys.argv[1], jeton_ecriture(mot_de_passe))
    print("Équipes saisies : %s." % (", ".join("%s %d" % (k, len(v)) for k, v in equipes.items()) or "aucune"))
    return 0


if __name__ == "__main__":
    sys.exit(main())


# --------------------------------------------------------------------------
# Arbitrage : garder, annuler ou refaire les équipes en jeu
# --------------------------------------------------------------------------

GAIN_MINIMUM = 0.005          # un changement n'est conseillé que s'il relève la chance d'au moins 0,5 point
FENETRE_MAX = 4


def _meilleure(cartes: list[dict], joueurs: dict, matchs: list[dict], lu_le: str, cible: float, residus,
               absence_par_jour: float, soirs_max: int = FENETRE_MAX) -> dict | None:
    """Meilleure équipe composable maintenant, résolue cette nuit ou sur 2 à `soirs_max` soirs."""
    soirs = sorted({modele.soir_de(m["date"]) for m in matchs if m["date"] > lu_le})[:soirs_max]
    meilleure = None
    for k in range(1, len(soirs) + 1):
        cands, _ = modele.candidats_fenetre(cartes, joueurs, matchs, soirs[:k], apres=lu_le, par_jour=absence_par_jour)
        trouvees = modele.meilleures_lineups(cands, cible, residus, nombre=1)
        if trouvees and (meilleure is None or trouvees[0]["q"] > meilleure["q"]):
            meilleure = {**trouvees[0], "soirs": k}
    return meilleure


def arbitrer(suivies: list[dict], cartes: list[dict], joueurs: dict, matchs: list[dict], lu_le: str, cible: float,
             vies_libres: int, residus, absence_par_jour: float) -> dict | None:
    """Compare toutes les façons de jouer les équipes en jeu et retient celle qui passe le palier le plus souvent.

    - Une équipe en cours peut être gardée ou annulée : annulée, elle perd sa vie et libère ses 5 cartes.
    - Une équipe en attente se modifie sans coût : elle est refaite avec les meilleures cartes disponibles.
    - S'il n'y a pas d'équipe en attente mais une vie libre, une équipe nouvelle peut être engagée avec elle.
    Le critère est la chance qu'au moins une équipe passe le palier (le temps n'est pas compté).
    """
    from itertools import combinations
    en_cours = [e for e in suivies if e["etat"] == "en_cours"]
    en_attente = [e for e in suivies if e["etat"] == "en_attente"]
    if not en_cours and not en_attente:
        return None
    places = len(en_attente) + (1 if not en_attente and vies_libres > 0 else 0)

    def chance(qs):
        rate = 1.0
        for q in qs:
            rate *= 1 - q
        return 1 - rate

    actuel = chance([e["q"] for e in en_cours + en_attente])

    def evaluer(soirs_max):
        options = []
        for n in range(len(en_cours) + 1):
            for annulees in combinations(en_cours, n):
                gardees = [e for e in en_cours if e not in annulees]
                reserve = retirer(cartes, [(c["joueur"], c["edition"]) for e in gardees for c in e["cartes"]])
                nouvelles = []
                for _ in range(places):
                    l = _meilleure(reserve, joueurs, matchs, lu_le, cible, residus, absence_par_jour, soirs_max)
                    if l is None:
                        break
                    nouvelles.append(l)
                    reserve = retirer(reserve, [(c["joueur"], c["edition"]) for c in l["cartes"]])
                options.append({"annuler": [e["id"] for e in annulees], "garder": [e["id"] for e in gardees],
                                "nouvelles": nouvelles, "chance": chance([e["q"] for e in gardees] + [l["q"] for l in nouvelles])})
        meilleure = max(options, key=lambda o: o["chance"])
        sans_annuler = next(o for o in options if not o["annuler"])
        if meilleure["annuler"] and meilleure["chance"] - sans_annuler["chance"] < GAIN_MINIMUM:
            meilleure = sans_annuler                   # annuler ne vaut pas le coup pour si peu
        return meilleure, sans_annuler, options

    meilleure, sans_annuler, options = evaluer(FENETRE_MAX)
    changer = meilleure["chance"] - actuel >= GAIN_MINIMUM
    # Variante rapide : uniquement des équipes résolues cette nuit, utile quand attendre plusieurs soirs coûte cher
    rapide = None
    if changer and any(l.get("soirs", 1) > 1 for l in meilleure["nouvelles"]):
        r, _, _ = evaluer(1)
        if r["chance"] - actuel >= GAIN_MINIMUM:
            rapide = r
    return {"actuel": actuel, "places": places, "en_attente": [e["id"] for e in en_attente],
            "conseil": meilleure if changer else None, "rapide": rapide, "sans_annuler": sans_annuler["chance"],
            "options": sorted(({"annuler": o["annuler"], "chance": o["chance"]} for o in options), key=lambda o: -o["chance"])}
