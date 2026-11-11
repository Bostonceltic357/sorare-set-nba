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


# --- plans B ---

import passage  # noqa: E402


def joueur(nom, mu, demi, statut=None):
    return {"joueur": nom, "nom": nom, "mu": mu, "sigma": 8.0, "demi": demi, "statut": statut,
            "match": "Game:1", "date": "2026-11-11T01:00:00Z", "bonus": 1.0}


def test_plan_b_quand_le_douteux_change_la_donne():
    base = [joueur("j%d" % i, 30.0, 6) for i in range(8)]          # 3 étoiles, 30 points chacun
    reference = __import__("modele").meilleures_lineups(base, 170, None, nombre=1)[0]
    star = joueur("star", 70.0, 6, "GTD")                          # même prix, bien plus de points
    plans = passage.plans_b(base, [star], reference, 170, None)
    assert len(plans) == 1
    assert plans[0]["entrants"] == ["star"] and len(plans[0]["sortants"]) == 1
    assert plans[0]["q"] > plans[0]["q_sans"]


def test_pas_de_plan_b_quand_le_douteux_ne_sert_a_rien():
    base = [joueur("j%d" % i, 30.0, 6) for i in range(8)]
    reference = __import__("modele").meilleures_lineups(base, 170, None, nombre=1)[0]
    cher = joueur("cher", 40.0, 10, "GTD")                         # 5 étoiles pour 10 points de plus : hors budget utile
    assert passage.plans_b(base, [cher], reference, 170, None) == []
    assert passage.plans_b(base, [cher], None, 170, None) == []


def test_fiche_affiche_les_plans_b():
    d = donnees()
    c = d["comptes"][0]
    c["plans_b"] = [{"joueur": "Giannis Antetokounmpo", "statut": "GTD", "q": 0.15, "q_sans": 0.12,
                     "sortants": ["Desmond Bane"], "entrants": ["Giannis Antetokounmpo"], "lineup": {}}]
    texte = fiche.ecrire(d)
    assert "**Giannis Antetokounmpo** (GTD) : remplace Desmond Bane par Giannis Antetokounmpo → **15 %** au lieu de 12 %" in texte


def test_vies_libres_et_equipes_en_jeu():
    d = donnees()
    texte = fiche.ecrire(d)
    assert "déjà en jeu" in texte and "en jeu |" in texte
    c = d["comptes"][0]
    c["etat_lu"]["vies"] = 0
    assert "Rien à engager : toutes les vies sont en jeu" in "\n".join(fiche.section_compte(c, d))


def test_squad_affichee_meme_sans_vie_libre():
    d = donnees()
    c = d["comptes"][0]
    c["squad"] = {"journee": "2026-11-11", "total": 195.2, "ecart_type": 30.0, "etoiles": 16.0,
                  "cartes": c["lineups"]["4"][0]["cartes"]}
    assert "### Squad · journée de mercredi 11 : 195 points attendus" in fiche.ecrire(d)
    c["etat_lu"]["vies"] = 0
    assert "### Squad" in "\n".join(fiche.section_compte(c, d))
