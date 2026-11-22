"""Joueurs conditionnels (22/11/2026, cas Towns / Drummond) : remplaçant gonflé par un titulaire incertain."""

import pytest

import conditionnels
import modele


@pytest.fixture(autouse=True)
def statuts():
    avant = (modele.STATUTS, modele.ABSENCE_TITULAIRE_INCERTAIN, modele.CORRECTIONS)
    modele.STATUTS = {
        "towns": {"nom": "Karl-Anthony Towns", "equipe": "nyk", "statut": "GTD", "l10": 48.0},
        "drummond": {"nom": "Andre Drummond", "equipe": "nyk", "statut": None, "l10": 12.0},
        "brunson": {"nom": "Jalen Brunson", "equipe": "nyk", "statut": "OUT", "l10": 45.0},
        "hart": {"nom": "Josh Hart", "equipe": "nyk", "statut": None, "l10": 18.0},
        "a1": {"nom": "Ailleurs Un", "equipe": "bos", "statut": None, "l10": 30.0},
    }
    modele.ABSENCE_TITULAIRE_INCERTAIN = 0.5
    modele.CORRECTIONS = {}
    yield
    modele.STATUTS, modele.ABSENCE_TITULAIRE_INCERTAIN, modele.CORRECTIONS = avant


def match(towns=0.0, drummond=28.0, date="2026-11-23T01:00:00Z", id_="M"):
    return {"id": id_, "date": date, "domicile": "nyk", "exterieur": "bos",
            "projections": {"towns": towns, "drummond": drummond, "brunson": 0.0, "hart": 27.0, "a1": 30.0}}


def test_titulaire_incertain_projete_absent():
    dep = modele.titulaire_incertain("drummond", modele.STATUTS["drummond"], 28.0, match())
    assert dep["nom"] == "Karl-Anthony Towns" and dep["l10_remplacant"] == 12.0


def test_titulaire_incertain_projete_present_ne_gonfle_rien():
    assert modele.titulaire_incertain("drummond", modele.STATUTS["drummond"], 28.0, match(towns=45.0)) is None


def test_titulaire_out_ne_decote_pas():
    # Hart monte à cause de Brunson, forfait certain (Towns projeté présent) : la projection est la bonne
    assert modele.titulaire_incertain("hart", modele.STATUTS["hart"], 27.0, match(towns=45.0)) is None


def test_pas_de_saut_pas_de_dependance():
    assert modele.titulaire_incertain("drummond", modele.STATUTS["drummond"], 14.0, match(drummond=14.0)) is None


def joueurs():
    return {s: {"nom": t["nom"], "equipe": t["equipe"], "etoiles": 1.0, "l10": t["l10"], "scores15": [10.0, 14.0] * 5,
                "blessures": []} for s, t in modele.STATUTS.items() if s in ("drummond", "hart", "a1")}


def cartes():
    return [{"joueur": s, "edition": "s", "bonus": 1.0} for s in ("drummond", "hart", "a1")]


def drummond(matchs, apres="2026-11-22T12:00:00Z"):
    r, _ = modele.candidats_du_soir(cartes(), joueurs(), matchs, "2026-11-22", apres=apres)
    return next(c for c in r if c["joueur"] == "drummond")


def test_decote_si_l_equipe_se_fige_avant():
    # un match plus tôt ouvre le soir : l'équipe se fige avant que le statut de Towns tombe
    tot = {"id": "T", "date": "2026-11-22T23:00:00Z", "domicile": "x", "exterieur": "y", "projections": {}}
    c = drummond([tot, match()])
    assert c["depend_de"]["decote"] and c["projection"] == pytest.approx(0.5 * 28 + 0.5 * 12)
    assert c["sigma"] > drummond([match()])["sigma"]


def test_pas_de_decote_si_son_match_ouvre_le_soir():
    c = drummond([match()])
    assert not c["depend_de"]["decote"] and c["projection"] == pytest.approx(28.0)


def test_decote_a_la_derniere_veille():
    # 30 min avant le match, Towns toujours incertain : plus de passage avant que l'équipe se fige
    c = drummond([match()], apres="2026-11-23T00:30:00Z")
    assert c["depend_de"]["decote"] and c["projection"] == pytest.approx(20.0)


def test_opportunites():
    # Towns projeté présent : Hart et Drummond montent par le forfait de Brunson, certain
    o = conditionnels.opportunites(cartes(), joueurs(), [match(towns=45.0)], "2026-11-22", "2026-11-22T12:00:00Z", {"hart"})
    par = {x["joueur"]: x for x in o}
    assert set(par) == {"drummond", "hart"} and all(x["certain"] for x in o)
    assert par["hart"]["dans_le_plan"] and not par["drummond"]["dans_le_plan"]
    assert [a["nom"] for a in par["hart"]["absents"]] == ["Jalen Brunson"]
    # Towns incertain et projeté absent : à confirmer
    o = conditionnels.opportunites(cartes(), joueurs(), [match()], "2026-11-22", "2026-11-22T12:00:00Z")
    assert not any(x["certain"] for x in o) and o[0]["absents"][0]["nom"] == "Karl-Anthony Towns"


def test_journal_noter_resoudre_mesurer():
    lignes = []
    assert conditionnels.noter(lignes, [match()], "2026-11-22T12:00:00Z") == 2          # Drummond et Hart
    assert {l["remplacant"] for l in lignes} == {"drummond", "hart"} and {l["titulaire"] for l in lignes} == {"towns"}
    # Towns finalement déclaré présent avant le match : le cas disparaît, la dernière lecture fait foi
    conditionnels.noter(lignes, [match(towns=45.0)], "2026-11-22T20:00:00Z")
    assert lignes == []
    conditionnels.noter(lignes, [match()], "2026-11-22T20:00:00Z")
    h = [{"match": "M", "joueur": "towns", "a_joue": False, "score": 0.0},
         {"match": "M", "joueur": "drummond", "a_joue": True, "score": 31.0}]
    assert conditionnels.resoudre(lignes, h) == 2
    d = next(l for l in lignes if l["remplacant"] == "drummond")
    assert d["titulaire_a_joue"] == "0" and d["score_remplacant"] == "31.0"
    m = conditionnels.mesure(lignes)                    # Towns compte une fois, malgré deux remplaçants
    assert m["cas"] == 1 and m["absents"] == 1 and not m["applique"]


def test_recalage_apres_vingt_cas():
    lignes = [{"match": "M%d" % i, "titulaire": "t", "titulaire_a_joue": "0" if i < 16 else "1"} for i in range(20)]
    m = conditionnels.mesure(lignes)
    assert m["applique"] and m["retenue"] == pytest.approx((16 + 5) / 30)
