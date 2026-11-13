"""Écart-type mélangé : 15 derniers scores et 82 derniers matchs officiels (scores_longs.py)."""

import math

import numpy as np
import pytest

import modele
import scores_longs


@pytest.fixture(autouse=True)
def sans_scores_longs():
    avant = modele.SCORES_LONGS
    modele.SCORES_LONGS = {}
    yield
    modele.SCORES_LONGS = avant


def test_melange_des_variances():
    courts = [10, 20, 30, 40, 50] * 3            # 15 scores
    longs = [20, 40] * 41                        # 82 matchs, écart-type 10
    modele.SCORES_LONGS = {"a": longs}
    attendu = math.sqrt((15 * np.var(courts) + modele.POIDS_LONG * 100.0) / (15 + modele.POIDS_LONG))
    assert modele.dispersion_brute(courts, 30.0, "a") == pytest.approx(attendu)
    assert modele.dispersion_carte(courts, 30.0, 1.1, "a") == pytest.approx(attendu * 1.1)
    # sans joueur ou joueur inconnu : comme avant
    assert modele.dispersion_brute(courts, 30.0) == pytest.approx(np.std(courts))
    assert modele.dispersion_brute(courts, 30.0, "b") == pytest.approx(np.std(courts))


def test_longs_seuls_quand_trop_peu_de_scores_recents():
    modele.SCORES_LONGS = {"a": [20, 40] * 10}
    assert modele.dispersion_brute([30, 31], 50.0, "a") == pytest.approx(10.0)


def test_trop_peu_de_longs_ignores():
    modele.SCORES_LONGS = {"a": [0, 100] * 5}    # 10 matchs < LONGS_MINIMUM
    assert modele.dispersion_brute([10, 20, 30, 40, 50], 30.0, "a") == pytest.approx(np.std([10, 20, 30, 40, 50]))


def test_plancher_garde():
    modele.SCORES_LONGS = {"a": [30, 31] * 20}
    assert modele.dispersion_brute([30, 31] * 5, 30.0, "a") == modele.PLANCHER_SIGMA


def test_presaison_retiree_un_pour_un():
    assert scores_longs.sans_hors_journee([49.2, 27.8, 50.0, 27.8], [27.8, 12.0]) == [49.2, 50.0, 27.8]


def test_appliquer_branche_le_modele_et_nettoie():
    h = {"scores15": {"a": [40.0, 22.0, 41.0]}}
    joueurs = {"a": {"scores15": [40.0, 22.0, 41.0]}}
    scores_longs.appliquer({"a": {"scores": [1.0] * 20, "hors_journee": [22.0]}}, h, joueurs)
    assert modele.SCORES_LONGS == {"a": [1.0] * 20}
    assert h["scores15"]["a"] == [40.0, 41.0] and joueurs["a"]["scores15"] == [40.0, 41.0]


def test_banque_utilise_l_ecart_type_melange():
    lignes = [{"joueur": "a", "projection": 30.0, "score": 50.0}]
    scores15 = {"a": [25, 35] * 5}               # écart-type 5 -> plancher 6
    z_avant = modele.banque_residus(lignes, scores15)[0]
    modele.SCORES_LONGS = {"a": [10, 50] * 20}   # écart-type 20
    z_apres = modele.banque_residus(lignes, scores15)[0]
    assert z_avant == pytest.approx(modele.QUEUE_SEUIL + modele.QUEUE_COMPRESSION * (20 / 6 - modele.QUEUE_SEUIL))
    assert z_apres < z_avant


def test_ecarts_d_avant_le_set_dans_la_banque():
    avant = modele.ECARTS_LONGS
    try:
        longs = {"a": {"scores": [20, 40] * 10, "hors_journee": [],
                       "ecarts": [["2026-03-01T00:00:00Z", 30.0, 40.0], ["2026-11-01T00:00:00Z", 30.0, 50.0]]}}
        scores_longs.appliquer(longs, {"depuis": "2026-10-30T10:00:00Z", "scores15": {}})
        assert modele.ECARTS_LONGS == [("a", 30.0, 40.0)]           # seul l'écart d'avant le set
        z = modele.banque_residus([], {})
        assert len(z) == 1 and z[0] == pytest.approx(10.0 / 10.0)  # écart-type des scores longs : 10
    finally:
        modele.ECARTS_LONGS = avant


def test_compression_de_la_queue():
    z = modele.comprimer_queue(np.array([-2.0, 0.0, 1.5, 3.5]))
    assert list(z) == pytest.approx([-2.0, 0.0, 1.5, 1.5 + modele.QUEUE_COMPRESSION * 2.0])
