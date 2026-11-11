"""Joueurs déjà engagés dans une équipe Hot Streak en cours, signalés à la main dans engages.yaml.

Sorare ne montre pas les équipes en cours sans connexion : ce fichier permet de les écarter du
conseil Hot Streak. Le Squad et le défi +7 n'en tiennent pas compte (modes indépendants).

Format de engages.yaml, une entrée par joueur avec le jour où son équipe se termine :

    William:
      Karl-Anthony Towns: 13/11
      LaMelo Ball: 13/11
    Martin: {}

Une entrée dont le jour est passé est ignorée : pas besoin de nettoyer le fichier.
"""

from __future__ import annotations

import os
import unicodedata
from datetime import date

import yaml

RACINE = os.path.dirname(os.path.abspath(__file__))
CHEMIN = os.path.join(RACINE, "engages.yaml")


def normaliser(nom: str) -> str:
    sans_accents = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode()
    return " ".join("".join(ch if ch.isalnum() else " " for ch in sans_accents.lower()).split())


def lire(chemin: str = CHEMIN) -> dict:
    if not os.path.exists(chemin):
        return {}
    with open(chemin, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def jusqu_au(valeur, reference: date) -> date | None:
    """« 13/11 » ou « 13/11/2026 » -> date ; rien ou illisible -> None (engagé sans date de fin).

    Sans année, on prend celle qui place la date au plus près de `reference` (passage de décembre à janvier).
    """
    if valeur is None:
        return None
    morceaux = str(valeur).replace("-", "/").replace(".", "/").split("/")
    try:
        jour, mois = int(morceaux[0]), int(morceaux[1])
        if len(morceaux) > 2:
            annee = int(morceaux[2])
            return date(annee if annee > 100 else 2000 + annee, mois, jour)
        d = date(reference.year, mois, jour)
        if (reference - d).days > 180:
            d = date(reference.year + 1, mois, jour)
        elif (d - reference).days > 180:
            d = date(reference.year - 1, mois, jour)
        return d
    except (ValueError, IndexError):
        return None


def exclus(entrees: dict | None, joueurs: dict[str, dict], soir: str) -> tuple[set[str], list[str], list[str]]:
    """Slugs à écarter ce soir, noms reconnus, noms non reconnus.

    Un nom se reconnaît en entier ou par son seul nom de famille s'il n'y a pas d'ambiguïté dans la galerie.
    """
    aujourd_hui = date.fromisoformat(soir)
    noms = {slug: normaliser(j.get("nom", "")) for slug, j in joueurs.items()}

    def chercher(n: str) -> list[str]:
        exacts = [s for s, x in noms.items() if x == n]
        if exacts:
            return exacts
        fins = [s for s, x in noms.items() if n and x.endswith(" " + n)]   # nom de famille, même composé
        return fins if len(fins) == 1 else []

    slugs, reconnus, inconnus = set(), [], []
    for nom, fin in (entrees or {}).items():
        limite = jusqu_au(fin, aujourd_hui)
        if limite is not None and limite < aujourd_hui:
            continue                                   # équipe terminée : le joueur est libre
        n = normaliser(str(nom))
        trouves = chercher(n)
        if trouves:
            slugs.update(trouves)
            reconnus.append(joueurs[trouves[0]]["nom"])
        else:
            inconnus.append(str(nom))
    return slugs, reconnus, inconnus
