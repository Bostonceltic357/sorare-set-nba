"""Tests de la fiche conseil. Sans réseau."""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fiche  # noqa: E402

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def donnees():
    with open(os.path.join(RACINE, "tests", "donnees", "donnees_page.json"), encoding="utf-8") as f:
        return json.load(f)


def test_une_section_par_compte_avec_sa_decision():
    d = donnees()
    texte = fiche.ecrire(d)
    for c in d["comptes"]:
        assert "## %s" % c["alias"] in texte
        e = c["etats"]["%d-%d" % (c["etat_lu"]["palier"], max(1, c["etat_lu"]["vies"]))]
        assert "### %s" % fiche.titre_decision(e) in texte
    assert texte.count("| Joueur | Match |") >= len(d["comptes"])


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


def test_etat_des_troupes():
    d = donnees()
    texte = fiche.ecrire(d)
    assert texte.index("## État des troupes") < texte.index("## %s" % d["comptes"][0]["alias"])
    bloc = fiche.etat_des_troupes(d)
    assert sum(1 for l in bloc if l.startswith("| ") and "P" in l.split("|")[2]) == len(d["comptes"])
    assert any("de l'espérance en euros" in l for l in bloc)
