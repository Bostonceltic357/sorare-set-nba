"""Tests de l'étape 3 : recherche des meilleures lineups. Sans réseau."""

import json
import os
import sys
import time

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import modele  # noqa: E402

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CIBLES = [150, 180, 210, 240, 270, 290]


@pytest.fixture(scope="module")
def donnees():
    with open(os.path.join(RACINE, "tests", "donnees", "galerie.json"), encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def residus():
    with open(os.path.join(RACINE, "tests", "donnees", "historique.json"), encoding="utf-8") as f:
        h = json.load(f)
    return modele.banque_residus(h["lignes"], h["scores15"])


@pytest.fixture(scope="module")
def soirs(donnees):
    """Candidats de chaque soir de l'horizon enregistré."""
    jours = sorted({modele.soir_de(m["date"]) for m in donnees["matchs"] if m["date"] > donnees["lu_le"]})
    return {j: modele.candidats_du_soir(donnees["cartes"], donnees["joueurs"], donnees["matchs"], j,
                                        apres=donnees["lu_le"])[0] for j in jours}


def tableaux(cands, residus):
    decalage, echelle = modele.moments_residus(residus)
    mu = np.array([c["mu"] for c in cands])
    sigma = np.array([c["sigma"] for c in cands])
    demi = np.array([c["demi"] for c in cands])
    return mu + decalage * sigma, (echelle * sigma) ** 2, demi


# --- critère de validation : identique à la force brute sur 40 cartes ---

@pytest.mark.parametrize("graine", range(6))
def test_identique_a_la_force_brute_donnees_reelles(soirs, residus, graine):
    rng = np.random.default_rng(graine)
    cands = max(soirs.values(), key=len)                      # le soir le plus fourni
    tirage = [cands[i] for i in rng.choice(len(cands), 40, replace=False)]
    mu, var, demi = tableaux(tirage, residus)
    for cible in CIBLES:
        _, z_brut = modele.force_brute(mu, var, demi, cible)
        lineup, z = modele.recherche_lineup(mu, var, demi, cible)
        assert z == pytest.approx(z_brut, abs=1e-9), "cible %d" % cible
        assert demi[list(lineup)].sum() <= 32 and len(set(lineup)) == 5


@pytest.mark.parametrize("graine", range(6))
def test_identique_a_la_force_brute_donnees_synthetiques(graine):
    """Galeries inventées, plus dures : beaucoup de grosses cartes, le plafond d'étoiles mord vraiment."""
    rng = np.random.default_rng(100 + graine)
    demi = rng.integers(2, 11, 40)                            # de 1 à 5 étoiles
    mu = demi * rng.uniform(4.0, 8.0, 40)                     # points par demi-étoile variables
    var = (mu * rng.uniform(0.2, 0.6, 40)) ** 2
    for cible in CIBLES:
        _, z_brut = modele.force_brute(mu, var, demi, cible)
        _, z = modele.recherche_lineup(mu, var, demi, cible)
        assert z == pytest.approx(z_brut, abs=1e-9), "cible %d" % cible


def test_force_brute_respecte_le_plafond():
    mu = np.array([60.0] * 5 + [20.0] * 5)
    var = np.full(10, 100.0)
    demi = np.array([10] * 5 + [2] * 5)                       # cinq 5 étoiles, cinq 1 étoile
    lineup, _ = modele.force_brute(mu, var, demi, 200)
    assert demi[list(lineup)].sum() <= 32
    assert sum(demi[i] == 10 for i in lineup) == 2            # 3 x 5 étoiles + 2 x 1 étoile dépasserait 16 : 2 au plus avec 3 petits
    assert modele.recherche_lineup(mu, var, demi, 200)[0] == lineup


def test_aucune_lineup_possible():
    assert modele.recherche_lineup([50.0] * 5, [100.0] * 5, [10] * 5, 200) == (None, -np.inf)
    assert modele.meilleures_lineups([], 200) == []


# --- les 4 lineups d'un soir ---

@pytest.mark.parametrize("cible", CIBLES)
def test_quatre_lineups_sans_joueur_commun(soirs, residus, cible):
    cands = max(soirs.values(), key=len)
    lineups = modele.meilleures_lineups(cands, cible, residus)
    assert len(lineups) == 4
    joueurs = [c["joueur"] for l in lineups for c in l["cartes"]]
    assert len(joueurs) == len(set(joueurs)) == 20
    for l in lineups:
        assert len(l["cartes"]) == 5 and l["etoiles"] <= 16
        assert 0 <= l["q"] <= 1
    # la meilleure d'abord : la recherche est faite sur ce qui reste à chaque fois
    assert lineups[0]["q"] >= lineups[1]["q"] >= lineups[2]["q"] >= lineups[3]["q"]


def test_la_premiere_lineup_est_la_meilleure_du_soir(soirs, residus):
    """Aucune lineup trouvée par force brute sur 40 joueurs du soir ne bat la première proposée, limitée aux mêmes 40."""
    cands = max(soirs.values(), key=len)[:40]
    mu, var, demi = tableaux(cands, residus)
    for cible in (240, 290):
        brute, _ = modele.force_brute(mu, var, demi, cible)
        proposee = modele.meilleures_lineups(cands, cible, residus, nombre=1)[0]
        assert {c["joueur"] for c in proposee["cartes"]} == {cands[i]["joueur"] for i in brute}


# --- choix des cartes jouables ---

def test_candidats_une_carte_par_joueur_et_meilleur_bonus(donnees, soirs):
    for cands in soirs.values():
        slugs = [c["joueur"] for c in cands]
        assert len(slugs) == len(set(slugs))
        for c in cands:
            assert c["bonus"] == max(x["bonus"] for x in donnees["cartes"] if x["joueur"] == c["joueur"])
            assert c["projection"] > 0 and c["statut"] is None
            assert c["mu"] == pytest.approx(c["projection"] * c["bonus"])


def test_candidats_douteux(donnees):
    soir = min(modele.soir_de(m["date"]) for m in donnees["matchs"] if m["date"] > donnees["lu_le"])
    sans, ecartes = modele.candidats_du_soir(donnees["cartes"], donnees["joueurs"], donnees["matchs"], soir, donnees["lu_le"])
    avec, _ = modele.candidats_du_soir(donnees["cartes"], donnees["joueurs"], donnees["matchs"], soir, donnees["lu_le"],
                                       inclure_douteux=True)
    douteux = [c for c in ecartes if c["statut"] not in (None, "OUT") and c["projection"]]
    assert len(avec) == len(sans) + len(douteux)
    assert all(c["statut"] != "OUT" for c in avec)


def test_soir_de():
    assert modele.soir_de("2026-11-11T03:00:00Z") == "2026-11-10"     # 4 h du matin à Paris : soir du 10
    assert modele.soir_de("2026-11-11T10:59:00Z") == "2026-11-10"
    assert modele.soir_de("2026-11-11T18:00:00Z") == "2026-11-11"     # match de début de soirée le week-end


# --- critère de validation : moins de 2 minutes sur 400 cartes ---

def test_temps_sur_400_cartes(residus):
    rng = np.random.default_rng(7)
    etoiles = rng.choice([1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5], 400, p=[.40, .15, .17, .10, .07, .05, .03, .02, .01])
    cands = []
    for i, e in enumerate(etoiles):
        mu = float(e * rng.uniform(8, 14))
        cands.append({"joueur": "j%d" % i, "mu": mu, "sigma": max(6.0, mu * float(rng.uniform(0.25, 0.5))),
                      "demi": int(e * 2)})
    debut = time.time()
    for cible in CIBLES:
        assert len(modele.meilleures_lineups(cands, cible, residus)) == 4
    duree = time.time() - debut
    print("400 cartes, 6 cibles, 4 lineups : %.1f s" % duree)
    assert duree < 120


# --- équipes sur plusieurs soirs ---

def test_fenetre_chaque_joueur_sur_son_prochain_match(donnees):
    jours = sorted({modele.soir_de(m["date"]) for m in donnees["matchs"] if m["date"] > donnees["lu_le"]})
    cands, _ = modele.candidats_fenetre(donnees["cartes"], donnees["joueurs"], donnees["matchs"], jours[:3],
                                        apres=donnees["lu_le"])
    slugs = [c["joueur"] for c in cands]
    assert len(slugs) == len(set(slugs))                     # un joueur une seule fois
    premier = {}
    for m in sorted(donnees["matchs"], key=lambda m: m["date"]):
        if m["date"] > donnees["lu_le"]:
            for s in m["projections"]:
                premier.setdefault(s, m["id"])
    assert all(c["match"] == premier[c["joueur"]] for c in cands)
    ce_soir, _ = modele.candidats_du_soir(donnees["cartes"], donnees["joueurs"], donnees["matchs"], jours[0], donnees["lu_le"])
    assert {c["joueur"] for c in ce_soir} <= set(slugs)    # tous les joueurs du soir restent disponibles
    assert all(c["absence"] == 0 for c in cands if c["rang_soir"] == 0)
    assert all(c["absence"] > 0 for c in cands if c["jours"] > 0)


def test_proba_absence():
    assert modele.proba_absence(0) == 0
    assert modele.proba_absence(2, 0.02) == pytest.approx(1 - 0.98 ** 2)


def test_proba_avec_absences_exacte():
    """Deux joueurs, cible 100 : il faut les deux. Si l'un peut manquer à 10 %, q baisse de 10 %."""
    mus, sigmas = [60.0, 60.0], [1e-6, 1e-6]
    assert modele.proba_avec_absences(mus, sigmas, [0, 0], 100) == pytest.approx(1.0)
    assert modele.proba_avec_absences(mus, sigmas, [0, 0.1], 100) == pytest.approx(0.9)
    assert modele.proba_avec_absences(mus, sigmas, [0.1, 0.1], 100) == pytest.approx(0.81)
    assert modele.proba_avec_absences(mus, sigmas, [0.1, 0.1], 50) == pytest.approx(0.99)   # un seul suffit


def test_equipe_mixte_au_moins_aussi_bonne_hors_absences(donnees, residus):
    """Une fenêtre plus large ne retire aucun joueur du soir : sans risque d'absence, q ne peut que monter."""
    jours = sorted({modele.soir_de(m["date"]) for m in donnees["matchs"] if m["date"] > donnees["lu_le"]})
    soir, _ = modele.candidats_du_soir(donnees["cartes"], donnees["joueurs"], donnees["matchs"], jours[0], donnees["lu_le"])
    fen, _ = modele.candidats_fenetre(donnees["cartes"], donnees["joueurs"], donnees["matchs"], jours[:3],
                                      apres=donnees["lu_le"], par_jour=0.0)
    for cible in (240, 270):
        q_soir = modele.meilleures_lineups(soir, cible, residus, nombre=1)[0]["q"]
        q_fen = modele.meilleures_lineups(fen, cible, residus, nombre=1)[0]["q"]
        assert q_fen >= q_soir - 1e-9


# --- mode Squad ---

def test_meilleure_moyenne_identique_a_la_force_brute():
    from itertools import combinations
    rng = np.random.default_rng(11)
    for _ in range(5):
        demi = rng.integers(2, 11, 25)
        cands = [{"mu": float(d * rng.uniform(4, 8)), "sigma": 8.0, "demi": int(d), "joueur": str(i)} for i, d in enumerate(demi)]
        meilleur = max(sum(cands[i]["mu"] for i in c) for c in combinations(range(25), 5)
                       if sum(cands[i]["demi"] for i in c) <= 32)
        l = modele.meilleure_moyenne(cands)
        assert l["total"] == pytest.approx(meilleur)
        assert l["etoiles"] <= 16 and len(l["cartes"]) == 5


def test_meilleure_moyenne_impossible():
    assert modele.meilleure_moyenne([{"mu": 50.0, "sigma": 8.0, "demi": 10}] * 5) is None


def test_journee_squad():
    matchs = [{"date": "2026-11-11T00:30:00Z"}, {"date": "2026-11-11T03:00:00Z"}, {"date": "2026-11-12T01:00:00Z"}]
    assert modele.journee_squad(matchs, "2026-11-10T20:00:00Z") == "2026-11-10"   # avant le premier match du soir
    # le soir a commencé mais un match reste à venir (03:00) : on reste sur la journée, avec les joueurs pas encore partis
    assert modele.journee_squad(matchs, "2026-11-11T01:00:00Z") == "2026-11-10"
    assert modele.journee_squad(matchs, "2026-11-11T04:00:00Z") == "2026-11-11"   # tous les matchs commencés : suivante
    assert modele.journee_squad(matchs, "2026-11-13T00:00:00Z") is None
