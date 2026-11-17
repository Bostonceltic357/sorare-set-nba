"""Projection corrigée du biais habituel du joueur et de sa forme du moment (17/11/2026)."""

import pytest

import modele
import scores_longs


@pytest.fixture(autouse=True)
def corrections_propres():
    avant = modele.CORRECTIONS
    modele.CORRECTIONS = {}
    yield
    modele.CORRECTIONS = avant


def test_sans_correction_projection_inchangee():
    assert modele.projection_corrigee("inconnu", 40.0) == 40.0
    assert modele.projection_corrigee("x", None) is None


def test_joueur_surcote_et_en_petite_forme():
    # projeté 45, fait en moyenne 6 points de moins sur 30 matchs, 36 de moyenne sur ses 10 derniers
    modele.CORRECTIONS = {"x": (-6.0, 30, 36.0)}
    attendu = 0.7 * (45.0 - 0.5 * 6.0 * 30 / 40) + 0.3 * 36.0 + modele.RECALAGE_BANQUE
    assert modele.projection_corrigee("x", 45.0) == pytest.approx(attendu)
    assert modele.projection_corrigee("x", 45.0) < 42


def test_peu_de_matchs_peu_de_correction_du_biais():
    modele.CORRECTIONS = {"a": (-6.0, 30, None), "b": (-6.0, 3, None)}
    assert modele.projection_corrigee("b", 40.0) > modele.projection_corrigee("a", 40.0)


def test_corrections_calculees_depuis_les_releves():
    longs = {"x": {"ecarts": [["2026-03-%02dT01:00:00Z" % i, 40.0, 34.0] for i in range(1, 21)]}}
    h = {"lignes": [{"joueur": "x", "date": "2026-11-1%dT01:00:00Z" % i, "projection": 40.0, "score": 30.0, "a_joue": True}
                    for i in range(0, 5)]}
    c = scores_longs.corrections_forme(longs, h)
    biais, n, l10 = c["x"]
    assert n == 25 and biais == pytest.approx((5 * -10.0 + 20 * -6.0) / 25)
    assert l10 == pytest.approx((5 * 30.0 + 5 * 34.0) / 10)       # les 5 matchs du set d'abord
