"""Recalcul d'un seul compte : les autres ne sont recopiés que s'ils sont encore à jour (bug du 06/12/2026)."""

import passage


def test_compte_perime():
    matchs = [{"date": "2026-12-06T22:00:00Z"}, {"date": "2026-12-07T01:00:00Z"}]
    lignes = [{"date": "2026-12-06T03:00:00Z"}]
    # même soir NBA, aucun match commencé depuis : recopié
    assert not passage.perime({"calcule_le": "2026-12-06T14:00:00Z"}, "2026-12-06T15:00:00Z", matchs, lignes)
    # calculé la nuit d'avant (02:38 UTC, soir du 5/12) : recalculé
    assert passage.perime({"calcule_le": "2026-12-06T02:38:15Z"}, "2026-12-06T14:15:01Z", matchs, lignes)
    # même soir, mais un match a commencé depuis (22:00 UTC) : recalculé
    assert passage.perime({"calcule_le": "2026-12-06T20:00:00Z"}, "2026-12-06T22:30:00Z", matchs, lignes)
    # heure inconnue (passage d'avant ce champ) : recalculé
    assert passage.perime({}, "2026-12-06T15:00:00Z", matchs, lignes)
