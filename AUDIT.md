# Audit de l'assistant — 12 novembre 2026

Question posée : l'outil est-il construit pour la rentabilité maximale, avec les meilleures équipes, sans perdre de temps, et en ralentissant à mesure qu'on monte ?

## Où est l'argent

Gain espéré d'ici la fin du set (45 soirs de match), depuis le palier 1 :

| Compte | Espérance | Passages du palier 4 | Passages du palier 5 |
| :-- | --: | --: | --: |
| Martin | ~26 € | 1,3 | 0,19 |
| William | ~3,4 € | 0,6 | 0,03 |
| Marie | ~2,2 € | 0,6 | 0,02 |

- Presque tout l'argent vient du palier 5 (100 €) et donc de **Martin**, dont la galerie passe le palier 4 deux fois mieux que les autres (10 % par soir contre 4 %).
- À 0,02 € la gemme, les paliers 1 à 4 ne valent presque rien en soi : ils servent de chemin vers le palier 5. Les gemmes valent plus si elles améliorent la galerie (voir point 7).

## Points traités le 12 novembre

| # | Constat | Gravité | Traitement |
| :-- | :-- | :-- | :-- |
| 1 | Aux paliers 1 et 2, le plan ne proposait **aucune équipe** à 90 % : le « ne rien faire » était noté avec la valeur de ce soir, qui comprend déjà le meilleur coup. | Bloquant | Corrigé : ne rien faire = reprendre demain. Paliers 1-2 : 3 à 4 équipes cette nuit (une vie perdue n'y coûte presque rien). |
| 2 | Les équipes déjà en jeu n'entraient pas dans le plan : il prévoyait trop d'équipes et bloquait leurs cartes pour tout l'horizon. | Fort | Corrigé : comptées avec leur chance actuelle, sans vie, cartes bloquées jusqu'à leur résultat seulement. |
| 3 | Les équipes du plan ne cherchaient pas à se compléter. | Moyen | Corrigé : 6 équipes essayées par soir de départ et durée, gardée celle qui sert le mieux le plan (+1 à 2 points de chance). |
| 4 | Les absences de dernière minute étaient comptées deux fois pour les soirs suivants (banque d'écarts + risque par jour). | Moyen | Corrigé : 2,0 % par jour au lieu de 3,1 %. Les équipes sur plusieurs soirs ne sont plus pénalisées à tort. |
| 5 | Deux cartes d'un même joueur dans deux équipes étaient comptées comme indépendantes. | Moyen | Corrigé : simulation commune. |

Contrôle « de plus en plus lent en montant », plan sur la galerie de Martin, 4 vies :

| Palier | Plan | Chance | Plafond |
| :-- | :-- | --: | --: |
| 1 | 4 équipes cette nuit | 98 % | 100 % |
| 2 | 2 cette nuit + 1 sur 2 soirs | 92 % | 99 % |
| 3 | 2 équipes sur 2 soirs, 2 vies gardées | 64 % | 87 % |
| 4 | 1 sur 2 soirs + 1 sur 3 soirs | 28 % | 46 % |
| 5 | 1 équipe demain, sur 2 soirs | 4 % | 11 % |
| 6 | **Les chances annoncées sont peut-être trop prudentes** (44 passages réels pour 31 annoncés sur 2 soirs). | Si l'outil sous-estime, il attend trop. | **Traité le 12 novembre** : calibrage mesuré à chaque passage et affiché ; correction automatique de la banque d'écarts à partir de 10 soirs, plafonnée à ±0,3 écart-type. |

Le comportement voulu se retrouve sans règle écrite : vite en bas, patient en haut.

## Points ouverts, à trancher

| # | Constat | Enjeu | Proposition |
| :-- | :-- | :-- | :-- |
| 6 | **Les chances annoncées sont peut-être trop prudentes.** Sur les 2 soirs résolus du journal : 44 passages réels pour 31 annoncés (173 équipes). Sur les 10 soirs rejoués à l'étape 4 : 36 pour 38. | Si l'outil sous-estime, il attend trop et allonge trop les équipes. | Attendre ~10 soirs de journal (vers le 24 novembre) avant de corriger : 2 soirs, c'est trop peu, et les équipes des 3 comptes partagent des joueurs. Afficher le contrôle sur la page en attendant. |
| 7 | ~~La valeur de la gemme serait sous-estimée pour Martin.~~ **Vérifié le 12 novembre, hypothèse fausse** : `valeur_cartes.py` mesure la valeur des cartes, packs et gemmes pour chaque compte. Gemme : 0,024 € (William, Marie), 0,015 € (Martin, dont la galerie est déjà la plus forte). Les cartes qui changent la donne existent (Wembanyama : +8 à +12 € d'espérance selon le compte, Jokić +5 € pour William et Marie), mais elles sont trop rares dans les packs pour peser. | Le réglage 0,02 € est confirmé. | Recalcul chaque lundi, affiché sur la page (🃏). |
| 8 | La valeur V des états ignorait le jeu en parallèle, et trois moteurs décidaient chacun de leur côté (stratégie du soir, planificateur, arbitrage). | Conseils contradictoires (Marie : « 1 équipe à 7,7 % » dans le tableau des vies, « 3 équipes » dans le plan). | **Traité le 12 novembre** : le planificateur est le seul moteur (équipes en jeu, états choisis à la main, tableau des vies) ; V connaît l'action « nuit + plusieurs soirs en parallèle ». |
| 9 | Les cartes bloquées par une équipe longue ne sont pas retirées des soirs suivants dans la note « si tout échoue ». | Faible, un peu optimiste. | Laisser. |
| 10 | Joueur douteux du jour : 30 % d'absence les soirs suivants, valeur choisie, pas mesurée. | Faible. | Mesurer quand l'historique des statuts sera assez long. |

## Recommandation

1. Attendre ~10 soirs de journal pour le point 6, sans rien changer aux chances d'ici là.
2. Valeur des cartes faite (point 7) : la gemme reste à ~0,02 €. Le gain se joue sur le choix des équipes et sur les quelques cartes rares qui changent la donne, si un pack les donne.

## Deuxième audit — 13 novembre 2026

Mesuré sur la saison 2025-26 (11 000 à 14 000 matchs) plutôt que supposé.

**Ce qui tient :** indépendance des joueurs d'un même match et des matchs d'une même nuit ; dispersion propre à chaque joueur, stars comprises ; chances des équipes choisies justes jusqu'à 240 points ; projection Sorare comme moyenne.

| # | Constat | Traitement |
| :-- | :-- | :-- |
| 11 | Chances à 270 et 290 instables (banque de ~1 500 écarts, ±30 %) et trop optimistes en extrême queue (~+40 % à « moyenne + 60 »). Les espérances en euros étaient surévaluées. | **Traité le 13 novembre** : banque élargie aux matchs d'avant le set (~30 000 écarts) et haut de la banque comprimé. |
| 12 | Les équipes sur plusieurs soirs supposent qu'une projection lue 1 à 3 jours avant vaut la projection finale. Jamais mesuré. | **Traité le 13 novembre** : relevé à chaque passage (`avance.py`), correction automatique à partir de 300 mesures par jour d'avance. |
| 13 | Risque d'absence uniforme ; au deuxième soir d'un back-to-back, les joueurs de rotation sont absents deux fois plus souvent. | **Traité le 13 novembre** : supplément d'absence par niveau. |
| 14 | Jours à deux vagues (matchs en fin d'après-midi le dimanche, le 25 décembre) : passer un palier avec les matchs précoces puis tenter le suivant la nuit même. Non modélisé. | **Fermé le 13 novembre** : règle confirmée (résolution ~5 min après le dernier match, palier suivant engageable aussitôt), mais d'ici le 6 janvier seuls 10 jours ont une vague précoce, de 1 à 4 matchs (dont 19 h le 15 novembre, 18 h et 20 h 30 le 25 décembre, 4 matchs le 31 décembre). Une équipe de 5 joueurs pris dans 1 à 2 matchs ne passe au mieux que le palier 1 ; le gain espéré est de l'ordre de 1 € sur le set. Pas intégré au moteur. |
| 16 | Queue haute des scores d'équipe : comprimée le 13 novembre sur 4 080 équipes, elle rendait les beaux soirs trop rares (réel / annoncé 1,27 à moyenne + 40, 1,48 à + 60, sur 5 790 équipes et 193 soirs, intervalles par rééchantillonnage des soirs). | **Corrigé le 13 novembre** : compression retirée (1,02 / 1,07 / 0,98). Budgets recalculés : Martin 0,57 passage du palier 5 espéré, 116 € depuis le palier 1. |
| 15 | Valeur des cartes : un doublon d'un joueur possédé vaut 0, alors qu'il permet de l'aligner dans deux équipes. | Laissé : effet sur la gemme trop faible pour changer une décision. |

## Troisième audit — 13 novembre 2026 (sur données)

| # | Question | Mesure | Décision |
| :-- | :-- | :-- | :-- |
| 17 | Joueurs d'un même match corrélés (méthode des « stacks » des tournois de fantasy) ? | 103 matchs du set, 15 000 paires : coéquipiers −0,02 [−0,04 ; −0,00], adversaires −0,00 [−0,02 ; 0,01], matchs différents −0,01 | Écarté : joueurs indépendants, rien à empiler. |
| 18 | Malédiction du gagnant sur les équipes choisies ? | 1 008 équipes choisies par le moteur (galeries fictives, 2025-26) : réel / annoncé 0,99 à 210, 0,95 à 240, 0,90 à 270 | Écarté : léger, non significatif ; le calibrage du journal s'en chargera. |
| 19 | Combinaisons ratées par la recherche ? | Martin, palier 4, 6 soirs : 66,6 % (recherche courante), 68,1 % (×2), 68,3 % (×4) | Recherche affinée sur le budget retenu (+1,5 point). |
| 20 | Prudence sur les projections lointaines (3 × √jours, non mesurée) ? | 0 / 3 / 6 points : 66,0 / 66,6 / 70,6 %, même équipe ce soir | Gardée ; mesure réelle à partir du 14 novembre (`avance.py`). |
| 21 | Recalculs d'étoiles (lundi et vendredi selon des sources tierces) ? | Aucun changement relevé depuis le 10 novembre | À exploiter après le premier recalcul observé (équipe engagée avant une hausse). |
| 22 | Quota GitHub (2 000 min/mois) ? | Estimé ~1 900-2 000 min/mois | Passages doublés de 07:37 et 18:43 retirés ; états réglables à la main limités au palier lu (−1 min par passage). |
| 23 | Faut-il acheter des packs ? | Chaque lundi (`budgets.py`) : gain espéré d'un pack or par compte (joueurs 4 étoiles et plus refaits aux paliers 4 à 6). 13 novembre : William +1,68 € pour 1 € de gemmes (acheter), Martin −0,44 € (il a déjà les cartes qui comptent), Marie +0,92 € | Conseil affiché sur la page quand le pack rapporte au moins 0,50 € de plus que les gemmes. |

## Quatrième audit — 15 novembre 2026 : le cadre, règle par règle

Question : au-delà de la justesse des calculs, le moteur exploite-t-il tout ce que les règles permettent ?
Déclencheur : la stratégie « deux paliers dans la nuit » trouvée par le joueur (palier 2 : 92 % contre 93 %, et 39 % de chances de démarrer le palier 3 dès 01:00 avec 4 vies neuves).
Cause de l'angle mort : le moteur raisonne soir par soir ; le jeu se joue heure par heure.

| Règle | Ce qu'elle permet | Exploité ? | Levier |
| :-- | :-- | :-- | :-- |
| Un palier passé annule sans coût les autres équipes du palier et libère leurs cartes | Équipes de secours gratuites ; enchaîner le palier suivant dès la résolution | En partie (annulation comptée), pas l'enchaînement | **L1** : palier suivant au milieu de la nuit (équipe précoce + secours + gros joueurs tardifs réservés) |
| Une équipe se résout ~5 min après son dernier match | Résolution à heure connue, pas le lendemain matin | Non (granularité : le soir) | L1 |
| Une équipe se fige au premier match d'un de ses joueurs | Fenêtre de modification jusqu'à ce match | Non | **L2** : regrouper les joueurs par heure de match, pour que les équipes tardives restent modifiables jusqu'à leur premier match (forfait de dernière minute corrigé par la veille). Absence surprise : ~2,4 % par joueur et par match, soit ~11 % des équipes de 5 touchées. |
| Une carte compte sur le prochain match de son joueur après l'engagement | Choisir le match compté par l'heure d'engagement (engager après le début d'un match = compter le suivant) | Non (fenêtres à 11:00 UTC) | **L3** : équipes engagées en cours de nuit, mêlant matchs tardifs du soir et matchs du lendemain |
| Les essences ne servent qu'aux packs bronze | Valeur gratuite | Non vérifié | **L4** : dépenser les essences en packs bronze dès qu'elles sont là (Icon 0,1 %, Star 1,5 %, doublons utiles) |
| Les gemmes achètent des packs ; une carte sert d'autant plus qu'elle arrive tôt | Acheter dès 50 gemmes | Conseil le lundi seulement | **L5** : conseil de pack à chaque passage |
| Projections et blessures se précisent jusqu'au match | S'engager le plus tard possible | En partie (veille) | **L6** : « à faire avant HH:MM » sur chaque équipe (heure de son premier match) |
| Étoiles recalculées (lundi et vendredi selon des tiers) | Engager avant une hausse d'étoiles | Non observé | L7 : à étudier au premier recalcul relevé |
| Gemmes conservées au set suivant, cartes perdues | La valeur de la gemme peut monter en fin de set | Gemme à 0,02 € | L8 : revoir la valeur de la gemme près du 6 janvier |
| Comptes indépendants, pas d'échange de cartes | — | — | Aucun levier |
| Corrélations entre joueurs | Empiler un match | Mesuré : nulles | Écarté (audit 17) |

Fréquence de L1 (8 soirs du 15 au 22 novembre) : coupure exploitable à une heure d'éveil le 15 (2 matchs puis 3), le 21 (1 puis 5) et le 22 (1 puis 5) ; en semaine, coupures vers 03:40-04:10 seulement.

Priorité : L1 + L2 + L3 forment un seul chantier, le **moteur à l'heure** (le plan raisonne en heures de match : enchaînement de paliers, équipes regroupées par heure, match compté choisi par l'heure d'engagement). Puis L6, L5, L4 (action du joueur), L7 et L8 à leur moment.

## Recalcul des étoiles observé — 17 novembre 2026 (levier L7)

- **Quand** : deux recalculs relevés, dans la nuit du vendredi 13 au samedi 14 (entre 23:19 et 04:19, heure de Paris) et dans la nuit du lundi 16 au mardi 17 (entre 00:36 et 03:10). C'est le rythme « lundi et vendredi » des sources tierces.
- **Règle** : le barème est fixe, les étoiles suivent la moyenne des 10 derniers matchs (L10) par tranches : 1,5 étoile pour 14-19 ; 2 pour 19-24 ; 2,5 pour 25-29 ; 3 pour 30-34 ; 3,5 pour 35-39 ; 4 pour 40-44 ; 4,5 pour 45-49 ; 5 à partir de 50. Un joueur déclaré absent (OUT) est à 1 étoile quelle que soit sa L10 (Banchero 47, Haliburton 46, Edwards 40, Jackson Jr. 35).
- **Recalcul du 17** : 124 joueurs du Set changés, 70 en hausse et 54 en baisse (4,5 étoiles : 3 → 7 ; 5 étoiles : 4 → 6 ; 4 étoiles : 12 → 8). Ce n'est pas un durcissement : des joueurs en forme ont franchi une tranche, d'autres sont redescendus (Mitchell et Johnson 4 → 3,5, Sabonis 4 → 3).
- **Effet mesuré** (meilleure équipe d'un soir, étoiles de lundi contre étoiles actuelles, 4 soirs) : neutre pour les trois comptes, à ±2 points près (Martin, vendredi 20, cible 240 : 29,4 % → 30,9 % ; Marie, mercredi 18 : 11,6 % → 10,2 % ; William, vendredi 20 : 16,5 % → 20,0 %).
- **L'outil** relit les étoiles à chaque passage : les plans les utilisent d'eux-mêmes. Le relevé hebdomadaire `joueurs_set.json` et les budgets du lundi datent d'avant le recalcul du mardi (écart faible).
- **Levier** : entre deux recalculs, un joueur dont la L10 a franchi une tranche est sous-coté (ou sur-coté) jusqu'au recalcul suivant ; un blessé qui revient reste à 1 étoile jusqu'au premier recalcul qui suit son retour (au plus 3 à 4 jours). Une équipe engagée garde les étoiles du moment de son engagement (confirmé par le joueur).
- **Intégré le 17 novembre** : chaque équipe du plan est composée avec les étoiles du soir où elle sera engagée — celles d'aujourd'hui avant le prochain recalcul, celles prévues par le barème après (`modele.joueurs_au_soir`). Un blessé encore absent au recalcul reste à 1 étoile.
- **Palier « FAILED »** (nouvel état Sorare, Martin le 17/11) : 4 échecs, le compte repart du palier 1 avec 4 vies même si le tableau n'est pas encore remis à zéro. L'outil le croyait au palier 4 sans vie ; corrigé.
