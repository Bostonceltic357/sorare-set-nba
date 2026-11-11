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


# --- équipes saisies dans la page ---

import equipes  # noqa: E402


def test_jeton_et_empreinte():
    j = equipes.jeton_ecriture("essai")
    assert len(j) == 64 and j == equipes.jeton_ecriture("essai") != equipes.jeton_ecriture("autre")
    assert equipes.empreinte(j) != j and len(equipes.empreinte(j)) == 64


def test_retirer_une_carte_par_engagement():
    cartes = [{"joueur": "ball", "edition": "holo_base"}, {"joueur": "ball", "edition": "standard_base"},
              {"joueur": "ball", "edition": "standard_base"}, {"joueur": "towns", "edition": "standard_base"}]
    reste = equipes.retirer(cartes, [("ball", "standard_base"), ("towns", "standard_base")])
    assert reste == [{"joueur": "ball", "edition": "holo_base"}, {"joueur": "ball", "edition": "standard_base"}]


def test_suivre_score_et_chance():
    lignes = [{"joueur": "a", "match": "M1", "date": "2026-11-11T01:00:00Z", "score": 40.0},
              {"joueur": "a", "match": "M0", "date": "2026-11-09T01:00:00Z", "score": 99.0}]   # avant l'engagement : ignoré
    matchs = [{"id": "M2", "date": "2026-11-12T01:00:00Z", "projections": {"b": 30.0}}]
    joueurs = {"a": {"nom": "A", "etoiles": 3, "scores15": [30] * 10}, "b": {"nom": "B", "etoiles": 2, "scores15": [30] * 10}}
    e = {"id": "x", "le": "2026-11-10T12:00:00Z", "palier": 1, "cible": 60,
         "cartes": [{"joueur": "a", "edition": "holo_base", "bonus": 1.1}, {"joueur": "b", "edition": "standard_base", "bonus": 1.0}]}
    s = equipes.suivre([e], lignes, matchs, joueurs, "2026-11-11T12:00:00Z", None, 0.03)[0]
    assert s["etat"] == "en_cours" and s["total"] == 44.0 and s["reste"] == 16.0
    assert 0.5 < s["q"] < 1.0                                       # 30 projetés pour 16 à faire
    assert equipes.cartes_engagees([s]) == [("a", "holo_base"), ("b", "standard_base")]
    fini = equipes.suivre([e], lignes + [{"joueur": "b", "match": "M2", "date": "2026-11-12T01:00:00Z", "score": 10.0}],
                          [], joueurs, "2026-11-12T12:00:00Z", None, 0.03)[0]
    assert fini["etat"] == "terminee" and not fini["reussie"] and equipes.cartes_engagees([fini]) == []
    assert equipes.suivre([e], lignes, [], joueurs, "2026-11-20T12:00:00Z", None, 0.03)[0]["etat"] == "en_cours"


def test_arbitrage_annule_une_equipe_sans_espoir():
    """Une équipe en cours qui ne peut plus passer bloque deux bons joueurs : l'annuler pour refaire l'équipe en attente."""
    soir = "2026-11-12T01:00:00Z"
    noms = ["star1", "star2", "a", "b", "c", "d", "e", "f"]
    proj = {"star1": 55.0, "star2": 55.0, "a": 30.0, "b": 30.0, "c": 30.0, "d": 30.0, "e": 30.0, "f": 30.0}
    matchs = [{"id": "M", "date": soir, "domicile": "x", "exterieur": "y", "projections": proj}]
    joueurs = {n: {"nom": n, "etoiles": 3.0, "scores15": [proj[n]] * 10, "blessures": []} for n in noms}
    cartes = [{"joueur": n, "edition": "standard_base", "bonus": 1.0} for n in noms]
    def equipe(id_, etat, q, membres):
        return {"id": id_, "etat": etat, "q": q, "cartes": [{"joueur": m, "edition": "standard_base"} for m in membres]}
    suivies = [equipe("perdue", "en_cours", 0.0001, ["star1", "star2", "a", "b", "c"]),
               equipe("attente", "en_attente", 0.01, ["d", "e", "f", "a", "b"])]
    arb = equipes.arbitrer(suivies, cartes, joueurs, matchs, "2026-11-11T12:00:00Z", 200, 0, None, 0.03)
    assert arb["places"] == 1
    assert arb["conseil"] is not None and arb["conseil"]["annuler"] == ["perdue"]
    nouvelle = {c["joueur"] for c in arb["conseil"]["nouvelles"][0]["cartes"]}
    assert {"star1", "star2"} <= nouvelle
    assert arb["conseil"]["chance"] > arb["actuel"]
    # Rien à gagner : pas de conseil
    calme = equipes.arbitrer([equipe("bonne", "en_cours", 0.6, ["star1", "star2", "a", "b", "c"])], cartes, joueurs, matchs,
                             "2026-11-11T12:00:00Z", 200, 0, None, 0.03)
    assert calme["places"] == 0 and calme["conseil"] is None


def test_carte_reportee_compte_sur_un_match_plus_tardif():
    lignes = [{"joueur": "a", "match": "M1", "date": "2026-11-10T01:00:00Z", "score": 40.0}]
    matchs = [{"id": "M2", "date": "2026-11-13T01:00:00Z", "projections": {"a": 30.0}}]
    joueurs = {"a": {"nom": "A", "etoiles": 3, "scores15": [30] * 10}}
    base = {"id": "x", "le": "2026-11-08T07:00:00Z", "palier": 4, "cible": 240,
            "cartes": [{"joueur": "a", "edition": "holo_base", "bonus": 1.1}]}
    sans = equipes.suivre([base], lignes, matchs, joueurs, "2026-11-10T12:00:00Z", None, 0.03)[0]
    assert sans["cartes"][0]["joue"] and sans["total"] == 44.0
    reporte = {**base, "cartes": [{**base["cartes"][0], "apres": "2026-11-11T12:00:00Z"}]}
    avec = equipes.suivre([reporte], lignes, matchs, joueurs, "2026-11-11T12:00:00Z", None, 0.03)[0]
    assert not avec["cartes"][0]["joue"] and avec["total"] == 0.0 and avec["cartes"][0]["date"] == "2026-11-13T01:00:00Z"
