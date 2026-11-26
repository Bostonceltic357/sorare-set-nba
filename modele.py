"""Modèle de décision — étape 2 : probabilité qu'une lineup atteigne sa cible.

Fonctions pures : mêmes entrées, même sortie, aucun accès réseau ni hasard caché.

Deux façons de calculer q, la probabilité que le total des 5 cartes atteigne la cible :
  - proba_normale    : formule de la section 3.2 (total supposé gaussien) ;
  - proba_empirique  : chaque carte suit la distribution des écarts réellement
                       observés entre score et projection (banque de résidus),
                       et le total est obtenu par convolution exacte.
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta
from typing import Iterable, Sequence

import numpy as np

PLANCHER_SIGMA = 6.0       # points, avant bonus (section 3.1)
SCORES_MINIMUM = 5         # en dessous, l'écart-type des scores passés n'est pas fiable
SIGMA_PAR_DEFAUT = 0.4     # part de la projection, quand il y a trop peu de scores
PAS = 0.1                  # pas de la grille de points pour la convolution
PROJECTION_MIN_BANQUE = 15.0
DECALAGE = 0.0             # correction de calibrage de la banque d'écarts (calibrage.decalage), réglée par le passage
SCORES_LONGS: dict[str, list[float]] = {}   # 82 derniers matchs officiels par joueur (scores_longs.py), branchés par le passage
POIDS_LONG = 30            # poids des 82 derniers matchs dans la variance, face aux n derniers scores (rejeu du 12/11/2026)
LONGS_MINIMUM = 15
# Banque d'écarts élargie : écarts (joueur, projection, score) des matchs officiels d'avant le set (saison passée
# comprise), relevés chaque lundi par scores_longs.py et branchés par le passage. ~1 500 écarts du set seuls ne
# suffisent pas à décrire le haut de la distribution, qui fait les chances des paliers 5 et 6.
ECARTS_LONGS: list[tuple[str, float, float]] = []
# Haut de la banque : la compression (z -> seuil + QUEUE_COMPRESSION × (z - seuil) au-delà de QUEUE_SEUIL), essayée
# le 13/11/2026 sur 4 080 équipes, est retirée le même jour : sur 5 790 équipes de toutes forces (193 soirs de la
# saison 2025-26, intervalles par rééchantillonnage des soirs), réel / annoncé = 1,02 / 1,07 / 0,98 à moyenne + 20 /
# + 40 / + 60 sans compression, contre 1,08 / 1,27 / 1,48 avec : elle rendait les beaux soirs trop rares.
QUEUE_SEUIL = 1.5
QUEUE_COMPRESSION = 1.0   # 1,0 : pas de compression
# Deuxième soir d'un back-to-back : absences surprises en plus (saison 2025-26, 11 000 matchs) :
# projection < 35 : 4,3 % contre 2,1 % ; 35 et plus : 2,7 % contre 2,1 %.
EQUIPES_PAR_SOIR: dict[str, set] = {}      # soir -> équipes qui jouent ce soir-là (relevé + calendrier), branché par le passage
B2B_SUPPLEMENT = 0.021
B2B_SUPPLEMENT_STAR = 0.006
B2B_PROJECTION_STAR = 35.0
# Projections lues 1 à 3 jours avant le match (avance.py) : écart moyen et dispersion jusqu'à la projection finale,
# appliqués aux équipes sur plusieurs soirs une fois mesurés. jours d'avance -> (biais en points, écart-type en points).
DERIVE_AVANCE: dict[int, tuple[float, float]] = {}
# En attendant la mesure (avance.py, 300 paires par jour d'avance) : pas de biais, écart de 3 points × racine des jours.
# Prudent : une projection lue une semaine avant le match est comptée ~8 points plus incertaine.
DERIVE_PAR_DEFAUT = 3.0


def derive_avance(jours: int) -> tuple[float, float] | None:
    """(biais, écart-type) en points de la projection lue `jours` avant le match : mesurés, sinon valeur par défaut."""
    if jours < 1:
        return None
    if jours in DERIVE_AVANCE:
        return DERIVE_AVANCE[jours]
    mesures = [j for j in DERIVE_AVANCE if j <= jours]
    defaut = (0.0, DERIVE_PAR_DEFAUT * math.sqrt(jours))
    if mesures:                      # au-delà du dernier jour mesuré : au moins la mesure la plus proche
        b, e = DERIVE_AVANCE[max(mesures)]
        return (b, max(e, defaut[1]))
    return defaut
# Forme et biais de chaque joueur (17/11/2026) : la projection Sorare est corrigée de la moitié de l'écart habituel du
# joueur (score réel - projection, 30 derniers matchs joués, réduit s'il en a peu) et mêlée à 30 % de sa moyenne des
# 10 derniers matchs. Rejeu sur 17 000 matchs (réglage avant mars 2026, contrôle après) : erreur moyenne -1,5 %
# (8,92 -> 8,79 points). Rempli par scores_longs.appliquer à chaque passage : slug -> (biais, nombre de matchs, L10).
CORRECTIONS: dict[str, tuple[float, int, float | None]] = {}
POIDS_BIAIS = 0.5
N0_BIAIS = 10
POIDS_FORME = 0.3
# La banque d'écarts est mesurée sur la projection brute (écart moyen -1,14 point chez les joueurs qui jouent) ; la
# projection corrigée n'a plus que -0,65 d'écart moyen : on lui rend la différence pour ne pas compter deux fois.
RECALAGE_BANQUE = 0.49


def projection_corrigee(joueur: str, projection: float | None) -> float | None:
    """Projection Sorare corrigée du biais habituel du joueur et mêlée à sa forme du moment."""
    if not projection or joueur not in CORRECTIONS:
        return projection
    biais, n, l10 = CORRECTIONS[joueur]
    p = projection + POIDS_BIAIS * biais * n / (n + N0_BIAIS)
    if l10 is not None:
        p = (1 - POIDS_FORME) * p + POIDS_FORME * l10
    return max(0.0, p + RECALAGE_BANQUE)


# --------------------------------------------------------------------------
# Joueurs conditionnels (22/11/2026, cas Towns / Drummond) : un remplaçant dont la projection est gonflée parce
# que Sorare projette à 0 un titulaire de son équipe encore incertain (GTD). Relevé du 22/11 : un GTD projeté
# normalement ne gonfle personne ; un GTD projeté à 0 fait monter ses remplaçants (Memphis, Dallas). Un titulaire
# déclaré OUT ne change rien : la projection du remplaçant est alors la bonne.
# --------------------------------------------------------------------------
# Statut de tous les joueurs des matchs à venir (pas seulement ceux des galeries), branché par le passage :
# slug -> {"nom", "equipe", "statut", "l10"}.
STATUTS: dict[str, dict] = {}
INCERTAINS = ("GTD", "QUESTIONABLE", "DOUBTFUL", "DAY_TO_DAY")
SAUT_RAPPORT = 1.3            # projection au moins 1,3 fois la L10…
SAUT_POINTS = 5.0             # …et au moins 5 points au-dessus
L10_TITULAIRE = 20.0          # un titulaire dont l'absence compte : L10 d'au moins 20 (et au-dessus du remplaçant)
PROJETE_ABSENT = 0.5          # titulaire projeté sous la moitié de sa L10 : Sorare le compte absent
# Chance que le titulaire incertain soit vraiment absent. Hypothèse de départ, à recaler avec donnees/conditionnels.csv.
ABSENCE_TITULAIRE_INCERTAIN = 0.5
VEILLE_MINUTES = 10           # match à moins de 10 min du premier du soir : la veille de 30 min tranche à temps


def titulaire_incertain(slug: str, j: dict, projection: float | None, m: dict) -> dict | None:
    """Titulaire incertain dont l'absence supposée gonfle la projection de `slug` dans le match `m`, ou None.

    Renvoie {"joueur", "nom", "statut", "l10", "l10_remplacant"} : le titulaire de plus forte L10 s'il y en a plusieurs.
    """
    l10, equipe = j.get("l10"), j.get("equipe")
    if not projection or not l10 or not equipe:
        return None
    if projection < SAUT_RAPPORT * l10 or projection - l10 < SAUT_POINTS:
        return None
    trouve = None
    for s, p in m["projections"].items():
        t = STATUTS.get(s)
        if s == slug or not t or t.get("equipe") != equipe or t.get("statut") not in INCERTAINS:
            continue
        lt = float(t.get("l10") or 0)
        if lt < max(L10_TITULAIRE, l10) or (p or 0) >= PROJETE_ABSENT * lt:
            continue
        if trouve is None or lt > trouve["l10"]:
            trouve = {"joueur": s, "nom": t.get("nom", s), "statut": t["statut"], "l10": lt, "l10_remplacant": float(l10)}
    return trouve


def premier_match_du_soir(matchs: Iterable[dict], soir: str, apres: str = "") -> str | None:
    dates = [m["date"] for m in matchs if soir_de(m["date"]) == soir and m["date"] > apres]
    return min(dates) if dates else None


DERNIERE_CHANCE_MINUTES = 45  # à moins de 45 min du match, plus de passage avant que l'équipe se fige


def tranche_a_temps(date_match: str, premier: str | None, maintenant: str = "") -> bool:
    """Le statut du titulaire tombe ~30 min avant son match : connu à temps si ce match ouvre le soir (la veille
    de 30 min relance le calcul), sauf si on est déjà à cette veille et qu'il est toujours incertain."""
    def lire(x):
        return datetime.fromisoformat(x.replace("Z", "+00:00"))
    if maintenant and lire(date_match) - lire(maintenant) <= timedelta(minutes=DERNIERE_CHANCE_MINUTES):
        return False
    if not premier:
        return True
    return lire(date_match) - lire(premier) <= timedelta(minutes=VEILLE_MINUTES)


def projection_conditionnelle(projection: float, dep: dict, p_absent: float | None = None) -> tuple[float, float]:
    """(projection moyenne, écart-type ajouté) du remplaçant : mélange « titulaire absent » / « titulaire présent »."""
    if p_absent is None:
        p_absent = ABSENCE_TITULAIRE_INCERTAIN
    si_present = dep["l10_remplacant"]
    moyenne = p_absent * projection + (1 - p_absent) * si_present
    return moyenne, math.sqrt(p_absent * (1 - p_absent)) * abs(projection - si_present)


REGLAGES = ("DECALAGE", "SCORES_LONGS", "ECARTS_LONGS", "EQUIPES_PAR_SOIR", "DERIVE_AVANCE", "CORRECTIONS", "STATUTS",
            "ABSENCE_TITULAIRE_INCERTAIN", "ETOILES_SPECIALES")


def reglages() -> dict:
    """Réglages posés par le passage, à recopier dans les processus de calcul parallèles."""
    return {n: globals()[n] for n in REGLAGES}


def poser_reglages(r: dict) -> None:
    globals().update({n: v for n, v in r.items() if n in REGLAGES})


# --------------------------------------------------------------------------
# Par carte (section 3.1)
# --------------------------------------------------------------------------

def moyenne_carte(projection: float, bonus: float = 1.0) -> float:
    """Moyenne du score de la carte. `bonus` est le multiplicateur d'édition (1.05 pour +5 %)."""
    return projection * bonus


def dispersion_brute(scores: Sequence[float], projection: float, joueur: str | None = None) -> float:
    """Écart-type du joueur avant bonus, avec un plancher.

    Ses derniers scores, mélangés à ses 82 derniers matchs officiels quand on les connaît (SCORES_LONGS) :
    variance = (n * var(derniers) + POIDS_LONG * var(82 derniers)) / (n + POIDS_LONG).
    """
    longs = SCORES_LONGS.get(joueur, ()) if joueur else ()
    n = len(scores)
    if len(longs) >= LONGS_MINIMUM:
        var_long = float(np.var(np.asarray(longs, dtype=float)))
        var_court = float(np.var(np.asarray(scores, dtype=float))) if n >= SCORES_MINIMUM else 0.0
        n = n if n >= SCORES_MINIMUM else 0
        ecart = math.sqrt((n * var_court + POIDS_LONG * var_long) / (n + POIDS_LONG))
    elif n >= SCORES_MINIMUM:
        ecart = float(np.std(np.asarray(scores, dtype=float)))
    else:
        ecart = SIGMA_PAR_DEFAUT * projection
    return max(PLANCHER_SIGMA, ecart)


def dispersion_carte(scores: Sequence[float], projection: float, bonus: float = 1.0, joueur: str | None = None) -> float:
    """Écart-type du score de la carte, bonus inclus."""
    return dispersion_brute(scores, projection, joueur) * bonus


# --------------------------------------------------------------------------
# Par lineup : formule normale (section 3.2)
# --------------------------------------------------------------------------

def phi(x: float) -> float:
    """Fonction de répartition de la loi normale centrée réduite."""
    return 0.5 * math.erfc(-x / math.sqrt(2))


def proba_normale(mus: Iterable[float], sigmas: Iterable[float], cible: float) -> float:
    """q = 1 - Phi((cible - somme des moyennes) / racine(somme des variances))."""
    mu = float(sum(mus))
    variance = float(sum(s * s for s in sigmas))
    if variance <= 0:
        return 1.0 if mu >= cible else 0.0
    return 0.5 * math.erfc((cible - mu) / math.sqrt(2 * variance))


def proba_simulee_normale(mus: Sequence[float], sigmas: Sequence[float], cible: float,
                          tirages: int = 1_000_000, graine: int = 0) -> float:
    """Contrôle de la formule : tirages gaussiens indépendants, carte par carte."""
    rng = np.random.default_rng(graine)
    total = np.zeros(tirages)
    for mu, sigma in zip(mus, sigmas):
        total += rng.normal(mu, sigma, tirages)
    return float(np.mean(total >= cible))


# --------------------------------------------------------------------------
# Par lineup : distribution réelle des écarts à la projection
# --------------------------------------------------------------------------

def banque_residus(lignes: Iterable[dict], scores15: dict[str, Sequence[float]],
                   projection_min: float = PROJECTION_MIN_BANQUE) -> np.ndarray:
    """Écarts réduits z = (score réel - projection) / dispersion, sur les matchs joués.

    `lignes` : relevé de historique.py (joueur, projection, score, a_joue).
    Les joueurs projetés qui n'ont finalement pas joué comptent, avec un score de 0 :
    c'est un risque réel au moment d'engager la lineup.
    """
    z = []
    for l in lignes:
        scores = scores15.get(l["joueur"], ())
        if l["projection"] < projection_min or len(scores) < SCORES_MINIMUM:
            continue
        z.append((l["score"] - l["projection"]) / dispersion_brute(scores, l["projection"], l["joueur"]))
    # Écarts d'avant le set (ECARTS_LONGS), réduits par l'écart-type actuel du joueur, comme ceux du set
    ecarts: dict[str, float] = {}
    for joueur, projection, score in ECARTS_LONGS:
        if projection < projection_min:
            continue
        if joueur not in ecarts:
            scores = scores15.get(joueur, ())
            ecarts[joueur] = (dispersion_brute(scores, projection, joueur)
                              if len(scores) >= SCORES_MINIMUM or len(SCORES_LONGS.get(joueur, ())) >= LONGS_MINIMUM else 0.0)
        if ecarts[joueur]:
            z.append((score - projection) / ecarts[joueur])
    return comprimer_queue(np.sort(np.asarray(z, dtype=float))) + DECALAGE


def comprimer_queue(z: np.ndarray) -> np.ndarray:
    """Haut de la banque comprimé (voir QUEUE_SEUIL) : l'ordre est conservé."""
    return np.where(z > QUEUE_SEUIL, QUEUE_SEUIL + QUEUE_COMPRESSION * (z - QUEUE_SEUIL), z)


def _loi_carte(mu: float, sigma: float, residus: np.ndarray) -> np.ndarray:
    """Loi du score d'une carte sur la grille : mu + sigma * z, jamais sous zéro."""
    valeurs = np.maximum(0.0, mu + sigma * residus)
    indices = np.rint(valeurs / PAS).astype(int)
    return np.bincount(indices) / len(indices)


def loi_total(mus: Sequence[float], sigmas: Sequence[float], residus: np.ndarray) -> np.ndarray:
    """Loi du total de la lineup sur la grille de pas PAS (cartes indépendantes)."""
    loi = np.array([1.0])
    for mu, sigma in zip(mus, sigmas):
        loi = np.convolve(loi, _loi_carte(mu, sigma, residus))
    return loi


def proba_empirique(mus: Sequence[float], sigmas: Sequence[float], cible: float,
                    residus: np.ndarray) -> float:
    """q avec la distribution réelle des écarts. Calcul exact, sans tirage."""
    loi = loi_total(mus, sigmas, residus)
    premier = max(0, math.ceil(cible / PAS - 1e-9))
    return float(loi[premier:].sum())


def proba_simulee_empirique(mus: Sequence[float], sigmas: Sequence[float], cible: float,
                            residus: np.ndarray, tirages: int = 1_000_000, graine: int = 0) -> float:
    """Contrôle de proba_empirique par tirage dans la banque de résidus."""
    rng = np.random.default_rng(graine)
    total = np.zeros(tirages)
    for mu, sigma in zip(mus, sigmas):
        total += np.maximum(0.0, mu + sigma * rng.choice(residus, tirages))
    return float(np.mean(total >= cible))


# --------------------------------------------------------------------------
# Entrée commode : une liste de cartes
# --------------------------------------------------------------------------

def parametres(cartes: Iterable[dict]) -> tuple[list[float], list[float]]:
    """Moyennes et écarts-types d'une liste de cartes {projection, bonus, scores15}."""
    mus, sigmas = [], []
    for c in cartes:
        bonus = c.get("bonus", 1.0)
        mus.append(moyenne_carte(c["projection"], bonus))
        sigmas.append(dispersion_carte(c.get("scores15", ()), c["projection"], bonus, c.get("joueur")))
    return mus, sigmas


def proba_lineup(cartes: Iterable[dict], cible: float, residus: np.ndarray | None = None) -> float:
    """q pour 5 cartes et une cible. Avec une banque de résidus, calcul empirique ; sinon formule normale."""
    mus, sigmas = parametres(cartes)
    if residus is None:
        return proba_normale(mus, sigmas, cible)
    return proba_empirique(mus, sigmas, cible, residus)


# --------------------------------------------------------------------------
# Étape 3 : recherche des meilleures lineups d'un soir
# --------------------------------------------------------------------------

ETOILES_MAX = 16
# Budgets d'étoiles exceptionnels (semaine de Thanksgiving 2026 : 17 au lieu de 16), lus dans config.yaml par le
# passage : [(premier soir, dernier soir, étoiles)]. Le budget est celui du soir où l'équipe est engagée.
ETOILES_SPECIALES: list[tuple[str, str, float]] = []


def etoiles_max(soir: str | None) -> float:
    """Budget d'étoiles d'une équipe Hot Streak engagée le soir `soir` (format AAAA-MM-JJ, soir NBA)."""
    if soir:
        for du, au, n in ETOILES_SPECIALES:
            if du <= soir <= au:
                return float(n)
    return float(ETOILES_MAX)
TAILLE_LINEUP = 5
LAMBDAS = np.linspace(-0.10, 0.20, 61)   # grille du sac à dos : valeur d'un joueur = mu + lambda * variance
DEPARTS = 8                               # lineups issues du sac à dos, affinées ensuite par échanges


def moments_residus(residus: np.ndarray | None) -> tuple[float, float]:
    """Moyenne et écart-type des écarts réduits. Sans banque : 0 et 1 (formule normale brute)."""
    if residus is None or len(residus) == 0:
        return 0.0, 1.0
    return float(np.mean(residus)), float(np.std(residus))


def objectif(mu_total, var_total, cible: float):
    """Écart réduit entre le total attendu et la cible : le maximiser revient à maximiser q (formule normale)."""
    return (mu_total - cible) / np.sqrt(var_total)


def force_brute(mu: np.ndarray, var: np.ndarray, demi: np.ndarray, cible: float,
                budget: int = 2 * ETOILES_MAX) -> tuple[tuple[int, ...] | None, float]:
    """Toutes les combinaisons de 5 joueurs. Référence pour contrôler la recherche ; à réserver à 40 joueurs."""
    from itertools import combinations
    n = len(mu)
    combis = np.fromiter((i for c in combinations(range(n), TAILLE_LINEUP) for i in c), dtype=np.int32)
    combis = combis.reshape(-1, TAILLE_LINEUP)
    valides = demi[combis].sum(axis=1) <= budget
    if not valides.any():
        return None, -math.inf
    z = np.where(valides, objectif(mu[combis].sum(axis=1), var[combis].sum(axis=1), cible), -np.inf)
    k = int(np.argmax(z))
    return tuple(int(i) for i in combis[k]), float(z[k])


def _sac_a_dos(mu: np.ndarray, var: np.ndarray, demi: np.ndarray, cible: float, budget: int) -> list[tuple[int, ...]]:
    """Sac à dos sur les demi-étoiles, pour toute la grille de lambda à la fois. Renvoie les meilleures lineups distinctes."""
    n, nl, t = len(mu), len(LAMBDAS), TAILLE_LINEUP
    valeur = np.full((nl, t + 1, budget + 1), -np.inf)
    valeur[:, 0, 0] = 0.0
    som_mu = np.zeros_like(valeur)
    som_var = np.zeros_like(valeur)
    pris = np.zeros((n, nl, t + 1, budget + 1), dtype=bool)
    gain = mu[None, :] + LAMBDAS[:, None] * var[None, :]
    for i in range(n):
        d = int(demi[i])
        if d > budget:
            continue
        for k in range(t - 1, -1, -1):      # k décroissant : chaque joueur n'est pris qu'une fois
            candidat = valeur[:, k, :budget + 1 - d] + gain[:, i, None]
            mieux = candidat > valeur[:, k + 1, d:]
            valeur[:, k + 1, d:][mieux] = candidat[mieux]
            som_mu[:, k + 1, d:][mieux] = (som_mu[:, k, :budget + 1 - d] + mu[i])[mieux]
            som_var[:, k + 1, d:][mieux] = (som_var[:, k, :budget + 1 - d] + var[i])[mieux]
            pris[i, :, k + 1, d:] = mieux
    atteint = np.isfinite(valeur[:, t, :])
    if not atteint.any():
        return []
    z = np.where(atteint, objectif(som_mu[:, t, :], np.where(atteint, som_var[:, t, :], 1.0), cible), -np.inf)
    lineups: list[tuple[int, ...]] = []
    for plat in np.argsort(z, axis=None)[::-1]:
        il, h = divmod(int(plat), budget + 1)
        if not atteint[il, h] or len(lineups) >= DEPARTS:
            break
        choix, k = [], t
        for i in range(n - 1, -1, -1):
            if k and pris[i, il, k, h]:
                choix.append(i)
                h -= int(demi[i])
                k -= 1
        lineup = tuple(sorted(choix))
        if lineup not in lineups:
            lineups.append(lineup)
    return lineups


def _affiner(lineup: tuple[int, ...], mu: np.ndarray, var: np.ndarray, demi: np.ndarray,
             cible: float, budget: int) -> tuple[tuple[int, ...], float]:
    """Remplace un ou deux joueurs tant que l'objectif progresse (tous les échanges possibles sont essayés)."""
    n = len(mu)
    choix = list(lineup)
    z = float(objectif(mu[choix].sum(), var[choix].sum(), cible))
    paires_mu = mu[:, None] + mu[None, :]
    paires_var = var[:, None] + var[None, :]
    paires_demi = demi[:, None] + demi[None, :]
    triangle = np.triu(np.ones((n, n), dtype=bool), 1)
    while True:
        meilleur = None
        for a in range(TAILLE_LINEUP):
            for b in range(a + 1, TAILLE_LINEUP):
                gardes = [choix[k] for k in range(TAILLE_LINEUP) if k not in (a, b)]
                possible = triangle & (paires_demi <= budget - demi[gardes].sum())
                possible[gardes, :] = False
                possible[:, gardes] = False
                zs = np.where(possible, objectif(mu[gardes].sum() + paires_mu, var[gardes].sum() + paires_var, cible), -np.inf)
                k = int(np.argmax(zs))
                if zs.flat[k] > (meilleur[0] if meilleur else z) + 1e-12:
                    meilleur = (float(zs.flat[k]), gardes + list(divmod(k, n)))
        if meilleur is None:
            return tuple(sorted(choix)), z
        z, choix = meilleur


def recherche_lineup(mu: Sequence[float], var: Sequence[float], demi: Sequence[int], cible: float,
                     budget: int = 2 * ETOILES_MAX) -> tuple[tuple[int, ...] | None, float]:
    """Meilleure lineup de 5 joueurs sous le budget d'étoiles, au sens de la formule normale.

    `mu`, `var` : moyenne et variance du score de chaque joueur ; `demi` : ses demi-étoiles.
    Renvoie les indices des 5 joueurs et la valeur de l'objectif, ou (None, -inf) si rien n'est possible.
    """
    mu, var, demi = np.asarray(mu, float), np.asarray(var, float), np.asarray(demi, int)
    resultat: tuple[tuple[int, ...] | None, float] = (None, -math.inf)
    for depart in _sac_a_dos(mu, var, demi, cible, budget):
        lineup, z = _affiner(depart, mu, var, demi, cible, budget)
        if z > resultat[1]:
            resultat = (lineup, z)
    return resultat


def meilleures_lineups(candidats: Sequence[dict], cible: float, residus: np.ndarray | None = None,
                       nombre: int = 4, etoiles: float | None = None) -> list[dict]:
    """Les `nombre` meilleures lineups d'un soir, sans joueur commun : la meilleure, puis la meilleure du reste.

    `candidats` : un joueur par entrée, avec mu, sigma et demi (voir candidats_du_soir).
    La recherche utilise la formule normale corrigée du biais et de la dispersion réels ;
    le q annoncé est recalculé avec la distribution réelle des écarts.
    `etoiles` : budget d'étoiles (16 par défaut, voir etoiles_max).
    """
    budget = int(round(2 * (etoiles or ETOILES_MAX)))
    decalage, echelle = moments_residus(residus)
    mu = np.array([c["mu"] for c in candidats], float)
    sigma = np.array([c["sigma"] for c in candidats], float)
    demi = np.array([c["demi"] for c in candidats], int)
    absence = np.array([c.get("absence", 0.0) for c in candidats], float)
    # Un joueur absent marque 0 : moyenne et variance de son score, absence comprise
    m_eff = mu + decalage * sigma
    mu_r = (1 - absence) * m_eff
    var_r = (1 - absence) * (echelle * sigma) ** 2 + absence * (1 - absence) * m_eff ** 2
    libres = np.arange(len(candidats))
    lineups = []
    while len(lineups) < nombre and len(libres) >= TAILLE_LINEUP:
        choix, _ = recherche_lineup(mu_r[libres], var_r[libres], demi[libres], cible, budget)
        if choix is None:
            break
        indices = libres[list(choix)]
        q = proba_avec_absences(mu[indices], sigma[indices], absence[indices], cible, residus)
        lineups.append({
            "cartes": [candidats[i] for i in sorted(indices, key=lambda i: -mu[i])],
            "q": q,
            "q_normale": proba_normale(mu[indices], sigma[indices], cible) * float(np.prod(1 - absence[indices])),
            "total": float(mu[indices].sum()),
            "ecart_type": float(math.sqrt((sigma[indices] ** 2).sum())),
            "etoiles": float(demi[indices].sum() / 2),
            "presence": float(np.prod(1 - absence[indices])),
            "rang_dernier_soir": max(candidats[i].get("rang_soir", 0) for i in indices),
            "dernier_soir": max(soir_de(candidats[i]["date"]) for i in indices) if "date" in candidats[0] else None,
        })
        libres = np.setdiff1d(libres, indices)
    return lineups


# --------------------------------------------------------------------------
# Étape 3 : découpage en soirs et choix des cartes jouables
# --------------------------------------------------------------------------

def soir_de(date_iso: str) -> str:
    """Jour du soir NBA auquel appartient un match : un soir va de 11:00 UTC à 11:00 UTC le lendemain."""
    from datetime import datetime, timedelta
    d = datetime.fromisoformat(date_iso.replace("Z", "+00:00"))
    return (d - timedelta(hours=11)).strftime("%Y-%m-%d")


def candidats_du_soir(cartes: Iterable[dict], joueurs: dict[str, dict], matchs: Iterable[dict],
                      soir: str, apres: str = "", inclure_douteux: bool = False) -> tuple[list[dict], list[dict]]:
    """Joueurs jouables un soir donné : une carte par joueur (plus fort bonus), match ce soir-là, projection non nulle.

    `cartes`  : {joueur, edition, bonus} ; `joueurs` : slug -> {nom, etoiles, scores15, blessures} ;
    `matchs`  : {id, date, domicile, exterieur, projections: {slug: projection}} ;
    `apres`   : date ISO, les matchs déjà commencés à cette heure sont ignorés.
    Renvoie (retenus, écartés). Un joueur avec une blessure active est écarté, sauf `inclure_douteux`
    (les joueurs déclarés absents, statut OUT, restent écartés).
    """
    meilleure: dict[str, dict] = {}
    for c in cartes:
        if c["joueur"] not in meilleure or c["bonus"] > meilleure[c["joueur"]]["bonus"]:
            meilleure[c["joueur"]] = c
    retenus, ecartes = [], []
    from datetime import date, timedelta
    veille = EQUIPES_PAR_SOIR.get((date.fromisoformat(soir) - timedelta(days=1)).isoformat(), set())
    premier = premier_match_du_soir(matchs, soir, apres)
    for m in matchs:
        if soir_de(m["date"]) != soir or m["date"] <= apres:
            continue
        for slug, projection in m["projections"].items():
            carte, j = meilleure.get(slug), joueurs.get(slug)
            if carte is None or j is None or not j.get("etoiles"):
                continue
            statut = (j.get("blessures") or [{}])[0].get("status")
            bonus = carte["bonus"]
            # Titulaire incertain projeté absent : projection gonflée. Si son statut tombe avant que l'équipe ne se
            # fige (match qui ouvre le soir, veille 30 min avant), on garde la projection pleine et la veille tranche ;
            # sinon, mélange des deux cas (titulaire absent / présent).
            dep = titulaire_incertain(slug, j, projection, m)
            ajout_sigma = 0.0
            if dep:
                dep = {**dep, "projection_pleine": projection, "decote": not tranche_a_temps(m["date"], premier, apres)}
                if dep["decote"]:
                    projection, ajout_sigma = projection_conditionnelle(projection, dep)
            projection = projection_corrigee(slug, projection)
            sigma = dispersion_carte(j.get("scores15", ()), projection, bonus, slug)
            if ajout_sigma:
                sigma = math.sqrt(sigma ** 2 + (ajout_sigma * bonus) ** 2)
            ligne = {
                "joueur": slug, "nom": j["nom"], "edition": carte["edition"], "bonus": bonus, "photo": carte.get("photo"),
                "etoiles": j["etoiles"], "demi": int(round(j["etoiles"] * 2)),
                "projection": projection, "statut": statut,
                "match": m["id"], "date": m["date"],
                "affiche": "%s @ %s" % (m["exterieur"], m["domicile"]),
                "mu": moyenne_carte(projection, bonus),
                "sigma": sigma,
                "depend_de": dep,
                # absence surprise en plus de la moyenne déjà dans la banque : deuxième soir d'un back-to-back
                "absence": (B2B_SUPPLEMENT_STAR if (projection or 0) >= B2B_PROJECTION_STAR else B2B_SUPPLEMENT)
                           if j.get("equipe") and j["equipe"] in veille else 0.0,
            }
            if not projection or statut == "OUT" or (statut and not inclure_douteux):
                ecartes.append(ligne)
            else:
                retenus.append(ligne)
    return retenus, ecartes


# --------------------------------------------------------------------------
# Équipes sur plusieurs soirs : chaque joueur sur son prochain match, avec un risque d'absence
# --------------------------------------------------------------------------

PROBA_ABSENCE_PAR_JOUR = 0.02   # hypothèse : chance qu'un joueur soit déclaré absent, par jour d'écart avant son match


def equipes_par_soir(lignes: Iterable[dict], matchs: Iterable[dict]) -> dict[str, set]:
    """Soir -> équipes qui jouent ce soir-là : matchs déjà joués (relevé) et à venir (calendrier)."""
    sortie: dict[str, set] = {}
    for l in lignes:
        if l.get("equipe"):
            sortie.setdefault(soir_de(l["date"]), set()).add(l["equipe"])
    for m in matchs:
        for e in (m.get("domicile"), m.get("exterieur")):
            if e:
                sortie.setdefault(soir_de(m["date"]), set()).add(e)
    return sortie


def proba_absence(jours: int, par_jour: float = PROBA_ABSENCE_PAR_JOUR) -> float:
    """Chance qu'un joueur aujourd'hui disponible soit absent à un match situé `jours` jours plus tard."""
    return 1.0 - (1.0 - par_jour) ** max(0, jours)


# --------------------------------------------------------------------------
# Étoiles à venir (relevé du 17/11/2026, audit L7)
# --------------------------------------------------------------------------
# Les étoiles sont recalculées dans la nuit du vendredi soir et dans celle du lundi soir (nuits NBA), et valent
# alors la moyenne des 10 derniers matchs par tranches de 5 points (étoiles = L10 / 10, à la demi-étoile
# inférieure, de 1 à 5 ; vérifié sur 299 joueurs sur 301). Un joueur absent (OUT) au recalcul est mis à 1 étoile.
# Une équipe engagée garde les étoiles du moment où elle l'a été (règle du joueur, 17/11/2026).
SOIRS_DE_RECALCUL = (4, 0)          # vendredi, lundi (datetime.weekday du soir NBA)


def etoiles_du_bareme(l10: float | None) -> float | None:
    """Étoiles qu'un joueur aura au prochain recalcul, d'après la moyenne de ses 10 derniers matchs."""
    if l10 is None:
        return None
    return max(1.0, min(5.0, math.floor(float(l10) / 5.0) / 2.0))


def prochain_recalcul(soir_actuel: str) -> str:
    """Premier soir NBA où les étoiles ont changé : le lendemain du prochain vendredi ou lundi soir (inclus aujourd'hui)."""
    d = datetime.strptime(soir_actuel, "%Y-%m-%d")
    while d.weekday() not in SOIRS_DE_RECALCUL:
        d += timedelta(days=1)
    return (d + timedelta(days=1)).strftime("%Y-%m-%d")


def etoiles_au_recalcul(j: dict, soir_effectif: str) -> float | None:
    """Étoiles prévues pour un joueur à partir du soir `soir_effectif` (après un recalcul)."""
    blessure = (j.get("blessures") or [{}])[0]
    if blessure.get("status") == "OUT":
        fin = blessure.get("expectedEndDate")
        if not fin or soir_de(fin) >= soir_effectif:      # encore absent au recalcul : 1 étoile
            return 1.0
    return etoiles_du_bareme(j.get("l10")) or j.get("etoiles")


_ETOILES_PREVUES: dict = {}


def joueurs_au_soir(joueurs: dict, soir_engagement: str, soir_actuel: str) -> dict:
    """Joueurs avec les étoiles qu'ils auront le soir où une équipe est engagée.

    Avant le prochain recalcul : les étoiles d'aujourd'hui. Après : les étoiles prévues par le barème.
    (Au-delà de deux recalculs, la prévision reste celle du premier : la L10 future n'est pas connue.)
    """
    effectif = prochain_recalcul(soir_actuel)
    if soir_engagement < effectif:
        return joueurs
    cle = (id(joueurs), effectif)
    if cle not in _ETOILES_PREVUES:
        prevus = {}
        for s, j in joueurs.items():
            e = etoiles_au_recalcul(j, effectif) if j.get("etoiles") else None
            prevus[s] = {**j, "etoiles": e} if e and e != j.get("etoiles") else j
        if len(_ETOILES_PREVUES) > 64:
            _ETOILES_PREVUES.clear()
        _ETOILES_PREVUES[cle] = (joueurs, prevus)
    return _ETOILES_PREVUES[cle][1]


def ecart_jours(soir_a: str, soir_b: str) -> int:
    from datetime import date
    return (date.fromisoformat(soir_b) - date.fromisoformat(soir_a)).days


ABSENCE_DOUTEUX_PLUS_TARD = 0.30   # un joueur douteux aujourd'hui, pour un match d'un soir suivant : compté, pas écarté


def candidats_fenetre(cartes: Iterable[dict], joueurs: dict[str, dict], matchs: Sequence[dict],
                      soirs: Sequence[str], apres: str = "", inclure_douteux: bool = False,
                      par_jour: float = PROBA_ABSENCE_PAR_JOUR, soir_du_jour: str | None = None,
                      absence_douteux: float = ABSENCE_DOUTEUX_PLUS_TARD) -> tuple[list[dict], list[dict]]:
    """Joueurs jouables pour une équipe engagée le premier des `soirs` et résolue au plus tard le dernier.

    Une carte engagée compte sur le prochain match de son joueur : chaque joueur n'apparaît donc qu'une
    fois, sur son premier match après `apres`, et seulement si ce match tombe dans la fenêtre.
    Chaque candidat reçoit `rang_soir` (0 pour le premier soir), `jours` (écart en jours) et `absence`.
    """
    prochain: dict[str, str] = {}
    for m in sorted(matchs, key=lambda m: m["date"]):
        if m["date"] > apres:
            for slug in m["projections"]:
                prochain.setdefault(slug, m["id"])
    retenus, ecartes = [], []
    for rang, soir in enumerate(soirs):
        # Avec `soir_du_jour` : un joueur douteux aujourd'hui n'est écarté que pour un match de ce soir ;
        # pour un soir suivant, il est compté avec un fort risque d'absence (sa situation peut évoluer).
        plus_tard = soir_du_jour is not None and soir > soir_du_jour
        r, e = candidats_du_soir(cartes, joueurs, matchs, soir, apres=apres, inclure_douteux=inclure_douteux or plus_tard)
        jours = ecart_jours(soirs[0], soir)
        # projection lue `avance` jours avant le match : elle bougera encore (DERIVE_AVANCE, une fois mesurée)
        avance = ecart_jours(soir_du_jour or soirs[0], soir)
        derive = derive_avance(avance)
        for c in r:
            if prochain.get(c["joueur"]) == c["match"]:
                absence = 1.0 - (1.0 - proba_absence(jours, par_jour)) * (1.0 - c.get("absence", 0.0))
                if plus_tard and c["statut"] and not inclure_douteux:
                    absence = max(absence, absence_douteux)
                ligne = {**c, "rang_soir": rang, "jours": jours, "absence": absence}
                if derive:
                    ligne["mu"] = c["mu"] + derive[0] * c["bonus"]
                    ligne["sigma"] = math.sqrt(c["sigma"] ** 2 + (derive[1] * c["bonus"]) ** 2)
                retenus.append(ligne)
        ecartes += [c for c in e if prochain.get(c["joueur"]) == c["match"]]
    return retenus, ecartes


def proba_avec_absences(mus: Sequence[float], sigmas: Sequence[float], absences: Sequence[float],
                        cible: float, residus: np.ndarray | None = None) -> float:
    """q quand certains joueurs peuvent être absents (score 0) : moyenne sur les combinaisons de présents."""
    from itertools import product
    mus, sigmas, absences = list(mus), list(sigmas), list(absences)
    risque = [i for i, p in enumerate(absences) if p > 0]

    def q_de(indices):
        if not indices:
            return 1.0 if cible <= 0 else 0.0
        m, s = [mus[i] for i in indices], [sigmas[i] for i in indices]
        return proba_empirique(m, s, cible, residus) if residus is not None else proba_normale(m, s, cible)

    total = 0.0
    for presences in product((True, False), repeat=len(risque)):
        poids, absents = 1.0, set()
        for i, present in zip(risque, presences):
            poids *= (1 - absences[i]) if present else absences[i]
            if not present:
                absents.add(i)
        if poids < 1e-4:        # trois absents ou plus : négligeable
            continue
        total += poids * q_de([i for i in range(len(mus)) if i not in absents])
    return total


# --------------------------------------------------------------------------
# Mode Squad : la meilleure équipe de la journée, au total attendu
# --------------------------------------------------------------------------

def meilleure_moyenne(candidats: Sequence[dict], residus: np.ndarray | None = None,
                      budget: int = 2 * ETOILES_MAX) -> dict | None:
    """Équipe de 5 joueurs, 16 étoiles au plus, au total attendu maximal (sac à dos exact).

    Le total attendu tient compte de l'écart moyen réel entre score et projection (banque de résidus).
    Sert au mode Squad, où compte le score de la journée et non une cible fixe.
    """
    decalage, echelle = moments_residus(residus)
    valeur = [c["mu"] + decalage * c["sigma"] for c in candidats]
    # meilleur[(nombre, demi-étoiles)] = (total, indices)
    meilleur: dict[tuple[int, int], tuple[float, tuple[int, ...]]] = {(0, 0): (0.0, ())}
    for i, c in enumerate(candidats):
        for (k, b), (v, choix) in list(meilleur.items()):
            if k < TAILLE_LINEUP and b + c["demi"] <= budget:
                cle = (k + 1, b + c["demi"])
                if cle not in meilleur or meilleur[cle][0] < v + valeur[i]:
                    meilleur[cle] = (v + valeur[i], choix + (i,))
    complets = [x for (k, _), x in meilleur.items() if k == TAILLE_LINEUP]
    if not complets:
        return None
    total, choix = max(complets)
    cartes = sorted((candidats[i] for i in choix), key=lambda c: -c["mu"])
    return {"cartes": cartes, "total": float(total),
            "ecart_type": float(math.sqrt(sum((echelle * c["sigma"]) ** 2 for c in cartes))),
            "etoiles": float(sum(c["demi"] for c in cartes) / 2)}


def journee_squad(matchs: Iterable[dict], apres: str) -> str | None:
    """Journée Squad à proposer (de 8 h à 8 h, heure de Paris) : la première qui a encore un match à venir.

    Une squad se fige au premier match de SES joueurs, pas au premier match de la journée (règle du joueur,
    15/11/2026) : tant qu'il reste des matchs dans la journée, on propose une squad avec les joueurs dont le match
    n'a pas commencé (le passage ne garde que les matchs après `apres`). Une journée Squad couvre un soir NBA.
    """
    derniers: dict[str, str] = {}
    for m in matchs:
        s = soir_de(m["date"])
        derniers[s] = max(derniers.get(s, m["date"]), m["date"])
    a_venir = sorted(s for s, d in derniers.items() if d > apres)
    return a_venir[0] if a_venir else None


# --------------------------------------------------------------------------
# Défi quotidien « +7 » : un joueur qui fait au moins son L10 + 7 points, et au moins 20 points
# --------------------------------------------------------------------------

DEFI_ECART = 7.0
DEFI_MINIMUM = 20.0


def seuil_defi(l10: float) -> float:
    return max(DEFI_MINIMUM, l10 + DEFI_ECART)


def proba_seuil(projection: float, sigma: float, seuil: float, residus: np.ndarray | None) -> float:
    """Chance qu'un joueur marque au moins `seuil`, avec la distribution réelle des écarts à la projection.

    Les écarts réels comprennent les joueurs projetés qui n'ont finalement pas joué : ce risque est inclus.
    """
    if sigma <= 0:
        return float(projection >= seuil)
    z = (seuil - projection) / sigma
    if residus is None or len(residus) == 0:
        return 0.5 * math.erfc(z / math.sqrt(2))
    return float(np.mean(residus >= z))


def candidats_defi(candidats: Iterable[dict], joueurs: dict[str, dict], residus: np.ndarray | None) -> list[dict]:
    """Joueurs du jour classés par chance de réussir le défi. Le bonus d'édition ne compte pas : c'est le score du joueur."""
    liste = []
    for c in candidats:
        l10 = (joueurs.get(c["joueur"]) or {}).get("l10")
        if l10 is None or not c["projection"]:
            continue
        sigma = dispersion_brute((joueurs[c["joueur"]] or {}).get("scores15", ()), c["projection"], c["joueur"])
        seuil = seuil_defi(l10)
        liste.append({**c, "l10": l10, "seuil": seuil, "proba": proba_seuil(c["projection"], sigma, seuil, residus)})
    return sorted(liste, key=lambda x: -x["proba"])


def iso_moins(iso: str, ecart) -> str:
    """Date ISO (UTC, suffixe Z) diminuée d'un timedelta, au même format."""
    from datetime import datetime
    d = datetime.fromisoformat(iso.replace("Z", "+00:00")) - ecart
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")
