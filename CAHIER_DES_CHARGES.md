# Assistant Sorare Set NBA — cahier des charges

10 novembre 2026 · William

## 1. Objectif et périmètre

L'outil donne chaque jour, compte par compte, le coup qui rapporte le plus sur la durée du set : jouer pour passer le palier, attendre un meilleur soir, ou brûler ses vies pour redescendre et reprendre les récompenses du bas du tableau. Il sert le mode Set NBA (édition Divination), consulté sur téléphone.

Le seul but est le gain total par compte d'ici la fin de l'édition. Les paliers payés en euros (5 et 6) sont un alignement de planètes : leur probabilité reste faible même les meilleurs soirs, et c'est voulu par Sorare. L'outil ne les attend donc pas indéfiniment. Il enchaîne les allers-retours qui rapportent des gemmes et tente les paliers 5 et 6 les soirs où la chance est la moins mauvaise.

Ce document est destiné à Claude Code. Il décrit quoi construire, dans quel ordre, et ce qui doit être vérifié avant d'être tenu pour acquis.

- **Utilisateur :** une seule personne, 3 comptes Sorare, environ 400 cartes Set NBA par compte. La galerie change tous les jours.
- **Décision produite :** pour un palier et un nombre de vies donnés, « jouer ce soir », « attendre » ou « brûler les vies », avec le nombre de lineups à engager (0 à 4), les cartes à aligner et la probabilité d'atteindre la cible.
- **Critère d'optimisation :** le gain espéré du compte d'ici la fin de l'édition, pas le score attendu d'une lineup ni la probabilité de passer un palier donné.
- **Ce que l'outil ne fait pas :** il ne soumet aucune lineup, ne se connecte à aucun compte et ne construit pas son propre modèle de projection. Il réutilise la projection fournie par Sorare.
- **Langue :** interface et commentaires de code en français.

## 2. Règles du Set NBA

Le tableau compte 6 paliers à franchir dans l'ordre, avec 4 vies par palier. Les règles marquées « joueur » viennent de l'utilisateur, qui joue le mode. Celles marquées « tiers » viennent du dépôt [Grooverbeck/nba-optimizer](https://github.com/Grooverbeck/nba-optimizer) et sont à confirmer.

| Palier | Cible (points) | Récompense | Points par joueur | Points par étoile à 16 étoiles |
| --- | --- | --- | --- | --- |
| 1 | 150 | 2 000 essences | 30 | 9,4 |
| 2 | 180 | 5 000 essences | 36 | 11,3 |
| 3 | 210 | 10 gemmes | 42 | 13,1 |
| 4 | 240 | 30 gemmes | 48 | 15,0 |
| 5 | 270 | 100 € | 54 | 16,9 |
| 6 | 290 | 1 000 € | 58 | 18,1 |

**Composition (tiers, sauf mention)**

- 5 joueurs, sans contrainte de poste, pas de capitaine.
- 16 étoiles au maximum par lineup (joueur). Chaque joueur vaut de 1 à 5 étoiles, par demi-étoile. Les étoiles reposent sur la moyenne des 10 derniers matchs et sont recalculées à chaque début de Game Week, soit a priori le lundi et le vendredi (sources tierces sur le mode Pro, non confirmé pour le Set).
- Bonus d'édition appliqué au score de la carte : shiny +5 %, holo +10 %, shiny variant +15 %, holo variant +20 %, full art +30 %.
- Seules les cartes du Set en cours sont éligibles.

**Déroulement (joueur)**

- Un palier est franchi dès qu'une lineup atteint la cible. On reçoit alors 4 vies neuves pour le palier suivant.
- Chaque lineup jouée sans atteindre la cible coûte une vie. À 4 échecs sur un palier, retour au palier 1.
- On peut engager jusqu'à 4 lineups en même temps. Quatre lineups perdues le même soir font retomber directement au palier 1. Dès qu'une lineup valide le palier, les autres lineups engagées sont annulées et leurs cartes libérées aussitôt.
- Une carte engagée compte sur le prochain match de son joueur. Elle reste bloquée dans son équipe jusqu'à la résolution de celle-ci (dernier match de ses 5 joueurs) ou son annulation, même si son propre match est déjà joué (constaté par le joueur le 11 novembre 2026). Une équipe sur plusieurs soirs immobilise donc ses 5 cartes jusqu'à son dernier match.
- Les cartes sont réutilisables sans limite d'un palier à l'autre.
- Toutes les récompenses sont versées à chaque franchissement, autant de fois que le tableau est remonté pendant l'édition, qui se termine le 6 janvier 2027.
- Les gemmes achètent des packs de 4 cartes : argent à 10 gemmes, or à 50 gemmes (probabilités ci-dessous).

**Packs achetés en gemmes (relevé dans Sorare le 10 novembre 2026)**

Niveaux de joueurs : Icon 5 étoiles, Star+ 4,5, Star 4, Key+ 3,5, Key 3, Roster+ 2,5, Roster 2, Reserve+ 1,5, Reserve 1. Les quatre Icons sont Antetokounmpo, Dončić, Jokić et Wembanyama.

| Niveau | Argent, cartes 1 à 3 | Argent, carte 4 | Or, cartes 1 et 2 | Or, carte 3 | Or, carte 4 |
| --- | --- | --- | --- | --- | --- |
| Icon | 0 % | 3,5 % | 1,5 % | 6 % | 14 % |
| Star+ | 0 % | 1,5 % | 1,5 % | 3 % | 8 % |
| Star | 0,5 % | 13 % | 7 % | 19 % | 50 % |
| Key+ | 1 % | 24 % | 7 % | 17 % | 13 % |
| Key | 7,5 % | 58 % | 14 % | 25 % | 15 % |
| Roster+ | 18 % | 0 % | 24 % | 15 % | 0 % |
| Roster | 45 % | 0 % | 45 % | 15 % | 0 % |
| Reserve+ | 10 % | 0 % | 0 % | 0 % | 0 % |
| Reserve | 18 % | 0 % | 0 % | 0 % | 0 % |

| Pour 50 gemmes | 5 packs argent | 1 pack or |
| --- | --- | --- |
| Nombre moyen d'Icons | 0,18 | 0,23 |
| Nombre moyen de Star+ | 0,08 | 0,14 |
| Nombre moyen de Stars | 0,73 | 0,83 |
| Nombre moyen de Key et Key+ | 5,4 | 1,1 |
| Au moins un Icon | 16,3 % | 21,6 % |
| Au moins un joueur 4 étoiles ou plus | 65,6 % | 83,7 % |

Répartition des éditions relevée sur un Icon du pack argent : standard 85 %, shiny 13 %, holo 2 %.

**Pack bronze acheté en essences (relevé dans Sorare le 10 novembre 2026)**

1 000 essences, 4 cartes. Un tour des paliers 1 et 2 rapporte 7 000 essences, soit 7 packs bronze et 28 cartes.

| Niveau | Carte 1 | Carte 2 | Carte 3 | Carte 4 | Nombre moyen par pack |
| --- | --- | --- | --- | --- | --- |
| Icon | 0 % | 0 % | 0 % | 0,1 % | 0,001 |
| Star+ | 0 % | 0 % | 0 % | 0,4 % | 0,004 |
| Star | 0 % | 0 % | 0 % | 1,5 % | 0,015 |
| Key+ | 0 % | 0 % | 1,2 % | 2,76 % | 0,04 |
| Key | 0 % | 0 % | 6,8 % | 15,64 % | 0,22 |
| Roster+ | 4,5 % | 6 % | 13,8 % | 11,94 % | 0,36 |
| Roster | 25,5 % | 34 % | 78,2 % | 67,66 % | 2,05 |
| Reserve+ | 10,5 % | 9 % | 0 % | 0 % | 0,20 |
| Reserve | 59,5 % | 51 % | 0 % | 0 % | 1,11 |

**Fin d'édition (joueur) :** les cartes sont perdues, les gemmes sont conservées pour le set suivant. Les gemmes ne servent qu'à acheter des packs argent et or.

Une lineup se résout au dernier match de ses 5 joueurs. Mélanger un match de ce soir et un match à J+2 bloque donc le résultat jusqu'à J+2.

## 3. Modèle de décision

Le jeu est à seuils : il faut maximiser la probabilité d'atteindre la cible, pas le total attendu. Le modèle a trois étages : la carte, la lineup, puis la décision de jouer ou d'attendre.

### 3.1 Par carte

- **Moyenne :** projection affichée par Sorare (fournie par RotoWire) × (1 + bonus d'édition). Confirmé par le joueur : la projection affichée n'inclut pas le bonus.
- **Dispersion :** écart-type du joueur × (1 + bonus), avec un plancher de 6 points.
  - **Depuis le 12 novembre 2026 :** variance = (n × var(15 derniers scores) + 30 × var(82 derniers matchs officiels)) / (n + 30), n = nombre de scores récents (sans la présaison). Les 82 derniers matchs sont relus chaque lundi (`scores_longs.py`) ; les matchs sans journée Sorare (présaison, All-Star Game) ne comptent pas, et les scores de présaison sont retirés des 15 derniers.
  - **Pourquoi :** rejeu de 11 347 matchs (janvier à novembre 2026, 295 joueurs projetés à 15 ou plus), chaque écart-type calculé avec les seuls matchs d'avant. Erreur de prévision (log-vraisemblance par match) : 2,931 avec les 15 derniers, 2,904 avec le mélange, 2,903 avec les 82 derniers seuls. Le mélange garde la réaction à la forme récente. Aucune tranche de projection n'est mal décrite, stars comprises (projection 45 et plus) : leur plafond plus haut est déjà dans leur écart-type propre.
- **Statut incertain :** un joueur douteux a une distribution à deux bosses (0 ou son score normal). En version 1, l'exclure par défaut et l'afficher à part, avec une option pour l'inclure. Ajouté le 11 novembre 2026 : pour l'état lu de chaque compte, la fiche conseil donne un plan B par joueur douteux qui relèverait la probabilité d'au moins 10 % s'il était confirmé (joueurs à remplacer et nouvelle probabilité). Le joueur vérifie l'annonce dans Sorare avant d'engager : l'outil ne soumet rien et un passage GitHub peut partir en retard. Sorare affiche un indicateur de blessure ou d'incertitude sur la carte : retrouver ce champ dans l'API.
- **Doublons :** si plusieurs cartes du même joueur existent, ne garder que celle au plus fort bonus.

### 3.2 Par lineup

Le total des 5 cartes est approché par une loi normale. La probabilité q d'atteindre la cible T vaut :

```latex
q = 1 - \Phi\left(\frac{T - \sum_i \mu_i}{\sqrt{\sum_i \sigma_i^2}}\right)
```

- Version 1 : joueurs supposés indépendants. Les corrélations (coéquipiers, même match) sont un raffinement ultérieur, à n'ajouter que si le contrôle de calibrage de l'étape 4 le justifie.
- Contraintes : 5 joueurs distincts, 16 étoiles au maximum, tous disponibles (non engagés ailleurs).
- Recherche : 400 cartes donnent environ 83 milliards de combinaisons, donc pas de force brute. Approche recommandée : un sac à dos sur le budget d'étoiles (32 demi-étoiles, 5 objets) qui maximise la somme des μ + λ·σ², répété pour une grille de λ ; on retient la lineup de plus forte probabilité q. Vérifier le résultat contre une force brute sur un sous-ensemble de 40 cartes.
- Plusieurs lineups le même soir : la meilleure, puis la meilleure parmi les joueurs restants, et ainsi de suite. Les lineups suivantes sont donc moins bonnes que la première ; l'outil calcule les 4 pour chaque soir.
- **Précision dans la queue :** aux paliers 5 et 6, q est de l'ordre de 0,1 % à 2 % (mesuré à l'étape 1). À ce niveau, la loi normale peut se tromper d'un facteur 2 ou plus, parce que les scores réels ont une queue haute plus épaisse. L'étape 2 doit donc comparer la formule à une simulation qui tire dans les scores réels des joueurs, et retenir la méthode la plus juste pour les faibles probabilités. Ce qui compte est l'erreur relative sur q, pas l'erreur en points.
- **Méthode retenue à l'étape 2 :** q se calcule avec la distribution réelle des écarts entre score et projection, relevée sur les matchs joués du set (`historique.py`, `modele.proba_empirique`). Chaque carte vaut sa moyenne plus sa dispersion multipliée par un écart réduit tiré de cette banque, plancher à zéro ; le total des 5 cartes s'obtient par convolution exacte, sans tirage. La formule normale reste utilisée pour la recherche de l'étape 3, parce qu'elle est rapide, puis les lineups retenues sont réévaluées avec la distribution réelle.
- **Pourquoi :** sur 83 matchs (30 octobre au 10 novembre 2026), les projections Sorare sont optimistes d'environ 2,3 points par joueur projeté entre 15 et 45, joueurs finalement absents compris (1 à 3 % des cas), et l'écart-type réel dépasse de 15 % celui des 15 derniers scores. La formule normale ignore ces deux effets et donne un q environ deux fois trop élevé aux paliers 4 à 6. La banque de résidus est à reconstruire à chaque passage ; le calibrage de l'étape 4 dira si elle suffit.
- **Banque élargie et queue comprimée (13 novembre 2026) :** la banque reçoit aussi les écarts des matchs officiels d'avant le set, depuis le 15 octobre 2025 (projection 15 ou plus, absences à 0), relevés chaque lundi par `scores_longs.py` : environ 30 000 écarts au lieu de 1 500. Avec 1 500 écarts seulement, la chance d'atteindre « moyenne + 60 points » variait de ±30 % d'un tirage à l'autre. Au-delà de 1,5 écart-type, la banque est comprimée (z → 1,5 + 0,7 × (z − 1,5)) : sur 4 080 équipes de la saison 2025-26, la chance d'atteindre « moyenne + 60 » était annoncée à 0,98 % et 0,75 % pour 0,69 % et 0,50 % réels ; avec la compression, 0,63 % et 0,46 %. Le milieu bouge à peine (moins de 1 point). Une banque par tranche de projection ne corrigeait pas cet écart.

### 3.3 Jouer, attendre ou brûler les vies

**Principe.** Chaque compte suit sa propre stratégie, calculée sur sa propre galerie. La stratégie est une règle qui dit, pour chaque état et chaque soir, combien de lineups engager. Elle est choisie pour maximiser le gain espéré jusqu'à la fin de l'édition. Trois comportements en découlent :

- **Jouer pour passer :** la lineup a une chance réelle, on l'engage.
- **Attendre :** un soir nettement meilleur est proche, et la vie vaut plus que le jour perdu.
- **Brûler les vies :** le palier est hors de portée ou trop lent à franchir. Chaque jour passé dessus est un jour sans gain : on engage plusieurs lineups le même soir (jusqu'à 4) pour tenter sa chance une dernière fois et redescendre au palier 1, où les récompenses des paliers 1 à 4 se regagnent.

Un tour complet des paliers 1 à 4 rapporte 40 gemmes et 7 000 essences. Le nombre de tours possibles d'ici la fin de l'édition est donc une grandeur centrale, au même titre que la chance de toucher les 100 € ou les 1 000 €.

**État et décision.** L'état est le triplet (jours restants d, palier k, vies restantes v). La décision du soir est le nombre n de lineups engagées, de 0 à min(4, v). Avec des lineups de probabilités q₁ à qₙ, la probabilité de franchir le palier ce soir est :

```latex
P_n = 1 - \prod_{i=1}^{n} (1 - q_i)
```

**Valeur.** On note V(d, k, v) le gain espéré restant. Elle se calcule en remontant le temps depuis la fin de l'édition, où V(0, k, v) = 0 :

```latex
V(d, k, v) = \mathbb{E}\left[\max_{0 \le n \le \min(4, v)} \Big( P_n \cdot \big(r_k + V(d-1, k+1, 4)\big) + (1 - P_n) \cdot V(d-1, k, v-n) \Big)\right]
```

- r_k est la récompense du palier k, convertie en euros.
- Zéro vie ramène au bas du tableau : V(d, k, 0) = V(d, 1, 4). Après le palier 6, on repart aussi de (1, 4).
- L'espérance porte sur ce que le soir peut offrir : les probabilités q₁ à q₄ varient d'un soir à l'autre selon les matchs et les blessures.
- n = 0 correspond à « attendre ». Un n supérieur à ce que la seule chance de passer justifierait correspond à « brûler ».

Ce calcul remplace la recherche d'un gain moyen par jour constant : il tient compte de la fin de l'édition sans réglage à part. Le gain moyen par jour, V(d, 1, 4) / d, reste affiché comme indicateur.

**Seuil de réserve.** Pour une seule lineup, jouer vaut mieux qu'attendre si q dépasse :

```latex
q^*(d, k, v) = \frac{V(d-1, k, v) - V(d-1, k, v-1)}{r_k + V(d-1, k+1, 4) - V(d-1, k, v-1)}
```

Le numérateur est la valeur d'une vie, le dénominateur ce que rapporte un succès par rapport à un échec. Quand la vie ne vaut rien ou moins que rien (rester coûte plus que redescendre), le seuil tombe à zéro : c'est le signal de brûler.

**Entrées et réglages**

- **Ce que les soirs offrent :** pour chaque palier, la distribution des probabilités q₁ à q₄ observées soir après soir pour ce compte (journal de l'étape 4 ; au démarrage, les soirs de l'horizon visible). Les 3 à 4 prochains soirs sont connus et entrent dans le calcul avec leurs valeurs propres, réduites parce que les blessures ne sont pas encore connues : chacun des 5 joueurs peut être déclaré absent d'ici là (voir le risque d'absence ci-dessous). Au-delà, on tire dans la distribution, équipes sur plusieurs soirs comprises.
- **Valeur des récompenses :** tout est converti en euros, dans un fichier de configuration. La valeur de la gemme est le réglage le plus sensible : c'est elle qui arbitre entre tourner sur les paliers 1 à 4 et viser l'argent. Les gemmes achètent des packs qui améliorent la galerie, donc les probabilités futures ; cette valeur se mesure selon la méthode de la section 8. Défauts provisoires : gemme 1 €, essence 0 €.
- **Lineups qui se partagent un match :** deux lineups du même soir ne sont pas indépendantes si elles ont des joueurs dans le même match. En version 1, on applique la formule ci-dessus telle quelle et on note l'approximation.
- **Équipes sur plusieurs soirs (décidé par le joueur le 10 novembre 2026) :** une carte engagée compte sur le prochain match de son joueur, donc une équipe peut réunir des joueurs de ce soir et des 1 à 3 soirs suivants. Elle se résout au dernier match de ses 5 joueurs. Chaque soir, pour chaque compte, le modèle compare résoudre cette nuit (probabilité plus faible, vie suivante jouable demain) et engager une équipe sur 2 à 4 soirs (probabilité plus forte, résultat plus tard, risque d'absence). Il retient ce qui rapporte le plus d'ici la fin de l'édition, compte tenu du palier, des vies et de la galerie. Le temps se compte en soirs de match. Simplification de la version 1 : pendant qu'une équipe sur plusieurs soirs court, aucune autre action n'est prévue sur ce compte. Cette simplification est levée le 12 novembre 2026 par le plan des vies (section 3.5).
- **Risque d'absence :** un joueur disponible aujourd'hui peut être déclaré absent d'ici son match ; il marque alors 0. Mesuré à chaque passage sur les matchs joués du set (`historique.mesurer_absence`) : parmi les joueurs projetés à 15 points ou plus qui ont joué un match, part de ceux qui manquent le suivant, rapportée à l'écart en jours. Le 10 novembre 2026 : 67 absences sur 1 021 cas, 6,6 % par match à 2 jours d'écart, soit 3,3 % par jour. Cette mesure majore un peu le vrai risque, car certaines absences étaient annoncées à l'avance et l'outil écarte déjà les joueurs douteux. Depuis le 12 novembre 2026, la part des absences « surprises » (joueur encore projeté au moment du match, 2,4 %) est retirée de cette mesure, car elle figure déjà dans la banque d'écarts avec un score de 0 : 2,0 % par jour au lieu de 3,1 %. `config.yaml` permet d'imposer une valeur. La probabilité d'une équipe est calculée exactement sur les combinaisons de joueurs présents.
  - **Back-to-back (13 novembre 2026) :** au deuxième soir d'un back-to-back de son équipe, un joueur reçoit un risque d'absence surprise en plus : +2,1 points (projection sous 35 : 4,3 % d'absences contre 2,1 % sinon) ou +0,6 point (35 et plus : 2,7 % contre 2,1 %), mesuré sur 11 000 matchs de la saison 2025-26.
  - **Projections lues à l'avance (13 novembre 2026) :** une équipe sur plusieurs soirs est choisie avec des projections lues 1 à 3 jours avant le match. `avance.py` note à chaque passage ces projections et les compare à la projection finale une fois le match joué. Par jour d'avance, l'écart moyen corrige la moyenne et l'écart-type s'ajoute à la dispersion du joueur, à partir de 300 mesures. Affiché sur la page (🔭).
- **Hypothèses vérifiées le 13 novembre 2026 (saison 2025-26) :** aucune corrélation entre joueurs d'un même match (coéquipiers −0,03, adversaires −0,01) ni d'« effet soir » commun aux matchs d'une nuit ; les chances des équipes choisies par l'optimiseur se réalisent jusqu'à 240 points (69/69 %, 35/34 %, 12/10,5 %) ; mélanger la projection Sorare à la moyenne récente ne gagne qu'environ 1 % d'erreur, la projection reste seule.
- **Cartes déjà engagées :** elles ne sont pas lisibles sans connexion (section 4). L'outil suppose que toutes les cartes sont libres au moment de la décision et l'indique à l'écran.
- **Fin d'édition :** le 6 janvier 2027, dernier match à 03:00 UTC. Un palier qui ne peut plus être franchi avant la fin ne vaut rien ; le calcul le traite sans cas particulier.

### 3.4 Ce que le modèle doit reproduire

- Paliers 1 et 2 : résoudre cette nuit, la vitesse prime. Une équipe sur plusieurs soirs n'y est retenue que si elle apporte beaucoup plus qu'elle ne coûte en temps.
- Paliers 4 et 5 : une équipe sur plusieurs soirs devient la règle quand elle double la probabilité (relevé du 10 novembre sur le compte A, palier 4 : 4,2 % cette nuit, 11,4 % sur 4 soirs, risque d'absence compris).
- Paliers 5 et 6 : une probabilité faible est la situation normale, pas une anomalie. Le modèle ne doit ni attendre sans fin un soir qui ne viendra pas, ni gaspiller les vies un soir quelconque : il choisit les meilleurs soirs proches, puis redescend.
- Plus la gemme vaut cher, plus le modèle brûle vite ses vies aux paliers 5 et 6. À gemme nulle, il attend davantage. Ce sens de variation doit se retrouver.
- À l'approche de la fin de l'édition, les seuils baissent : une vie non jouée ne vaut plus rien.
- Sur le premier compte lu (10 novembre 2026), les ordres de grandeur du meilleur soir sont 96 %, 73 %, 34 %, 8 %, 0,8 % et 0,1 % pour les paliers 1 à 6. Une stratégie qui prévoit de franchir souvent le palier 5 sur ce compte est fausse.
- Si le modèle sort autre chose, c'est un signal d'erreur à examiner avant toute mise en service.

### 3.5 Le plan des vies (décidé par le joueur le 12 novembre 2026)

**Principe.** Pour l'état lu dans Sorare, l'outil ne décide plus « ce soir seulement » : il construit un plan complet des vies libres sur les 4 prochains soirs de match. Un plan est un ensemble d'équipes, chacune avec son soir de départ et son soir de résultat : équipes résolues dans la nuit, équipes sur 2 à 4 soirs, en parallèle ou étalées, et vies gardées. Seules les équipes qui partent ce soir sont à faire ; le reste du plan est recalculé à chaque passage avec les nouvelles projections.

**Règles prises en compte.**

- Une carte compte sur le prochain match de son joueur après l'engagement, et reste bloquée jusqu'au résultat de son équipe, même si son match est joué. Deux équipes qui se chevauchent dans le temps n'ont jamais la même carte. Bloquer une star dans une équipe sur trois soirs lui fait rater ses matchs suivants pour les autres équipes.
- Deux cartes du même joueur peuvent être dans deux équipes. Leurs résultats sont alors liés : le plan est évalué sur une simulation commune (20 000 tirages) où un même joueur a le même score dans toutes les équipes où il figure.
- Dès qu'une équipe passe le palier, les autres équipes du plan deviennent sans objet. Une équipe ratée coûte une vie ; sans vie, retour au palier 1.

**Note d'un plan.** Le gain espéré d'ici la fin du set, avec la valeur du jeu V de la section 3.3 : un succès au soir s rapporte r_k + V(s+1, k+1, 4) ; si tout le plan échoue, les vies non utilisées reprennent dès le soir qui suit le dernier départ prévu (une équipe longue ne gèle pas le compte). Cette note équilibre d'elle-même les trois forces en jeu :

- **la vitesse** : V baisse avec le temps, un palier passé cette nuit vaut plus qu'un palier passé dans trois soirs ;
- **la valeur réelle du palier** : passer le palier 3 vaut peu en soi, l'essentiel est d'avancer vers les paliers 5 et 6 ;
- **la chance** : plus d'équipes, plus de chance de passer, mais chaque vie engagée manque ensuite.

Si une nuit suffit, le plan la choisit ; une équipe sur plusieurs soirs n'est retenue que si elle rapporte plus qu'elle ne coûte en temps. Une équipe n'est proposée que si elle améliore la note : sinon, la vie est gardée.

**Plafond.** À côté du plan, l'outil calcule la meilleure chance de passer le palier sur les 4 soirs en jouant toutes les vies, sans regarder le temps. L'écart entre le plan et le plafond montre ce qu'on laisse volontairement pour aller plus vite ou garder des vies.

**Blessures.** Le risque d'absence mesuré (section 3.3) s'applique à chaque joueur selon l'écart en jours. Un joueur douteux aujourd'hui est écarté ce soir, mais compté les soirs suivants avec 30 % d'absence : les blessures du jour ne doivent pas figer le plan.

**Équipes déjà en jeu (ajouté le 12 novembre 2026).** Les équipes saisies dans la page et pas encore résolues entrent dans le plan avec leur chance actuelle : elles ne coûtent pas de vie, comptent dans la chance de passer, et leurs cartes restent bloquées jusqu'à leur résultat (puis redeviennent libres pour les soirs suivants).

**Recherche (jusqu'au 13 novembre 2026, voir plus bas).** Gloutonne : on ajoute une à une l'équipe (soir de départ et durée quelconques, cartes libres sur sa période) qui améliore le plus la note, tant qu'il reste des vies et que la note monte. Pour chaque soir de départ et chaque durée, les 6 meilleures équipes sont essayées : la plus forte seule n'est pas toujours celle qui complète le mieux les autres. Environ 15 secondes par compte ; le plafond se calcule avec la seule meilleure équipe.

**Cas du 12 novembre 2026, palier 3, 4 vies.** Ancien conseil, Marie : une équipe cette nuit à 7,7 %. Plan : deux équipes sur deux soirs, 42,8 % de passer, deux vies gardées ; plafond 71,5 % avec 4 équipes. Martin : deux équipes sur deux soirs, 63,5 %, deux vies gardées ; plafond 86,1 %.

**Un seul moteur (12 novembre 2026).** Le plan est la seule source de décision : conseil de l'état lu, équipes en jeu, état choisi à la main, tableau « avec un autre nombre de vies ». Pour les équipes en jeu, toutes les combinaisons sont notées : garder ou annuler chaque équipe en cours (annulée, sa vie reste perdue, ses cartes se libèrent), garder ou refaire les équipes en attente (sans coût). Un changement n'est conseillé que s'il relève la note d'au moins 0,2 %. Une option rapide (tout résolu cette nuit) est montrée quand le plan prévoit des équipes sur plusieurs soirs. Les plans B des joueurs douteux sont retirés : le plan compte déjà les douteux avec leur risque. Pour les 24 états, la recherche est simple (la meilleure équipe par départ et durée), environ 10 secondes par compte.

**Valeur des états.** La valeur V de la section 3.3, qui note les plans, connaît désormais une action parallèle : la meilleure lineup de la nuit et, avec d'autres joueurs, une équipe sur plusieurs soirs. Si la nuit passe, palier suivant le lendemain ; sinon on attend l'équipe longue, avec deux vies de moins. Pendant qu'une équipe longue court, V ne prévoit toujours rien d'autre : c'est une valeur prudente, le plan décide des vraies équipes.

**Tout le calendrier connu (13 novembre 2026).** Sorare projette chaque match jusqu'à 8 jours à l'avance, y compris le 2e, 3e ou 4e match d'un même joueur. Le plan voit donc 8 soirs (équipes de 1 à 4 soirs chacune) au lieu de 4. Raison : avec 4 soirs, les vies gardées étaient notées par V, qui ne sait pas jouer deux équipes sur plusieurs soirs en même temps et compte ~13 % par vie au palier 4, quand la galerie de Martin fait 20 à 25 % avec une équipe sur deux soirs. Le plan brûlait alors une vie pour une équipe à 4 % plutôt que de la garder pour deux équipes en parallèle trois soirs plus tard. Avec 8 soirs, il compare directement aux vraies équipes de la semaine : il ouvre plus loin quand le palier est dur, et joue tout de suite quand ce soir est le meilleur moment.

- Recherche en faisceau à la place de la recherche gloutonne : à chaque étape, les 4 meilleurs plans partiels reçoivent chacune des équipes possibles, et le meilleur plan vu à n'importe quelle étape est retenu (garder des vies en fait partie). Pour les 24 états, l'option rapide et le plafond, recherche simple.
- Une carte compte toujours sur le prochain match de son joueur après l'engagement : une équipe prévue dimanche prend le prochain match de chaque joueur après dimanche matin.
- Projection lue plusieurs jours avant le match : sa dérive est mesurée jour par jour de 1 à 7 jours (`avance.py`). En attendant 300 mesures par jour, écart-type ajouté de 3 × √jours points, sans biais (prudent).
- Vie gardée : le plan a essayé toutes les vraies équipes des 8 soirs (cartes vraiment libres, projections lointaines prudentes) ; une vie qu'il garde n'est donc comptée qu'après ces 8 soirs. Avant, elle était comptée dès le lendemain du dernier départ, toute la galerie libre et sans prudence : elle valait plus qu'une vraie équipe à 29 % et le plan gardait des vies à tort (relevé par le joueur sur Martin le 13 novembre).
- Une équipe dont aucun joueur ne joue le soir de départ est proposée le soir de son premier match (projections et blessures plus fraîches, veille à la bonne heure).
- Le journal et la valeur V gardent 4 soirs détaillés. Passage de 3 comptes : ~290 s (contre ~275 s).
- Cas du 13 novembre, Martin, palier 4, 4 vies : ancien plan, 3 équipes ce soir dont une à 4 %, 1 vie gardée ; nouveau plan, une équipe à 25 % ce soir, une à 16 % samedi, puis 30 % lundi et 29 % mardi-mercredi : 68 % de passer sur la semaine (plafond 68,6 %).

**Budget de soirs par palier (décidé par le joueur le 13 novembre 2026).** Chaque palier est un jeu dans le jeu : 4 vies, une cible, et le temps qu'on s'accorde.

- Chaque lundi (`budgets.py`), pour chaque compte et chaque palier : meilleure chance de passer avec 4 vies en T soirs (T = 1 à 8), toutes combinaisons d'équipes, sur la galerie entière et les 8 soirs à venir. Le set entier est ensuite résolu par programmation dynamique : W[k][n], gain espéré au palier k avec n soirs restants (4 vies neuves), et budget optimal par palier.
- À chaque passage, pour l'état réel du compte (vies, équipes en jeu, cartes libres) : courbe du palier en cours sur T = 1 à 8 soirs (plan de chance maximale pour chaque T), notée p(T) × (récompense + W[palier suivant]) + (1 − p(T)) × W[palier 1], aux soirs restants après passage ou échec. Le plan est celui du budget le mieux noté. Les équipes en jeu (garder, refaire, annuler) sont jugées de la même façon. Sans `budgets.json`, ancienne notation par V.
- 13 novembre (après le retrait de la compression de la queue) : budgets de Martin 2 · 1 · 2 · 6 · 8 · 8 soirs (paliers 1 à 6), 116 € espérés depuis le palier 1, 0,57 passage du palier 5 (contre ~0,24 avec V). « 8 soirs partout » : 61 € ; « 3 soirs partout » : 26 €. William et Marie : ~7 €, 0,05 passage du palier 5. Hypothèse : la semaine qui vient est représentative des suivantes.
- Coût : ~350 s par passage des 3 comptes ; ~8 min le lundi.

**Garde-fous (13 novembre 2026).** Avant publication, le passage vérifie le plan de chaque compte (`controles.py`) : équipe faible (sous 10 % et sous 40 % de la meilleure du plan) ; équipe proposée un soir où aucun de ses joueurs ne joue ; plus de 16 étoiles ; joueur forfait ; 5 joueurs différents ; carte dans deux équipes en même temps sans doublon dans la galerie (équipes en jeu comprises) ; équipe d'un palier franchi encore suivie. Une anomalie s'affiche « ⚠️ Plan à vérifier » sur la page et dans le journal du passage. Chaque contrôle a son test (mauvais cas détecté, bon cas accepté).

**Page (13 novembre 2026, décidé par le joueur).** La stratégie interne reste dans la boîte noire : la page montre le conseil du soir, les équipes en jeu avec leur verdict, les équipes à créer ce soir, la squad et le joueur du jour. Plus de budget, de courbe, de plafond, d'équipes des soirs suivants, de valeur des cartes ni de bilan.

**Calibrage.** À chaque passage, le journal compare les passages annoncés aux passages réels (3 comptes ensemble). À partir de 10 soirs résolus, la banque d'écarts est décalée de d écarts-types (au plus ±0,3) pour que les lineups du journal, recalculées avec leurs projections d'avant-match, annoncent autant de passages qu'il y en a eu. Avant, le calibrage est seulement affiché. Le 12 novembre : 2 soirs, 31 passages annoncés pour 44 réels ; même décalé de +0,3, le modèle n'expliquerait pas cet écart, signe de deux bons soirs plus que d'un défaut.

### 3.6 Valeur des cartes, des packs et de la gemme (ajouté le 12 novembre 2026)

Les cartes du set sont des communes : elles ne s'achètent pas sur le marché, elles viennent des packs. Chaque lundi, `valeur_cartes.py` mesure pour chaque compte ce qu'ajouterait au gain espéré d'ici la fin du set, depuis l'état lu :

- **chaque joueur manquant utile** : on l'ajoute à la galerie (carte standard), on rejoue les offres des soirs passés et à venir, on recalcule la stratégie. Un joueur pour qui le compte possède déjà 4 cartes aussi peu chères en étoiles et mieux projetées est compté à 0 (environ 25 joueurs recalculés par compte) ;
- **chaque achat de packs** : emplacement par emplacement, valeur moyenne d'une carte du niveau tiré (tirage uniforme parmi les joueurs du niveau) ;
- **la gemme** : point fixe sur le meilleur achat en gemmes, car un pack rapporte aussi des gemmes.

Premier relevé, le 12 novembre 2026 : gemme à 0,024 € (William, Marie) et 0,015 € (Martin) ; un pack or vaut 0,75 à 1,2 €. Wembanyama ajouterait 8 à 12 € d'espérance selon le compte, mais il y a 4 joueurs à 5 étoiles sur 542 et 1,5 % de 5 étoiles par emplacement d'un pack or. La valeur de 0,02 € de `config.yaml` est confirmée.

## 4. Données

Tout vient de l'API GraphQL de Sorare (`https://api.sorare.com/graphql`), en lecture seule et sans connexion. L'étape 1 l'a vérifié le 10 novembre 2026 sur un compte de 344 cartes, avec le script `faisabilite.py`.

| Donnée | Usage | Statut (vérifié en anonyme) |
| --- | --- | --- |
| Cartes Set NBA d'un compte (par identifiant public) | Galerie du jour | Lisible : `user.cards`, pages de 50 |
| Édition de chaque carte | Bonus de score | Lisible : `cardEditionName` et `skinEdition.bonus` |
| Étoiles de chaque joueur | Contrainte des 16 étoiles | Lisible : `gameplayTierStars(gameMode: SET)` |
| Projection Sorare par match | Moyenne du modèle | Lisible, match par match : `anyGame.playerGameScores.projectedScore` |
| Date et heure des matchs | Choix du soir | Lisible : `cardSet.currentSet.competitionGames`, fenêtre de 2 jours |
| 15 derniers scores du joueur | Dispersion | Lisible : `rawPlayerGameScores` (matchs non joués vides) |
| Tous les matchs passés du joueur | Dispersion (82 derniers matchs officiels) | Lisible : `anyPlayer { allPlayerGameScores }` par pages de 50, un joueur par requête ; `anyGame.so5Fixture` vide = présaison ou All-Star Game |
| Statut de blessure ou d'incertitude | Exclusion des douteux | Lisible : `activeInjuries.status`, valeurs `OUT`, `GTD` (« DMM » à l'écran), `OFS` |
| Palier et vies en cours du compte | Présélection de l'état | Lisible : `user.setBoard(mode: CAREER).steps` ; la saisie manuelle reste possible pour corriger |
| Cartes engagées dans une lineup | Disponibilité | **Non lisible** sans connexion |

**Contraintes constatées**

- L'introspection est refusée. Le schéma complet est publié à `https://api.sorare.com/graphql/schema` : s'y référer plutôt que de deviner les noms de champs.
- Complexité maximale de 500 par requête, 50 cartes par page, un seul match par requête. Le champ `totalCount` coûte à lui seul environ 1 500 : ne pas l'utiliser.
- Un passage coûte 17 requêtes par compte et une requête par match de l'horizon (31 pour 4 jours), ces dernières étant communes aux trois comptes. Mesuré : 48 requêtes en 20 secondes pour un compte.
- Ne pas lire la « projection de la prochaine Game Week » d'un joueur : elle ne porte pas forcément sur son prochain match.
- Respecter les limites de débit : pause entre requêtes, nouvelle tentative avec attente croissante en cas d'erreur 429. Aucune erreur 429 rencontrée à 0,3 seconde de pause ; la limite exacte n'est pas connue.

**Si l'accès anonyme ne suffit plus** (non nécessaire à ce jour)

- Sorare délivre des clés d'API sur demande, qui relèvent les limites. La clé irait dans les secrets du dépôt GitHub, jamais dans le code.
- Ne jamais stocker de mot de passe ni de jeton de session d'un compte.
- OAuth (« Se connecter avec Sorare ») : à vérifier dans la documentation de l'API, il faut a priori demander des identifiants d'application à Sorare. Un passage planifié sans personne devant l'écran suppose alors de conserver un jeton de renouvellement dans les secrets du dépôt, ce qui est plus lourd et plus sensible. À n'envisager que si les deux autres voies échouent.

**Configuration**

Un fichier `config.yaml` porte les alias des 3 comptes (leurs identifiants publics restent dans les secrets du dépôt), les valeurs des récompenses, la décote par jour et l'horizon en jours.

## 5. Architecture

Un script Python tourne trois fois par jour sur GitHub Actions et publie une page web statique, lue sur téléphone. Il n'y a ni serveur, ni base de données, ni appel à une IA à l'exécution.

1. **Collecte** (`collecte.py`) : lit la galerie de chaque compte et les données joueurs via l'API Sorare.
2. **Calcul** (`modele.py`) : applique la section 3 et produit, par compte, par palier et par nombre de vies, la décision et les lineups.
3. **Sortie** (`donnees.json`) : un seul fichier, horodaté, lu par la page.
4. **Journal** (`journal.csv`) : une ligne par compte, par palier et par soir avec la meilleure probabilité calculée, puis le score réel une fois les matchs joués. Il alimente le calibrage et le calcul des seuils.
5. **Page** (`index.html`) : statique, sans dépendance lourde, publiée par GitHub Pages et installable sur l'écran d'accueil du téléphone (manifeste d'application web).

**Passages planifiés (heure de Paris)**

| Heure | Jours | Rôle |
| --- | --- | --- |
| 08:00 | Tous les jours | Galerie du jour, résultats de la nuit versés au journal |
| 18:00 | Tous les jours | Projections et statuts mis à jour |
| 22:30 | Soirs de lundi, mardi et mercredi | Dernier passage, à l'heure du coucher en semaine |
| 00:30 | Soirs de jeudi, vendredi, samedi et dimanche (donc dans la nuit qui suit) | Dernier passage, plus proche des premiers matchs |

**Veille de dernière minute (ajoutée le 13 novembre 2026)**

- Une équipe se fige au premier match de ses joueurs, et les absences définitives tombent souvent 30 à 60 min avant le match. Chaque passage note (`veille.py`) l'heure de veille de chaque équipe qui peut encore changer : 30 min avant son premier match, pour les équipes saisies en attente et les équipes proposées pour la nuit.
- Un robot Cloudflare (`worker/veille.js`, toutes les 5 min, gratuit) lit ces heures dans le stockage des équipes et relance le calcul du compte ~6 min avant, pour que la page soit à jour à l'heure de veille. Plusieurs comptes au même moment : un seul calcul de tous les comptes.
- La page signale sur l'équipe concernée le joueur forfait, incertain ou projeté à 0, et dit s'il est encore temps de la modifier. Pas de notification : alerte sur la page seulement (choix du 13 novembre).
- Les passages fixes de fin de soirée sont réduits à un par nuit (22:47 en semaine, 00:13 du jeudi au dimanche) : la veille les complète.

- La planification de GitHub est en UTC et peut partir avec retard : prévoir aussi un déclenchement manuel, et afficher l'heure du dernier calcul sur la page.
- Les week-ends, certains matchs débutent en soirée, heure de Paris : le passage de 18:00 doit le signaler.

**Confidentialité**

- Les identifiants des comptes vont dans les secrets du dépôt. Ils n'apparaissent ni dans le code, ni dans `donnees.json`, ni sur la page, où les comptes portent un alias (« Compte A », « Compte B »).
- La page demande aux moteurs de recherche de ne pas l'indexer. Son adresse reste accessible à qui la connaît.
- À vérifier : GitHub Pages sur un dépôt privé suppose une formule payante. À défaut, dépôt public avec les précautions ci-dessus.

**Technique**

- Python 3.12, `requests`, `numpy`, `scipy`. Tests avec `pytest`.
- Le modèle est une fonction pure : mêmes données d'entrée, même sortie. Il se teste sans réseau, sur des données enregistrées.
- Durée visée : moins de 2 minutes par compte et par passage.

## 6. Écran mobile

Une seule page, pensée pour un téléphone tenu d'une main : on choisit le compte, on touche son palier et ses vies, et la décision s'affiche. Tout est précalculé pour les 24 états possibles (6 paliers × 4 vies), donc l'affichage est instantané et fonctionne hors connexion après chargement.

**De haut en bas**

1. **Compte :** onglets par alias. Heure du dernier calcul, en rouge si elle date de plus de 12 heures.
2. **État :** deux rangées de boutons, palier (1 à 6) et vies restantes (1 à 4), présélectionnées sur l'état lu dans Sorare au dernier calcul. Un choix manuel est mémorisé par compte sur l'appareil.
3. **Décision :** un bandeau « Jouer ce soir », « Attendre » ou « Brûler les vies », avec le nombre de lineups à engager, la probabilité de franchir le palier ce soir, le seuil de réserve et une phrase de raison (par exemple « meilleur soir d'ici 4 jours » ou « redescendre rapporte plus que rester »).
4. **Lineups à engager :** pour chacune, 5 cartes avec le joueur, l'adversaire, l'heure du match en heure de Paris, les étoiles, la projection bonus inclus et l'édition. En pied : total d'étoiles, total projeté, cible. Rappel : l'outil ne sait pas quelles cartes sont déjà engagées.
5. **Autres lineups du soir :** celles que la stratégie ne retient pas, repliées, avec leur probabilité.
6. **Stratégie du compte :** gain espéré d'ici la fin de l'édition, gain moyen par jour, nombre de tours des paliers 1 à 4 attendus, chance de toucher au moins une fois le palier 5 et le palier 6.
7. **Soirs suivants :** une ligne par soir sur 3 à 4 jours, avec la meilleure probabilité décotée et le nombre de matchs.
8. **Joueurs douteux :** liste des joueurs exclus pour statut incertain, avec ce que deviendrait la probabilité s'ils jouaient.

**Règles d'affichage**

- Texte lisible sans zoom, boutons d'au moins 44 px, aucun défilement horizontal, thème clair et sombre.
- Les probabilités sont affichées en pourcentage entier. Sous 1 %, afficher « < 1 % ».
- Aux paliers 1 à 3, si une lineup dépasse 90 %, ne pas afficher les soirs suivants : ils n'apportent rien.
- Aucune action vers Sorare depuis la page, hormis un lien d'ouverture de l'application.

## 7. Étapes de réalisation

Six étapes, dans cet ordre. Ne pas passer à la suivante tant que le critère de validation n'est pas rempli, et s'arrêter pour rendre compte à la fin de chacune.

| Étape | Livrable | Critère de validation |
| --- | --- | --- |
| 1. Faisabilité des données | Script qui lit la galerie Set NBA d'un compte et, pour chaque carte, les champs de la section 4 | Le nombre de cartes lues égale celui affiché dans Sorare ; 10 cartes tirées au hasard ont les bonnes étoiles, édition et projection |
| 2. Probabilité d'une lineup | Fonction qui renvoie q pour 5 cartes et une cible | Tests unitaires ; résultat conforme à une simulation à 1 000 000 de tirages, à 1 point près quand q dépasse 10 % et à 25 % près en valeur relative en dessous ; comparaison chiffrée entre la loi normale et un tirage dans les scores réels pour les cibles 270 et 290 |
| 3. Recherche de la meilleure lineup | Les 4 meilleures lineups par soir sous 16 étoiles, sans joueur commun, pour les 6 cibles | Identique à la force brute sur 40 cartes ; moins de 2 minutes sur 400 cartes |
| 4. Journal et calibrage | Journal alimenté à chaque passage, rapport de calibrage | Le journal se remplit à chaque passage (suffit pour continuer). Contrôle différé après 2 semaines : les lineups annoncées à 20 % passent entre 10 % et 30 % du temps ; sinon corriger la dispersion |
| 5. Stratégie du compte | Pour les 24 états : nombre de lineups à engager ce soir, seuil de réserve, gain espéré d'ici la fin de l'édition | Le modèle reproduit les comportements de la section 3.4 ; une simulation de 10 000 éditions jouées avec la stratégie retrouve le gain espéré calculé, à 5 % près |
| 6. Page et planification | Page mobile, trois passages par jour, déclenchement manuel | La page s'ouvre sur téléphone, s'installe sur l'écran d'accueil et affiche un calcul de moins de 12 heures |

**À la fin de l'étape 1, rendre compte de ce qui suit avant de continuer**

- Ce qui est lisible en anonyme et ce qui ne l'est pas.
- Le nombre de requêtes par compte et le temps total.
- Les valeurs réelles de q de la meilleure lineup du soir pour les paliers 4, 5 et 6. Si elles sont sous 3 % au palier 6, le dire clairement : l'intérêt de tout l'outil est à réévaluer.

**Résultat de l'étape 1 (10 novembre 2026) :** validée, 344 cartes lues sur 344 et 10 cartes contrôlées conformes. Estimation provisoire de q ce soir-là : 7,8 % au palier 4, 0,8 % au palier 5, 0,1 % au palier 6. Réévaluation faite avec le joueur : l'outil garde son intérêt, mais son but devient la stratégie de gain sur la durée du set (sections 1 et 3.3), où les paliers 5 et 6 sont des tentatives à faible probabilité entre deux tours des paliers 1 à 4.

**Résultat de l'étape 2 (10 novembre 2026) :** 25 tests passent ; la formule normale et la convolution sont conformes à une simulation à un million de tirages pour les 6 cibles. Sur la lineup de l'étape 1, la distribution réelle donne 3,8 % au palier 4, 0,36 % au palier 5 et 0,05 % au palier 6, contre 7,8 %, 0,78 % et 0,10 % avec la formule normale. Réserve : 10 soirs de recul seulement ; un contrôle sur des lineups tirées au hasard dans le passé situe la réalité entre les deux méthodes, sans pouvoir trancher à mieux qu'un facteur 2. `scipy` n'est pas utilisé : `numpy` et la bibliothèque standard suffisent.

**Résultat de l'étape 3 (10 novembre 2026) :** la recherche (sac à dos sur une grille de lambda, puis échanges d'un ou deux joueurs) donne le même résultat que la force brute sur 40 cartes dans les 312 cas essayés, galeries réelles et inventées, pour les 6 cibles. Sur 400 cartes : 12 secondes pour 6 cibles et 4 lineups. Sur le compte réel : 2 secondes pour 4 soirs. La recherche maximise la formule normale corrigée du biais et de la dispersion mesurés à l'étape 2 ; le q affiché est recalculé avec la distribution réelle. Le script `lineups.py` est la livraison intermédiaire ci-dessous. Constat : la deuxième lineup d'un soir est déjà 2 à 10 fois moins probable que la première, et les suivantes davantage ; engager 4 lineups sert surtout à redescendre.

**Résultat de l'étape 4 (10 novembre 2026) :** `passage.py` enchaîne relevé des matchs joués, lecture des comptes, calcul et journal : 54 requêtes et 25 secondes pour un compte. `journal.csv` reçoit 96 lignes par compte et par passage (4 soirs, 6 paliers, 4 lineups), remplacées tant que le soir n'a pas commencé, puis complétées du score réel. Deux passages de suite ne créent aucun doublon. `donnees/etoiles.csv` note les changements d'étoiles. Le contrôle différé à deux semaines reste à faire avec `calibrage.py`. En attendant, un contrôle rétrospectif sur les 10 soirs déjà joués (240 lineups rejouées avec la galerie du compte 1) donne 36 passages réels pour 38,3 annoncés avec la distribution réelle, contre 53,2 annoncés par la formule normale ; les lineups annoncées entre 15 % et 30 % sont passées 21 % du temps. La méthode retenue à l'étape 2 est confirmée, sous réserve des limites de ce contrôle (galerie et étoiles d'aujourd'hui appliquées au passé).

**Résultat de l'étape 5 (10 novembre 2026) :** `strategie.py` calcule la valeur des 24 états en remontant depuis la fin de l'édition, `conseil.py` l'affiche. 82 tests passent. Les comportements de la section 3.4 sont reproduits : jeu immédiat aux paliers 1 à 3, davantage de vies engagées en haut quand la gemme vaut plus cher, seuils qui tombent à zéro le dernier soir. La simulation de 10 000 éditions retrouve le gain calculé à 5 % près, ou à 3 erreurs-types près quand le gain tient surtout à l'événement rare du palier 5. Sur le compte 1, avec 47 soirs restants : environ 45 gemmes, 40 000 essences, 1 € d'espérance en euros, 0,5 palier 4 franchi et 1 % de chance de toucher le palier 5. Le goulot est le palier 4 (3,7 % en moyenne, 7 % les meilleurs soirs), pas le palier 5. `valeur_gemme.py` chiffre la gemme par ouvertures de packs simulées : environ 0,02 à 0,03 € sur ce compte (pack or), 0,01 € en packs argent, et une essence environ 0,00003 € hors missions de collection. À cette valeur, la stratégie attend les meilleurs soirs aux paliers 5 et 6 ; elle ne brûle les vies en haut qu'à partir d'une gemme autour de 0,20 €. Non modélisé : les missions de collection, les essences des paliers 5 et 6, les cartes déjà engagées.

**État de l'étape 6 (10 novembre 2026) :** construite, pas encore en ligne. `passage.py` écrit `site/donnees.json` pour les 24 états de chaque compte (45 secondes par compte). La page `site/index.html` a été vérifiée dans un navigateur en largeur de téléphone (375 px) : aucun défilement horizontal, boutons d'au moins 44 px, thèmes clair et sombre, choix d'état mémorisé, manifeste et icônes présents, copie hors connexion. La planification est dans `.github/workflows/passage.yml`, la marche à suivre dans `README.md`. Restent à faire, avec un dépôt GitHub : le premier passage automatique, l'ouverture sur un vrai téléphone et l'installation sur l'écran d'accueil. Écarts assumés par rapport à la section 6 : les probabilités sous 10 % sont affichées avec une décimale (aux paliers 4 à 6 tout se joue sous 10 %), et la page est publiée depuis le dossier `site/` seul, pour que le code et le journal ne soient pas servis avec elle.

**Équipes sur plusieurs soirs (10 novembre 2026) :** ajoutées au modèle, à la stratégie, au journal (colonne `soirs`) et à la page. 93 tests passent. Sur les 3 comptes, le passage dure 155 secondes (90 requêtes). Gain espéré d'ici la fin, gemme à 0,02 €, compte A au palier 4 avec 1 vie : 4,06 € avec ces équipes contre 2,04 € sans, la chance de toucher le palier 5 passant de 1,2 % à 3,2 %. Le compte B (Jokić) est de loin le mieux placé : environ 22 % de chance de toucher le palier 5 au moins une fois d'ici la fin. Ces chiffres reposaient sur 2 % d'absence par jour ; le risque est désormais mesuré à chaque passage (3,3 % par jour le 10 novembre).

**Mode Squad (ajouté le 11 novembre 2026) :** chaque jour, de 8 h à 8 h (heure de Paris), chaque compte aligne une équipe de 5 joueurs, 16 étoiles au plus ; la squad de 10 membres garde ses 3 meilleures équipes de la journée pour atteindre un palier. Indépendant du Hot Streak : les mêmes cartes peuvent servir aux deux. Les 3 comptes sont dans la même squad. La fiche donne, pour chaque compte, l'équipe au meilleur total attendu de la prochaine journée (sac à dos exact, projections corrigées de l'écart moyen réel). Non lisible sans connexion : le tableau Squad (cibles, récompenses, scores des autres membres). Raffinement possible : viser la chance d'être dans les 3 meilleures plutôt que le total attendu.

**Défi quotidien « +7 » (ajouté le 11 novembre 2026) :** chaque jour, choisir un joueur qui marque au moins son L10 + 7 points, et au moins 20 points ; récompense 2 000 essences. L10 lu dans l'API (`averageScore(type: LAST_TEN_PLAYED_SO5_AVERAGE_SCORE)`, la moyenne affichée par Sorare). Pour chaque compte, la fiche classe ses joueurs de la journée par chance de réussir : projection Sorare et distribution réelle des écarts (absences comprises), bonus d'édition non compté. Les meilleurs candidats sont en général ceux dont la projection dépasse nettement le L10 (rôle qui vient de changer). Hypothèse : le joueur choisi doit être une carte du compte ; si n'importe quel joueur est permis, le classement peut porter sur toute la NBA.

**Présentation (11 novembre 2026) :** la fiche s'ouvre sur un tableau « ce soir en un coup d'œil » (Hot Streak, Squad, défi +7 par compte, pastilles de couleur), puis l'état des troupes, puis une section par compte ; les détails sont repliés.

**Équipes en jeu et arbitrage (11 novembre 2026) :** les équipes engagées se saisissent dans la page (« Je l'ai faite », ou composition avec la galerie et le jour d'engagement), gardées par un service Cloudflare protégé par le mot de passe. À chaque passage, le robot les suit (score, reste à faire, chance de passer), retire leurs cartes des conseils, et arbitre : pour chaque combinaison d'équipes en cours gardées ou annulées, il refait au mieux les équipes en attente (ou une nouvelle avec une vie libre) et retient celle qui maximise la chance qu'au moins une équipe passe le palier. Un changement n'est conseillé que s'il rapporte au moins 0,5 point. Règles confirmées par le joueur : modifier une équipe en attente ne coûte pas de vie ; annuler une équipe en cours coûte sa vie et libère ses 5 cartes. Limite : le temps n'est pas compté dans l'arbitrage.

**Livraison intermédiaire utile**

Dès l'étape 3, un script en ligne de commande qui affiche les meilleures lineups du soir par palier est déjà utilisable. Le livrer tel quel, sans attendre la page.

## 8. Hors périmètre et points ouverts

La version 1 s'arrête à la recommandation : aucune action automatique sur Sorare, aucun modèle de projection maison, pas de marché ni d'achat de cartes.

**Hors périmètre**

- Soumission automatique des lineups, ou toute connexion à un compte.
- Projection maison des scores, analyse d'adversaire ajoutée à la main : la projection Sorare les intègre déjà.
- Mode football, autres compétitions NBA (Champion, Contender).
- Notifications, comptes utilisateurs, base de données.

**Points ouverts, à trancher pendant la réalisation**

- [ ] **Prioritaire.** Valeur en euros d'une gemme : le défaut de 1 € est provisoire, et c'est le réglage qui pèse le plus sur la stratégie (section 3.3). Méthode : à l'étape 3, mesurer pour chaque niveau de joueur ce qu'une carte de plus ajoute à la probabilité de franchir les paliers 5 et 6 (meilleure lineup avec et sans elle), le convertir en euros sur les cycles restants, puis pondérer par le contenu moyen d'un pack or (section 2) et diviser par 50.
- [ ] Jour et heure exacts du recalcul des étoiles dans le Set : a priori lundi et vendredi. Le journal enregistre les étoiles de chaque joueur à chaque passage, ce qui permet de le constater. Un joueur dont le rôle vient de changer reste sous-coté en étoiles jusqu'au recalcul : l'afficher comme opportunité.
- [x] Heure exacte de fin de l'édition : 6 janvier 2027 à 22:59:59 UTC, dernier match jouable à 03:00 UTC le même jour (lu dans l'API).
- [ ] Conditions d'utilisation de l'API Sorare pour un usage personnel en lecture. Documentation de l'API lue le 10 novembre 2026 (dépôt `sorare/api`) : Sorare la présente comme une plateforme ouverte aux développeurs, publie le schéma, et fixe les limites à 20 appels par minute sans connexion, 150 par minute pour les requêtes NBA, profondeur 7 et complexité 500 en anonyme. L'outil est réglé à 85 appels par minute au plus et respecte l'en-tête `Retry-After` des erreurs 429. Les conditions générales de Sorare (`sorare.com/terms_and_conditions`) n'ont pas pu être lues automatiquement : à lire par le joueur, en particulier sur l'accès automatisé et sur le fait de détenir plusieurs comptes.
- [ ] Bonus de l'édition « holo variant 2 » : l'API liste 7 éditions pour Divination, la section 2 n'en compte que 5 avec bonus. Vérifiés dans l'API : standard ×1,00, shiny ×1,05, holo ×1,10, shiny variant ×1,15. Le script lit le bonus dans l'API plutôt que dans un tableau figé.
- [ ] Cartes engagées : non lisibles sans connexion. À voir à l'usage si une saisie manuelle des cartes prises est nécessaire.
- [ ] Valeur des essences : 7 000 par tour des paliers 1 à 4. Elles achètent des packs bronze, dont les cartes font avancer les missions de collection, qui rapportent des gemmes (voir ci-dessous). Leur valeur se déduit donc de celle de la gemme : gemmes de mission gagnées par pack bronze, divisées par le prix du pack. Elle baisse à mesure que la collection se remplit (doublons) et tombe à zéro une fois les missions terminées. Le contenu du pack bronze est en section 2. Reste à lister, par compte, les joueurs manquants de chaque mission et leur niveau : un pack bronze ne donne un joueur 4 étoiles ou plus que 2 fois sur 100, donc une mission qui exige les Icons n'est pas atteignable par cette voie.
- [ ] La valeur de la gemme ne se fixe pas à la main : les gemmes ne se convertissent pas en euros, elles ne valent que par ce que les packs ajoutent aux chances de toucher les paliers 5 et 6. À l'étape 5, la calculer en simulant des ouvertures de packs sur la galerie réelle du compte et en mesurant l'écart de gain espéré en euros. D'ici là, faire tourner la stratégie pour plusieurs valeurs (0,05 €, 0,20 €, 1 €) et montrer où la décision change. Les gemmes se gardent d'un set à l'autre, les cartes non : une gemme a donc une valeur plancher, celle d'un pack ouvert au premier jour du set suivant, où les cartes servent toute l'édition. Conséquences : le résultat d'un compte s'exprime en deux quantités, euros espérés et gemmes en fin d'édition ; et passé une certaine date, garder ses gemmes vaut mieux que les dépenser. L'outil doit indiquer cette date.

**Missions de collection (relevé du joueur, compte 1, 10 novembre 2026)**

Récompenses versées une seule fois, quand la mission est complète. Elles ne se regagnent pas à chaque tour du tableau.

| Mission | Avancement | Récompense |
| --- | --- | --- |
| Collectionne des joueurs (niveau 15, le dernier) | 348 / 402 | 75 gemmes |
| Collectionne des joueurs US | 277 / 309 | 50 gemmes |
| Collectionne des pivots | 68 / 92 | 30 gemmes |
| Top 4 de la Conférence Est | 45 / 60 | 25 gemmes |
| Top 4 de la Conférence Ouest | 44 / 60 | 25 gemmes |
| Collectionne des cartes Shiny | 47 / 48 | 2 000 essences |
| Collectionne des Shiny Four Suits | 3 / 4 | 2 500 essences |
| Collectionne des cartes Holo | 9 / 18 | 1 000 essences |
| Collectionne des cartes Légendaires | 0 / 1 | 2 500 essences |
| Complète des collections | 0 / 1 | 2 500 essences |

Soit 205 gemmes encore à prendre sur ce compte dans les missions visibles, l'équivalent de 5 tours des paliers 1 à 4. La liste relevée est incomplète (missions plus bas dans l'écran).

**Points tranchés par le joueur le 10 novembre 2026**

- La projection affichée n'inclut pas le bonus d'édition : il faut l'appliquer.
- Une lineup qui valide le palier annule les autres et libère leurs cartes aussitôt.
- Il n'y a pas de « 100 Club » en NBA : rien à intégrer.
- Quatre lineups perdues le même soir font retomber au palier 1.
- Trois comptes à suivre.
- Le but est le gain total par compte sur la durée du set, rien d'autre. Les paliers en euros sont un alignement de planètes : on va le chercher sans l'attendre, en optimisant le nombre d'allers-retours qui rapportent des gemmes, quitte à redescendre vite.

**Évolutions possibles après la version 1**

- Corrélations entre joueurs d'un même match.
- Distribution à deux bosses pour les joueurs douteux, au lieu de leur exclusion.
- Comparaison de la projection Sorare avec les lignes de paris joueurs, pour repérer les écarts.
