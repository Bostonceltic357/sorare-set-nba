"""Budget d'étoiles exceptionnel : 17 étoiles la semaine de Thanksgiving 2026, selon le soir d'engagement."""

import numpy as np
import pytest

import controles
import modele
import planificateur


@pytest.fixture(autouse=True)
def semaine():
    avant = modele.ETOILES_SPECIALES
    modele.ETOILES_SPECIALES = [("2026-11-26", "2026-12-02", 17.0)]
    yield
    modele.ETOILES_SPECIALES = avant


def test_etoiles_max_par_soir():
    assert modele.etoiles_max("2026-11-25") == 16.0
    assert modele.etoiles_max("2026-11-26") == 17.0
    assert modele.etoiles_max("2026-12-02") == 17.0
    assert modele.etoiles_max("2026-12-03") == 16.0
    assert modele.etoiles_max(None) == 16.0


def candidats():
    # 5 stars à 4 étoiles (20 au total) et 5 joueurs à 2,5 étoiles : à 16 il faut panacher, à 17 on prend une 4e star
    c = [{"joueur": "s%d" % i, "mu": 50.0, "sigma": 10.0, "demi": 8} for i in range(5)]
    c += [{"joueur": "r%d" % i, "mu": 25.0, "sigma": 8.0, "demi": 5} for i in range(5)]
    return c


def test_dix_sept_etoiles_permettent_mieux():
    l16 = modele.meilleures_lineups(candidats(), 200, nombre=1)[0]
    l17 = modele.meilleures_lineups(candidats(), 200, nombre=1, etoiles=17)[0]
    assert l16["etoiles"] <= 16 and l17["etoiles"] <= 17
    assert l17["total"] > l16["total"]


def test_planificateur_budget_du_soir_d_engagement():
    joueurs, proj = {}, {}
    for i in range(5):
        joueurs["s%d" % i] = {"nom": "S%d" % i, "etoiles": 4.0, "scores15": [40.0, 60.0] * 5}
        proj["s%d" % i] = 50.0
        joueurs["r%d" % i] = {"nom": "R%d" % i, "etoiles": 2.5, "scores15": [20.0, 30.0] * 5}
        proj["r%d" % i] = 25.0
    cartes = [{"joueur": s, "edition": "s", "bonus": 1.0} for s in joueurs]
    residus = np.random.default_rng(0).standard_normal(4000) * 0.9

    def total(soir):
        m = [{"id": "M", "date": soir + "T23:00:00Z", "domicile": "a", "exterieur": "b", "projections": proj}]
        e = planificateur.construire(cartes, {}, 0, 1, joueurs, m, [soir], soir + "T12:00:00Z", 200, residus, 0.02)
        return e[0].lineup["etoiles"]
    assert total("2026-11-26") == 17.0         # trois stars et deux à 2,5 : 17 étoiles
    assert total("2026-12-03") <= 16.0          # deux stars seulement (15,5)


def test_controle_dix_sept_etoiles():
    def sortie(debut):
        cartes = [{"joueur": "j%d" % i, "nom": "J%d" % i, "etoiles": e, "date": debut + "T23:00:00Z"}
                  for i, e in enumerate([4, 4, 4, 2.5, 2.5])]
        return {"plan": {"soirs": [debut], "equipes": [{"q": 0.5, "debut": debut, "fin": debut, "cartes": cartes}]}, "galerie": [], "equipes": []}
    assert not any("étoiles" in a for a in controles.verifier(sortie("2026-11-27")))
    assert any("16 au plus" in a for a in controles.verifier(sortie("2026-12-04")))


def test_squad_dix_sept_etoiles():
    l16 = modele.meilleure_moyenne(candidats())
    l17 = modele.meilleure_moyenne(candidats(), budget=int(2 * modele.etoiles_max("2026-11-27")))
    assert l16["etoiles"] <= 16 and l17["etoiles"] == 17 and l17["total"] > l16["total"]
