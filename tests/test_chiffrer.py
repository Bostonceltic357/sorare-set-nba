"""Tests du chiffrement de la page publiée. Sans réseau."""

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chiffrer  # noqa: E402


def test_aller_retour_et_mauvais_mot_de_passe():
    paquet = chiffrer.chiffrer(b'{"a": 1}', "bon mot de passe", iterations=1000)
    assert chiffrer.dechiffrer(paquet, "bon mot de passe") == b'{"a": 1}'
    with pytest.raises(Exception):
        chiffrer.dechiffrer(paquet, "mauvais")
    assert b'"a"' not in json.dumps(paquet).encode()


def test_sel_et_iv_changent_a_chaque_fois():
    a = chiffrer.chiffrer(b"x", "m", iterations=1000)
    b = chiffrer.chiffrer(b"x", "m", iterations=1000)
    assert a["sel"] != b["sel"] and a["iv"] != b["iv"] and a["donnees"] != b["donnees"]


def test_dossier_publie_sans_donnees_en_clair(tmp_path):
    racine = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    source = tmp_path / "site"
    source.mkdir()
    for nom in chiffrer.FICHIERS_PAGE:
        (source / nom).write_bytes(open(os.path.join(racine, "site", nom), "rb").read())
    (source / "donnees.json").write_text('{"comptes": [{"alias": "William"}]}', encoding="utf-8")
    sortie = tmp_path / "publie"
    chiffrer.preparer(str(source), str(sortie), "essai")
    publies = set(os.listdir(sortie))
    assert "donnees.json" not in publies and chiffrer.SORTIE_CHIFFREE in publies
    contenu = (sortie / chiffrer.SORTIE_CHIFFREE).read_text(encoding="utf-8")
    assert "William" not in contenu
    assert json.loads(chiffrer.dechiffrer(json.loads(contenu), "essai"))["comptes"][0]["alias"] == "William"


def test_refus_sans_mot_de_passe(tmp_path):
    with pytest.raises(SystemExit):
        chiffrer.preparer("site", str(tmp_path / "publie"), "")
