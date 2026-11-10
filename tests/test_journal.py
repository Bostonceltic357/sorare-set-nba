"""Tests de l'étape 4 : journal. Sans réseau."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import journal  # noqa: E402


def lineup(prefixe, q=0.2, bonus=1.0):
    return {"q": q, "q_normale": q * 2, "total": 200.0, "ecart_type": 30.0, "etoiles": 16.0,
            "cartes": [{"joueur": "%s%d" % (prefixe, i), "match": "Game:%d" % i, "bonus": bonus} for i in range(5)]}


def soir(lignes, lu_le, lineups, compte="Compte A"):
    return journal.inscrire_soir(lignes, compte, "2026-11-10", lu_le, "2026-11-11T00:30:00Z",
                                 {4: (240, lineups)}, nb_matchs=6, nb_jouables=87)


def historique(scores, prefixe="a"):
    return [{"match": "Game:%d" % i, "joueur": "%s%d" % (prefixe, i), "score": s} for i, s in enumerate(scores)]


def test_inscrire_une_ligne_par_lineup():
    lignes = []
    assert soir(lignes, "2026-11-10T17:00:00Z", [lineup("a"), lineup("b")]) == 2
    assert [(l["palier"], l["rang"], l["cible"]) for l in lignes] == [("4", "1", "240"), ("4", "2", "240")]
    assert lignes[0]["joueurs"] == "a0|a1|a2|a3|a4"
    assert lignes[0]["score_reel"] == ""


def test_un_passage_plus_tardif_remplace_sans_doublon():
    lignes = []
    soir(lignes, "2026-11-10T07:00:00Z", [lineup("a", 0.10), lineup("b", 0.05)])
    soir(lignes, "2026-11-10T17:00:00Z", [lineup("c", 0.12)])        # une seule lineup au second passage
    assert len(lignes) == 1
    assert lignes[0]["joueurs"].startswith("c0") and lignes[0]["lu_le"] == "2026-11-10T17:00:00Z"


def test_rien_n_est_ecrit_une_fois_le_soir_commence():
    lignes = []
    soir(lignes, "2026-11-10T21:30:00Z", [lineup("a", 0.10)])
    assert soir(lignes, "2026-11-11T01:00:00Z", [lineup("z", 0.90)]) == 0
    assert lignes[0]["joueurs"].startswith("a0")


def test_les_comptes_ne_se_melangent_pas():
    lignes = []
    soir(lignes, "2026-11-10T17:00:00Z", [lineup("a")], "Compte A")
    soir(lignes, "2026-11-10T17:00:00Z", [lineup("b")], "Compte B")
    soir(lignes, "2026-11-10T18:00:00Z", [lineup("c")], "Compte A")
    assert sorted(l["compte"] + l["joueurs"][0] for l in lignes) == ["Compte Ac", "Compte Bb"]


def test_resoudre_applique_le_bonus_et_la_cible():
    lignes = []
    soir(lignes, "2026-11-10T17:00:00Z", [lineup("a", bonus=1.05)])
    assert journal.resoudre(lignes, historique([50, 50, 50, 50, 30]), "2026-11-11T07:00:00Z") == 1
    assert float(lignes[0]["score_reel"]) == pytest.approx(230 * 1.05)   # 241,5 : cible 240 atteinte grâce au bonus
    assert lignes[0]["atteint"] == "1"
    assert lignes[0]["resolu_le"] == "2026-11-11T07:00:00Z"


def test_resoudre_attend_que_tous_les_matchs_soient_joues():
    lignes = []
    soir(lignes, "2026-11-10T17:00:00Z", [lineup("a")])
    assert journal.resoudre(lignes, historique([50, 50, 50, 50]), "2026-11-11T07:00:00Z") == 0
    assert lignes[0]["score_reel"] == ""
    assert journal.resoudre(lignes, historique([50, 50, 50, 50, 10]), "2026-11-11T08:00:00Z") == 1
    assert lignes[0]["atteint"] == "0"


def test_une_ligne_resolue_n_est_plus_jamais_modifiee():
    lignes = []
    soir(lignes, "2026-11-10T17:00:00Z", [lineup("a")])
    journal.resoudre(lignes, historique([60, 60, 60, 60, 60]), "2026-11-11T07:00:00Z")
    assert journal.resoudre(lignes, historique([0, 0, 0, 0, 0]), "2026-11-12T07:00:00Z") == 0
    assert soir(lignes, "2026-11-10T18:00:00Z", [lineup("z")]) == 0
    assert lignes[0]["score_reel"] == "300.00"


def test_aller_retour_fichier(tmp_path):
    lignes = []
    soir(lignes, "2026-11-10T17:00:00Z", [lineup("a"), lineup("b")])
    chemin = str(tmp_path / "journal.csv")
    journal.ecrire(lignes, chemin)
    assert journal.lire(chemin) == lignes
    assert journal.lire(str(tmp_path / "absent.csv")) == []


def test_etoiles_notees_seulement_quand_elles_changent(tmp_path):
    chemin = str(tmp_path / "etoiles.csv")
    joueurs = {"a": {"etoiles": 3.0}, "b": {"etoiles": 1.5}, "c": {"etoiles": None}}
    assert journal.noter_etoiles(joueurs, "2026-11-10T08:00:00Z", chemin) == 0       # première lecture : pas un changement
    assert journal.noter_etoiles(joueurs, "2026-11-10T18:00:00Z", chemin) == 0
    joueurs["a"]["etoiles"] = 3.5
    assert journal.noter_etoiles(joueurs, "2026-11-13T08:00:00Z", chemin) == 1
    with open(chemin, encoding="utf-8") as f:
        contenu = f.read().split()
    assert contenu == ["joueur;vu_le;etoiles", "a;2026-11-10T08:00:00Z;3.0", "b;2026-11-10T08:00:00Z;1.5",
                       "a;2026-11-13T08:00:00Z;3.5"]
