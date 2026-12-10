# DECISIONS.md — BETA : décisions OUVERTES de Jonas

> **But** : un arbitrage de Jonas ne doit jamais vivre uniquement dans une conversation.
> Ce fichier ne contient QUE ce qui attend encore quelque chose — une réponse de Jonas, ou du
> code à écrire. Il se lit en entier en début de session, avant tout code.
>
> **Même règle de tenue qu'ARIT** (`ARIT2.0/DECISIONS.md`, règle du 17/08) : une décision
> appliquée, fermée ou abandonnée **disparaît d'ici dans la même session**, après avoir déposé
> ce qu'elle laisse de durable à sa destination pérenne (travail restant → `CHANTIERS.md`,
> piège ou mesure → les notes du dépôt). La trace des fermées est dans `git log -p -- DECISIONS.md`.
>
> **Frontière avec ARIT** (19/08) : les décisions qui portent sur **AritV1 en production**
> (levier, vétos macro, calendrier, dry-run, VPS, ablations de scores) restent dans
> `ARIT2.0/DECISIONS.md`. Celles qui portent sur **le banc et la recherche d'autres
> stratégies** sont ici. Aucune ne vit aux deux endroits.
>
> **L'état d'avancement n'est pas ici** : il est dans `CHANTIERS.md`, qui fait foi.
>
> **Rangé le 15/11/2026** : les sections closes (F1, A1, A2 et les voies C, audits, compteurs, S6,
> S8, S10, TI1, Temps 1, R13 et R14) sont dans `archives/DECISIONS_closes_2026-11-15.md`, mot
> pour mot. Un renvoi « `DECISIONS.md` § … » écrit avant cette date (code, préenregistrements
> figés, `CHANTIERS.md`) se lit désormais dans ce fichier d'archives.

---


## En attente de Jonas

Tout ce qui attend une réponse, en une table. Le détail des sections closes est dans
`archives/DECISIONS_closes_2026-11-15.md` (texte d'origine, déplacé le 15/11/2026).

| # | Objet | Depuis | Détail |
|---|---|---|---|
| **B-a** | R3 (funding) : la mesurer quand même, ou l'écarter ? | 11/09 | § B-a ci-dessous |
| **B-c** | I16 (momentum 14-60 j) en candidate n° 2 du banc de trading. Le momentum 30 j a été mesuré le 10/11 en **test invest** (MOMENTUM30_BTC), pas dans le moteur de trading : dire si cela ferme B-c | 11/09 | § B-c et § MOMENTUM30_BTC ci-dessous |
| **Gardes de ruine** | Voies C : garde quand le dénominateur d'un ratio est ≤ 0 (S8 corrigée le 15/10 ; les voies C attendent) | 15/10 | `/root/rapports/2026-10-15_ratios-denominateurs.md` (VPS) |
| **TI1** | Clore TI1 : « aucun vote ne protège mieux que le hasard ; socle, DFII10, NASDAQ, F&G non concluants en stress test » (revérifié le 21/10, 0 écart) | 21/10 | archives, § 2026-10-20 |
| **Temps 1, étape A** | Relancer avec les dates ALFRED de DEXJPUS ? Ce serait une nouvelle mesure (+14 au compteur invest) | 21/10 | archives, § 2026-10-21 |
| **Lake hors freqtrade** | Sortir le lake crypto de freqtrade (proposé le 21/10 ; touche l'invariant n° 1 de lecture d'ARIT) | 21/10 | `/root/rapports/2026-10-21_temps1-et-marches.md` (VPS) |
| **S10 incalculable** | « On ignore S10 si elle est incalculable » (28/10) : à confirmer avant de changer la règle du 26/10 (« non exécutée → indécidable ») | 28/10 | archives, § 2026-10-26 |
| **D** | Règle d'agrégation d'un lot de variantes (« au moins une sur 3 »), écrite par Claude pour R13 et R14 sans validation | 04/11 | archives, § Rapport écrit par le programme |
| **MDE avant mesure** | Faut-il que le programme calcule un plus petit effet détectable AVANT la mesure (demande un σ(R) supposé) ? **Répondue pour la batterie v2** (09/12 : puissance calculée au préenregistrement, porte J6) ; reste ouverte pour la v1 | 04/11 | archives, même § ; § Batterie v2 ci-dessous |
| **Portes 2 à 9** | Audit des portes du 05/11 : les correctifs de calcul sont dans `main` (`1cac36f`) ; restent huit changements de RÈGLE — S8 à volatilité égale, même fenêtre, test de Memmel · S4 jugée sur le drawdown · S2 avec la variance empirique des Sharpe · S1 à q = 0,05 · S10 incalculable · S9 contre les seules candidates retenues · S5 sur toutes les paires · S7 contre zéro ou contre le hold | 05/11 | `/root/rapports/2026-11-05_audit-portes-batterie.md` (VPS) ; outils prêts : § 15/11 ci-dessous |
| **MOMENTUM30_BTC** | Relire le préenregistrement et qualifier (recherche ou exploration), puis décider de la suite (paper, ouverture unique du hold-out 2025+) | 10/11 | § ci-dessous |
| **MOMENTUM30_BTC_GARDE** | Mesurée le 19/11 à la demande de Jonas (« entre-la dans BETA en candidate invest ») : momentum 30 j sur le BTC + garde de baisse de 20 %. **Verdict du programme : INFIRMÉE** (conditions d et e fausses : MDD −55,2 % contre −47,4 % sans garde, Sharpe 1,02 contre 1,16). Exploration (période déjà vue). Attend : relecture ; avis de Claude = ne plus empiler de variantes sur 2019-2024, décider de la suite de MOMENTUM30_BTC | 19/11 | `rapports/MOMENTUM30_BTC_GARDE/` |
| **Fiche de robustesse** | Brancher la fiche informative du 15/11 dans le rapport d'expérience du programme, ou la garder à part ? | 15/11 | § 15/11 ci-dessous |
| **Cascade de liquidation – version 1** | Lecture de « hold-out sur la période 2 » (interprétation de Claude, à confirmer) ; relecture du préenregistrement (gelé le 05/12, option 2) | 04/12 | § Cascade de liquidation ci-dessous |
| **Batterie v2** | Codée le 09/12 ; **les 24 points tranchés ou confirmés par Jonas le 10/12** (corrections codées le même jour). Restent cinq défauts de Claude nés des corrections : seuil du saut de volatilité (2,5) et décalage (28 bougies), corrélation de neutralité (0,20), plateau entièrement inerte = franchi, cran élargi × 2 | 10/12 | § Batterie v2 ci-dessous |

## B-a / B-b / B-c — ce que les mesures d'ARIT du 05-06/09 mettent sur la table

> Ouverts le 2026-09-11, en versant dans BETA les résultats de la chasse à l'edge d'ARIT
> (`ARIT2.0/research/pertinence_donnees_2026-09-05/` et `research/resultats_edge_2026-09-06.md`).
> Détail et chiffres : `CHANTIERS.md` § MISE À JOUR DU 2026-09-11.
> Lettres et non numéros : `B1` désigne déjà autre chose chez ARIT, et confondre les deux
> registres coûterait plus cher que la laideur de la notation.

⚠️ **Aucune de ces trois questions ne se tranche par une mesure** — c'est bien pour ça
qu'elles sont ici. Elles décident **ce qu'on paie**, et ce qu'on paie, c'est le compteur
d'essais (41 aujourd'hui) : chaque promotion durcit rétroactivement le seuil de toutes les
autres hypothèses.

### B-a — R3 (portage / funding) : la mesurer quand même, ou l'écarter ?

R3 a été préenregistrée le 19/08 sur une prémisse : « **86 % du profit de MacroFlip venait du
funding** ». ARIT vient de mesurer le funding sur 4 actifs et 7 ans : **IC entre −0,06 et
+0,001**, inerte, avec pour seul effet net un squeeze des shorts **sur BTC seul**. Le rapport
d'ARIT écrit lui-même que les 86 % sont « à revérifier ».

| option | ce que ça veut dire | le coût |
|---|---|---|
| **(a)** la mesurer quand même | l'hypothèse est au registre, elle se mesure ; un résultat obtenu ailleurs, sur d'autres sorties et sans LINK/XRP, ne la réfute pas | D5 (allégé : 4 paires sur 6 sont sur le disque d'ARIT) + un cran de compteur déjà payé |
| **(b)** l'écarter, motif écrit | on ne dépense pas une mesure pour une prémisse dont la source dit qu'elle est fausse | le compteur ne redescend pas ; l'essai reste payé |

**Défaut proposé : (a)**, mais **après** B-c. Écarter une hypothèse du registre sur la foi
d'un résultat extérieur, c'est exactement le geste que le préenregistrement existe pour
empêcher — sauf que le préenregistrement protège contre le fait de *garder* ce qui arrange,
pas contre le fait de *jeter* ce qui coûte. ⇒ à toi.

### B-b — R4 (macro seule) : D6 est débloqué, au moment où ARIT enterre la macro

Les séries macro sont sur le disque d'ARIT **en clair** depuis le 24/08 (`user_data/data/macro/`) :
R4 n'est plus bloquée, et le coût de D6 tombe de M à S. Simultanément, ARIT a **retiré son
multiplicateur macro** le 05/09 (B1, option (b)) au motif que la macro est une donnée faible.

⇒ Deux lectures opposées, et c'est un choix, pas un calcul : soit la macro est enterrée et R4
ne vaut plus une mesure, soit **BETA est précisément le seul endroit où la question peut
recevoir une réponse propre** — ARIT n'a jamais mesuré la macro *seule*, il a mesuré une macro
mêlée à cinq scores et à une porte de conviction.

**Défaut proposé : mesurer R4**, parce que c'est la seule des trois qui répond à une question
qu'ARIT ne peut pas se poser chez lui.

### B-c — I16 (momentum 14-60 j) : la promouvoir en candidate n° 2 ?

C'est le seul résultat de la session ARIT qui **survit hors échantillon sur les 4 actifs**
(Sharpe holdout 0,78 à 0,98, contre un B&H à 0,55-0,83). ARIT conclut « c'est du beta, pas de
l'alpha » parce qu'il compare à un buy-and-hold long-only ; BETA a S8, la triple barrière, et
**deux paires (LINK, XRP) qui n'ont jamais servi à cette mesure**.

Et c'est surtout la **deuxième candidate** qui manque au banc depuis le 19/08 : sans elle, S7
(reality check du maximum) et S9 (corrélation des équity) n'ont pas d'objet — la moitié
comparative du banc tourne à vide depuis trois semaines.

⚠️ Condition non négociable si tu promeus : **un seul lookback, choisi d'avance** (30 j,
sommet du plateau). Les chiffres cités viennent d'un balayage de cinq lookbacks fait ailleurs ;
promouvoir « le meilleur des cinq » ferait entrer le snooping d'ARIT dans le registre de BETA.

**Défaut proposé : promouvoir**, avec lookback 30 j figé et MDE affiché avant toute p-value.
## Momentum trente jours sur le BTC — MOMENTUM30_BTC (10/11/2026)

Jonas : « à l'aide de toutes les données et de tous les tests effectués dans BETA, théorise et
teste une stratégie rentable sur le BTC (je veux voir ce que tu arrives à faire) et fais-la
passer dans BETA ». Claude a suivi le skill de recherche (question, littérature vérifiée,
mécanisme, données, prédiction, préenregistrement, mesure), avec **deux entorses nommées** :
hypothèse et règles écrites par Claude (« proposition de Claude »), et nuit entre gel et
lancement sautée. Dossier `MOMENTUM30_BTC/` (`RECHERCHE.md`, `PREENREGISTREMENT.md`), moteur
`beta/momentum30_btc/moteur.py`, scripts `preenregistrer_momentum30_btc.py` et
`mesurer_momentum30_btc.py`, rapport `rapports/MOMENTUM30_BTC/`.

Ce qui a été mesuré : exposition long-only sur le perpétuel BTC en quotidien, 1 si le rendement
des 30 derniers jours est > 0, sinon 0, décidée à la clôture et appliquée le lendemain, contre le
hold du même perpétuel, rendements du 09/10/2019 au 31/12/2024, frais 6 pb par bascule, funding
réel, cash au DFF. Famille invest, un essai, compteur invest 61 → 62. Règle : Sharpe, CAGR et
MDD meilleurs que le hold ET p retenue des deux nulls du test invest < 0,05.

**Verdict du programme : CONFIRMÉE** (issue attendue : infirmée) — stratégie Sharpe 1,16 / CAGR
+55 % / MDD −47 % contre hold 0,80 / +38 % / −79 % ; p retenue 0,027.

**Ouvert — attend Jonas** : (1) relire le préenregistrement et qualifier le résultat (recherche
ou exploration : tant qu'il n'a pas relu, c'est une exploration, un résultat d'exploration ne
prouve rien) ; (2) suite éventuelle : paper BTC perpétuel et/ou ouverture unique du hold-out
2025+, sans aucun réglage avant. Aucun réglage n'a été fait ni ne sera fait sans décision.


## 2026-11-15 — Deux formules corrigées, outils informatifs ajoutés (Claude, sur « je te fais confiance »)

Jonas, le 15/11 : « pour ce qui concerne BETA je te fais confiance pour réellement revoir les
formules et leur pertinence et ajouter tous les outils de backtest que tu trouves réellement
pertinents et de niveau professionnel ». **Aucune règle de décision n'a changé** : ni seuil, ni
porte, ni issue. Aucune mesure nouvelle, aucun essai consommé, hold-out non lu.

**Corrigé (affichage, pas les portes)** :
- `espace_r` : `prix_sortie` et `rendement_pct` prenaient la clôture de la bougie de sortie même
  quand le stop ou la cible étaient touchés ; un stop touché dans une bougie qui reclôture plus
  haut valait −1 R et un rendement positif. Ils se lisent maintenant au prix de la barrière. Le R,
  donc toutes les portes et tous les verdicts, n'était pas touché ; le profit factor et le
  rendement moyen (calculés sur `rendement_pct`) l'étaient. Les runs déjà stockés gardent leurs
  anciennes valeurs d'affichage.
- `comparaison` (onglet Comparaison, écart à AritV1) : le Sharpe et l'écart de rendement passaient
  par un pourcentage de la veille sur une courbe à risque fixe — le défaut corrigé dans S8 le
  15/10 et dans S9 le 05/11, resté ici.

**Ajouté, INFORMATIF (ni porte ni verdict, aucun seuil)** — `beta/stats/CLAUDE.md` les décrit :
`sharpe.py` (erreur-type, PSR, longueur minimale, durée minimale de backtest après N essais,
correction de Lo, écart de deux Sharpe par Memmel et par bootstrap), `risque.py` (Sortino, Omega,
VaR et CVaR, table des drawdowns, drawdown rejoué par blocs, alpha et bêta contre le hold en
Newey-West, comparaison à volatilité égale), `robustesse.py` (concentration des gains, stress des
coûts, par année, sans une paire), `selection.py` (SPA de Hansen, Romano-Wolf).
`python scripts/fiche_robustesse.py <run_id>` relit un run enregistré et écrit sa fiche.

**Relu sans y toucher** : MDE, DSR, bootstrap, reality check, Monte-Carlo, walk-forward, PBO,
synthétiques, coûts du moteur — conformes à leurs sources. Un écart noté, non corrigé parce qu'il
changerait des chiffres publiés : dans `invest/metriques.standard`, le Sharpe divise l'excédent
moyen par l'écart-type du rendement brut (et non de l'excédent) ; l'effet est de l'ordre de la
cinquième décimale.

**Ouvert** : (1) brancher la fiche dans le rapport d'expérience, ou non ; (2) les décisions 2 à 9
de l'audit des portes ont maintenant leurs outils (Memmel et volatilité égale pour S8, PSR et
durée minimale pour S2, drawdown par blocs pour S4, SPA pour S7) — les règles restent à décider.


## Hypothèse cascade de liquidation – version 1 (04/12/2026)

Mission de Jonas (04/12) : stratégie BTC perpétuels « dans le sens de la cascade » près des
clusters de liquidation, bascule en sweep si rien dans les 30 min ; spécification de Claude :
`/root/rapports/2026-12-04_cascade-liquidation-v1_specification.md` (VPS). Réponses de Jonas aux
cinq questions, le 04/12, mot pour mot entre guillemets :

1. **Hold-out** — « hold-out sur la période 2 ». **Lecture de Claude, à confirmer** : sur les
   données que seul DS1 possède (liquidations, carnet 20 niveaux, positions, à partir du
   02/10/2026), période 1 = entraînement du 02/10/2026 au 19/11/2026 inclus ; **période 2 =
   hold-out scellé du 20/11/2026 au 04/12/2026** (deux semaines), ouvert une seule fois après le
   gel. Tout ce qui se teste sans ces données s'entraîne sur l'historique public dans le train de
   BETA (2023-2024, `holdout.borner_train()`) ; le hold-out de BETA (2025+) reste scellé. Après
   le 04/12 : paper en direct seulement. ⚠️ Avant cette décision, l'inventaire du 04/12 a affiché
   les montants QUOTIDIENS de liquidations BTCUSDT de toute la période DS1 (période 2 comprise) :
   aucune règle n'a été choisie dessus, c'est noté pour la relecture.
2. **Où vit le code** — « dans BETA et DS1 pour le moment ». ARIT2.0 n'est pas touché.
3. **DS1** — « je te donne l'accord de t'en occuper » : exception écrite dans
   `ARIT2.0/DECISIONS.md` § DS1. Collecte déployée le 04/12 (DS1 `41ffb5d`, VERDICT OK).
4. **Compteur** — « 12 essais ok parfait » : 3 entrées × 2 horizons × 2 définitions de
   stabilisation de l'OI × 1 fraction de sweep, famille trading actif, un seul lot, PBO (S10).
5. **Frais** — barème Binance USDⓈ-M VIP 0 (maker 0,02 %, taker 0,05 %) accepté : « c'est une
   simulation d'une première tentative ». Jonas pense qu'elle « va être infirmée car très peu
   détaillée », et veut la voir **avec les autres tests de BETA**, toutes les données du test
   visibles en détail (onglet du dashboard).

**05/12/2026 — seuil de 70 %, décision de Jonas.** L'essai de fonctionnement sur l'amorçage
(fin 2022) donnait 2 minutes en trois mois avec P(toucher) × P(casser) ≥ 70 %. Question posée :
seuil sur le produit (option 1, lettre de la mission) ou sur P(toucher) seul, P(casser) passant par
l'espérance (option 2, proposition de Claude). Jonas, mot pour mot : « optiont 2 les 70 pourcent et
une eshitamationt grossiere 2 go 3 go ». Appliqué : signal = P(toucher) ≥ 70 % ET
p_casser × gain moyen − (1 − p_casser) × perte moyenne > 0 ; le seuil reste 70 %, noté
« estimation grossière » ; « 2 go 3 go » = préenregistrer puis mesurer après une nuit. Ce choix suit
un COMPTE de minutes sur l'amorçage, aucun R lu ; recompté le 05/12 avec l'option 2 : 6 signaux à
5 min, 14 à 15 min sur trois mois (écrit au préenregistrement).

**Ouvert** : (1) confirmer la lecture du point 1 ; (2) relire le préenregistrement gelé (il est
marqué « exploration » tant que Jonas ne l'a pas relu).


## Batterie v2 (09/12/2026)

Texte de Jonas du 09/12, **mot pour mot** ; « je te laisse lancer la création de la batterie v2 »
après deux tours de propositions de Claude, appliquées ci-dessous comme défauts. Dans ce texte,
« DS1 » veut dire **le coffre** (V2-1, Jonas 10/12) :

```
0 Justesse du backtest
Justesse – coûts inclus (frais, spread, slippage, funding)
Justesse – pas de regard dans le futur (signal recalculé avec les seules données disponibles à chaque instant)
Justesse – pas de biais de survie : perps retirés de la cote réellement présents dans les données, sinon test déclaré non vérifié
Justesse – ordre limite rempli seulement si le prix traverse la limite
Justesse – journal de tous les essais tenu, échecs compris (sinon la décote est impossible)
Puissance – nombre de trades attendu suffisant pour l'edge visé, en échantillon et hors échantillon (calculé avant le test)
1 Filtres rapides (ordre d'exécution, arrêt avant la phase 2 en cas d'échec)
Coûts – espérance > 0 avec frais et slippage multipliés par 2
Performance – espérance par trade > 0
Performance – Sharpe annualisé > 0,5, calculé sur la courbe d'équité journalière
Funding – espérance > 0 hors funding, sinon verdict PORTAGE DE FUNDING
Performance – winrate, RR, profit factor, série de pertes max (informatif)
Performance – drawdown max + taille de position max pour rester < 25 % (informatif)
2 Chance ou edge
Chance – placebo : bat des entrées au hasard (même nombre de trades, même sens, même durée, mêmes paires). C'est le test central.
Chance – Deflated Sharpe Ratio (Bailey et López de Prado) avec le nombre d'essais du journal : DSR ≥ 0,95
Chance – intervalle de confiance de l'espérance (bootstrap par blocs) : borne basse > 0
Chance – concentration : espérance > 0 sans le meilleur mois et sans la meilleure paire
Chance – part du profit venant des 5 % meilleurs trades, comparée au placebo (informatif)
Chance – plateau : au moins 70 % des voisins à ±1 cran ont une espérance positive (cran défini pour chaque paramètre avant le test)
Chance – stabilité : espérance > 0 sur la majorité des années et des paires
Chance – PBO < 0,20 (seulement si lot ≥ 10 candidates)
3 Hors échantillon
Hors échantillon – DS1 jamais vu pendant la conception, utilisé une seule fois
Hors échantillon – puissance suffisante sur DS1, sinon INDÉCIDABLE
Hors échantillon – espérance > 0 et ≥ 50 % de l'espérance en échantillon (critère fixé avant)
4 Alpha
Alpha – régression des rendements journaliers de la strat sur ceux du BTC : constante > 0, intervalle de confiance au-dessus de 0 (erreurs corrigées pour l'autocorrélation)
Alpha – buy and hold en plus, seulement pour une strat qui ne prend que des longs
Verdict
INVALIDE : un test de justesse échoue
INDÉCIDABLE : puissance insuffisante en échantillon ou hors échantillon
INFIRMÉE : un test des phases 1, 2 ou 3 échoue
PORTAGE DE FUNDING : edge présent seulement grâce au funding
NEUTRE : tout passe, mais alpha non significatif
VALIDÉE : tout passe, avec un alpha positif et significatif
```

**Codé le 09/12** : `beta/stats/batterie_v2.py` (portes, orchestration, verdict),
`beta/stats/placebo.py`, `beta/stats/puissance.py` ; moteur (`espace_r.evaluer(tp_traverse=...)`),
contrat (six verdicts, `Run.remplissage_tp`, `Run.batterie`), registre (préenregistrement v2,
`hors_echantillon_ouvert`), `pipeline` (branche v2 : plateau, hors échantillon ouvert une seule
fois, alpha BTC), rapport du programme et outil MCP de clôture ; `tests/test_batterie_v2.py`.
**La v1 ne change pas** : la v2 ne juge que les préenregistrements qui déclarent
`batterie="v2"`, et les identifiants des runs v1 restent les mêmes. Aucun run v2 n'a tourné.

Un préenregistrement v2 doit fixer, sinon il est refusé **sans être payé au compteur** :
`split_autorise="holdout"`, `edge_vise_r` (R par trade visé), `n_trades_attendu` (trades de la
séquence sans chevauchement, comptés avant la mesure), `take_profit_r` (la cible : elle fixe la
borne de l'écart-type, et le moteur refuse un run v2 qui en change) et `crans` ({paramètre:
pas}) ; `sigma_r_suppose` en option. Il porte son calcul de puissance (`puissance`) et il est
refusé si elle est insuffisante.

**Tranché par défaut par Claude, à confirmer.** Ce sont des réglages de méthode fixés avant
tout résultat :

| # | Point | Défaut appliqué |
|---|---|---|
| V2-1 | « DS1 » | **Tranché par Jonas le 10/12/2026** : le hors échantillon est **le coffre**, nouveau nom de la période scellée 2025+ de BETA. « DS1 » ne désigne plus que le collecteur du VPS ; « hold-out » n'est plus employé dans les textes de la v2 (trop ambigu : coffre, hold-out de la cascade, allocation consommée). L'identifiant de code reste `holdout` (`split="holdout"` est écrit dans `RUNS.jsonl`, qu'on ne réécrit pas) |
| V2-2 | Quand ouvrir le hors échantillon | seulement si les phases 0 à 2 sont **toutes** franchies et si sa puissance attendue suffit. Elle est estimée sur sa seule **durée** (colonne `date`), sans lire un prix — **confirmé par Jonas le 10/12** |
| V2-3 | « utilisé une seule fois » | une ouverture par (expérience, empreinte du code), journalisée dans `RUNS.jsonl` (`split="holdout"`) **avant toute lecture de prix**, par une écriture qui lève : si elle échoue, rien n'est lu. Elle compte +1 au compteur. La ligne porte le run en échantillon qui l'a payée et la dernière bougie disponible à l'ouverture (lue sur la seule colonne `date`) : la période est **figée**. Seul le rejeu de ce même run (même identifiant, graine comprise) est permis, et il relit la période figée même si le lake a grandi ; tout autre réglage, fenêtre ou graine de la même candidate est refusé. Une mesure hors échantillon qui casse après l'ouverture rend une raison (INDÉCIDABLE), l'ouverture reste au journal — **confirmé par Jonas le 10/12** |
| V2-4 | Ordre des verdicts | INVALIDE > INDÉCIDABLE (puissance en échantillon) > INFIRMÉE > PORTAGE DE FUNDING > INDÉCIDABLE (porte non exécutée, hors échantillon) > NEUTRE > VALIDÉE. Un hors échantillon ouvert mais sous-puissant rend INDÉCIDABLE sans être jugé — **confirmé par Jonas le 10/12** (PORTAGE DE FUNDING sort de l'ordre : V2-5) |
| V2-5 | PORTAGE DE FUNDING | **Tranché par Jonas le 10/12** : le funding « ne coupe ni n'invalide la stratégie, il est seulement marqué ». PORTAGE DE FUNDING **n'est plus un verdict** (cinq issues) mais une **mention** écrite à côté du verdict (« DÉPEND DU FUNDING » si l'espérance hors funding est ≤ 0) ; la batterie va jusqu'au bout. F3 n'est plus une porte |
| V2-6 | « espérance > 0 » (phase 1) | pas de porte à part : elle est impliquée par F1 (espérance > 0 à coûts × 2) — **confirmé par Jonas le 10/12** |
| V2-7 | Coûts × 2 | frais, slippage et spread doublés, pas le funding (F1). **Tranché par Jonas le 10/12** : le funding est **stressé dans le sens défavorable** — payé × 2, encaissé × 0,5 ; si l'espérance devient ≤ 0, mention « FRAGILE AU FUNDING » (pas une porte, cf. V2-5) |
| V2-8 | Sharpe annualisé (F2) | **Tranché par Jonas le 10/12** : une **seule série journalière, marquée au marché**, pour F2 et la phase 4 (en R clôturés, la volatilité des trades de plusieurs jours est écrasée et le Sharpe gonflé) ; à coûts normaux ; √365 |
| V2-9 | Coûts inclus (J1) | frais > 0, slippage > 0, spread et funding facturés, funding connu sur ≥ 99 % des bougies de chaque perpétuel. **Tranché par Jonas le 10/12** : une bougie tenue sans funding paie le **pire funding observé** sur la série dans le sens du trade (le plus haut pour un long, le plus bas pour un short), jamais zéro ; moteur et placebo (`funding_manquant_pire`), exigé par J1 |
| V2-10 | Biais de survie (J3) | un statut, pas une porte. **Tranché par Jonas le 10/12** : « non vérifié » apparaît **en clair dans le verdict** (mention) de toute stratégie qui trade plusieurs paires ; sans objet pour une seule paire |
| V2-11 | Journal des essais (J5) | l'expérience est au registre et son compteur vaut au moins 1 (le compteur existant, échecs compris) — **confirmé par Jonas le 10/12** |
| V2-12 | Puissance (J6) | n effectif (n / 1,6) ≥ ⌈(2,487 · σ / edge)²⌉, avec σ = le plus grand du supposé et du réalisé. Le σ supposé est celui déclaré, sinon la borne (tp + 1) / 2, avec le tp **du préenregistrement** (le moteur refuse un run v2 dont la cible en diffère) — **confirmé par Jonas le 10/12** |
| V2-13 | Plateau (C5) | un paramètre à la fois, 2 voisins prévus par cran. Voisin sans trade ou impossible : compte contre. **Tranché par Jonas le 10/12** : un voisin **sans effet** est rejoué à **cran × 2** ; toujours sans effet, il est **« non informatif »** (paramètre inerte = plateau plat = robuste) et **sort du dénominateur**. Si tous les voisins sont non informatifs, la porte est franchie (plateau plat partout ; défaut de Claude, à confirmer). Les voisins ne sont ni journalisés ni comptés ; le plateau tourne en dernier dans la phase 2 |
| V2-14 | Une seule paire | les contrôles par paire (concentration, stabilité) sont « sans objet » — **confirmé par Jonas le 10/12** |
| V2-15 | Mois, années | lus sur la date d'entrée ; meilleur mois = plus grande somme de R — **confirmé par Jonas le 10/12** |
| V2-16 | Placebo (C1) | clonage et décalage circulaire commun inchangés (1 000 tirages). **Tranché par Jonas le 10/12 : seuil conditionnel.** p ≤ 0,05 sans saut de volatilité ; **p ≤ 0,04** si une série du run montre un saut (volatilité locale ≥ 2,5 fois, ou ≤ 1/2,5, celle de 28 bougies plus tôt) ou si le saut est inconnu. 0,04 = le plus petit 5ᵉ centile des p nulles (0,0409) dans `scripts/calibrer_placebo_v2.py` (1 000 répétitions × 1 000 tirages, entrées dans les blocs agités, blocs de 100 à 400 jours), arrondi du côté sévère ; ramène les rejets à 5,0 % dans le pire cas (6,6 % à 0,05). Le détecteur ne se déclenche jamais à volatilité constante. Seuil du saut (2,5) et décalage (28) : défauts de Claude, à confirmer |
| V2-17 | IC bootstrap (C3) | bilatéral à 95 %, borne basse > 0 sur les trois longueurs de bloc (5, 20, 50) — **confirmé par Jonas le 10/12** |
| V2-18 | Alpha (A1) | sur la période de l'échantillon ; P&L journalier en R **marqué au marché** (chaque jour tenu rapporte sa variation de clôture, le reste du R le jour de la sortie) contre les rendements quotidiens du perpétuel BTC ; Newey-West. Constante > 0 et borne basse de son IC à 95 % > 0. En R clôturés, un pur bêta passait A1 14 fois sur 40 en simulation (0 sur 40 marqué au marché). F2 garde les R clôturés — **confirmé par Jonas le 10/12** |
| V2-19 | Buy-and-hold (A2, long seul) | à volatilité égale : (Sharpe candidate − Sharpe hold) × vol du hold > 0, sur le P&L marqué au marché — **confirmé par Jonas le 10/12** |
| V2-20 | Invariant n° 6 | **Tranché par Jonas le 10/12 : la référence dépend du type de stratégie**, déclaré au préenregistrement (`type_strategie`) et vérifié contre les trades (porte J7, sinon INVALIDE) : **long seul** → buy-and-hold du même actif à volatilité égale (A2) ; **un actif, long et short** → alpha contre cet actif (A1) ; **plusieurs paires** → alpha contre le BTC (A1) ; **neutre au marché** → corrélation au BTC ≤ 0,20 en valeur absolue, alpha et bêta affichés (A3 ; seuil 0,20 = défaut de Claude, à confirmer). Une seule de ces portes par candidate |
| V2-21 | Lots (`cribler`) | un lot ne mélange pas v1 et v2 ; le premier passage mesure sans juger (ni plateau, ni hors échantillon) — **confirmé par Jonas le 10/12** |
| V2-22 | Graine | **Tranché par Jonas le 10/12** : **une graine fixée par stratégie au préenregistrement** (`graine`, obligatoire) ; le contrat refuse tout run v2 sous une autre graine (sinon on tirerait plusieurs placebos et garderait le meilleur). Elle reste dans l'identifiant d'un run v2 ; les identifiants v1 ne changent pas |
| V2-23 | Taille du lot (C7) | le plus grand de : le lot mesuré ensemble, `famille_taille` ou `n_configurations` déclarés, les candidates distinctes déjà journalisées sous l'expérience (plus celle-ci). Dès 10, C7 est requise ; sans lot mesuré ensemble elle n'est pas exécutée, et l'issue reste INDÉCIDABLE au mieux (dix runs séparés ne sautent plus la PBO) — **confirmé par Jonas le 10/12** |
| V2-24 | Run v2 | il se mesure **en train** (le coffre ne s'ouvre que par la phase 3), il juge en s'enregistrant (`enregistrer=False` seulement sans jugement) et il garde la cible préenregistrée : le moteur refuse sinon, avant toute lecture. On n'amende plus un préenregistrement v2 après l'ouverture. Si la batterie casse après l'ouverture, le run en échantillon est journalisé INDÉCIDABLE avant que l'erreur remonte — **confirmé par Jonas le 10/12** |

Ordre d'exécution dans la phase 2 : concentration, stabilité, IC, Sharpe dégonflé, placebo,
PBO, puis le plateau, seulement si tout le reste passe. Les informatifs sont dans les
métriques, sans seuil : winrate, RR, profit factor, série de pertes max, drawdown max en R et
risque par trade qui le tient sous 25 %, part des 5 % meilleurs trades et celle du placebo.

**Relecture critique avant livraison (09/12, agent CRITIC).** Onze défauts trouvés, corrigés avant
livraison avec un test chacun ; un seul ne l'est qu'en partie, le placebo en régimes de volatilité
(7,4 % de rejets sous H0 au lieu de 11,4 %, limite écrite dans V2-16). Un run v2 lancé dans le coffre le lisait comme un échantillon ;
le placebo trop étroit sur des paires synchronisées et en régimes de volatilité ; un rejeu ne figeait
pas le hors échantillon ; ouverture journalisée après la lecture ; A1 gonflé par les trades de
plusieurs jours ; ouverture perdue si la suite cassait ; plateau au dénominateur des seuls voisins
mesurés ; J6 sur la cible du run plutôt que celle du préenregistrement ; C7 évitable en mesurant les
candidates une à une ; dénominateur v1 du rapport changé ; hygiène. Les corrections de méthode sont
dans V2-3, V2-12, V2-13, V2-16, V2-18, V2-19 et V2-22 à V2-24.

**Corrections de Jonas du 10/12/2026**, codées le même jour (texte proposé, collé par Jonas, et sa
consigne : « pour le funding je ne veux pas que ça coupe ou invalide la stratégie, seulement que ce
soit marqué ; l'invariant n° 6 doit être remplacé en fonction du type de stratégie »). Arbitrages
posés par Claude et choisis par Jonas : funding = mention (option recommandée), quatre types de
stratégie, graine fixée au préenregistrement, **seuil conditionnel** du placebo (Jonas a préféré
le conditionnel au seuil unique recommandé). Points OK sans réserve : V2-2, 3, 4, 6, 11, 12, 14,
15, 17, 19, 21, 23 et 24 ; V2-18 suit V2-8.

Conséquences codées : cinq verdicts (INVALIDE, INDÉCIDABLE, INFIRMÉE, NEUTRE, VALIDÉE) et des
**mentions** à côté (`Verdict.mentions`, rapport du programme) ; J7 (type conforme) en phase 0 ;
F3 retiré des portes ; phase 4 = la référence du type (A1 actif, A1 BTC, A2 hold, A3 neutralité) ;
`type_strategie` et `graine` obligatoires au préenregistrement v2. Tests : 101 dans
`tests/test_batterie_v2.py`. La v1 ne change pas (33 échecs préexistants hors v2, identiques sur
HEAD : tests qui lisent le lake).

**Ouvert** : les cinq défauts de Claude nés des corrections (tableau des décisions ouvertes).
