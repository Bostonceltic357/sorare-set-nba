"""Calibrage : bilan du journal et décalage de la banque d'écarts."""

import numpy as np

import calibrage
import modele


def ligne(soir, q, atteint, joueurs=("a",), matchs=("M",), cible=30.0):
    return {"soir": soir, "q": str(q), "atteint": "1" if atteint else "0", "score_reel": "1", "cible": str(cible),
            "joueurs": "|".join(joueurs), "matchs": "|".join(matchs), "bonus": "|".join("1.00" for _ in joueurs)}


def test_bilan():
    b = calibrage.bilan([ligne("s1", 0.5, True), ligne("s2", 0.5, False), {**ligne("s3", 0.5, True), "score_reel": ""}])
    assert b["soirs"] == 2 and b["lignes"] == 2 and b["reel"] == 1 and abs(b["annonce"] - 1.0) < 1e-9


def test_decalage_vers_le_haut_quand_ca_passe_plus_que_prevu():
    rng = np.random.default_rng(0)
    residus = np.sort(rng.standard_normal(4000))
    historique = [{"match": "M", "joueur": "a", "projection": 30.0}]
    scores15 = {"a": [30.0] * 10}
    # projeté 30 pour 30 : environ une chance sur deux ; il passe 9 fois sur 10
    lignes = [ligne("s%d" % i, 0.5, i != 0) for i in range(10)]
    d = calibrage.decalage(lignes, historique, scores15, residus)
    assert 0 < d <= calibrage.DECALAGE_MAX


def test_regler_n_applique_rien_avant_dix_soirs():
    h = {"lignes": [{"match": "M", "joueur": "a", "projection": 30.0, "score": 30.0, "date": "2026-11-10T01:00:00Z", "a_joue": True}],
         "scores15": {"a": [30.0] * 10}}
    r = calibrage.regler([ligne("s1", 0.5, True)], h)
    assert not r["applique"] and modele.DECALAGE == 0.0
