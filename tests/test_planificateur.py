"""Planificateur des vies : note des plans, cartes bloquées, résultats liés."""

import numpy as np

import planificateur as P


def lineup(*joueurs, mu=30.0, sigma=8.0, match="m1"):
    return {"cartes": [{"joueur": j, "match": match, "projection": mu, "sigma": sigma, "bonus": 1.0, "absence": 0.0}
                       for j in joueurs]}


def V_jouet(t=6):
    V = np.zeros((t, 6, 5))
    for s in range(t):
        for k in range(6):
            V[s, k, 1:] = 10 + k - 0.5 * s + np.arange(1, 5) * 0.1
            V[s, k, 0] = V[s, 0, 4]
    return V


def test_plan_vide_vaut_attendre():
    V, r = V_jouet(), [0, 0, 0.2, 0.6, 100, 1000]
    assert P.valeur([], V, r, 3, 4) == V[0][2][4]


def test_vies_restantes_reprennent_apres_le_dernier_depart():
    V, r = V_jouet(), [0, 0, 0.2, 0.6, 100, 1000]
    e = P.Equipe(debut=0, fin=2, q=0.0, lineup=lineup("a"))
    # échec certain : les 3 vies restantes reprennent dès demain, pas après le résultat
    assert abs(P.valeur([e], V, r, 3, 4) - V[1][2][3]) < 1e-9


def test_plus_de_vie_retour_au_palier_1_apres_le_resultat():
    V, r = V_jouet(), [0, 0, 0.2, 0.6, 100, 1000]
    e = P.Equipe(debut=0, fin=2, q=0.0, lineup=lineup("a"))
    assert abs(P.valeur([e], V, r, 3, 1) - V[3][0][4]) < 1e-9


def test_memes_joueurs_resultats_lies():
    sim = P.Simulation(np.random.default_rng(0).standard_normal(5000), tirages=4000)
    l = lineup("a", "b", "c", "d", "e")
    e1 = P.Equipe(0, 0, 0.5, l)
    e2 = P.Equipe(0, 0, 0.5, l)
    seule = P.chance([e1], sim, 150.0)
    # deux fois la même équipe n'ajoute rien, alors que l'indépendance promettait 75 %
    assert abs(P.chance([e1, e2], sim, 150.0) - seule) < 1e-12
    assert P.chance([e1, e2]) == 0.75


def test_carte_bloquee_sur_la_periode():
    occ = {3: [(0, 2)]}
    assert not P._libre(occ, 3, 1, 1)
    assert not P._libre(occ, 3, 2, 3)
    assert P._libre(occ, 3, 3, 3)
    assert P._libre(occ, 4, 0, 0)
