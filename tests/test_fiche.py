"""Tests de la fiche conseil. Sans réseau."""

import json
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fiche  # noqa: E402
import modele  # noqa: E402
import passage  # noqa: E402

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def donnees():
    with open(os.path.join(RACINE, "tests", "donnees", "donnees_page.json"), encoding="utf-8") as f:
        return json.load(f)


# --- structure ---

def test_en_tete_coup_d_oeil_puis_comptes():
    d = donnees()
    texte = fiche.ecrire(d)
    assert texte.index("## Ce soir en un coup d'œil") < texte.index("## 📈 État des troupes") < texte.index("## 👤 %s" % d["comptes"][0]["alias"])
    for c in d["comptes"]:
        assert "## 👤 %s" % c["alias"] in texte
        assert fiche.titre_decision(fiche.etat_courant(c)) in texte
    ligne = [l for l in texte.split("\n") if l.startswith("| 🔥 Hot Streak")][0]
    assert ligne.count("|") == len(d["comptes"]) + 2


def test_aucun_identifiant_de_compte():
    """Les identifiants ne sont écrits nulle part, même pas ici : on les lit dans l'environnement s'ils y sont."""
    texte = fiche.ecrire(donnees()).lower()
    assert "slug" not in texte
    for s in os.environ.get("SORARE_SLUGS", "").split(","):
        if s.strip():
            assert s.strip().lower() not in texte


def test_formats():
    assert fiche.pct(0.0004) == "< 0,1 %"
    assert fiche.pct(0.042) == "4,2 %"
    assert fiche.pct(0.44) == "44 %"
    assert fiche.quand("2026-11-11T00:30:00Z") == "mer. 01:30"      # heure de Paris, UTC+1 en novembre
    assert fiche.nom_du_soir("2026-11-13") == "vendredi 13"
    assert fiche.nombre(25927) == "25 927"


def test_alerte_si_calcul_ancien():
    d = donnees()
    d["calcule_le"] = "2020-01-01T00:00:00Z"
    assert "Calcul vieux de plus de 12 heures" in fiche.ecrire(d)


def test_etat_des_troupes():
    d = donnees()
    bloc = fiche.etat_des_troupes(d)
    assert sum(1 for l in bloc if l.startswith("| ") and " · " in l) == len(d["comptes"])
    assert any("de l'espérance en euros" in l for l in bloc)


def test_vies_libres_et_equipes_en_jeu():
    d = donnees()
    texte = fiche.ecrire(d)
    assert "déjà en jeu" in texte and "en jeu |" in texte
    c = d["comptes"][0]
    c["etat_lu"]["vies"] = 0
    bloc = "\n".join(fiche.section_compte(c, d))
    assert "Rien à engager : toutes les vies sont en jeu" in bloc
    assert fiche.resume_decision(c) == "⚪ tout est en jeu"


# --- plans B ---

def joueur(nom, mu, demi, statut=None):
    return {"joueur": nom, "nom": nom, "mu": mu, "sigma": 8.0, "demi": demi, "statut": statut,
            "match": "Game:1", "date": "2026-11-11T01:00:00Z", "bonus": 1.0}


def test_plan_b_quand_le_douteux_change_la_donne():
    base = [joueur("j%d" % i, 30.0, 6) for i in range(8)]          # 3 étoiles, 30 points chacun
    reference = modele.meilleures_lineups(base, 170, None, nombre=1)[0]
    star = joueur("star", 70.0, 6, "GTD")                          # même prix, bien plus de points
    plans = passage.plans_b(base, [star], reference, 170, None)
    assert len(plans) == 1
    assert plans[0]["entrants"] == ["star"] and len(plans[0]["sortants"]) == 1
    assert plans[0]["q"] > plans[0]["q_sans"]


def test_pas_de_plan_b_quand_le_douteux_ne_sert_a_rien():
    base = [joueur("j%d" % i, 30.0, 6) for i in range(8)]
    reference = modele.meilleures_lineups(base, 170, None, nombre=1)[0]
    cher = joueur("cher", 40.0, 10, "GTD")                         # 5 étoiles pour 10 points de plus : hors budget utile
    assert passage.plans_b(base, [cher], reference, 170, None) == []
    assert passage.plans_b(base, [cher], None, 170, None) == []


def test_fiche_affiche_les_plans_b():
    d = donnees()
    c = d["comptes"][0]
    c["etat_lu"]["vies"] = max(1, c["etat_lu"]["vies"])
    c["plans_b"] = [{"joueur": "Giannis Antetokounmpo", "statut": "GTD", "q": 0.15, "q_sans": 0.12,
                     "sortants": ["Desmond Bane"], "entrants": ["Giannis Antetokounmpo"], "lineup": {}}]
    texte = fiche.ecrire(d)
    assert "**Giannis Antetokounmpo** (GTD) : remplace Desmond Bane par Giannis Antetokounmpo → **15 %** au lieu de 12 %" in texte


# --- Squad et défi +7 ---

def test_squad_affichee_meme_sans_vie_libre():
    d = donnees()
    c = d["comptes"][0]
    c["squad"] = {"journee": "2026-11-11", "total": 195.2, "ecart_type": 30.0, "etoiles": 16.0,
                  "cartes": c["lineups"]["4"][0]["cartes"]}
    assert "### 👥 Squad · mercredi 11 · 195 pts attendus" in fiche.ecrire(d)
    c["etat_lu"]["vies"] = 0
    assert "### 👥 Squad" in "\n".join(fiche.section_compte(c, d))


def test_fiche_defi():
    d = donnees()
    c = d["comptes"][0]
    c["defi"] = [{"nom": "Isaiah Collier", "l10": 13, "seuil": 20, "projection": 32.2, "proba": 0.8,
                  "date": "2026-11-12T02:00:00Z", "adversaire": "vs Orlando Magic"},
                 {"nom": "Day'Ron Sharpe", "l10": 24, "seuil": 31, "projection": 33.5, "proba": 0.51,
                  "date": "2026-11-12T01:00:00Z", "adversaire": "@ New Orleans"}]
    texte = fiche.ecrire(d)
    assert "### 🎯 Défi +7 · Isaiah Collier" in texte
    assert "**80 %** de réussir · objectif **20 pts** (L10 13)" in texte
    assert "| Day'Ron Sharpe | 31 | 33,5 | 51 % |" in texte
    assert "Collier · 80 %" in texte                                # tableau d'en tête


def test_seuil_et_proba_du_defi():
    assert modele.seuil_defi(10) == 20                                 # au moins 20 points
    assert modele.seuil_defi(30) == 37                                 # L10 + 7
    assert modele.proba_seuil(30.0, 1e-9, 25.0, None) == 1.0
    assert modele.proba_seuil(30.0, 10.0, 30.0, None) == pytest.approx(0.5)
    residus = np.array([-3.0, -1.0, 0.0, 1.0, 2.0])
    assert modele.proba_seuil(30.0, 10.0, 40.0, residus) == pytest.approx(0.4)    # z = 1 : deux écarts sur cinq


def test_candidats_defi_classes_par_chance():
    joueurs = {"a": {"l10": 30, "scores15": [30] * 10}, "b": {"l10": 10, "scores15": [10] * 10}, "c": {"l10": None}}
    cands = [{"joueur": "a", "projection": 33.0}, {"joueur": "b", "projection": 28.0}, {"joueur": "c", "projection": 40.0}]
    liste = modele.candidats_defi(cands, joueurs, None)
    assert [x["joueur"] for x in liste] == ["b", "a"]                  # b : objectif 20 pour 28 projetés ; a : 37 pour 33
    assert liste[0]["seuil"] == 20 and liste[1]["seuil"] == 37


def test_fiche_joueurs_engages():
    d = donnees()
    c = d["comptes"][0]
    c["etat_lu"]["vies"] = max(1, c["etat_lu"]["vies"])
    c["etat_lu"]["engagees"] = 2
    c["engages"] = {"reconnus": ["Karl-Anthony Towns", "LaMelo Ball"], "inconnus": ["Wembanyama"]}
    texte = fiche.ecrire(d)
    assert "🔒 Écartés car déjà engagés : Karl-Anthony Towns, LaMelo Ball" in texte
    assert "Non reconnus dans engages.yaml : Wembanyama" in texte
    c["engages"] = {"reconnus": [], "inconnus": []}
    assert "aucun joueur signalé dans engages.yaml" in fiche.ecrire(d)
