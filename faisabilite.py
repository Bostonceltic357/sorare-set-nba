"""Étape 1 — faisabilité des données (cahier des charges, section 7).

Lit en accès anonyme, pour un compte Sorare :
  - la galerie Set NBA (édition et bonus de chaque carte) ;
  - les étoiles, les 15 derniers scores et les blessures de chaque joueur ;
  - les matchs à venir et la projection Sorare de chaque joueur par match ;
  - le palier et les vies en cours.

Puis affiche un contrôle (10 cartes au hasard) et une première estimation de q
pour la meilleure lineup du soir à chaque palier. Cette estimation est
provisoire : le calcul propre relève des étapes 2 et 3.

Usage :
    python faisabilite.py <identifiant-public>
    ou variable d'environnement SORARE_SLUG.
L'identifiant n'est jamais écrit sur disque ni affiché.

Aucune dépendance hors bibliothèque standard.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import statistics
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

URL = "https://api.sorare.com/graphql"
AGENT = "sorare-set-nba/0.1 (usage personnel, lecture seule)"
PAUSE = 0.6            # secondes entre deux requêtes : au plus ~85 appels par minute, la documentation
                       # de l'API fixe 150 appels par minute pour les requêtes NBA
TAILLE_PAGE = 50       # maximum accepté par l'API pour la galerie
LOT_JOUEURS = 40       # joueurs par requête (complexité ≈ 10 par joueur)
HORIZON_JOURS = 4
CIBLES = {1: 150, 2: 180, 3: 210, 4: 230, 5: 260, 6: 290}   # paliers 4 et 5 baissés de 10 par Sorare le 14/12/2026
ETOILES_MAX = 16
PLANCHER_SIGMA = 6.0

try:
    from zoneinfo import ZoneInfo
    PARIS = ZoneInfo("Europe/Paris")
except Exception:  # pas de base de fuseaux (Windows sans tzdata) : on reste en UTC
    PARIS = None


# --------------------------------------------------------------------------
# Accès à l'API
# --------------------------------------------------------------------------

class Client:
    """Client GraphQL anonyme : pause entre requêtes, nouvelle tentative sur 429."""

    def __init__(self) -> None:
        self.requetes = 0
        self.tentatives_429 = 0
        self.complexite_max = 0
        self.debut = time.time()

    def appel(self, requete: str, variables: dict | None = None) -> dict:
        corps = json.dumps({"query": requete, "variables": variables or {}}).encode()
        attente = 5.0
        for _ in range(6):
            time.sleep(PAUSE)
            req = urllib.request.Request(
                URL, data=corps,
                headers={"Content-Type": "application/json", "User-Agent": AGENT})
            self.requetes += 1
            try:
                with urllib.request.urlopen(req, timeout=60) as rep:
                    brut = rep.read()
                    cx = rep.headers.get("x-gql-complexity")
                    if cx:
                        self.complexite_max = max(self.complexite_max, int(cx))
            except urllib.error.HTTPError as err:
                if err.code == 429 or err.code >= 500:
                    self.tentatives_429 += err.code == 429
                    time.sleep(float(err.headers.get("Retry-After") or attente))
                    attente *= 2
                    continue
                brut = err.read()
            donnees = json.loads(brut)
            if donnees.get("errors"):
                raise RuntimeError(donnees["errors"][0].get("message", "erreur GraphQL"))
            return donnees["data"]
        raise RuntimeError("API indisponible après plusieurs tentatives")


Q_ETAT = """
query($slug: String!) { user(slug: $slug) {
  cardCounts(sport: NBA) { common total }
  setBoard(mode: CAREER, sport: NBA) { steps { level target state
    ... on CareerStep { remainingLineupsCount maxLineupsCount pendingLineupsCount lockedLineupsCount } } }
} cardSet { currentSet(sport: NBA) { slug name endDate lastGameDate } } }
"""

Q_GALERIE = """
query($slug: String!, $apres: String) { user(slug: $slug) {
  cards(sport: NBA, rarities: [common], first: %d, after: $apres) {
    pageInfo { endCursor hasNextPage }
    nodes { slug cardEditionName pictureUrl ... on NBACard { skinEdition { bonus } usedIn { __typename } } anyPlayer { slug } }
} } }
""" % TAILLE_PAGE

Q_JOUEURS = """
query($slugs: [String!]) { players(slugs: $slugs) { slug displayName activeClub { slug }
  activeInjuries { status kind expectedEndDate }
  ... on NBAPlayer { gameplayTierStars(gameMode: SET) rawPlayerGameScores(last: 15)
    l10: averageScore(type: LAST_TEN_PLAYED_SO5_AVERAGE_SCORE) } } }
"""

Q_CALENDRIER = """
query($du: ISO8601DateTime, $au: ISO8601DateTime) { cardSet { currentSet(sport: NBA) {
  competitionGames(fromDate: $du, toDate: $au) { games { id date } } } } }
"""

Q_MATCH = """
query($id: ID!) { anyGame(id: $id) { id date statusTyped homeTeam { slug } awayTeam { slug }
  playerGameScores { projectedScore anyPlayer { slug } } } }
"""


def iso(d: datetime) -> str:
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def lire_etat(c: Client, slug: str) -> dict:
    d = c.appel(Q_ETAT, {"slug": slug})
    return {"compte": d["user"], "set": d["cardSet"]["currentSet"]}


def lire_galerie(c: Client, slug: str, set_slug: str) -> list[dict]:
    cartes, apres = [], None
    while True:
        page = c.appel(Q_GALERIE, {"slug": slug, "apres": apres})["user"]["cards"]
        for n in page["nodes"]:
            edition = n.get("cardEditionName") or ""
            if not edition.startswith(set_slug + "_"):
                continue  # carte commune d'un autre set : non éligible
            cartes.append({
                "carte": n["slug"],
                "joueur": n["anyPlayer"]["slug"],
                "edition": edition[len(set_slug) + 1:],
                "bonus": (n.get("skinEdition") or {}).get("bonus") or 1.0,
                "engagee_api": n.get("usedIn") is not None,
                "photo": n.get("pictureUrl"),       # visuel générique du joueur dans cette édition, sans lien avec le compte
            })
        if not page["pageInfo"]["hasNextPage"]:
            return cartes
        apres = page["pageInfo"]["endCursor"]


def lire_joueurs(c: Client, slugs: list[str]) -> dict[str, dict]:
    joueurs = {}
    for i in range(0, len(slugs), LOT_JOUEURS):
        for j in c.appel(Q_JOUEURS, {"slugs": slugs[i:i + LOT_JOUEURS]})["players"]:
            joueurs[j["slug"]] = {
                "nom": j["displayName"],
                "equipe": (j.get("activeClub") or {}).get("slug"),
                "etoiles": j.get("gameplayTierStars"),
                "scores15": [s for s in (j.get("rawPlayerGameScores") or []) if s is not None],
                "blessures": j.get("activeInjuries") or [],
                "l10": j.get("l10"),
            }
    return joueurs


def lire_matchs(c: Client, maintenant: datetime) -> list[dict]:
    """Matchs à venir sur l'horizon, avec la projection de chaque joueur."""
    matchs = {}
    for k in range(0, HORIZON_JOURS, 2):  # l'API limite la fenêtre à 2 jours
        d = c.appel(Q_CALENDRIER, {"du": iso(maintenant + timedelta(days=k)),
                                   "au": iso(maintenant + timedelta(days=k + 2))})
        for comp in d["cardSet"]["currentSet"]["competitionGames"]:
            for g in comp["games"]:
                matchs[g["id"]] = g
    resultat = []
    # Un match par requête : l'API refuse plusieurs `anyGame` dans une même requête,
    # et `playerGameScores` n'est pas lisible dans une liste de matchs.
    for gid in sorted(matchs, key=lambda i: matchs[i]["date"]):
        g = c.appel(Q_MATCH, {"id": gid})["anyGame"]
        resultat.append({
            "id": g["id"], "date": g["date"], "statut": g["statusTyped"],
            "domicile": (g.get("homeTeam") or {}).get("slug"),
            "exterieur": (g.get("awayTeam") or {}).get("slug"),
            "projections": {p["anyPlayer"]["slug"]: p["projectedScore"]
                            for p in g["playerGameScores"]},
        })
    return resultat


# --------------------------------------------------------------------------
# Assemblage
# --------------------------------------------------------------------------

def date_utc(texte: str) -> datetime:
    return datetime.fromisoformat(texte.replace("Z", "+00:00"))


def heure_paris(texte: str) -> str:
    d = date_utc(texte)
    return d.astimezone(PARIS).strftime("%a %d/%m %H:%M") if PARIS else d.strftime("%d/%m %H:%M UTC")


def fin_de_soiree(maintenant: datetime) -> datetime:
    """Prochain 11:00 UTC : aucun match NBA ne débute à cette heure, c'est la coupure entre deux soirs."""
    borne = maintenant.replace(hour=11, minute=0, second=0, microsecond=0)
    return borne if borne > maintenant else borne + timedelta(days=1)


def assembler(cartes: list[dict], joueurs: dict, matchs: list[dict], maintenant: datetime) -> list[dict]:
    prochain = {}  # joueur -> premier match à venir où il figure
    for m in sorted(matchs, key=lambda m: m["date"]):
        if date_utc(m["date"]) <= maintenant:
            continue
        for slug, proj in m["projections"].items():
            prochain.setdefault(slug, (m, proj))
    lignes = []
    for carte in cartes:
        j = joueurs.get(carte["joueur"], {})
        m, proj = prochain.get(carte["joueur"], (None, None))
        lignes.append({
            **carte,
            "nom": j.get("nom", carte["joueur"]),
            "etoiles": j.get("etoiles"),
            "scores15": j.get("scores15", []),
            "blessure": (j.get("blessures") or [{}])[0].get("status"),
            "match_id": m and m["id"],
            "match_date": m and m["date"],
            "match": m and "%s @ %s" % (m["exterieur"], m["domicile"]),
            "projection": proj,
        })
    return lignes


# --------------------------------------------------------------------------
# Estimation provisoire de q (anticipe les étapes 2 et 3, sans les remplacer)
# --------------------------------------------------------------------------

def phi(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def candidats_du_soir(lignes: list[dict], maintenant: datetime) -> tuple[list[dict], list[dict]]:
    """Une carte par joueur (plus fort bonus), match ce soir, projection > 0, sans blessure active."""
    fin = fin_de_soiree(maintenant)
    meilleurs: dict[str, dict] = {}
    for l in lignes:
        if not l["match_date"] or date_utc(l["match_date"]) >= fin or not l["etoiles"]:
            continue
        if l["joueur"] not in meilleurs or l["bonus"] > meilleurs[l["joueur"]]["bonus"]:
            meilleurs[l["joueur"]] = l
    retenus, exclus = [], []
    for l in meilleurs.values():
        if l["blessure"] or not l["projection"]:
            exclus.append(l)
            continue
        sc = l["scores15"]
        # Hypothèse : moins de 5 scores connus -> dispersion forfaitaire de 30 % de la projection
        ecart = statistics.pstdev(sc) if len(sc) >= 5 else 0.3 * l["projection"]
        retenus.append({**l,
                        "mu": l["projection"] * l["bonus"],
                        "sigma": max(PLANCHER_SIGMA, ecart) * l["bonus"],
                        "demi": round(l["etoiles"] * 2)})
    return retenus, exclus


def meilleure_lineup(cands: list[dict], cible: float) -> tuple[float, list[dict]]:
    """Sac à dos sur les demi-étoiles, maximisant somme(mu + lambda*sigma²) pour une grille de lambda."""
    budget = ETOILES_MAX * 2
    meilleur = (0.0, [])
    for pas in range(-10, 41):
        lam = pas * 0.01
        # dp[n][h] = (valeur, indices) pour n joueurs et h demi-étoiles exactement
        dp = [[None] * (budget + 1) for _ in range(6)]
        dp[0][0] = (0.0, ())
        for i, cd in enumerate(cands):
            v = cd["mu"] + lam * cd["sigma"] ** 2
            for n in range(4, -1, -1):
                for h in range(budget - cd["demi"], -1, -1):
                    etat = dp[n][h]
                    if etat is None:
                        continue
                    cible_etat = dp[n + 1][h + cd["demi"]]
                    if cible_etat is None or etat[0] + v > cible_etat[0]:
                        dp[n + 1][h + cd["demi"]] = (etat[0] + v, etat[1] + (i,))
        for etat in dp[5]:
            if etat is None:
                continue
            choix = [cands[i] for i in etat[1]]
            mu = sum(x["mu"] for x in choix)
            sigma = math.sqrt(sum(x["sigma"] ** 2 for x in choix))
            q = 1 - phi((cible - mu) / sigma)
            if q > meilleur[0]:
                meilleur = (q, choix)
    return meilleur


# --------------------------------------------------------------------------
# Programme principal
# --------------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser(description="Étape 1 : faisabilité des données Sorare Set NBA")
    ap.add_argument("slug", nargs="?", default=os.environ.get("SORARE_SLUG"),
                    help="identifiant public du compte (ou variable SORARE_SLUG)")
    ap.add_argument("--graine", type=int, default=None, help="graine du tirage des 10 cartes")
    ap.add_argument("--sortie", help="fichier JSON où enregistrer les données lues (sans l'identifiant)")
    args = ap.parse_args()
    if not args.slug:
        ap.error("identifiant public manquant")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    c = Client()
    maintenant = datetime.now(timezone.utc)

    etat = lire_etat(c, args.slug)
    n_etat = c.requetes
    cartes = lire_galerie(c, args.slug, etat["set"]["slug"])
    n_galerie = c.requetes - n_etat
    joueurs = lire_joueurs(c, sorted({x["joueur"] for x in cartes}))
    n_joueurs = c.requetes - n_etat - n_galerie
    matchs = lire_matchs(c, maintenant)
    n_matchs = c.requetes - n_etat - n_galerie - n_joueurs
    duree = time.time() - c.debut
    lignes = assembler(cartes, joueurs, matchs, maintenant)

    print("== Set : %s, fin le %s, dernier match le %s" % (
        etat["set"]["name"], etat["set"]["endDate"], etat["set"]["lastGameDate"]))
    print("== Galerie : %d cartes du set lues (API : %d cartes NBA communes), %d joueurs distincts" % (
        len(cartes), etat["compte"]["cardCounts"]["common"], len(joueurs)))
    editions: dict[str, list] = {}
    for x in cartes:
        editions.setdefault(x["edition"], [0, x["bonus"]])[0] += 1
    for nom, (nb, bonus) in sorted(editions.items(), key=lambda e: e[1][1]):
        print("   %-18s %4d cartes   bonus x%.2f" % (nom, nb, bonus))
    print("   cartes signalées engagées par l'API : %d" % sum(x["engagee_api"] for x in cartes))

    print("== Tableau du Set")
    for s in etat["compte"]["setBoard"]["steps"]:
        print("   palier %d  cible %d  état %-12s vies restantes %d/%d  (lineups en attente %d, verrouillées %d)" % (
            s["level"] + 1, s["target"], s["state"], s["remainingLineupsCount"], s["maxLineupsCount"],
            s["pendingLineupsCount"], s["lockedLineupsCount"]))

    print("== Requêtes : %d au total (état %d, galerie %d, joueurs %d, matchs %d) en %.1f s ; "
          "complexité maximale %d ; erreurs 429 : %d" % (
              c.requetes, n_etat, n_galerie, n_joueurs, n_matchs, duree, c.complexite_max, c.tentatives_429))
    print("== Matchs lus sur %d jours : %d" % (HORIZON_JOURS, len(matchs)))

    print("== Contrôle : 10 cartes au hasard, à comparer avec Sorare")
    print("   %-26s %-16s %-7s %-10s %-9s %s" % ("joueur", "édition", "étoiles", "projection", "blessure", "prochain match"))
    for l in random.Random(args.graine).sample(lignes, min(10, len(lignes))):
        print("   %-26s %-16s %-7s %-10s %-9s %s" % (
            l["nom"][:26], l["edition"], l["etoiles"],
            "—" if l["projection"] is None else "%.1f" % l["projection"],
            l["blessure"] or "—",
            "aucun sous %d j" % HORIZON_JOURS if not l["match_date"] else "%s  %s" % (heure_paris(l["match_date"]), l["match"])))

    cands, exclus = candidats_du_soir(lignes, maintenant)
    print("== Ce soir (matchs avant %s) : %d joueurs jouables, %d exclus (blessure ou projection nulle)" % (
        iso(fin_de_soiree(maintenant)), len(cands), len(exclus)))
    print("== Estimation provisoire de q, meilleure lineup du soir par palier")
    for palier, cible in CIBLES.items():
        q, choix = meilleure_lineup(cands, cible)
        if not choix:
            print("   palier %d (cible %d) : aucune lineup possible" % (palier, cible))
            continue
        print("   palier %d  cible %d  q = %5.1f %%  total projeté %.1f  écart-type %.1f  étoiles %.1f" % (
            palier, cible, 100 * q, sum(x["mu"] for x in choix),
            math.sqrt(sum(x["sigma"] ** 2 for x in choix)), sum(x["etoiles"] for x in choix)))
        if palier >= 4:
            for x in sorted(choix, key=lambda x: -x["mu"]):
                print("        %-26s %.1f★  proj %.1f x%.2f  σ %.1f  %s" % (
                    x["nom"][:26], x["etoiles"], x["projection"], x["bonus"], x["sigma"], heure_paris(x["match_date"])))

    if args.sortie:
        with open(args.sortie, "w", encoding="utf-8") as f:
            json.dump({"lu_le": iso(maintenant), "set": etat["set"],
                       "tableau": etat["compte"]["setBoard"]["steps"],
                       "cartes": lignes, "matchs": matchs}, f, ensure_ascii=False, indent=1)
        print("== Données enregistrées dans", args.sortie)
    return 0


if __name__ == "__main__":
    sys.exit(main())
