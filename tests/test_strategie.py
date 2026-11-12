"""Tests de l'étape 5 : stratégie du compte, équipes sur plusieurs soirs comprises. Sans réseau."""

import json
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import conseil  # noqa: E402
import historique  # noqa: E402
import strategie  # noqa: E402
from strategie import Offres, sans_mixte  # noqa: E402

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEMMES = [0.0, 0.05, 0.20, 1.0]


def une_nuit(q_par_palier):
    """Un soir où seule la première lineup de la nuit existe, avec la probabilité donnée à chaque palier."""
    q = np.zeros((1, 6, 4))
    q[0, :, 0] = q_par_palier
    return sans_mixte(q)


def avec_mixte(nuit_q, mixte_q, duree, fenetre=3):
    """Un soir avec une lineup de la nuit et une équipe sur plusieurs soirs, identiques à tous les paliers."""
    o = une_nuit([nuit_q] * 6)
    k = strategie.FENETRES.index(fenetre)
    o.mixte[0, k, :] = mixte_q
    o.duree[0, k, :] = duree
    return o


@pytest.fixture(scope="module")
def compte():
    with open(os.path.join(RACINE, "tests", "donnees", "galerie.json"), encoding="utf-8") as f:
        d = json.load(f)
    return conseil.preparer(d, historique.charger(os.path.join(RACINE, "tests", "donnees", "historique.json")))


def calcul(compte, gemme, nb_soirs=None):
    r = strategie.recompenses(gemme)
    return r, strategie.calculer(compte["connues"], compte["tirage"], nb_soirs or compte["nb_soirs"], r)


# --- mécanique ---

def test_recompenses():
    assert strategie.recompenses(1.0).tolist() == [0, 0, 10, 30, 100, 1000]
    assert strategie.recompenses(0.2, 0.001).tolist() == pytest.approx([2, 5, 2, 6, 100, 1000])


def test_un_seul_soir_restant():
    r = strategie.recompenses(1.0)
    o = une_nuit([0.9, 0.5, 0.2, 0.1, 0.1, 0.01])
    v = strategie.calculer(o, o, 1, r)
    assert v[0, 4, 1] == pytest.approx(0.1 * 100)       # palier 5 : 10 % de toucher 100 €
    assert v[0, 5, 3] == pytest.approx(0.01 * 1000)
    assert v[0, 0, 4] == 0.0                            # palier 1 : des essences, comptées à 0 €
    assert strategie.decision(o, v, r, 5, 1)["n"] == 1


def test_sans_recompense_on_ne_joue_pas():
    r = np.zeros(6)
    o = une_nuit([0.9] * 6)
    v = strategie.calculer(o, o, 10, r)
    assert np.all(v == 0)
    assert strategie.decision(o, v, r, 3, 2)["n"] == 0


def test_jamais_plus_de_lineups_que_de_vies():
    r = strategie.recompenses(1.0)
    q = np.full((6, 4), 0.3)
    valeurs = strategie.valeurs_des_actions(q, np.zeros((6, 5)), r)
    for vies in range(1, 5):
        assert np.all(np.isfinite(valeurs[:, vies, :vies + 1]))
        assert np.all(np.isinf(valeurs[:, vies, vies + 1:]))
    o = sans_mixte(q)
    assert strategie.decision(o, np.zeros((2, 6, 5)), r, 5, 2)["n"] <= 2


def test_plusieurs_lineups_cumulent_les_chances():
    r = strategie.recompenses(1.0)
    valeurs = strategie.valeurs_des_actions(np.full((6, 4), 0.5), np.zeros((6, 5)), r)
    assert valeurs[4, 4].tolist() == pytest.approx([0, 50, 75, 87.5, 93.75])


def test_decote_par_risque_d_absence():
    o = sans_mixte(np.full((4, 6, 4), 0.5))
    facteurs = strategie.decoter(o, 0.02).nuit[:, 0, 0] / 0.5
    assert facteurs.tolist() == pytest.approx([1, 0.98 ** 5, 0.98 ** 10, 0.98 ** 15])


def test_apres_le_palier_6_on_repart_du_palier_1():
    r = strategie.recompenses(1.0)
    o = une_nuit([1.0] * 6)                          # tout passe : un palier par soir
    v = strategie.calculer(o, o, 12, r)
    assert v[0, 0, 4] == pytest.approx(2 * (10 + 30 + 100 + 1000))   # deux tours complets en 12 soirs


# --- équipes sur plusieurs soirs ---

def test_equipe_mixte_valeur_exacte():
    """Dernière chance au palier 5 : une équipe sur 3 soirs à 30 % rapporte 30 € si elle se résout avant la fin."""
    r = strategie.recompenses(0.0)
    o = avec_mixte(0.05, 0.30, 3)
    v = strategie.calculer(o, sans_mixte(o.nuit), 3, r)
    assert v[0, 4, 1] == pytest.approx(30.0)
    dec = strategie.decision(o, v, r, 5, 1)
    assert dec["type"] == "mixte" and dec["duree"] == 3 and dec["passe"] == pytest.approx(0.30)


def test_equipe_mixte_impossible_si_elle_finit_apres_l_edition():
    r = strategie.recompenses(0.0)
    o = avec_mixte(0.05, 0.30, 3)
    v = strategie.calculer(o, sans_mixte(o.nuit), 2, r)          # 2 soirs restants, l'équipe en demande 3
    assert strategie.decision(o, v, r, 5, 1)["type"] == "nuit"


def test_equipe_mixte_seulement_si_elle_vaut_le_temps_perdu():
    """Au palier 1 tout passe vite : perdre deux soirs pour gagner 5 points ne vaut pas le coup."""
    r = strategie.recompenses(1.0)
    o = avec_mixte(0.90, 0.95, 3)
    v = strategie.calculer(o, o, 40, r)
    assert strategie.decision(o, v, r, 1, 4)["type"] == "nuit"
    # Au palier 5, une équipe deux fois plus probable l'emporte
    o2 = avec_mixte(0.02, 0.06, 3)
    v2 = strategie.calculer(o2, o2, 40, r)
    assert strategie.decision(o2, v2, r, 5, 4)["type"] == "mixte"


def test_simulation_avec_equipes_mixtes():
    r = strategie.recompenses(1.0)
    o = avec_mixte(0.3, 0.6, 3)
    v = strategie.calculer(o, o, 30, r)
    sim = strategie.simuler(o, o, 30, r, v, 1, 4, 20_000, graine=3)
    assert sim["equipes_mixtes"] > 0
    assert abs(sim["gain"] - v[0, 0, 4]) <= max(0.03 * v[0, 0, 4], 3 * sim["erreur_type"])


# --- comportements attendus (section 3.4), sur le compte enregistré ---

@pytest.mark.parametrize("gemme", GEMMES[1:])
def test_paliers_1_et_2_on_resout_vite(compte, gemme):
    r, v = calcul(compte, gemme)
    for palier in (1, 2):
        for vies in (1, 2, 3, 4):
            dec = strategie.decision(compte["connues"], v, r, palier, vies)
            assert dec["n"] >= 1 and dec["type"] == "nuit"


def test_plus_la_gemme_vaut_cher_plus_on_joue_en_haut(compte):
    """Gemme chère : redescendre vite paie, on engage au moins autant de lineups (ou une équipe) au palier 5."""
    poids = []
    for gemme in GEMMES:
        r, v = calcul(compte, gemme)
        dec = strategie.decision(compte["connues"], v, r, 5, 4)
        poids.append(dec["n"])
    assert poids == sorted(poids)


def test_en_fin_d_edition_les_seuils_baissent(compte):
    r = strategie.recompenses(0.05)
    seuils = []
    for nb_soirs in (compte["nb_soirs"], 10, 3, 1):
        v = strategie.calculer(compte["connues"], compte["tirage"], nb_soirs, r)
        seuils.append(strategie.decision(compte["connues"], v, r, 5, 2)["seuil"])
    # Pas forcément monotone : à 10 soirs de la fin, une vie au palier 5 peut valoir un peu plus qu'à 47,
    # parce qu'on n'aurait plus le temps de remonter jusque-là après une redescente. Mais tout à la fin, elle tombe.
    assert seuils[2] <= seuils[0]
    assert seuils[-1] == 0.0                            # dernier soir : une vie non jouée ne vaut rien


def test_les_equipes_mixtes_augmentent_le_gain(compte):
    r, v = calcul(compte, 0.02)
    sans = lambda o: Offres(o.nuit, np.zeros_like(o.mixte), o.duree)
    v0 = strategie.calculer(sans(compte["connues"]), sans(compte["tirage"]), compte["nb_soirs"], r)
    assert v[0, 3, 1] >= v0[0, 3, 1]
    assert v[0, 0, 4] >= v0[0, 0, 4]


def test_le_palier_6_reste_un_alignement_de_planetes(compte):
    for gemme in GEMMES[1:]:
        r, v = calcul(compte, gemme)
        sim = strategie.simuler(compte["connues"], compte["tirage"], compte["nb_soirs"], r, v, 1, 4, 5000, graine=4)
        assert sim["palier6"] < 0.02
        assert sim["franchis"][0] > sim["franchis"][3] > sim["franchis"][5]


# --- critère de validation : 10 000 éditions simulées retrouvent le gain calculé ---

@pytest.mark.parametrize("gemme", GEMMES[1:])
@pytest.mark.parametrize("etat", [(1, 4), (4, 1), (5, 4)])
def test_simulation_conforme_au_calcul(compte, gemme, etat):
    r, v = calcul(compte, gemme)
    sim = strategie.simuler(compte["connues"], compte["tirage"], compte["nb_soirs"], r, v, etat[0], etat[1], 10_000, graine=5)
    calcule = v[0, etat[0] - 1, etat[1]]
    # tolérance : 5 %, ou 3 erreurs-types quand le gain dépend surtout d'un événement rare (100 € au palier 5)
    assert abs(sim["gain"] - calcule) <= max(0.05 * calcule, 3 * sim["erreur_type"])


def test_parallele_nuit_et_plusieurs_soirs():
    """Une lineup de la nuit et une équipe longue faite d'autres joueurs, en même temps : jamais moins bien que l'une seule."""
    q = np.zeros((4, 6, 4))
    q[:, 2, 0] = 0.3
    o = Offres(q.copy(), np.zeros((4, strategie.K, 6)), np.ones((4, strategie.K, 6), int))
    o.mixte1[0, 0, 2] = 0.4
    o.duree1[0, 0, 2] = 2
    r = strategie.recompenses(0.02)
    sans = strategie.calculer(Offres(q.copy(), o.mixte, o.duree), sans_mixte(q), 4, r)
    avec = strategie.calculer(o, sans_mixte(q), 4, r)
    assert avec[0, 2, 4] >= sans[0, 2, 4] - 1e-12
    d = strategie.decision(o, avec, r, 3, 4)
    assert d["type"] in ("parallele", "nuit", "mixte")
    if d["type"] == "parallele":
        assert abs(d["passe"] - (1 - 0.7 * 0.6)) < 1e-9
    s = strategie.simuler(o, sans_mixte(q), 4, r, avec, 3, 4, 2000)
    assert s["gain"] >= 0
