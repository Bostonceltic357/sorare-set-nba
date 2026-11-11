"""Tests des joueurs engagés signalés à la main. Sans réseau."""

import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import engages  # noqa: E402

JOUEURS = {"kat": {"nom": "Karl-Anthony Towns"}, "ball": {"nom": "LaMelo Ball"}, "lonzo": {"nom": "Lonzo Ball"},
           "jokic": {"nom": "Nikola Jokić"}, "sga": {"nom": "Shai Gilgeous-Alexander"}}


def test_nom_complet_famille_et_accents():
    slugs, reconnus, inconnus = engages.exclus(
        {"Karl-Anthony Towns": "13/11", "jokic": "13/11", "gilgeous alexander": None}, JOUEURS, "2026-11-11")
    assert slugs == {"kat", "jokic", "sga"}
    assert inconnus == []
    assert "Nikola Jokić" in reconnus


def test_nom_de_famille_ambigu_ou_inconnu():
    slugs, _, inconnus = engages.exclus({"Ball": "13/11", "Wembanyama": "13/11"}, JOUEURS, "2026-11-11")
    assert slugs == set()                                  # deux Ball dans la galerie : il faut le prénom
    assert inconnus == ["Ball", "Wembanyama"]


def test_entree_terminee_ignoree():
    slugs, reconnus, _ = engages.exclus({"Karl-Anthony Towns": "10/11", "LaMelo Ball": "11/11"}, JOUEURS, "2026-11-11")
    assert slugs == {"ball"}                               # Towns libre depuis le 10 ; Ball encore pris ce soir
    assert reconnus == ["LaMelo Ball"]


def test_dates():
    ref = date(2026, 12, 30)
    assert engages.jusqu_au("02/01", ref) == date(2027, 1, 2)          # passage à la nouvelle année
    assert engages.jusqu_au("13/11", date(2026, 11, 11)) == date(2026, 11, 13)
    assert engages.jusqu_au("13/11/2026", ref) == date(2026, 11, 13)
    assert engages.jusqu_au(None, ref) is None
    assert engages.jusqu_au("bientôt", ref) is None


def test_fichier_absent_ou_vide(tmp_path):
    assert engages.lire(str(tmp_path / "absent.yaml")) == {}
    (tmp_path / "vide.yaml").write_text("", encoding="utf-8")
    assert engages.lire(str(tmp_path / "vide.yaml")) == {}
    assert engages.exclus(None, JOUEURS, "2026-11-11") == (set(), [], [])


def test_fichier_du_depot_lisible():
    contenu = engages.lire()
    assert isinstance(contenu, dict)
