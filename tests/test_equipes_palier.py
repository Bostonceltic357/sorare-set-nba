"""Équipes saisies d'un palier déjà passé : oubliées."""

import equipes


def test_equipes_d_un_palier_passe_oubliees():
    saisies = [{"id": "a", "palier": 3}, {"id": "b", "palier": 4}, {"id": "c"}]
    assert [e["id"] for e in equipes.du_palier_en_cours(saisies, 4)] == ["b", "c"]
    assert [e["id"] for e in equipes.du_palier_en_cours(saisies, 3)] == ["a", "b", "c"]
    assert equipes.du_palier_en_cours(saisies, None) == saisies


def test_statut_des_joueurs_pas_encore_joues():
    import numpy as np
    e = [{"id": "a", "le": "2026-11-13T10:00:00Z", "palier": 3, "cible": 210,
          "cartes": [{"joueur": "x", "edition": "s", "bonus": 1.0}, {"joueur": "y", "edition": "s", "bonus": 1.0},
                     {"joueur": "z", "edition": "s", "bonus": 1.0}]}]
    matchs = [{"id": "m", "date": "2026-11-14T00:00:00Z", "projections": {"x": 40.0, "y": 30.0, "z": 0.0}}]
    joueurs = {"x": {"nom": "X", "blessures": [{"status": "OUT"}]}, "y": {"nom": "Y"}, "z": {"nom": "Z"}}
    s = equipes.suivre(e, [], matchs, joueurs, "2026-11-13T12:00:00Z", np.zeros(50), 0.02)
    assert [c["statut"] for c in s[0]["cartes"]] == ["OUT", None, "ZERO"]


def test_joueur_en_train_de_jouer_compte_sur_ce_match():
    """Bug du 14/11/2026 : juste après les matchs, avant la publication des scores, un joueur était recompté
    sur son match suivant et l'équipe repassait « en attente » (modifiable), alors qu'elle est figée."""
    import numpy as np
    e = [{"id": "a", "le": "2026-11-13T18:00:00Z", "palier": 4, "cible": 240,
          "cartes": [{"joueur": "x", "edition": "s", "bonus": 1.0}, {"joueur": "y", "edition": "s", "bonus": 1.0}]}]
    matchs = [{"id": "ce_soir", "date": "2026-11-14T01:00:00Z", "projections": {"x": 40.0}},
              {"id": "demain", "date": "2026-11-15T01:00:00Z", "projections": {"x": 42.0, "y": 30.0}}]
    joueurs = {"x": {"nom": "X"}, "y": {"nom": "Y"}}
    s = equipes.suivre(e, [], matchs, joueurs, "2026-11-14T03:00:00Z", np.zeros(50), 0.02)[0]
    x = s["cartes"][0]
    assert x["date"] == "2026-11-14T01:00:00Z" and x.get("en_match")     # compté sur le match de ce soir
    assert s["etat"] == "en_cours"                                          # équipe figée
