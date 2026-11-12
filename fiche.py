"""Fiche conseil en Markdown, lisible dans l'appli GitHub ou Safari sur téléphone (dépôt privé, rien de publié).

Écrite à chaque passage à partir de site/donnees.json : CONSEIL.md, à la racine du dépôt.
En tête, un tableau « ce soir en un coup d'œil » ; puis une section par compte : Hot Streak, Squad, défi +7.
Tableaux étroits pour un écran de téléphone, détails repliés.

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
PASTILLES = {"mixte": "🔵", "Jouer": "🟢", "Attendre": "🟡", "Brûler les vies": "🔴", "rien": "⚪"}

try:
    from zoneinfo import ZoneInfo
    PARIS = ZoneInfo("Europe/Paris")
except Exception:                               # sans base de fuseaux : l'édition est entièrement à UTC+1
    PARIS = timezone(timedelta(hours=1))


# --------------------------------------------------------------------------
# Formats
# --------------------------------------------------------------------------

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


def etoiles(x: float) -> str:
    return nombre(x, 1 if x % 1 else 0)


# --------------------------------------------------------------------------
# Décision Hot Streak
# --------------------------------------------------------------------------

def etat_courant(c: dict) -> dict | None:
    if not c.get("etat_lu"):
        return None
    return c["etats"]["%d-%d" % (c["etat_lu"]["palier"], max(1, c["etat_lu"]["vies"]))]


def titre_decision(e: dict) -> str:
    if e["type"] == "mixte":
        return "Équipe sur %d soirs · résultat %s" % (e["duree"], nom_du_soir(e["fin"]))
    if e["n"] == 0:
        return "Attendre"
    libelle = {"Jouer": "Jouer cette nuit", "Brûler les vies": "Brûler les vies"}[e["libelle"]]
    return "%s · %d lineup%s" % (libelle, e["n"], "s" if e["n"] > 1 else "")


def pastille(e: dict | None, libres: int = 1) -> str:
    if e is None or libres == 0:
        return PASTILLES["rien"]
    return PASTILLES["mixte"] if e["type"] == "mixte" else PASTILLES[e["libelle"]]


def resume_plan(p: dict) -> str:
    ce_soir = [e for e in p["equipes"] if e["ce_soir"]]
    if not ce_soir:
        return "🟡 attendre"
    longues = any(e["fin"] != e["debut"] for e in ce_soir)
    return "%s %d équipe%s · %s" % ("🔵" if longues else "🟢", len(ce_soir), "s" if len(ce_soir) > 1 else "", pct(p["chance"]))


def bloc_plan(p: dict) -> list[str]:
    """Le plan des vies sur les prochains soirs : ce qu'on engage ce soir, ce qui suivra si rien ne passe."""
    ce_soir = [e for e in p["equipes"] if e["ce_soir"]]
    plus_tard = [e for e in p["equipes"] if not e["ce_soir"]]
    gardees = p["vies_gardees"]
    if not ce_soir:
        out = ["**🟡 Le plan : rien ce soir**", ""]
    else:
        out = ["**%s Le plan : %d équipe%s ce soir%s**" % (
            "🔵" if any(e["fin"] != e["debut"] for e in ce_soir) else "🟢", len(ce_soir), "s" if len(ce_soir) > 1 else "",
            " · %d vie%s gardée%s" % (gardees, "s" if gardees > 1 else "", "s" if gardees > 1 else "") if gardees else ""), ""]
    out += ["**%s** de passer le palier avec ce plan · plafond %s en jouant tout (%d équipe%s)" % (
        pct(p["chance"]), pct(p["plafond"]), p["plafond_equipes"], "s" if p["plafond_equipes"] > 1 else ""), ""]
    if p.get("nb_en_jeu"):
        out += ["⏳ Équipes déjà en jeu comprises dans le plan : %s à elles seules." % pct(p["chance_en_jeu"]), ""]
    for rang, e in enumerate(ce_soir, 1):
        fin = "résultat cette nuit" if e["fin"] == e["debut"] else "résultat %s" % nom_du_soir(e["fin"])
        out += ["Équipe %d · %s · %s" % (rang, pct(e["q"]), fin), ""]
        out += tableau_joueurs(e["cartes"], e["total"], e["etoiles"]) + [""]
    if plus_tard:
        out += ["Ensuite, si rien n'est passé : " + " ; ".join(
            "%s → %s (%s)" % (nom_du_soir(e["debut"]), ", ".join(x["nom"].split(" ")[-1] for x in e["cartes"]), pct(e["q"]))
            for e in plus_tard) + ".", ""]
    return out


def resume_decision(c: dict) -> str:
    """Une cellule du tableau d'en tête : pastille, action, chance."""
    e = etat_courant(c)
    if e is None:
        return "état non lu"
    if c["etat_lu"]["vies"] == 0:
        return "⚪ tout est en jeu"
    if c.get("plan"):
        return resume_plan(c["plan"])
    if e["type"] == "mixte":
        return "🔵 %d soirs · %s" % (e["duree"], pct(e["passe"]))
    if e["n"] == 0:
        return "🟡 attendre"
    mot = "brûler" if e["libelle"] == "Brûler les vies" else "jouer"
    return "%s %s%s · %s" % (pastille(e), mot, " ×%d" % e["n"] if e["n"] > 1 else "", pct(e["passe"]))


def tableau_joueurs(cartes: list[dict], total: float | None = None, nb_etoiles: float | None = None) -> list[str]:
    lignes = ["| Joueur | Quand | ★ | Pts |", "| :-- | :-- | --: | --: |"]
    for c in cartes:
        nom = c["nom"] + (" ✨" if c.get("bonus") else "")
        lignes.append("| %s | %s | %s | %s |" % (nom, quand(c["date"]), etoiles(c["etoiles"]), nombre(c["points"], 1)))
    if total is not None:
        lignes.append("| | | **%s** | **%s** |" % (etoiles(nb_etoiles), nombre(total, 1)))
    return lignes


# --------------------------------------------------------------------------
# Sections
# --------------------------------------------------------------------------

def en_tete(d: dict) -> list[str]:
    calcul = paris(d["calcule_le"])
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(d["calcule_le"].replace("Z", "+00:00"))).total_seconds() / 3600
    out = ["# 🏀 Sorare Set NBA", "",
           "Mis à jour **%s %d %s à %s** · %d soirs de match avant la fin du set" % (
               JOURS[calcul.weekday()], calcul.day, MOIS[calcul.month - 1], calcul.strftime("%H:%M"), d["soirs_restants"]), ""]
    if age > 12:
        out += ["> ⚠️ **Calcul vieux de plus de 12 heures** : un passage a raté. Onglet Actions → Passage → Run workflow.", ""]
    return out


def coup_d_oeil(d: dict) -> list[str]:
    comptes = d["comptes"]
    out = ["## Ce soir en un coup d'œil", "",
           "| | " + " | ".join(c["alias"] for c in comptes) + " |",
           "| :-- |" + " :-- |" * len(comptes)]
    out.append("| 🔥 Hot Streak | " + " | ".join(resume_decision(c) for c in comptes) + " |")
    out.append("| 👥 Squad | " + " | ".join(
        "%s pts" % nombre(c["squad"]["total"]) if c.get("squad") else "—" for c in comptes) + " |")
    out.append("| 🎯 Défi +7 | " + " | ".join(
        "%s · %s" % (c["defi"][0]["nom"].split(" ")[-1], pct(c["defi"][0]["proba"])) if c.get("defi") else "—"
        for c in comptes) + " |")
    out += ["", "🟢 jouer cette nuit · 🔵 équipe sur plusieurs soirs · 🟡 attendre · 🔴 brûler les vies · ✨ édition à bonus", ""]
    return out


def etat_des_troupes(d: dict) -> list[str]:
    """Ce que chaque compte peut espérer d'ici la fin du set, depuis son état actuel."""
    lignes, euros = [], {}
    for c in d["comptes"]:
        e = etat_courant(c)
        if e is None:
            continue
        euros[c["alias"]] = e["euros"]
        engagees = c["etat_lu"].get("engagees", 0)
        lignes.append("| %s | P%d · %d libre%s%s | %s | %s € | %s |" % (
            c["alias"], c["etat_lu"]["palier"], c["etat_lu"]["vies"], "s" if c["etat_lu"]["vies"] > 1 else "",
            " + %d en jeu" % engagees if engagees else "",
            nombre(e["gemmes"]), nombre(e["euros"], 1), pct(e["palier5"])))
    if not lignes:
        return []
    out = ["## 📈 État des troupes d'ici la fin du set", "",
           "| Compte | Tableau | 💎 | Euros | Palier 5 |", "| :-- | :-- | --: | --: | --: |"] + lignes + [""]
    total = sum(euros.values())
    if total > 0:
        meilleur = max(euros, key=euros.get)
        out += ["%s porte %d %% de l'espérance en euros des comptes." % (meilleur, round(100 * euros[meilleur] / total)), ""]
    return out


def bloc_hot_streak(c: dict, d: dict) -> list[str]:
    palier, libres = c["etat_lu"]["palier"], c["etat_lu"]["vies"]
    engagees = c["etat_lu"].get("engagees", 0)
    cible = d["cibles"][str(palier)]
    e = etat_courant(c)
    out = ["### 🔥 Hot Streak · palier %d (%d pts)" % (palier, cible), "",
           "❤️ %d vie%s libre%s%s" % (libres, "s" if libres > 1 else "", "s" if libres > 1 else "",
                                      " · ⏳ %d équipe%s déjà en jeu" % (engagees, "s" if engagees > 1 else "") if engagees else ""), ""]
    eng = c.get("engages") or {}
    if eng.get("reconnus"):
        out += ["🔒 Écartés car déjà engagés : %s" % ", ".join(eng["reconnus"]), ""]
    if eng.get("inconnus"):
        out += ["> ⚠️ Non reconnus dans engages.yaml : %s. Vérifie l'orthographe." % ", ".join(eng["inconnus"]), ""]
    arb0 = c.get("arbitrage")
    if libres == 0 and not (arb0 and arb0.get("conseil")):
        return out + ["**⚪ Rien à engager : toutes les vies sont en jeu**", ""]
    if libres == 0:
        out += ["**⚪ Aucune vie libre, mais tes équipes en jeu peuvent être améliorées :**", ""]
        out += ["**⚖️ Arbitrage des équipes en jeu** : %s → **%s** de passer le palier" % (pct(arb0["actuel"]), pct(arb0["conseil"]["chance"])), ""]
        out += ["- Annuler l'équipe en cours %s" % arb0["noms"].get(i, "") for i in arb0["conseil"]["annuler"]]
        att = [arb0["noms"].get(i, "") for i in arb0.get("en_attente", [])]
        for n, l in enumerate(arb0["conseil"]["nouvelles"]):
            out.append("- %s : %s (%s)" % ("Modifier l'équipe en attente " + att[n] if n < len(att) else "Nouvelle équipe",
                                          ", ".join(x["nom"] for x in l["cartes"]), pct(l["q"])))
        return out + [""]

    if c.get("plan"):
        out += bloc_plan(c["plan"])
    else:
        out += ["**%s %s**" % (pastille(e), titre_decision(e)), ""]
        if e["n"]:
            out += ["**%s** de passer%s · seuil de réserve %s" % (
                pct(e["passe"]), " (absences comprises)" if e["type"] == "mixte" else "", pct(e["seuil"])), ""]

        if e["type"] == "mixte":
            lineups = c["mixtes"][str(e["fenetre"])][str(palier)][:1]
        else:
            lineups = c["lineups"][str(palier)][:max(e["n"], 1)]
        for rang, l in enumerate(lineups, 1):
            if len(lineups) > 1:
                out += ["Lineup %d · %s" % (rang, pct(l["q"])), ""]
            elif e["n"] == 0:
                out += ["Meilleure lineup du soir, non conseillée · %s" % pct(l["q"]), ""]
            out += tableau_joueurs(l["cartes"], l["total"], l["etoiles"]) + [""]
        out += ["> %s." % (e["raison"][0].upper() + e["raison"][1:]), ""]
    if engagees and not eng.get("reconnus"):
        out += ["> ⚠️ %d équipe%s en jeu, mais aucun joueur signalé dans engages.yaml : remplace ceux qui sont déjà pris." % (
            engagees, "s" if engagees > 1 else ""), ""]

    arb = c.get("arbitrage")
    if arb and arb.get("conseil"):
        out += ["**⚖️ Arbitrage des équipes en jeu** : %s → **%s** de passer le palier" % (pct(arb["actuel"]), pct(arb["conseil"]["chance"])), ""]
        out += ["- Annuler l'équipe en cours %s" % arb["noms"].get(i, "") for i in arb["conseil"]["annuler"]]
        attente = [arb["noms"].get(i, "") for i in arb.get("en_attente", [])]
        for n, l in enumerate(arb["conseil"]["nouvelles"]):
            out.append("- %s : %s (%s)" % ("Modifier l'équipe en attente " + attente[n] if n < len(attente) else "Nouvelle équipe avec la vie libre",
                                          ", ".join(x["nom"] for x in l["cartes"]), pct(l["q"])))
        out.append("")
    elif arb:
        out += ["⚖️ Équipes en jeu : à garder telles quelles (%s de passer le palier)." % pct(arb["actuel"]), ""]

    plans = c.get("plans_b", [])
    if plans:
        out += ["<details><summary>🔁 Plans B si un douteux est confirmé</summary>", ""]
        out += ["- **%s** (%s) : remplace %s par %s → **%s** au lieu de %s" % (
            pl["joueur"], pl["statut"], ", ".join(pl["sortants"]), ", ".join(pl["entrants"]), pct(pl["q"]), pct(pl["q_sans"]))
            for pl in plans]
        out += ["", "</details>", ""]

    out += ["<details><summary>❤️ Avec un autre nombre de vies</summary>", "",
            "| Vies | Conseil | Chance |", "| :-- | :-- | --: |"]
    for v in range(1, 5):
        x = c["etats"]["%d-%d" % (palier, v)]
        out.append("| %d | %s %s | %s |" % (v, pastille(x), titre_decision(x), pct(x["passe"]) if x["n"] else "—"))
    out += ["", "</details>", ""]
    return out


def bloc_squad(c: dict) -> list[str]:
    """Mode Squad, indépendant du Hot Streak : la meilleure équipe de la journée, au total attendu."""
    sq = c.get("squad")
    if not sq:
        return []
    return (["### 👥 Squad · %s · %s pts attendus" % (nom_du_soir(sq["journee"]), nombre(sq["total"])), ""]
            + tableau_joueurs(sq["cartes"], sq["total"], sq["etoiles"]) + [""])


def bloc_defi(c: dict) -> list[str]:
    """Défi +7 : le joueur le plus susceptible de faire son L10 + 7 points, et au moins 20."""
    defi = c.get("defi") or []
    if not defi:
        return []
    x = defi[0]
    out = ["### 🎯 Défi +7 · %s" % x["nom"], "",
           "**%s** de réussir · objectif **%s pts** (L10 %s) · projeté %s · %s %s" % (
               pct(x["proba"]), nombre(x["seuil"]), nombre(x["l10"]), nombre(x["projection"], 1), quand(x["date"]),
               x["adversaire"]), ""]
    if len(defi) > 1:
        out += ["<details><summary>Autres candidats</summary>", "",
                "| Joueur | Objectif | Projeté | Chance |", "| :-- | --: | --: | --: |"]
        out += ["| %s | %s | %s | %s |" % (y["nom"], nombre(y["seuil"]), nombre(y["projection"], 1), pct(y["proba"]))
                for y in defi[1:]]
        out += ["", "</details>", ""]
    return out


def bloc_valeur_cartes(c: dict) -> list[str]:
    """Cartes manquantes qui rapporteraient le plus, et ce que vaut un pack pour ce compte."""
    v = c.get("valeur_cartes")
    if not v:
        return []
    out = ["<details><summary>🃏 Cartes qui changeraient la donne · gemme à %s €</summary>" % nombre(v["valeur_gemme"], 3), "",
           "| Joueur | ★ | Proj. | Gain espéré |", "| :-- | --: | --: | --: |"]
    out += ["| %s | %s | %s | +%s € |" % (k["nom"], etoiles(k["etoiles"]), nombre(k["projection"], 1), nombre(k["valeur"], 2))
            for k in v["cartes"][:8]]
    out += ["", "Packs : " + " · ".join("%s ≈ %s € (%s %s)" % (nom, nombre(a["valeur"], 2), nombre(a["prix"]), a["monnaie"])
                                     for nom, a in v["achats"].items()) + ".", "", "</details>", ""]
    return out


def section_compte(c: dict, d: dict) -> list[str]:
    out = ["---", "", "## 👤 %s" % c["alias"], ""]
    if not c.get("etat_lu"):
        out += ["État du tableau non lu dans Sorare.", ""]
    else:
        out += bloc_hot_streak(c, d)
    out += bloc_squad(c) + bloc_defi(c)
    e = etat_courant(c)
    if e:
        out += ["📈 D'ici la fin du set : **%s 💎**, %s essences, **%s €** espérés · palier 5 : %s" % (
            nombre(e["gemmes"]), nombre(e["essences"]), nombre(e["euros"], 1), pct(e["palier5"])), ""]
    out += bloc_valeur_cartes(c)
    return out


def ecrire(d: dict) -> str:
    out = en_tete(d) + coup_d_oeil(d) + etat_des_troupes(d)
    for c in d["comptes"]:
        out += section_compte(c, d)
    out += ["---", "",
            "<sub>Cartes engagées invisibles pour l'outil · risque d'absence %s par jour et par joueur (%s) · gemme comptée %s € · "
            "défi +7 : chance de faire au moins L10 + 7 et 20 points, bonus d'édition non compris.</sub>" % (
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
