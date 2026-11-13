"""Équipes saisies d'un palier déjà passé : oubliées."""

import equipes


def test_equipes_d_un_palier_passe_oubliees():
    saisies = [{"id": "a", "palier": 3}, {"id": "b", "palier": 4}, {"id": "c"}]
    assert [e["id"] for e in equipes.du_palier_en_cours(saisies, 4)] == ["b", "c"]
    assert [e["id"] for e in equipes.du_palier_en_cours(saisies, 3)] == ["a", "b", "c"]
    assert equipes.du_palier_en_cours(saisies, None) == saisies
