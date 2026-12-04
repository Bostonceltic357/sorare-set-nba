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
    # Matchs pas encore relevés, y compris ceux déjà commencés (score pas encore publié) : un joueur en train de jouer
    # compte sur CE match, pas sur le suivant (bug du 14/11/2026 : passage juste après les matchs de la nuit)
    a_venir = list(matchs)
    soir = modele.soir_de(lu_le)
    resultat = []
    for e in equipes:
        cartes, total, mus, sigmas, absences, dernier = [], 0.0, [], [], [], ""
        for c in e["cartes"]:
            joue, prevu = match_compte(c["joueur"], max(e["le"], c.get("apres") or ""), joues, a_venir)
            j = joueurs.get(c["joueur"], {})
            ligne = {**c, "nom": j.get("nom", c.get("nom", c["joueur"])), "etoiles": j.get("etoiles"), "photo": c.get("photo"),
                     "statut": None}
            if joue:
                points = joue["score"] * c["bonus"]
                total += points
                dernier = max(dernier, joue["date"])
                ligne.update({"joue": True, "points": round(points, 1), "date": joue["date"]})
            elif prevu and prevu["date"] <= lu_le:
                # match commencé, score pas encore relevé : compté sur sa projection, sans risque d'absence
                projection = modele.projection_corrigee(c["joueur"], prevu["projections"].get(c["joueur"])) or 0.0
                mus.append(projection * c["bonus"])
                sigmas.append(modele.dispersion_carte(j.get("scores15", ()), projection, c["bonus"], c["joueur"]) if projection else 0.0)
                absences.append(0.0)
                dernier = max(dernier, prevu["date"])
                ligne.update({"joue": False, "en_match": True, "points": round(projection * c["bonus"], 1), "date": prevu["date"]})
            elif prevu:
                projection = modele.projection_corrigee(c["joueur"], prevu["projections"].get(c["joueur"])) or 0.0
                mus.append(projection * c["bonus"])
                sigmas.append(modele.dispersion_carte(j.get("scores15", ()), projection, c["bonus"], c["joueur"]) if projection else 0.0)
                absences.append(modele.proba_absence(modele.ecart_jours(soir, modele.soir_de(prevu["date"])), absence_par_jour))
                dernier = max(dernier, prevu["date"])
                # blessure ou absence annoncée : à voir avant que l'équipe ne se fige (premier match de l'équipe)
                statut = (j.get("blessures") or [{}])[0].get("status")
                # projection gonflée par un titulaire incertain que Sorare compte absent (modele.titulaire_incertain)
                dep = modele.titulaire_incertain(c["joueur"], j, prevu["projections"].get(c["joueur"]), prevu)
                ligne.update({"joue": False, "points": round(projection * c["bonus"], 1), "date": prevu["date"],
                              "statut": statut or ("ZERO" if not projection else None),
                              "depend_de": {"nom": dep["nom"], "statut": dep["statut"]} if dep else None})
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
        # Une équipe est figée dès le premier match d'un de ses joueurs (joué ou en cours)
        etat = "terminee" if termine else ("en_cours" if any(x["joue"] or x.get("en_match") for x in cartes) else "en_attente")
        resultat.append({"id": e["id"], "le": e["le"], "palier": e.get("palier"), "cible": cible,
                         "total": round(total, 1), "reste": round(reste, 1), "q": q, "etat": etat,
                         "reussie": termine and total >= cible, "fin": dernier or None, "cartes": cartes})
    return resultat


def donnees_immediates(slugs, joueurs: dict, matchs: list[dict], historique_lignes: list[dict], lu_le: str,
                       jours: int = 5) -> dict:
    """Pour la page : de quoi suivre tout de suite une équipe ajoutée à la main, sans attendre le recalcul.

    Par joueur : « j », ses matchs relevés des `jours` derniers jours [date, score] ; « v », ses 2 prochains matchs
    pas encore relevés [date, projection corrigée, écart-type], bonus non compris (même règle que suivre).
    """
    depuis = modele.iso_moins(lu_le, timedelta(days=jours))
    slugs = set(slugs)
    sortie = {s: {"j": [], "v": []} for s in slugs}
    for l in historique_lignes:
        if l["joueur"] in slugs and l["date"] > depuis:
            sortie[l["joueur"]]["j"].append([l["date"], round(float(l["score"]), 1)])
    for m in sorted(matchs, key=lambda m: m["date"]):
        for s, brute in m["projections"].items():
            if s in slugs and len(sortie[s]["v"]) < 2:
                projection = modele.projection_corrigee(s, brute) or 0.0
                sigma = modele.dispersion_carte(joueurs.get(s, {}).get("scores15", ()), projection, 1.0, s) if projection else 0.0
                sortie[s]["v"].append([m["date"], round(projection, 1), round(sigma, 1)])
    for v in sortie.values():
        v["j"].sort()
    return {s: v for s, v in sortie.items() if v["j"] or v["v"]}


def du_palier_en_cours(saisies: list[dict], palier: int | None) -> list[dict]:
    """Sans les équipes d'un palier déjà passé : elles n'existent plus dans Sorare une fois le palier franchi."""
    if palier is None:
        return saisies
    return [e for e in saisies if not e.get("palier") or int(e["palier"]) >= palier]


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
