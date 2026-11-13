"""Veille de dernière minute : 30 min avant le premier match de chaque équipe qui peut encore changer."""

import json

import veille


def carte(nom, date):
    return {"nom": nom, "date": date}


def test_heures_de_veille():
    compte = {"alias": "Martin",
              "equipes": [
                  {"etat": "en_attente", "cartes": [carte("A B", "2026-11-14T01:00:00Z"), carte("C D", "2026-11-14T00:30:00Z")]},
                  {"etat": "en_cours", "cartes": [carte("E F", "2026-11-14T03:00:00Z")]},           # figée : pas de veille
              ],
              "plan": {"equipes": [
                  {"ce_soir": True, "cartes": [carte("G H", "2026-11-14T00:35:00Z")]},              # regroupée avec 00:30
                  {"ce_soir": True, "cartes": [carte("I J", "2026-11-14T03:00:00Z")]},
                  {"ce_soir": False, "cartes": [carte("K L", "2026-11-15T01:00:00Z")]},             # plus tard : pas encore
              ]}}
    h = veille.heures(compte, "2026-11-13T18:00:00Z")
    assert [x["a"] for x in h] == ["2026-11-14T00:00:00Z", "2026-11-14T02:30:00Z"]
    assert h[0]["equipes"] == ["B, D", "H"]
    # passée l'heure de veille : rien
    assert [x["a"] for x in veille.heures(compte, "2026-11-14T00:10:00Z")] == ["2026-11-14T02:30:00Z"]


def test_ecrire(tmp_path):
    chemin = tmp_path / "v.json"
    veille.ecrire([{"alias": "Marie", "equipes": [], "plan": None}], "2026-11-13T18:00:00Z", str(chemin))
    assert json.loads(chemin.read_text(encoding="utf-8"))["veilles"] == {"Marie": []}
