"""Tests de l'étape 2. Aucun accès réseau : tout repose sur des données enregistrées."""

import json
import math
import os
import statistics
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import modele  # noqa: E402

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CIBLES = [150, 180, 210, 240, 270, 290]


def conforme(q, reference):
    """Critère de l'étape 2 : 1 point près au-dessus de 10 %, 25 % près en relatif en dessous."""
    if reference > 0.10:
        return abs(q - reference) <= 0.01
    return abs(q - reference) <= 0.25 * reference


@pytest.fixture(scope="module")
def lineup():
    with open(os.path.join(RACINE, "tests", "donnees", "lineup_etape1.json"), encoding="utf-8") as f:
        return json.load(f)["cartes"]


@pytest.fixture(scope="module")
def residus():
    with open(os.path.join(RACINE, "tests", "donnees", "historique.json"), encoding="utf-8") as f:
        h = json.load(f)
    return modele.banque_residus(h["lignes"], h["scores15"])


# --- par carte ---

def test_moyenne_applique_le_bonus():
    assert modele.moyenne_carte(40.0, 1.05) == pytest.approx(42.0)
    assert modele.moyenne_carte(40.0) == 40.0


def test_dispersion_ecart_type_des_scores():
    scores = [10, 20, 30, 40, 50]
    assert modele.dispersion_carte(scores, 30.0) == pytest.approx(statistics.pstdev(scores))
    assert modele.dispersion_carte(scores, 30.0, 1.10) == pytest.approx(statistics.pstdev(scores) * 1.10)


def test_dispersion_plancher():
    assert modele.dispersion_carte([20, 21, 20, 21, 20, 21], 20.0) == 6.0
    assert modele.dispersion_carte([20, 21, 20, 21, 20, 21], 20.0, 1.30) == pytest.approx(7.8)


def test_dispersion_trop_peu_de_scores():
    assert modele.dispersion_carte([30, 40], 50.0) == pytest.approx(20.0)   # 40 % de la projection
    assert modele.dispersion_carte([], 10.0) == 6.0                          # plancher


# --- formule normale ---

def test_normale_valeurs_connues():
    mus, sigmas = [40.0] * 5, [math.sqrt(180.0)] * 5      # total : moyenne 200, écart-type 30
    assert modele.proba_normale(mus, sigmas, 200) == pytest.approx(0.5)
    assert modele.proba_normale(mus, sigmas, 230) == pytest.approx(0.158655, abs=1e-6)
    assert modele.proba_normale(mus, sigmas, 170) == pytest.approx(0.841345, abs=1e-6)
    assert modele.proba_normale(mus, sigmas, 290) == pytest.approx(0.001350, abs=1e-6)


def test_normale_decroit_avec_la_cible(lineup):
    mus, sigmas = modele.parametres(lineup)
    q = [modele.proba_normale(mus, sigmas, c) for c in CIBLES]
    assert all(a > b for a, b in zip(q, q[1:]))
    assert 0 < q[-1] < q[0] < 1


def test_normale_sans_dispersion():
    assert modele.proba_normale([50, 50], [0, 0], 100) == 1.0
    assert modele.proba_normale([50, 50], [0, 0], 101) == 0.0


def test_parametres_lineup_etape1(lineup):
    mus, sigmas = modele.parametres(lineup)
    assert len(mus) == 5
    assert sum(mus) == pytest.approx(197.3, abs=0.1)                       # total relevé à l'étape 1
    assert math.sqrt(sum(s * s for s in sigmas)) == pytest.approx(30.0, abs=0.1)


@pytest.mark.parametrize("cible", CIBLES)
def test_normale_conforme_a_la_simulation(lineup, cible):
    """Critère de validation de l'étape 2 : un million de tirages."""
    mus, sigmas = modele.parametres(lineup)
    q = modele.proba_normale(mus, sigmas, cible)
    assert conforme(q, modele.proba_simulee_normale(mus, sigmas, cible, 1_000_000, graine=1))


# --- distribution réelle des écarts ---

def test_banque_residus(residus):
    assert len(residus) > 1000
    assert np.all(np.diff(residus) >= 0)
    assert -0.6 < residus.mean() < 0.2
    assert 0.8 < residus.std() < 1.5


def test_empirique_retrouve_la_normale_avec_des_residus_gaussiens(lineup):
    """Avec une banque de résidus exactement gaussienne, la convolution doit redonner la formule."""
    loi = statistics.NormalDist()
    gaussiens = np.array([loi.inv_cdf((k + 0.5) / 20000) for k in range(20000)])
    mus, sigmas = modele.parametres(lineup)
    for cible in CIBLES:
        assert conforme(modele.proba_empirique(mus, sigmas, cible, gaussiens),
                        modele.proba_normale(mus, sigmas, cible))


@pytest.mark.parametrize("cible", CIBLES)
def test_empirique_conforme_a_la_simulation(lineup, residus, cible):
    mus, sigmas = modele.parametres(lineup)
    q = modele.proba_empirique(mus, sigmas, cible, residus)
    assert conforme(q, modele.proba_simulee_empirique(mus, sigmas, cible, residus, 1_000_000, graine=2))


def test_loi_total_somme_a_un(lineup, residus):
    mus, sigmas = modele.parametres(lineup)
    loi = modele.loi_total(mus, sigmas, residus)
    assert loi.sum() == pytest.approx(1.0)
    assert modele.proba_empirique(mus, sigmas, 0, residus) == pytest.approx(1.0)
    assert modele.proba_empirique(mus, sigmas, 10_000, residus) == 0.0


def test_proba_lineup_choisit_la_methode(lineup, residus):
    mus, sigmas = modele.parametres(lineup)
    assert modele.proba_lineup(lineup, 240) == modele.proba_normale(mus, sigmas, 240)
    assert modele.proba_lineup(lineup, 240, residus) == modele.proba_empirique(mus, sigmas, 240, residus)


def test_fonction_pure(lineup, residus):
    assert modele.proba_lineup(lineup, 270, residus) == modele.proba_lineup(lineup, 270, residus)
