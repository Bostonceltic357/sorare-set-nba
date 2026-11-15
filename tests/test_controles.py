"""Garde-fous du plan : chaque contrôle détecte le mauvais cas et laisse passer le bon."""

import copy

import controles


def carte(joueur, date="2026-11-14T01:00:00Z", etoiles=3.0, edition="standard_base", statut=None):
    return {"joueur": joueur, "nom": joueur.capitalize(), "date": date, "etoiles": etoiles,
            "edition_brute": edition, "statut": statut}


def equipe(joueurs, q=0.3, debut="2026-11-13", fin="2026-11-13", **k):
    return {"q": q, "debut": debut, "fin": fin, "cartes": [carte(j, **k) for j in joueurs]}


def bon_compte():
    return {
        "etat_lu": {"palier": 4, "vies": 4},
        "galerie": [{"joueur": j, "edition": "standard_base", "nombre": 1} for j in "abcdefghij"],
        "equipes": [],
        "plan": {"soirs": ["2026-11-13", "2026-11-14"],
                 "equipes": [equipe("abcde", q=0.30), equipe("fghij", q=0.25)]},
    }


def test_un_bon_plan_passe():
    assert controles.verifier(bon_compte()) == []


def test_equipe_faible_a_cote_d_une_forte():
    s = bon_compte()
    s["plan"]["equipes"][1]["q"] = 0.06
    assert any("faible" in a for a in controles.verifier(s))
    # paliers hauts : toutes les équipes sont faibles, ce n'est pas suspect
    s["plan"]["equipes"][0]["q"] = 0.08
    assert not any("faible" in a for a in controles.verifier(s))


def test_equipe_proposee_un_soir_sans_match():
    s = bon_compte()
    for c in s["plan"]["equipes"][0]["cartes"]:
        c["date"] = "2026-11-15T01:00:00Z"          # premier match deux soirs plus tard
    assert any("premier match" in a for a in controles.verifier(s))


def test_plus_de_16_etoiles():
    s = bon_compte()
    s["plan"]["equipes"][0]["cartes"][0]["etoiles"] = 5.0   # 5 + 4 × 3 = 17
    assert any("étoiles" in a for a in controles.verifier(s))


def test_joueur_forfait():
    s = bon_compte()
    s["plan"]["equipes"][0]["cartes"][2]["statut"] = "OUT"
    assert any("forfait" in a for a in controles.verifier(s))


def test_cinq_joueurs_differents():
    s = bon_compte()
    s["plan"]["equipes"][0]["cartes"][1] = copy.deepcopy(s["plan"]["equipes"][0]["cartes"][0])
    assert any("5 joueurs" in a for a in controles.verifier(s))


def test_carte_deux_fois_sans_doublon():
    s = bon_compte()
    s["plan"]["equipes"][1]["cartes"][0] = carte("a")       # même carte « a » dans les deux équipes ce soir
    assert any("utilisée 2 fois" in a for a in controles.verifier(s))
    s["galerie"][0]["nombre"] = 2                            # avec un doublon : permis
    assert not any("utilisée" in a for a in controles.verifier(s))


def test_carte_d_une_equipe_en_jeu_reutilisee():
    s = bon_compte()
    s["equipes"] = [{"etat": "en_cours", "palier": 4, "fin": "2026-11-14T03:00:00Z",
                     "cartes": [{"joueur": "a", "edition": "standard_base", "joue": True}]}]
    assert any("utilisée" in a for a in controles.verifier(s))     # « a » bloquée jusqu'au résultat de son équipe


def test_equipe_d_un_palier_franchi():
    s = bon_compte()
    s["equipes"] = [{"etat": "en_cours", "palier": 3, "fin": "2026-11-14T03:00:00Z", "cartes": []}]
    assert any("palier déjà franchi" in a for a in controles.verifier(s))


def test_equipe_a_refaire_ne_bloque_pas_ses_cartes():
    s = bon_compte()
    s["equipes"] = [{"id": "x", "etat": "en_attente", "palier": 4, "fin": "2026-11-14T03:00:00Z",
                     "cartes": [{"joueur": "a", "edition": "standard_base"}]}]
    assert any("utilisée" in a for a in controles.verifier(s))
    s["plan"]["refaire"] = ["x"]                     # l'équipe en attente sera refaite : sa carte « a » se libère
    assert not any("utilisée" in a for a in controles.verifier(s))
