"""Valeur des cartes : joueurs utiles, valeur d'un pack, point fixe de la gemme."""

import pytest

import valeur_cartes as V


def test_projections_recentes_sur_les_derniers_matchs():
    lignes = [{"joueur": "a", "date": "2026-11-0%d" % i, "projection": float(i)} for i in range(1, 4)]
    assert V.projections_recentes(lignes, n=2)["a"] == pytest.approx(2.5)


def test_joueur_domine_ecarte():
    tous = {"a": {"etoiles": 2}, "b": {"etoiles": 2}, "c": {"etoiles": 3}, "x": {"etoiles": 3}, "y": {"etoiles": 2}}
    proj = {"a": 30, "b": 28, "c": 35, "x": 25, "y": 40}
    cartes = [{"joueur": j} for j in ("a", "b", "c")]
    # x (3★, 25 pts) est battu par a, b et c : dominé dès 3 ; y (2★, 40 pts) ne l'est jamais
    assert V.non_domines(cartes, tous, proj, dominants=3) == ["y"]
    assert V.non_domines(cartes, tous, proj, dominants=4)[0] == "y"


def test_valeur_pack_moyenne_par_niveau():
    niveaux = {5.0: ["w", "j"], 1.0: ["p", "q"]}
    valeurs = {"w": 10.0, "j": 2.0}
    pack = [{5: 50, 1: 50}, {1: 100}]
    # emplacement 1 : moitié 5★ (moyenne 6 €), moitié 1★ (0 €) ; emplacement 2 : 0 €
    assert V.valeur_pack(pack, valeurs, niveaux) == pytest.approx(3.0)


def test_niveau_absent_du_set_ignore():
    assert V.valeur_pack([{4.5: 50, 5: 50}], {"w": 4.0}, {5.0: ["w"]}) == pytest.approx(4.0)


def test_gemme_point_fixe():
    # un achat de 50 gemmes vaut 1 € plus 10 gemmes rendues : g = (1 + 10 g) / 50 -> g = 1 / 40
    assert V.gemme_point_fixe(lambda g: 1 + 10 * g, 50) == pytest.approx(0.025, abs=1e-4)
