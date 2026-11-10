"""Étape 5 — stratégie du compte : jouer, attendre ou brûler les vies (section 3.3).

Le calcul remonte le temps depuis la fin de l'édition. Pour chaque soir restant et chaque
état (palier, vies), il retient le nombre de lineups à engager qui maximise le gain espéré
d'ici la fin, en comptant ce que rapporte une redescente au palier 1.

Fonctions pures, sans réseau. Le script en ligne de commande est conseil.py.

Conventions des tableaux :
  - une « offre » est ce qu'un soir propose à un compte : q[palier - 1][rang - 1], la probabilité
    de la lineup de ce rang à ce palier (0 si la lineup n'existe pas), forme (6, 4) ;
  - une valeur V est indexée [palier - 1][vies], forme (6, 5), la colonne 0 n'est pas utilisée.
"""

from __future__ import annotations

import numpy as np

import modele

PALIERS = 6
VIES = 4
RECOMPENSES = {           # par palier : euros, gemmes, essences (section 2)
    1: (0, 0, 2000),
    2: (0, 0, 5000),
    3: (0, 10, 0),
    4: (0, 30, 0),
    5: (100, 0, 0),
    6: (1000, 0, 0),
}
DECOTE_PAR_JOUR = 0.10


def recompenses(valeur_gemme: float, valeur_essence: float = 0.0) -> np.ndarray:
    """Récompense de chaque palier convertie en euros."""
    return np.array([e + g * valeur_gemme + s * valeur_essence for e, g, s in RECOMPENSES.values()], float)


def offre(par_palier: dict[int, list[dict]]) -> np.ndarray:
    """Tableau (6, 4) des q à partir des lineups de modele.meilleures_lineups, palier par palier."""
    q = np.zeros((PALIERS, VIES))
    for palier, lineups in par_palier.items():
        for rang, lineup in enumerate(lineups[:VIES]):
            q[palier - 1, rang] = lineup["q"]
    return q


def decoter(offres_connues: np.ndarray, decote: float = DECOTE_PAR_JOUR) -> np.ndarray:
    """Les soirs à venir sont moins sûrs que ce soir : blessures pas encore connues."""
    facteurs = np.clip(1.0 - decote * np.arange(len(offres_connues)), 0.0, 1.0)
    return offres_connues * facteurs[:, None, None]


def _echec(v_suivant: np.ndarray) -> np.ndarray:
    """Valeur après n lineups perdues : [palier, vies, n]. Zéro vie ramène au palier 1 avec 4 vies."""
    b = np.full((PALIERS, VIES + 1, VIES + 1), -np.inf)
    for v in range(1, VIES + 1):
        for n in range(0, v + 1):
            b[:, v, n] = v_suivant[:, v - n] if v - n >= 1 else v_suivant[0, VIES]
    return b


def _succes(v_suivant: np.ndarray, r: np.ndarray) -> np.ndarray:
    """Valeur après un palier franchi : récompense, puis palier suivant avec 4 vies (ou retour au palier 1)."""
    suivant = np.append(v_suivant[1:, VIES], v_suivant[0, VIES])
    return r + suivant


def valeurs_des_actions(q: np.ndarray, v_suivant: np.ndarray, r: np.ndarray) -> np.ndarray:
    """Valeur de chaque nombre de lineups engagées : [..., palier, vies, n], pour des offres de forme (..., 6, 4)."""
    rate = np.concatenate([np.ones(q.shape[:-1] + (1,)), np.cumprod(1.0 - q, axis=-1)], axis=-1)   # (..., 6, 5)
    succes = _succes(v_suivant, r)[:, None, None]                                                   # (6, 1, 1)
    echec = _echec(v_suivant)                                                                       # (6, 5, 5)
    rate = rate[..., :, None, :]                                                                    # (..., 6, 1, 5)
    with np.errstate(invalid="ignore"):
        return np.where(np.isfinite(echec), (1.0 - rate) * succes + rate * np.where(np.isfinite(echec), echec, 0.0), -np.inf)


def calculer(offres_connues: np.ndarray, offres_tirage: np.ndarray, nb_soirs: int, r: np.ndarray) -> np.ndarray:
    """Valeur V[t][palier - 1][vies] au début du soir t (t = 0 : ce soir ; t = nb_soirs : édition finie, 0).

    `offres_connues` : forme (h, 6, 4), les h prochains soirs, déjà décotés ;
    `offres_tirage`  : forme (s, 6, 4), ce que les soirs offrent d'habitude à ce compte, pour les soirs au-delà.
    """
    v = np.zeros((nb_soirs + 1, PALIERS, VIES + 1))
    for t in range(nb_soirs - 1, -1, -1):
        if t < len(offres_connues):
            v[t] = valeurs_des_actions(offres_connues[t], v[t + 1], r).max(axis=-1)
        else:
            v[t] = valeurs_des_actions(offres_tirage, v[t + 1], r).max(axis=-1).mean(axis=0)
        v[t][:, 0] = 0.0
    return v


def decision(q: np.ndarray, v_suivant: np.ndarray, r: np.ndarray, palier: int, vies: int) -> dict:
    """Décision d'un soir pour un état : nombre de lineups, seuil de réserve, libellé."""
    valeurs = valeurs_des_actions(q, v_suivant, r)[palier - 1, vies, :vies + 1]
    n = int(np.argmax(valeurs >= valeurs.max() - 1e-9))          # à égalité, le moins de lineups
    echec = v_suivant[palier - 1, vies - 1] if vies > 1 else v_suivant[0, VIES]
    succes = _succes(v_suivant, r)[palier - 1]
    valeur_vie = v_suivant[palier - 1, vies] - echec
    seuil = float(np.clip(valeur_vie / (succes - echec), 0.0, 1.0)) if succes > echec else 1.0
    passe = float(1.0 - np.prod(1.0 - q[palier - 1, :n]))
    if n == 0:
        libelle = "Attendre"
    elif passe < 0.5 and (valeur_vie <= 1e-9 or (n >= 2 and q[palier - 1, n - 1] < seuil)):
        # perdre une vie ne coûte rien, ou la dernière lineup engagée est sous le seuil de réserve :
        # sa chance de passer ne justifie pas de la jouer, le but est de redescendre
        libelle = "Brûler les vies"
    else:
        libelle = "Jouer"
    return {"n": n, "libelle": libelle, "seuil": seuil, "q1": float(q[palier - 1, 0]), "passe": passe,
            "valeur": float(valeurs.max()), "valeur_vie": float(valeur_vie)}


def simuler(offres_connues: np.ndarray, offres_tirage: np.ndarray, nb_soirs: int, r: np.ndarray,
            v: np.ndarray, palier: int, vies: int, editions: int = 10_000, graine: int = 0) -> dict:
    """Joue `editions` fins d'édition avec la stratégie calculée, pour contrôler V et décrire ce qu'elle produit."""
    rng = np.random.default_rng(graine)
    k = np.full(editions, palier - 1)
    w = np.full(editions, vies)
    franchis = np.zeros((editions, PALIERS), int)
    tous = np.arange(editions)
    for t in range(nb_soirs):
        if t < len(offres_connues):
            q = np.broadcast_to(offres_connues[t], (editions, PALIERS, VIES))
        else:
            q = offres_tirage[rng.integers(0, len(offres_tirage), editions)]
        valeurs = valeurs_des_actions(q, v[t + 1], r)[tous, k, w]                 # (editions, 5)
        n = np.argmax(valeurs >= valeurs.max(axis=1, keepdims=True) - 1e-9, axis=1)
        rate = np.concatenate([np.ones((editions, 1)), np.cumprod(1.0 - q[tous, k], axis=1)], axis=1)[tous, n]
        gagne = rng.random(editions) >= rate
        franchis[tous[gagne], k[gagne]] += 1
        perdu = ~gagne & (w - n < 1)
        w = np.where(gagne, VIES, np.where(perdu, VIES, w - n))
        k = np.where(gagne, (k + 1) % PALIERS, np.where(perdu, 0, k))
    euros = sum(franchis[:, p - 1] * RECOMPENSES[p][0] for p in RECOMPENSES)
    gemmes = sum(franchis[:, p - 1] * RECOMPENSES[p][1] for p in RECOMPENSES)
    essences = sum(franchis[:, p - 1] * RECOMPENSES[p][2] for p in RECOMPENSES)
    gain = franchis @ r
    return {
        "gain": float(gain.mean()), "erreur_type": float(gain.std() / np.sqrt(editions)),
        "euros": float(euros.mean()), "gemmes": float(gemmes.mean()), "essences": float(essences.mean()),
        "tours": float(franchis[:, 3].mean()),                      # paliers 1 à 4 enchaînés jusqu'au bout
        "palier5": float((franchis[:, 4] > 0).mean()), "palier6": float((franchis[:, 5] > 0).mean()),
        "franchis": franchis.mean(axis=0).tolist(),
    }


def offres_passees(cartes: list[dict], joueurs: dict, historique_lignes: list[dict],
                   scores15: dict) -> dict[str, np.ndarray]:
    """Ce que chaque soir déjà joué aurait offert à cette galerie : soir -> tableau (6, 4).

    La banque d'écarts exclut le soir rejoué. Les blessures de l'époque sont inconnues et ignorées :
    la projection d'avant-match fait foi.
    """
    from collections import defaultdict
    from faisabilite import CIBLES
    par_match, dates = defaultdict(dict), {}
    for l in historique_lignes:
        par_match[l["match"]][l["joueur"]] = l["projection"]
        dates[l["match"]] = l["date"]
    matchs = [{"id": m, "date": dates[m], "domicile": "", "exterieur": "", "projections": p}
              for m, p in par_match.items()]
    sans_blessure = {s: {**j, "blessures": []} for s, j in joueurs.items()}
    resultat = {}
    for soir in sorted({modele.soir_de(d) for d in dates.values()}):
        residus = modele.banque_residus([l for l in historique_lignes if modele.soir_de(l["date"]) != soir], scores15)
        cands, _ = modele.candidats_du_soir(cartes, sans_blessure, matchs, soir)
        resultat[soir] = offre({p: modele.meilleures_lineups(cands, cible, residus) for p, cible in CIBLES.items()})
    return resultat
