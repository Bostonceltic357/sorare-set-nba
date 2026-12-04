"""Données de suivi immédiat d'une équipe ajoutée à la main (page, avant le recalcul)."""

import equipes


def test_matchs_recents_et_prochains_matchs():
    lignes = [{"joueur": "x", "date": "2026-11-20T00:00:00Z", "score": 50.0},      # trop ancien
              {"joueur": "x", "date": "2026-12-03T01:00:00Z", "score": 42.25},
              {"joueur": "x", "date": "2026-12-02T00:30:00Z", "score": 18.0},
              {"joueur": "autre", "date": "2026-12-03T01:00:00Z", "score": 30.0}]   # pas dans la galerie
    matchs = [{"id": "c", "date": "2026-12-06T00:00:00Z", "projections": {"x": 40.0}},
              {"id": "a", "date": "2026-12-04T00:00:00Z", "projections": {"x": 35.0, "y": 0.0}},
              {"id": "b", "date": "2026-12-05T00:00:00Z", "projections": {"x": 38.0}}]
    joueurs = {"x": {"scores15": [30, 40, 35, 45, 38]}, "y": {}}
    d = equipes.donnees_immediates({"x", "y", "z"}, joueurs, matchs, lignes, "2026-12-04T08:00:00Z")
    assert d["x"]["j"] == [["2026-12-02T00:30:00Z", 18.0], ["2026-12-03T01:00:00Z", 42.2]]
    assert [m[0] for m in d["x"]["v"]] == ["2026-12-04T00:00:00Z", "2026-12-05T00:00:00Z"]   # les 2 prochains, dans l'ordre
    assert d["x"]["v"][0][1] > 0 and d["x"]["v"][0][2] > 0
    assert d["y"]["v"] == [["2026-12-04T00:00:00Z", 0.0, 0.0]]      # projeté à 0 : écart-type nul
    assert "z" not in d                                             # ni match récent, ni match à venir
    assert "autre" not in d
