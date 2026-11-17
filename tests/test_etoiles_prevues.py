"""Étoiles à venir : barème par tranches de L10, recalculs du vendredi et du lundi soir, blessés (17/11/2026)."""

import pytest

import modele


def test_bareme():
    assert modele.etoiles_du_bareme(45) == 4.5
    assert modele.etoiles_du_bareme(44.9) == 4.0
    assert modele.etoiles_du_bareme(39) == 3.5
    assert modele.etoiles_du_bareme(67) == 5.0          # plafonné à 5
    assert modele.etoiles_du_bareme(8) == 1.0           # au moins 1
    assert modele.etoiles_du_bareme(None) is None


def test_prochain_recalcul():
    assert modele.prochain_recalcul("2026-11-17") == "2026-11-21"    # mardi -> recalcul vendredi soir, effectif samedi
    assert modele.prochain_recalcul("2026-11-20") == "2026-11-21"    # vendredi : l'équipe de ce soir garde les étoiles
    assert modele.prochain_recalcul("2026-11-21") == "2026-11-24"    # samedi -> recalcul lundi soir, effectif mardi
    assert modele.prochain_recalcul("2026-11-23") == "2026-11-24"


def test_joueurs_au_soir():
    joueurs = {"monte": {"etoiles": 4.0, "l10": 47.0},                     # passera à 4,5
               "baisse": {"etoiles": 4.0, "l10": 38.0},                    # passera à 3,5
               "blesse_revient": {"etoiles": 1.0, "l10": 46.0,
                                  "blessures": [{"status": "OUT", "expectedEndDate": "2026-11-20T04:59:59Z"}]},
               "blesse_longtemps": {"etoiles": 1.0, "l10": 40.0,
                                    "blessures": [{"status": "OUT", "expectedEndDate": "2026-12-22T04:59:59Z"}]}}
    avant = modele.joueurs_au_soir(joueurs, "2026-11-20", "2026-11-17")
    assert avant is joueurs                                               # vendredi : étoiles d'aujourd'hui
    apres = modele.joueurs_au_soir(joueurs, "2026-11-21", "2026-11-17")
    assert apres["monte"]["etoiles"] == 4.5 and apres["baisse"]["etoiles"] == 3.5
    assert apres["blesse_revient"]["etoiles"] == 4.5                      # revenu avant le recalcul
    assert apres["blesse_longtemps"]["etoiles"] == 1.0                    # encore absent au recalcul
    assert joueurs["monte"]["etoiles"] == 4.0                             # l'original n'est pas modifié


def test_palier_echoue_repart_du_palier_1():
    from lineups import engagees, palier_en_cours
    tableau = [{"level": 0, "state": "CLAIMED", "remainingLineupsCount": 1, "pendingLineupsCount": 0},
               {"level": 3, "state": "FAILED", "remainingLineupsCount": 0, "pendingLineupsCount": 0},
               {"level": 4, "state": "LOCKED", "remainingLineupsCount": 4, "pendingLineupsCount": 0}]
    assert palier_en_cours(tableau) == (1, 4) and engagees(tableau) == 0
