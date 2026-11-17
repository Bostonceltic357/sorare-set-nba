"""Budget de soirs par palier : programmation dynamique du set et notation d'un budget."""

import numpy as np
import pytest

import budgets
import planificateur


def courbes_simples(p_par_palier, soirs=1):
    """Même chance quel que soit le budget, résolue en `soirs` soirs."""
    return {"%d-%d" % (k, T): {"p": p_par_palier[k - 1], "d_ok": soirs, "d_ko": soirs, "n": 1}
            for k in range(1, 7) for T in range(1, 9)}


def test_valeur_suite_interpolee_et_bornee():
    W = np.array([[0.0, 10.0, 20.0]] * 6)
    assert planificateur.valeur_suite(W, 0, 1.5) == pytest.approx(15.0)
    assert planificateur.valeur_suite(W, 0, -3) == 0.0
    assert planificateur.valeur_suite(W, 0, 9) == 20.0


def test_resoudre_un_palier_certain():
    # palier 1 toujours passé en un soir, récompense 1, les autres jamais : 1 € par cycle de 2 soirs (P1 puis P2 raté)
    r = [1.0, 0, 0, 0, 0, 0]
    W, choix = budgets.resoudre(courbes_simples([1.0, 0, 0, 0, 0, 0]), r, 10)
    assert W[0][10] == pytest.approx(5.0)
    assert choix[0][10] >= 1


def test_vite_en_bas_patient_en_haut():
    # palier 1 : 60 % en 1 soir, 90 % en 4 soirs ; échouer ne coûte presque rien -> budget court
    # palier 2 : 10 % en 1 soir, 60 % en 6 soirs, grosse récompense -> budget long
    c = {}
    for T in range(1, 9):
        c["1-%d" % T] = {"p": 0.6 if T < 4 else 0.9, "d_ok": 1 if T < 4 else 4, "d_ko": 1 if T < 4 else 4, "n": 4}
        c["2-%d" % T] = {"p": 0.1 if T < 6 else 0.6, "d_ok": 1 if T < 6 else 6, "d_ko": 1 if T < 6 else 6, "n": 4}
        for k in range(3, 7):
            c["%d-%d" % (k, T)] = {"p": 0.0, "d_ok": 1, "d_ko": 1, "n": 1}
    W, choix = budgets.resoudre(c, [0.0, 100.0, 0, 0, 0, 0], 40)
    assert choix[0][40] < 4 and choix[1][40] >= 6


def test_note_budget():
    W = np.zeros((6, 11))
    W[0, :] = np.arange(11)            # palier 1 : 1 € par soir restant
    W[1, :] = 2 * np.arange(11)        # palier 2 : 2 € par soir restant
    n = planificateur.note_budget(0.5, 2.0, 3.0, 0, W, [10.0] * 6, 1, 10)
    assert n == pytest.approx(0.5 * (10.0 + 16.0) + 0.5 * 7.0)


def test_issue_d_un_plan():
    sim = planificateur.Simulation(np.zeros(100), tirages=1000)
    e1 = planificateur.Equipe(debut=0, fin=0, q=1.0, lineup={}, en_jeu="a")
    e2 = planificateur.Equipe(debut=0, fin=2, q=0.0, lineup={}, en_jeu="b")
    p, d_ok, d_ko = planificateur.issue([e1, e2], sim, 0.0)
    assert p == 1.0 and d_ok == 1.0 and d_ko == 3.0
    assert planificateur.issue([], sim, 0.0) == (0.0, 0.0, 0.0)


def test_vies_gardees_valeur_croissante_et_concave():
    W = np.zeros((6, 11))
    W[2, :] = 10.0                     # palier 3, 4 vies neuves
    vals = [planificateur.note_budget(0.0, 0.0, 1.0, v, W, [0.0] * 6, 3, 10) for v in range(5)]
    assert vals[0] == 0.0 and vals[4] == pytest.approx(10.0)
    gains = np.diff(vals)
    assert all(g > 0 for g in gains) and all(gains[i] >= gains[i + 1] for i in range(3))   # rendement décroissant


def test_equipe_faible_pas_ajoutee_quand_garder_la_vie_vaut_plus():
    """Cas réel du 13/11/2026 (Marie) : une 2e équipe à quelques % ne doit pas griller une vie qui vaut plus."""
    joueurs, cartes, proj = {}, [], {}
    for i in range(5):                                   # 5 joueurs forts, 3 étoiles
        joueurs["f%d" % i] = {"nom": "F%d" % i, "etoiles": 3.0, "scores15": [40.0, 50.0] * 5}
        proj["f%d" % i] = 46.0
    for i in range(5):                                   # 5 joueurs faibles, 3 étoiles
        joueurs["w%d" % i] = {"nom": "W%d" % i, "etoiles": 3.0, "scores15": [22.0, 46.0] * 5}
        proj["w%d" % i] = 34.0
    cartes = [{"joueur": s, "edition": "s", "bonus": 1.0} for s in joueurs]
    matchs = [{"id": "M", "date": "2026-11-14T01:00:00Z", "statut": "scheduled", "domicile": "a", "exterieur": "b",
               "projections": proj}]
    residus = np.random.default_rng(0).standard_normal(4000) * 0.9
    W = np.zeros((6, 41))
    W[0, :] = np.linspace(0, 10, 41)                     # palier 1
    W[2, :] = np.linspace(0, 30, 41)                     # palier 3 : rester au palier vaut bien plus que retomber
    W[3, :] = np.linspace(0, 40, 41)
    r = [0.0, 0.0, 1.0, 0, 0, 0]
    pl = planificateur.planifier_budget(cartes, joueurs, matchs, "2026-11-13T12:00:00Z", 3, 210.0, 2, W, r, residus,
                                        0.02, soirs_restants=40, variantes=2, largeur=2)
    faible = planificateur.planifier(cartes, joueurs, matchs, "2026-11-13T12:00:00Z", 3, 210.0, 2, np.zeros((2, 6, 5)), r,
                                     residus, 0.02, critere="chance", variantes=2, largeur=2, horizon=1)
    assert len(faible["equipes"]) == 2 and 0.02 < min(e.q for e in faible["equipes"]) < 0.15   # le cas existe bien
    assert len(pl["equipes"]) == 1 and pl["equipes"][0].q > 0.3          # la forte seule, une vie gardée


def _dix_joueurs_egaux(palier):
    joueurs, proj = {}, {}
    for i in range(10):
        joueurs["j%d" % i] = {"nom": "J%d" % i, "etoiles": 3.0, "scores15": [30.0, 50.0] * 5}
        proj["j%d" % i] = 40.0
    cartes = [{"joueur": s, "edition": "s", "bonus": 1.0} for s in joueurs]
    matchs = [{"id": "M", "date": "2026-11-14T01:00:00Z", "domicile": "a", "exterieur": "b", "projections": proj}]
    residus = np.random.default_rng(0).standard_normal(4000) * 0.9
    W = np.zeros((6, 41))
    W[0, :] = np.linspace(0, 1.0, 41)                    # palier 1
    W[1, :] = np.linspace(0, 1.5, 41)                    # palier 2 : un peu mieux, mais presque rien en euros
    W[2, :] = np.linspace(0, 2.0, 41)
    return planificateur.planifier_budget(cartes, joueurs, matchs, "2026-11-13T12:00:00Z", palier, 150.0, 4, W, [0.0] * 6,
                                          residus, 0.02, soirs_restants=40, variantes=2, largeur=2)


def test_pas_d_equipe_en_plus_pour_presque_rien():
    """Palier 2 et plus : une 2e équipe n'est proposée que si elle rapporte au moins 0,25 € (vies précieuses)."""
    assert len(_dix_joueurs_egaux(2)["equipes"]) == 1     # 200 projetés pour 150 : une seule suffit


def test_palier_1_toutes_les_equipes_utiles():
    """Palier 1 (17/11/2026, Martin) : une vie perdue ne coûte rien, la 2e équipe est proposée même pour peu."""
    assert len(_dix_joueurs_egaux(1)["equipes"]) == 2     # 10 joueurs : deux équipes distinctes
