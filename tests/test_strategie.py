"""Tests de l'étape 5 : stratégie du compte. Sans réseau."""

import json
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import conseil  # noqa: E402
import historique  # noqa: E402
import strategie  # noqa: E402

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEMMES = [0.0, 0.05, 0.20, 1.0]


def offre_constante(q_par_palier):
    """Un soir où seule la première lineup existe, avec la probabilité donnée à chaque palier."""
    q = np.zeros((1, 6, 4))
    q[0, :, 0] = q_par_palier
    return q


@pytest.fixture(scope="module")
def compte():
    with open(os.path.join(RACINE, "tests", "donnees", "galerie.json"), encoding="utf-8") as f:
        d = json.load(f)
    return conseil.preparer(d, historique.charger(os.path.join(RACINE, "tests", "donnees", "historique.json")))


def calcul(compte, gemme, nb_soirs=None):
    r = strategie.recompenses(gemme)
    return r, strategie.calculer(compte["connues"], compte["tirage"], nb_soirs or compte["nb_soirs"], r)


# --- mécanique ---

def test_recompenses():
    assert strategie.recompenses(1.0).tolist() == [0, 0, 10, 30, 100, 1000]
    assert strategie.recompenses(0.2, 0.001).tolist() == pytest.approx([2, 5, 2, 6, 100, 1000])


def test_un_seul_soir_restant():
    r = strategie.recompenses(1.0)
    q = offre_constante([0.9, 0.5, 0.2, 0.1, 0.1, 0.01])
    v = strategie.calculer(q, q, 1, r)
    assert v[0, 4, 1] == pytest.approx(0.1 * 100)       # palier 5 : 10 % de toucher 100 €
    assert v[0, 5, 3] == pytest.approx(0.01 * 1000)
    assert v[0, 0, 4] == 0.0                            # palier 1 : des essences, comptées à 0 €
    assert strategie.decision(q[0], v[1], r, 5, 1)["n"] == 1


def test_sans_recompense_on_ne_joue_pas():
    r = np.zeros(6)
    q = offre_constante([0.9] * 6)
    v = strategie.calculer(q, q, 10, r)
    assert np.all(v == 0)
    assert strategie.decision(q[0], v[1], r, 3, 2)["n"] == 0


def test_jamais_plus_de_lineups_que_de_vies():
    r = strategie.recompenses(1.0)
    q = np.full((6, 4), 0.3)
    valeurs = strategie.valeurs_des_actions(q, np.zeros((6, 5)), r)
    for vies in range(1, 5):
        assert np.all(np.isfinite(valeurs[:, vies, :vies + 1]))
        assert np.all(np.isinf(valeurs[:, vies, vies + 1:]))
    assert strategie.decision(q, np.zeros((6, 5)), r, 5, 2)["n"] <= 2


def test_plusieurs_lineups_cumulent_les_chances():
    r = strategie.recompenses(1.0)
    q = np.full((6, 4), 0.5)
    valeurs = strategie.valeurs_des_actions(q, np.zeros((6, 5)), r)
    assert valeurs[4, 4].tolist() == pytest.approx([0, 50, 75, 87.5, 93.75])


def test_decote_des_soirs_a_venir():
    q = np.full((4, 6, 4), 0.5)
    assert strategie.decoter(q)[:, 0, 0].tolist() == pytest.approx([0.5, 0.45, 0.40, 0.35])


def test_apres_le_palier_6_on_repart_du_palier_1():
    r = strategie.recompenses(1.0)
    q = offre_constante([1.0] * 6)                      # tout passe : un palier par soir
    v = strategie.calculer(q, q, 12, r)
    assert v[0, 0, 4] == pytest.approx(2 * (10 + 30 + 100 + 1000))   # deux tours complets en 12 soirs


# --- comportements attendus (section 3.4), sur le compte enregistré ---

@pytest.mark.parametrize("gemme", GEMMES[1:])
def test_paliers_1_a_3_on_joue_tout_de_suite(compte, gemme):
    r, v = calcul(compte, gemme)
    for palier in (1, 2, 3):
        for vies in (1, 2, 3, 4):
            assert strategie.decision(compte["connues"][0], v[1], r, palier, vies)["n"] >= 1


def test_plus_la_gemme_vaut_cher_plus_on_engage_de_vies_en_haut(compte):
    for palier in (5, 6):
        n = []
        for gemme in GEMMES:
            r, v = calcul(compte, gemme)
            n.append(strategie.decision(compte["connues"][0], v[1], r, palier, 4)["n"])
        assert n == sorted(n), "palier %d : %s" % (palier, n)
        assert n[-1] > n[0]


def test_la_gemme_fait_baisser_le_seuil_en_haut(compte):
    seuils = []
    for gemme in GEMMES:
        r, v = calcul(compte, gemme)
        seuils.append(strategie.decision(compte["connues"][0], v[1], r, 5, 4)["seuil"])
    assert seuils == sorted(seuils, reverse=True)


def test_en_fin_d_edition_les_seuils_baissent(compte):
    r = strategie.recompenses(0.05)
    seuils = []
    for nb_soirs in (compte["nb_soirs"], 10, 3, 1):
        v = strategie.calculer(compte["connues"], compte["tirage"], nb_soirs, r)
        seuils.append(strategie.decision(compte["connues"][0], v[1], r, 5, 2)["seuil"])
    assert seuils == sorted(seuils, reverse=True)
    assert seuils[-1] == 0.0                            # dernier soir : une vie non jouée ne vaut rien


def test_le_palier_5_reste_un_alignement_de_planetes(compte):
    for gemme in GEMMES[1:]:
        r, v = calcul(compte, gemme)
        sim = strategie.simuler(compte["connues"], compte["tirage"], compte["nb_soirs"], r, v, 1, 4, 5000, graine=4)
        assert sim["palier5"] < 0.05
        assert sim["franchis"][0] > sim["franchis"][3] > sim["franchis"][5]


# --- critère de validation : 10 000 éditions simulées retrouvent le gain calculé à 5 % près ---

@pytest.mark.parametrize("gemme", GEMMES[1:])
@pytest.mark.parametrize("etat", [(1, 4), (4, 1), (5, 4)])
def test_simulation_conforme_au_calcul(compte, gemme, etat):
    r, v = calcul(compte, gemme)
    sim = strategie.simuler(compte["connues"], compte["tirage"], compte["nb_soirs"], r, v, etat[0], etat[1], 10_000, graine=5)
    calcule = v[0, etat[0] - 1, etat[1]]
    # tolérance : 5 %, ou 3 erreurs-types quand le gain dépend surtout d'un événement rare (100 € au palier 5)
    assert abs(sim["gain"] - calcule) <= max(0.05 * calcule, 3 * sim["erreur_type"])
