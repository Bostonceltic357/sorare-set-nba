# Assistant Sorare Set NBA

Dit chaque jour, compte par compte, s'il faut jouer, attendre ou brûler ses vies au mode Set NBA de Sorare,
pour maximiser le gain sur la durée du set. Le détail est dans [CAHIER_DES_CHARGES.md](CAHIER_DES_CHARGES.md).

L'outil lit l'API publique de Sorare sans connexion. Il ne soumet aucune lineup.

## Utilisation à la main

```bash
pip install -r requirements.txt
```

| Commande | Rôle |
| --- | --- |
| `python passage.py ID1 ID2 ID3` | Passage complet : relevés, calcul, journal, `site/donnees.json` |
| `python conseil.py ID` | Conseil du soir pour un compte, pour plusieurs valeurs de la gemme |
| `python lineups.py ID` | Les 4 meilleures lineups du soir par palier |
| `python calibrage.py` | Les probabilités annoncées se réalisent-elles ? |
| `python valeur_gemme.py ID` | Valeur d'une gemme par ouvertures de packs simulées (6 minutes) |
| `python -m pytest -q` | Tests, sans réseau |

`ID` est l'identifiant public du compte. Il peut aussi venir de la variable `SORARE_SLUG`
(`SORARE_SLUGS`, séparés par des virgules, pour `passage.py`). Il n'est écrit dans aucun fichier.

Les réglages sont dans [config.yaml](config.yaml) : alias des comptes, valeur de la gemme, décote, horizon.

## Lire le conseil sur le téléphone

Chaque passage écrit [CONSEIL.md](CONSEIL.md) à la racine du dépôt : pour chaque compte, l'état lu dans Sorare,
la décision, les joueurs à aligner et ce que rapporte la stratégie. Dans l'appli GitHub, ouvrir le dépôt
puis ce fichier. Le dépôt reste privé, rien n'est publié.

## Tes équipes, comme dans Sorare

Dans la page, sous l'équipe conseillée : « ✓ Je l'ai faite », ou « J'en ai fait une autre » pour la composer
avec tes cartes (chaque version, avec son bonus). Les équipes sont gardées par un petit service Cloudflare
(`functions/api/equipes.js`, stockage KV), protégé par le mot de passe de la page. À chaque passage, le robot
les relit (`equipes.py`), écarte leurs cartes des conseils et affiche où elles en sont : score des joueurs
qui ont joué, ce qu'il reste à faire, chance de passer. Le jeton Cloudflare doit avoir le droit
« Workers KV Storage : Edit » en plus de « Cloudflare Pages : Edit ».

## Signaler les joueurs déjà engagés (ancienne méthode)

Sorare ne montre pas les équipes Hot Streak en cours sans connexion. Pour que l'outil ne propose pas un joueur
déjà pris, l'ajouter dans [engages.yaml](engages.yaml), sous le compte, avec le jour où son équipe se termine :

```yaml
William:
  Karl-Anthony Towns: 13/11
```

Sur le téléphone : ouvrir engages.yaml dans GitHub, toucher le crayon, modifier, puis « Commit changes ».
Une ligne dont le jour est passé est ignorée. Le Squad et le défi +7 n'en tiennent pas compte.

## La page sur le téléphone (Cloudflare)

La page `site/index.html` (un onglet par compte : Hot Streak, Squad, joueur du jour) est publiée sur
Cloudflare Pages à `set-nba-l14r8b.pages.dev`. Les données y sont **chiffrées** (AES-GCM, clé tirée d'un
mot de passe) par `chiffrer.py` : la page demande le mot de passe une fois et le garde sur l'appareil.
Réglages côté GitHub : secrets `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `PAGE_MOT_DE_PASSE`,
puis variable `PUBLIER_CLOUDFLARE` = `oui`. Pour changer de mot de passe, changer le secret : la page
redemandera le nouveau au prochain chargement.

## Mise en ligne

1. Créer un dépôt GitHub et y pousser ce dossier.
2. Dans *Settings > Secrets and variables > Actions*, créer le secret `SORARE_SLUGS` :
   les identifiants publics des comptes, séparés par des virgules, dans l'ordre des alias de `config.yaml`.
3. Dans l'onglet *Actions*, lancer le flux *Passage* à la main une première fois.
4. Facultatif, publier la page : *Settings > Pages*, source *GitHub Actions*, puis créer la variable
   de dépôt `PUBLIER_PAGE` avec la valeur `oui`. Sans elle, le passage tourne et enregistre le journal,
   mais aucune page n'est publiée. Une page GitHub Pages est lisible par quiconque connaît son adresse,
   même si le dépôt est privé, et Pages sur un dépôt privé demande une formule payante.
5. Si la page est publiée : sur le téléphone, l'ouvrir puis « Ajouter à l'écran d'accueil ».

Les passages suivants partent seuls, deux fois de suite à chaque fois (heure de Paris) : 06:37 et 07:37,
17:43 et 18:43 tous les jours, 22:17 et 22:47 du lundi au mercredi, 00:13 et 00:43 les nuits du jeudi au dimanche.
GitHub retarde ou saute parfois ses passages planifiés : le second sert de secours. L'heure du calcul est en tête de la fiche.

## Confidentialité

- Les identifiants ne figurent que dans le secret du dépôt. Les comptes portent un alias partout ailleurs.
- La page demande aux moteurs de ne pas l'indexer, mais son adresse reste ouverte à qui la connaît.
- Sur un dépôt public, le journal et la composition des galeries (noms de joueurs, sans identifiant) sont visibles.
  GitHub Pages sur un dépôt privé demande une formule payante.

## Fichiers

- `faisabilite.py` : accès à l'API Sorare. `historique.py` : matchs joués, projection et score réel.
- `modele.py` : probabilité d'une lineup, recherche des meilleures lineups. `strategie.py` : jouer, attendre ou brûler.
- `journal.py`, `journal.csv` : prévisions et résultats. `donnees/` : relevés. `site/` : la page.
