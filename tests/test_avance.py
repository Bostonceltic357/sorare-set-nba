"""Projections lues à l'avance (avance.py) et absences des back-to-back (modele)."""

import pytest

import avance
import modele


@pytest.fixture(autouse=True)
def reglages_propres():
    sauve = (modele.DERIVE_AVANCE, modele.EQUIPES_PAR_SOIR)
    modele.DERIVE_AVANCE, modele.EQUIPES_PAR_SOIR = {}, {}
    yield
    modele.DERIVE_AVANCE, modele.EQUIPES_PAR_SOIR = sauve


def match(id_, date, projections, dom="d", ext="e"):
    return {"id": id_, "date": date, "domicile": dom, "exterieur": ext, "projections": projections}


def test_noter_garde_la_premiere_lecture_par_jour_d_avance():
    a = {"en_attente": {}, "paires": []}
    m = [match("M", "2026-11-15T01:00:00Z", {"x": 30.0, "y": 5.0})]           # soir du 14
    assert avance.noter(a, m, "2026-11-12T20:00:00Z") == 1                    # 2 jours d'avance ; y trop bas
    m[0]["projections"]["x"] = 33.0
    assert avance.noter(a, m, "2026-11-12T23:00:00Z") == 0                    # même jour d'avance : gardée
    assert avance.noter(a, m, "2026-11-13T20:00:00Z") == 1                    # 1 jour d'avance
    assert a["en_attente"]["M"]["lectures"]["x"] == {"2": 30.0, "1": 33.0}
    assert avance.noter(a, m, "2026-11-14T20:00:00Z") == 0                    # le soir même : rien


def test_resoudre_et_mesurer():
    a = {"en_attente": {"M": {"date": "2026-11-15T01:00:00Z", "lectures": {"x": {"2": 30.0, "1": 33.0}, "z": {"1": 20.0}}},
                        "VIEUX": {"date": "2026-11-01T01:00:00Z", "lectures": {"x": {"1": 30.0}}}}, "paires": []}
    lignes = [{"match": "M", "joueur": "x", "projection": 34.0}, {"match": "M", "joueur": "z", "projection": 0.0}]
    assert avance.resoudre(a, lignes, "2026-11-15T12:00:00Z") == 2            # z déclaré absent : exclu
    assert a["en_attente"] == {}                                              # M résolu, VIEUX oublié
    m = avance.mesure(a)
    assert m[2]["biais"] == pytest.approx(4.0) and m[1]["biais"] == pytest.approx(1.0) and not m[1]["applique"]


def test_derive_appliquee_aux_soirs_suivants_seulement():
    joueurs = {"x": {"nom": "X", "etoiles": 3.0, "scores15": [30.0, 40.0] * 5}}
    cartes = [{"joueur": "x", "edition": "s", "bonus": 1.0}]
    matchs = [match("M", "2026-11-14T01:00:00Z", {"x": 30.0})]
    soirs = ["2026-11-12", "2026-11-13"]
    defaut = modele.DERIVE_PAR_DEFAUT
    modele.DERIVE_PAR_DEFAUT = 0.0
    try:
        sans, _ = modele.candidats_fenetre(cartes, joueurs, matchs, soirs, soir_du_jour="2026-11-12")
    finally:
        modele.DERIVE_PAR_DEFAUT = defaut
    modele.DERIVE_AVANCE = {1: (-2.0, 8.0)}
    avec, _ = modele.candidats_fenetre(cartes, joueurs, matchs, soirs, soir_du_jour="2026-11-12")
    assert avec[0]["mu"] == pytest.approx(sans[0]["mu"] - 2.0)
    assert avec[0]["sigma"] == pytest.approx((sans[0]["sigma"] ** 2 + 64) ** 0.5)
    ce_soir, _ = modele.candidats_fenetre(cartes, joueurs, [match("N", "2026-11-13T01:00:00Z", {"x": 30.0})], soirs,
                                          soir_du_jour="2026-11-12")
    assert ce_soir[0]["mu"] == pytest.approx(30.0)                            # match de ce soir : rien


def test_back_to_back():
    joueurs = {"x": {"nom": "X", "etoiles": 3.0, "scores15": [30.0] * 10, "equipe": "e"},
               "s": {"nom": "S", "etoiles": 5.0, "scores15": [50.0] * 10, "equipe": "e"},
               "y": {"nom": "Y", "etoiles": 3.0, "scores15": [30.0] * 10, "equipe": "f"}}
    cartes = [{"joueur": j, "edition": "s", "bonus": 1.0} for j in joueurs]
    m = [match("M", "2026-11-14T01:00:00Z", {"x": 30.0, "s": 50.0}, dom="e", ext="g"),
         match("N", "2026-11-14T01:30:00Z", {"y": 30.0}, dom="f", ext="h")]
    modele.EQUIPES_PAR_SOIR = modele.equipes_par_soir([{"equipe": "e", "date": "2026-11-13T01:00:00Z"}], [])
    r, _ = modele.candidats_du_soir(cartes, joueurs, m, "2026-11-13")
    a = {c["joueur"]: c["absence"] for c in r}
    assert a == {"x": modele.B2B_SUPPLEMENT, "s": modele.B2B_SUPPLEMENT_STAR, "y": 0.0}


def test_derive_par_defaut_puis_mesuree():
    avant = modele.DERIVE_AVANCE
    try:
        modele.DERIVE_AVANCE = {}
        assert modele.derive_avance(0) is None
        assert modele.derive_avance(4) == pytest.approx((0.0, modele.DERIVE_PAR_DEFAUT * 2.0))
        modele.DERIVE_AVANCE = {1: (-1.0, 4.0), 2: (-1.5, 9.0)}
        assert modele.derive_avance(1) == (-1.0, 4.0)
        b, e = modele.derive_avance(5)                       # au-delà du dernier jour mesuré
        assert b == -1.5 and e == pytest.approx(max(9.0, modele.DERIVE_PAR_DEFAUT * 5 ** 0.5))
    finally:
        modele.DERIVE_AVANCE = avant
