"""Fiche conseil en Markdown, lisible dans l'appli GitHub sur téléphone (dépôt privé, rien de publié).

Écrite à chaque passage à partir de site/donnees.json : CONSEIL.md, à la racine du dépôt.
Une section par compte, sur l'état lu dans Sorare. Tableaux étroits, pour un écran de téléphone.

Usage : python fiche.py [site/donnees.json] [CONSEIL.md]
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone

RACINE = os.path.dirname(os.path.abspath(__file__))
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
        "novembre", "décembre"]

try:
    from zoneinfo import ZoneInfo
    PARIS = ZoneInfo("Europe/Paris")
except Exception:                               # sans base de fuseaux : l'édition est entièrement à UTC+1
    PARIS = timezone(timedelta(hours=1))


def paris(iso: str) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(PARIS)


def quand(iso: str) -> str:
    """« mer. 01:30 » : jour et heure de Paris d'un match."""
    d = paris(iso)
    return "%s. %s" % (JOURS[d.weekday()][:3], d.strftime("%H:%M"))


def nom_du_soir(soir: str) -> str:
    from datetime import date
    j = date.fromisoformat(soir)
    return "%s %d" % (JOURS[j.weekday()], j.day)


def pct(q: float) -> str:
    if q < 0.001:
        return "< 0,1 %"
    v = 100 * q
    return ("%d %%" % round(v)) if v >= 10 else ("%.1f %%" % v).replace(".", ",")


def nombre(x: float, decimales: int = 0) -> str:
    return ("{:,.%df}" % decimales).format(x).replace(",", " ").replace(".", ",")


def titre_decision(e: dict) -> str:
    if e["type"] == "mixte":
        return "Équipe sur %d soirs · résultat %s" % (e["duree"], nom_du_soir(e["fin"]))
    if e["n"] == 0:
        return "Attendre"
    libelle = {"Jouer": "Jouer cette nuit", "Brûler les vies": "Brûler les vies"}[e["libelle"]]
    return "%s · %d lineup%s" % (libelle, e["n"], "s" if e["n"] > 1 else "")


def tableau_lineup(l: dict) -> list[str]:
    lignes = ["| Joueur | Match | ★ | Pts |", "| --- | --- | --- | --- |"]
    for c in l["cartes"]:
        nom = c["nom"] + (" (%s +%d %%)" % (c["edition"], c["bonus"]) if c["bonus"] else "")
        lignes.append("| %s | %s %s | %s | %s |" % (nom, quand(c["date"]), c["adversaire"],
                                                 nombre(c["etoiles"], 1 if c["etoiles"] % 1 else 0), nombre(c["points"], 1)))
    lignes.append("| **Total** | | **%s** | **%s** |" % (nombre(l["etoiles"], 1 if l["etoiles"] % 1 else 0), nombre(l["total"], 1)))
    return lignes


def bloc_squad(c: dict) -> list[str]:
    """Mode Squad, indépendant du Hot Streak : la meilleure équipe de la journée, au total attendu."""
    sq = c.get("squad")
    if not sq:
        return []
    return (["### Squad · journée de %s : %s points attendus" % (nom_du_soir(sq["journee"]), nombre(sq["total"], 0)), ""]
            + tableau_lineup({"cartes": sq["cartes"], "etoiles": sq["etoiles"], "total": sq["total"]}) + [""])


def section_compte(c: dict, d: dict) -> list[str]:
    out = ["## %s" % c["alias"], ""]
    if not c["etat_lu"]:
        out += ["État du tableau non lu dans Sorare.", ""]
        return out
    palier, libres = c["etat_lu"]["palier"], c["etat_lu"]["vies"]
    engagees = c["etat_lu"].get("engagees", 0)
    vies = max(1, libres)
    cible = d["cibles"][str(palier)]
    e = c["etats"]["%d-%d" % (palier, vies)]
    out += ["Palier **%d** (cible %d) · **%d** vie%s libre%s%s · %d cartes" % (
        palier, cible, libres, "s" if libres > 1 else "", "s" if libres > 1 else "",
        " · **%d** équipe%s déjà en jeu" % (engagees, "s" if engagees > 1 else "") if engagees else "", c["nb_cartes"]), ""]
    if engagees:
        out += ["> Le conseil porte sur les vies libres. Si une équipe en jeu passe le palier, celle-ci sera annulée "
                "sans coût. L'outil ne voit pas les joueurs déjà engagés : choisis des remplaçants s'ils sont dans la liste.", ""]
    if libres == 0:
        out += ["### Rien à engager : toutes les vies sont en jeu", ""]
        return out + bloc_squad(c)
    out += ["### %s" % titre_decision(e), ""]
    if e["n"]:
        out += ["**%s** de passer%s · seuil de réserve %s" % (
            pct(e["passe"]), ", absences comprises" if e["type"] == "mixte" else "", pct(e["seuil"])), ""]
    out += [e["raison"][0].upper() + e["raison"][1:] + ".", ""]

    if e["type"] == "mixte":
        lineups = c["mixtes"][str(e["fenetre"])][str(palier)][:1]
    else:
        lineups = c["lineups"][str(palier)][:max(e["n"], 1)]
    for rang, l in enumerate(lineups, 1):
        titre = "Lineup %d · %s" % (rang, pct(l["q"])) if e["type"] == "nuit" else "Équipe · %s" % pct(l["q"])
        if e["n"] == 0:
            titre = "Meilleure lineup du soir, non conseillée · %s" % pct(l["q"])
        out += ["**%s**" % titre, ""] + tableau_lineup(l) + [""]

    # Plans B : si un joueur douteux est confirmé avant son match
    plans = c.get("plans_b", [])
    if plans:
        out += ["**Si un douteux est confirmé** (vérifie l'annonce dans Sorare avant d'engager) :", ""]
        for pl in plans:
            out.append("- **%s** (%s) : remplace %s par %s → **%s** au lieu de %s" % (
                pl["joueur"], pl["statut"], ", ".join(pl["sortants"]), ", ".join(pl["entrants"]),
                pct(pl["q"]), pct(pl["q_sans"])))
        out.append("")
    elif c["douteux"] and e["n"]:
        out += ["Aucun joueur douteux ne changerait cette équipe de façon notable.", ""]

    out += bloc_squad(c)

    # Les autres nombres de vies au même palier : utile si l'état lu est en retard sur le jeu
    out += ["<details><summary>Si tu as un autre nombre de vies au palier %d</summary>" % palier, "",
            "| Vies | Conseil | Chance |", "| --- | --- | --- |"]
    for v in range(1, 5):
        x = c["etats"]["%d-%d" % (palier, v)]
        out.append("| %d | %s | %s |" % (v, titre_decision(x), pct(x["passe"]) if x["n"] else "—"))
    out += ["", "</details>", ""]

    out += ["**D'ici la fin du set** : %s gemmes, %s essences, %s € espérés · palier 5 au moins une fois : %s" % (
        nombre(e["gemmes"]), nombre(e["essences"]), nombre(e["euros"], 2), pct(e["palier5"])), ""]
    if c["douteux"]:
        out += ["Douteux écartés ce soir : " + ", ".join("%s (%s)" % (x["nom"], x["statut"]) for x in c["douteux"][:6]) + ".", ""]
    return out


def etat_des_troupes(d: dict) -> list[str]:
    """Un tableau des comptes : ce que chacun peut espérer d'ici la fin du set, depuis son état actuel."""
    lignes, euros = [], {}
    for c in d["comptes"]:
        if not c["etat_lu"]:
            continue
        e = c["etats"]["%d-%d" % (c["etat_lu"]["palier"], max(1, c["etat_lu"]["vies"]))]
        euros[c["alias"]] = e["euros"]
        engagees = c["etat_lu"].get("engagees", 0)
        lignes.append("| %s | P%d · %d libre%s%s | %s | %s € | %s |" % (
            c["alias"], c["etat_lu"]["palier"], c["etat_lu"]["vies"], "s" if c["etat_lu"]["vies"] > 1 else "",
            " + %d en jeu" % engagees if engagees else "",
            nombre(e["gemmes"]), nombre(e["euros"], 1), pct(e["palier5"])))
    if not lignes:
        return []
    out = ["## État des troupes", "", "D'ici la fin du set, depuis l'état actuel de chaque compte :", "",
           "| Compte | État | Gemmes | Euros | Palier 5 |", "| --- | --- | --- | --- | --- |"] + lignes + [""]
    total = sum(euros.values())
    if total > 0:
        meilleur = max(euros, key=euros.get)
        out += ["%s porte %d %% de l'espérance en euros des comptes." % (meilleur, round(100 * euros[meilleur] / total)), ""]
    return out


def ecrire(d: dict) -> str:
    calcul = paris(d["calcule_le"])
    out = ["# Conseil Set NBA", "",
           "Calculé le **%s %d %s à %s** (heure de Paris) · %d soirs de match restants" % (
               JOURS[calcul.weekday()], calcul.day, MOIS[calcul.month - 1], calcul.strftime("%H:%M"), d["soirs_restants"]),
           "", "> Si cette heure date de plus de 12 heures, le dernier passage a échoué : onglet Actions.", ""]
    out += etat_des_troupes(d)
    for c in d["comptes"]:
        out += section_compte(c, d)
    out += ["---", "",
            "L'outil ne voit pas les cartes déjà engagées : vérifie qu'elles sont libres. "
            "Risque d'absence : %s par jour et par joueur, %s. Gemme comptée %s €." % (
                pct(d["absence_par_jour"]), d["absence_origine"], nombre(d["valeur_gemme"], 2)), ""]
    return "\n".join(out)


def main() -> int:
    source = sys.argv[1] if len(sys.argv) > 1 else os.path.join(RACINE, "site", "donnees.json")
    cible = sys.argv[2] if len(sys.argv) > 2 else os.path.join(RACINE, "CONSEIL.md")
    with open(source, encoding="utf-8") as f:
        d = json.load(f)
    with open(cible, "w", encoding="utf-8") as f:
        f.write(ecrire(d))
    print("Fiche : %s écrite." % os.path.relpath(cible, RACINE))
    return 0


if __name__ == "__main__":
    sys.exit(main())
