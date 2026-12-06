# CASCADE_LIQUIDATION_V1 — rapport du programme

- Écrit par le programme (`scripts/rapport_experience.py CASCADE_LIQUIDATION_V1`, module `beta/rapport/experience.py`, commit `c3f9dc6`), le 06/12/2026 00:04 UTC.
- Sources : `EXPERIMENTS.jsonl` (préenregistrement, mesures, clôture), `RUNS.jsonl`, `data/runs/<run>/` (`verdict.json`, `batterie.json`, `trades.parquet`, `epreuve.json`).
- Aucun chiffre tapé à la main. Arrondis faits par le programme : R à 4 décimales ici (2 dans le résumé Discord), pourcentages à 2 décimales, taux à 1 décimale ; valeurs exactes dans les fichiers cités.
- État du calcul : 🟠 expérience non close ou indécidable ; 72 contrôles sur 72 passés. La pastille dit l'état du calcul, pas un jugement du résultat.

## CASCADE_LIQUIDATION_V1 (registre : CASCADE_LIQUIDATION_V1)

### Verdict du programme

**INDÉCIDABLE** — ligne de clôture du registre, datée du 06/12/2026 ; conforme à l'issue attendue : non.

Issues des variantes (moteur) : Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 1 : INDÉCIDABLE ; Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 2 : INDÉCIDABLE ; Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 1 : INFIRMÉE ; Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 2 : INFIRMÉE ; Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 1 : INDÉCIDABLE ; Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 2 : INDÉCIDABLE ; Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 1 : INFIRMÉE ; Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 2 : INFIRMÉE ; Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 1 : INDÉCIDABLE ; Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 2 : INDÉCIDABLE ; Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 1 : INDÉCIDABLE ; Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 2 : INDÉCIDABLE.

Texte de la clôture, tel qu'au registre :

> cascade_v1_entree_A_h5_stab1 : indecidable, n=15, R moyen=-0.31248660219803287 ; cascade_v1_entree_A_h5_stab2 : indecidable, n=16, R moyen=-0.3087350370441758 ; cascade_v1_entree_A_h15_stab1 : infirmee, n=44, R moyen=-0.3717723449600379 ; cascade_v1_entree_A_h15_stab2 : infirmee, n=40, R moyen=-0.3776761223120265 ; cascade_v1_entree_B_h5_stab1 : indecidable, n=13, R moyen=-0.09301783785271509 ; cascade_v1_entree_B_h5_stab2 : indecidable, n=16, R moyen=-0.21982363040706482 ; cascade_v1_entree_B_h15_stab1 : infirmee, n=30, R moyen=-0.25033614476463417 ; cascade_v1_entree_B_h15_stab2 : infirmee, n=32, R moyen=-0.31449637807174613 ; cascade_v1_entree_C_h5_stab1 : indecidable, n=17, R moyen=-0.040534189366386475 ; cascade_v1_entree_C_h5_stab2 : indecidable, n=17, R moyen=-0.0939501206535183 ; cascade_v1_entree_C_h15_stab1 : indecidable, n=11, R moyen=0.10955951281185326 ; cascade_v1_entree_C_h15_stab2 : indecidable, n=13, R moyen=-0.06705732162011793

### Préenregistrement (tel qu'écrit avant la mesure)

- Écrit le 05/12/2026 ; empreinte de la ligne `9743f9ae8c14a76f` ; N au préenregistrement : 100 ; famille du compteur : trading ; split autorisé : train.
- Famille déclarée : 12 ; issue attendue : INFIRMÉE ; MDE attendu : non déclaré.
- Décidé par : « Jonas, 2026-12-04 : mission, hold-out periode 2, code BETA et DS1, exception DS1, 12 essais, frais VIP 0 ; 2026-12-05 : option 2 (seuil de 70 % sur P(toucher), P(casser) par l'esperance ; 70 % = estimation grossiere) »

**Hypothèse**

> BTCUSDT perpetuel : pres d'un niveau de liquidation reconstruit, si P(toucher) >= 70 % et l'esperance estimee avec P(casser | toucher) > 0 (option 2 de Jonas, 05/12), une position dans le sens de la cascade, avec bascule en sweep si la cascade ne part pas dans les 30 min, a un R moyen net strictement positif en 2024 (modeles ajustes sur 2023, geles), frais VIP 0, slippage et funding deduits.

**Métrique primaire**

> R moyen net par trade de chaque essai en 2024 (cascade et sweep ensemble)

**Règle de décision**

- `verdict_par_essai` : « batterie.issue de BETA (S0-S10), N fige = compteur trading + 12, BH sur la famille de 12, S7/S9/S10 sur le lot, S8 contre le buy-and-hold BTC 1h sur 2024 »
- `confirmee` : « au moins un essai CONFIRME par la batterie »
- `indecidable` : « aucun confirme et au moins un indecidable (moins de 30 trades, ou porte non executable) »
- `infirmee` : « aucun confirme ni indecidable »
- `pbo` : « S10 : PBO par CSCV du choix parmi les 12 (beta.stats.pbo), seuil 20 % »
- `plafond` : « S5 non executable (pas de generateur conjoint prix/mark/OI/carnet) : chaque essai est au mieux INDECIDABLE »
- `critere_de_jonas` : « affiche par essai, informatif : esperance positive ET resultat net positif apres frais »
- `verdict_par_le_programme` : « scripts/mesurer_cascade_liquidation_v1.py applique cette regle et clot l'experience lui-meme »
- `suite_si_survit` : « aucun passage au reel ; paper sur DS1 et lecture unique du hold-out periode 2 (20/11 -> 04/12/2026), decisions de Jonas »

**Règles déclarées** (`regles`)

- `actif` : BTC (perpetuel Binance BTCUSDT)
- `timeframe` : 1m
- `ajustement` : ["2023-01-01", "2023-12-31"]
- `mesure` : ["2024-01-01", "2024-12-31"]
- `holdout_ds1_periode_2` : ["2026-11-20", "2026-12-04"]
- `candidates` : ["cascade_v1_entree_A_h5_stab1", "cascade_v1_entree_A_h5_stab2", "cascade_v1_entree_A_h15_stab1", "cascade_v1_entree_A_h15_stab2", "cascade_v1_entree_B_h5_stab1", "cascade_v1_entree_B_h5_stab2", "cascade_v1_entree_B_h15_stab1", "cascade_v1_entree_B_h15_stab2", "cascade_v1_entree_C_h5_stab1", "cascade_v1_entree_C_h5_stab2", "cascade_v1_entree_C_h15_stab1", "cascade_v1_entree_C_h15_stab2"]
- `mesure_pas_avant` : 2026-12-06

**Déjà connu au préenregistrement**

> Voir CASCADE_LIQUIDATION_V1/PREENREGISTREMENT.md, section « Ce qui etait deja connu » : montants quotidiens des liquidations DS1 affiches a l'inventaire (periode 2 comprise) ; essai de fonctionnement sur l'amorcage 01/10-31/12/2022 seulement (2 minutes avec le produit >= 70 % en trois mois ; option 2 de Jonas le 05/12 apres ce COMPTE, aucun R lu : 6 signaux a 5 min, 14 a 15 min, n attendu petit) ; couverture des series 2023-2024 verifiee, aucun rendement lu.

### Données et paramètres de la mesure

- Paires : BTC ; timeframe 1m ; split train ; début demandé 2024-01-01 ; fin demandée 2024-12-31.
- Barrières : take_profit_r = 2,0000 ; horizon_bougies = 120 ; stop_atr (si la candidate ne donne pas de stop) = 2,0000.
- Coûts : frais_pct = 0,1000 ; slippage_pct = 0,1000 ; cout_aller_retour_pct = 0,2000 ; spread = non (modèle tick) ; funding = oui.
- Paramètres de `cascade_v1_entree_A_h5_stab1` : {"entree": "A", "horizon_min": 5, "stabilisation": 1, "code": "13793cbbb9e3e7c1"}
- Paramètres de `cascade_v1_entree_A_h5_stab2` : {"entree": "A", "horizon_min": 5, "stabilisation": 2, "code": "13793cbbb9e3e7c1"}
- Paramètres de `cascade_v1_entree_A_h15_stab1` : {"entree": "A", "horizon_min": 15, "stabilisation": 1, "code": "13793cbbb9e3e7c1"}
- Paramètres de `cascade_v1_entree_A_h15_stab2` : {"entree": "A", "horizon_min": 15, "stabilisation": 2, "code": "13793cbbb9e3e7c1"}
- Paramètres de `cascade_v1_entree_B_h5_stab1` : {"entree": "B", "horizon_min": 5, "stabilisation": 1, "code": "13793cbbb9e3e7c1"}
- Paramètres de `cascade_v1_entree_B_h5_stab2` : {"entree": "B", "horizon_min": 5, "stabilisation": 2, "code": "13793cbbb9e3e7c1"}
- Paramètres de `cascade_v1_entree_B_h15_stab1` : {"entree": "B", "horizon_min": 15, "stabilisation": 1, "code": "13793cbbb9e3e7c1"}
- Paramètres de `cascade_v1_entree_B_h15_stab2` : {"entree": "B", "horizon_min": 15, "stabilisation": 2, "code": "13793cbbb9e3e7c1"}
- Paramètres de `cascade_v1_entree_C_h5_stab1` : {"entree": "C", "horizon_min": 5, "stabilisation": 1, "code": "13793cbbb9e3e7c1"}
- Paramètres de `cascade_v1_entree_C_h5_stab2` : {"entree": "C", "horizon_min": 5, "stabilisation": 2, "code": "13793cbbb9e3e7c1"}
- Paramètres de `cascade_v1_entree_C_h15_stab1` : {"entree": "C", "horizon_min": 15, "stabilisation": 1, "code": "13793cbbb9e3e7c1"}
- Paramètres de `cascade_v1_entree_C_h15_stab2` : {"entree": "C", "horizon_min": 15, "stabilisation": 2, "code": "13793cbbb9e3e7c1"}

### Résultats par variante (moteur, `verdict.json`)

| Variante | Run | Issue | Signaux mesurés | Trades retenus | R moyen | R médian | σ(R) | MDE | Taux de gain | Profit factor | MFE moyen | MAE moyen | Durée médiane (h) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 1 | `f2e2b47be6a1` | INDÉCIDABLE | — | 15 | −0,3125 | −1,0260 | 1,1292 | 0,9172 | 33,3 % | 0,4885 | — | — | — |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 2 | `e75e14e02ac1` | INDÉCIDABLE | — | 16 | −0,3087 | −0,9083 | 1,1171 | 0,8786 | 37,5 % | 0,4720 | — | — | — |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 1 | `d99d6749911d` | INFIRMÉE | — | 44 | −0,3718 | −0,5852 | 0,9604 | 0,4555 | 29,5 % | 0,3750 | — | — | — |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 2 | `65fa1d306d76` | INFIRMÉE | — | 40 | −0,3777 | −0,5852 | 0,9730 | 0,4840 | 27,5 % | 0,3646 | — | — | — |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 1 | `39547c8942fd` | INDÉCIDABLE | — | 13 | −0,0930 | −0,0054 | 1,2186 | 1,0633 | 46,2 % | 0,8347 | — | — | — |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 2 | `72adac866a3e` | INDÉCIDABLE | — | 16 | −0,2198 | −0,4135 | 1,0962 | 0,8622 | 31,2 % | 0,6264 | — | — | — |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 1 | `d39e2e7e43b0` | INFIRMÉE | — | 30 | −0,2503 | −0,6289 | 1,0922 | 0,6273 | 36,7 % | 0,5756 | — | — | — |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 2 | `f667cc5affb8` | INFIRMÉE | — | 32 | −0,3145 | −0,6026 | 1,0389 | 0,5777 | 31,2 % | 0,4657 | — | — | — |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 1 | `bc9129e06f05` | INDÉCIDABLE | — | 17 | −0,0405 | −0,3141 | 1,1816 | 0,9016 | 47,1 % | 0,9611 | — | — | — |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 2 | `da74a5f1d030` | INDÉCIDABLE | — | 17 | −0,0940 | −0,3141 | 1,1489 | 0,8766 | 47,1 % | 0,8463 | — | — | — |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 1 | `9bbb248c79e5` | INDÉCIDABLE | — | 11 | +0,1096 | +0,1893 | 1,0240 | 0,9863 | 72,7 % | 1,4100 | — | — | — |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 2 | `34308eba1cbe` | INDÉCIDABLE | — | 13 | −0,0671 | +0,1397 | 0,9209 | 0,8749 | 61,5 % | 0,8594 | — | — | — |

« Signaux mesurés » vient de la réserve écrite par le moteur à chaque run ; « Trades retenus » = après élimination des chevauchements (`metriques.n`).

### R brut, coûts, R net (recalculés par le programme depuis `trades.parquet`)

Moyennes par trade, en R. Informatif : la métrique primaire est le R net, et aucune règle de décision ne porte sur le R brut.

| Variante | Trades | R brut | Coûts (total) | dont frais | dont spread | dont funding | R net |
|---|---|---|---|---|---|---|---|
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 1 | 15 | −0,2393 | 0,0732 | — | — | +0,0000 | −0,3125 |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 2 | 16 | −0,2362 | 0,0726 | — | — | +0,0000 | −0,3087 |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 1 | 44 | −0,2961 | 0,0757 | — | — | +0,0000 | −0,3718 |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 2 | 40 | −0,3025 | 0,0751 | — | — | +0,0000 | −0,3777 |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 1 | 13 | +0,0015 | 0,0945 | — | — | +0,0000 | −0,0930 |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 2 | 16 | −0,1243 | 0,0955 | — | — | +0,0000 | −0,2198 |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 1 | 30 | −0,1532 | 0,0972 | — | — | +0,0000 | −0,2503 |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 2 | 32 | −0,2187 | 0,0958 | — | — | +0,0000 | −0,3145 |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 1 | 17 | +0,0533 | 0,0938 | — | — | −0,0016 | −0,0405 |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 2 | 17 | −0,0001 | 0,0938 | — | — | −0,0016 | −0,0940 |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 1 | 11 | +0,2034 | 0,0938 | — | — | +0,0000 | +0,1096 |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 2 | 13 | +0,0264 | 0,0935 | — | — | +0,0000 | −0,0671 |

### Sorties, par raison (`trades.parquet`)

| Variante | Sortie | Trades | Part | R moyen | R total | Taux de gain |
|---|---|---|---|---|---|---|
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 1 | cascade_refusee | 1 | 6,7 % | −0,7196 | −0,72 | 0,0 % |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 1 | stabilisation_oi_1 | 3 | 20,0 % | +0,8473 | +2,54 | 66,7 % |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 1 | stop | 7 | 46,7 % | −1,1126 | −7,79 | 0,0 % |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 1 | sweep_temps | 4 | 26,7 % | +0,3196 | +1,28 | 75,0 % |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 2 | cascade_refusee | 1 | 6,2 % | −0,7196 | −0,72 | 0,0 % |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 2 | stabilisation_oi_2 | 3 | 18,8 % | +1,1302 | +3,39 | 100,0 % |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 2 | stop | 8 | 50,0 % | −1,1111 | −8,89 | 0,0 % |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 2 | sweep_temps | 4 | 25,0 % | +0,3196 | +1,28 | 75,0 % |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 1 | cascade_refusee | 7 | 15,9 % | −0,5152 | −3,61 | 0,0 % |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 1 | stabilisation_oi_1 | 6 | 13,6 % | +1,0818 | +6,49 | 83,3 % |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 1 | stop | 17 | 38,6 % | −1,1163 | −18,98 | 0,0 % |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 1 | sweep_temps | 14 | 31,8 % | −0,0189 | −0,26 | 57,1 % |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 2 | cascade_refusee | 7 | 17,5 % | −0,5152 | −3,61 | 0,0 % |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 2 | stabilisation_oi_2 | 4 | 10,0 % | +1,5744 | +6,30 | 100,0 % |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 2 | stop | 16 | 40,0 % | −1,1149 | −17,84 | 0,0 % |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 2 | sweep_temps | 13 | 32,5 % | +0,0031 | +0,04 | 53,8 % |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 1 | stabilisation_oi_1 | 3 | 23,1 % | +1,4513 | +4,35 | 100,0 % |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 1 | stop | 6 | 46,2 % | −1,1402 | −6,84 | 0,0 % |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 1 | sweep_temps | 4 | 30,8 % | +0,3196 | +1,28 | 75,0 % |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 2 | stabilisation_oi_2 | 4 | 25,0 % | +0,8790 | +3,52 | 50,0 % |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 2 | stop | 7 | 43,8 % | −1,1425 | −8,00 | 0,0 % |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 2 | sweep_temps | 5 | 31,2 % | +0,1928 | +0,96 | 60,0 % |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 1 | cascade_refusee | 3 | 10,0 % | −0,7482 | −2,24 | 0,0 % |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 1 | stabilisation_oi_1 | 5 | 16,7 % | +1,4595 | +7,30 | 100,0 % |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 1 | stop | 11 | 36,7 % | −1,1453 | −12,60 | 0,0 % |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 1 | sweep_temps | 11 | 36,7 % | +0,0032 | +0,04 | 54,5 % |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 2 | cascade_refusee | 4 | 12,5 % | −0,7068 | −2,83 | 0,0 % |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 2 | stabilisation_oi_2 | 5 | 15,6 % | +1,1748 | +5,87 | 80,0 % |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 2 | stop | 11 | 34,4 % | −1,1453 | −12,60 | 0,0 % |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 2 | sweep_temps | 12 | 37,5 % | −0,0427 | −0,51 | 50,0 % |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 1 | stabilisation_oi_1 | 4 | 23,5 % | +1,2274 | +4,91 | 75,0 % |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 1 | stop | 5 | 29,4 % | −1,1468 | −5,73 | 0,0 % |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 1 | sweep_temps | 8 | 47,1 % | +0,0169 | +0,14 | 62,5 % |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 2 | stabilisation_oi_2 | 4 | 23,5 % | +1,0004 | +4,00 | 75,0 % |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 2 | stop | 5 | 29,4 % | −1,1468 | −5,73 | 0,0 % |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 2 | sweep_temps | 8 | 47,1 % | +0,0169 | +0,14 | 62,5 % |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 1 | stabilisation_oi_1 | 2 | 18,2 % | +1,3216 | +2,64 | 100,0 % |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 1 | stop | 3 | 27,3 % | −1,1426 | −3,43 | 0,0 % |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 1 | sweep_temps | 6 | 54,5 % | +0,3317 | +1,99 | 100,0 % |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 2 | stabilisation_oi_2 | 2 | 15,4 % | +1,0956 | +2,19 | 100,0 % |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 2 | stop | 4 | 30,8 % | −1,1429 | −4,57 | 0,0 % |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 2 | sweep_temps | 7 | 53,8 % | +0,2155 | +1,51 | 85,7 % |

### Par sens (`trades.parquet`)

| Variante | Sens | Trades | Part | R moyen | R total | Taux de gain |
|---|---|---|---|---|---|---|
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 1 | -1 | 10 | 66,7 % | −0,4851 | −4,85 | 20,0 % |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 1 | 1 | 5 | 33,3 % | +0,0327 | +0,16 | 60,0 % |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 2 | -1 | 11 | 68,8 % | −0,4639 | −5,10 | 27,3 % |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 2 | 1 | 5 | 31,2 % | +0,0327 | +0,16 | 60,0 % |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 1 | -1 | 28 | 63,6 % | −0,5039 | −14,11 | 14,3 % |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 1 | 1 | 16 | 36,4 % | −0,1406 | −2,25 | 56,2 % |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 2 | -1 | 26 | 65,0 % | −0,5275 | −13,72 | 15,4 % |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 2 | 1 | 14 | 35,0 % | −0,0994 | −1,39 | 50,0 % |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 1 | -1 | 8 | 61,5 % | −0,1680 | −1,34 | 37,5 % |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 1 | 1 | 5 | 38,5 % | +0,0270 | +0,13 | 60,0 % |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 2 | -1 | 10 | 62,5 % | −0,2496 | −2,50 | 20,0 % |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 2 | 1 | 6 | 37,5 % | −0,1702 | −1,02 | 50,0 % |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 1 | -1 | 18 | 60,0 % | −0,3365 | −6,06 | 27,8 % |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 1 | 1 | 12 | 40,0 % | −0,1211 | −1,45 | 50,0 % |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 2 | -1 | 19 | 59,4 % | −0,4243 | −8,06 | 21,1 % |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 2 | 1 | 13 | 40,6 % | −0,1540 | −2,00 | 46,2 % |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 1 | -1 | 10 | 58,8 % | −0,0197 | −0,20 | 30,0 % |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 1 | 1 | 7 | 41,2 % | −0,0703 | −0,49 | 71,4 % |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 2 | -1 | 10 | 58,8 % | −0,1105 | −1,10 | 30,0 % |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 2 | 1 | 7 | 41,2 % | −0,0703 | −0,49 | 71,4 % |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 1 | -1 | 5 | 45,5 % | −0,1570 | −0,78 | 40,0 % |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 1 | 1 | 6 | 54,5 % | +0,3317 | +1,99 | 100,0 % |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 2 | -1 | 5 | 38,5 % | −0,2473 | −1,24 | 40,0 % |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 2 | 1 | 8 | 61,5 % | +0,0456 | +0,36 | 75,0 % |

### Par année de sortie (`trades.parquet`)

| Variante | Année | Trades | Part | R moyen | R total | Taux de gain |
|---|---|---|---|---|---|---|
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 1 | 2024 | 15 | 100,0 % | −0,3125 | −4,69 | 33,3 % |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 2 | 2024 | 16 | 100,0 % | −0,3087 | −4,94 | 37,5 % |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 1 | 2024 | 44 | 100,0 % | −0,3718 | −16,36 | 29,5 % |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 2 | 2024 | 40 | 100,0 % | −0,3777 | −15,11 | 27,5 % |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 1 | 2024 | 13 | 100,0 % | −0,0930 | −1,21 | 46,2 % |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 2 | 2024 | 16 | 100,0 % | −0,2198 | −3,52 | 31,2 % |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 1 | 2024 | 30 | 100,0 % | −0,2503 | −7,51 | 36,7 % |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 2 | 2024 | 32 | 100,0 % | −0,3145 | −10,06 | 31,2 % |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 1 | 2024 | 17 | 100,0 % | −0,0405 | −0,69 | 47,1 % |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 2 | 2024 | 17 | 100,0 % | −0,0940 | −1,60 | 47,1 % |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 1 | 2024 | 11 | 100,0 % | +0,1096 | +1,21 | 72,7 % |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 2 | 2024 | 13 | 100,0 % | −0,0671 | −0,87 | 61,5 % |

### Batterie, porte par porte (`verdict.json` et `batterie.json`)

| Porte | Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 1 | Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 2 | Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 1 | Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 2 | Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 1 | Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 2 | Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 1 | Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 2 | Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 1 | Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 2 | Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 1 | Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 2 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S1 · Benjamini-Hochberg | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** |
| S2 · Sharpe dégonflé | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** |
| S3 · bootstrap par blocs | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** |
| S4 · Monte-Carlo | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** |
| S5 · chemins synthétiques | non exécutée | non exécutée | non exécutée | non exécutée | non exécutée | non exécutée | non exécutée | non exécutée | non exécutée | non exécutée | non exécutée | non exécutée |
| S6 · walk-forward purgé | non exécutée | non exécutée | **ÉCHEC** | **ÉCHEC** | non exécutée | non exécutée | **ÉCHEC** | **ÉCHEC** | non exécutée | non exécutée | non exécutée | non exécutée |
| S7 · reality check | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** |
| S8 · buy-and-hold | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** |
| S9 · diversification | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** | **ÉCHEC** |
| S10 · PBO (CSCV) | non exécutée | non exécutée | non exécutée | non exécutée | non exécutée | non exécutée | non exécutée | non exécutée | non exécutée | non exécutée | non exécutée | non exécutée |
| Portes échouées | 7 sur 10 | 7 sur 10 | 8 sur 10 | 8 sur 10 | 7 sur 10 | 7 sur 10 | 8 sur 10 | 8 sur 10 | 7 sur 10 | 7 sur 10 | 7 sur 10 | 7 sur 10 |

**Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 1** (`cascade_v1_entree_A_h5_stab1`, run `f2e2b47be6a1`) — champs du moteur :

- S1 · Benjamini-Hochberg : p_brute = 0,9985 ; seuil_BH = 0,0833 ; signif_BH = non ; m_declare = 12
- S2 · Sharpe dégonflé : sharpe = −0,2767 ; sharpe_seuil = 0,6869 ; n_essais = 112 ; dsr = 0,0015
- S3 · bootstrap par blocs : p_value (ell = 5) = 0,9690 ; p_value (ell = 20) = 0,9960 ; p_value (ell = 50) = 0,9985
- S4 · Monte-Carlo : permutation.p_perte = 1,0000 ; permutation.p_ruine = 0,0000 ; permutation.p_drawdown_pire_que_seuil = 0,0000
- S7 · reality check : p_value = 0,8302 ; meilleure = cascade_v1_entree_C_h15_stab1 ; n_candidates = 12
- S8 · buy-and-hold : hold.rendement_total_pct = 96,8611 ; candidate.rendement_total_pct = −7,4761 ; ecart_rendement_pct = −104,3372 ; ecart_sharpe = −3,5095
- S9 · diversification : correlation_max = 0,9692 ; avec = cascade_v1_entree_A_h5_stab2 ; seuil = 0,7000
- S10 · PBO (CSCV) : seuil = 0,2000 ; n_configs = 12 ; raison = PBO incalculable : ecart-type nul ou non fini sur une moitie : Sharpe indefini

Réserves du moteur, mot pour mot :

- 15 trades : sous 30, aucune porte n'est informative — le resultat est indecidable par construction
- effet observe (-0.3125 R) sous le MDE (0.9172 R) : l'echantillon ne permet pas de le distinguer de zero
- bootstrap instable ou non significatif — l=5: p=0.969, l=20: p=0.996, l=50: p=0.999
- Sharpe -0.277 contre 0.687 attendu du maximum de 112 essais
- ne bat pas le hold : ecart de rendement -104.3 pts, ecart de Sharpe -3.51
- correlee a 0.97 avec cascade_v1_entree_A_h5_stab2 : n'apporte pas de diversification
- S10 non executee : PBO incalculable : ecart-type nul ou non fini sur une moitie : Sharpe indefini
- S5 non executable : aucun generateur de BETA ne simule ensemble prix, mark, OI et carnet — declare au preenregistrement
- 15 trades, AUCUNE elimination des chevauchements (mission : aucune limite de positions)

**Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 2** (`cascade_v1_entree_A_h5_stab2`, run `e75e14e02ac1`) — champs du moteur :

- S1 · Benjamini-Hochberg : p_brute = 0,9970 ; seuil_BH = 0,0667 ; signif_BH = non ; m_declare = 12
- S2 · Sharpe dégonflé : sharpe = −0,2764 ; sharpe_seuil = 0,6636 ; n_essais = 112 ; dsr = 0,0017
- S3 · bootstrap par blocs : p_value (ell = 5) = 0,9610 ; p_value (ell = 20) = 0,9920 ; p_value (ell = 50) = 0,9970
- S4 · Monte-Carlo : permutation.p_perte = 1,0000 ; permutation.p_ruine = 0,0000 ; permutation.p_drawdown_pire_que_seuil = 0,0000
- S7 · reality check : p_value = 0,8302 ; meilleure = cascade_v1_entree_C_h15_stab1 ; n_candidates = 12
- S8 · buy-and-hold : hold.rendement_total_pct = 96,8611 ; candidate.rendement_total_pct = −7,8501 ; ecart_rendement_pct = −104,7112 ; ecart_sharpe = −3,6436
- S9 · diversification : correlation_max = 0,9692 ; avec = cascade_v1_entree_A_h5_stab1 ; seuil = 0,7000
- S10 · PBO (CSCV) : seuil = 0,2000 ; n_configs = 12 ; raison = PBO incalculable : ecart-type nul ou non fini sur une moitie : Sharpe indefini

Réserves du moteur, mot pour mot :

- 16 trades : sous 30, aucune porte n'est informative — le resultat est indecidable par construction
- effet observe (-0.3087 R) sous le MDE (0.8786 R) : l'echantillon ne permet pas de le distinguer de zero
- bootstrap instable ou non significatif — l=5: p=0.961, l=20: p=0.992, l=50: p=0.997
- Sharpe -0.276 contre 0.664 attendu du maximum de 112 essais
- ne bat pas le hold : ecart de rendement -104.7 pts, ecart de Sharpe -3.64
- correlee a 0.97 avec cascade_v1_entree_A_h5_stab1 : n'apporte pas de diversification
- S10 non executee : PBO incalculable : ecart-type nul ou non fini sur une moitie : Sharpe indefini
- S5 non executable : aucun generateur de BETA ne simule ensemble prix, mark, OI et carnet — declare au preenregistrement
- 16 trades, AUCUNE elimination des chevauchements (mission : aucune limite de positions)

**Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 1** (`cascade_v1_entree_A_h15_stab1`, run `d99d6749911d`) — champs du moteur :

- S1 · Benjamini-Hochberg : p_brute = 1,0000 ; seuil_BH = 0,0917 ; signif_BH = non ; m_declare = 12
- S2 · Sharpe dégonflé : sharpe = −0,3871 ; sharpe_seuil = 0,3920 ; n_essais = 112 ; dsr = 0,0002
- S3 · bootstrap par blocs : p_value (ell = 5) = 0,9970 ; p_value (ell = 20) = 1,0000 ; p_value (ell = 50) = 1,0000
- S4 · Monte-Carlo : permutation.p_perte = 1,0000 ; permutation.p_ruine = 0,0000 ; permutation.p_drawdown_pire_que_seuil = 0,0941
- S6 · walk-forward purgé : ancre.is_moyen = −0,4755 ; ancre.oos_moyen = −0,2146 ; ancre.efficacite = 0,4513 ; ancre.plis_positifs = 1 ; cpcv.part_chemins_perdants = 0,9333
- S7 · reality check : p_value = 0,8302 ; meilleure = cascade_v1_entree_C_h15_stab1 ; n_candidates = 12
- S8 · buy-and-hold : hold.rendement_total_pct = 96,8611 ; candidate.rendement_total_pct = −31,1824 ; ecart_rendement_pct = −128,0435 ; ecart_sharpe = −4,7829
- S9 · diversification : correlation_max = 0,9416 ; avec = cascade_v1_entree_A_h15_stab2 ; seuil = 0,7000
- S10 · PBO (CSCV) : seuil = 0,2000 ; n_configs = 12 ; raison = PBO incalculable : ecart-type nul ou non fini sur une moitie : Sharpe indefini

Réserves du moteur, mot pour mot :

- effet observe (-0.3718 R) sous le MDE (0.4555 R) : l'echantillon ne permet pas de le distinguer de zero
- bootstrap instable ou non significatif — l=5: p=0.997, l=20: p=1.000, l=50: p=1.000
- Sharpe -0.387 contre 0.392 attendu du maximum de 112 essais
- 100 % des chronologies simulees ont un drawdown au moins aussi severe que l'observe : la chronologie reelle a ete chanceuse, le drawdown publie sous-estime le risque
- R moyen in-sample -0.4755 <= 0 : efficacite OOS/IS sans objet, S6 echoue
- 93% des chemins CPCV finissent en perte
- ne bat pas le hold : ecart de rendement -128.0 pts, ecart de Sharpe -4.78
- correlee a 0.94 avec cascade_v1_entree_A_h15_stab2 : n'apporte pas de diversification
- S10 non executee : PBO incalculable : ecart-type nul ou non fini sur une moitie : Sharpe indefini
- S5 non executable : aucun generateur de BETA ne simule ensemble prix, mark, OI et carnet — declare au preenregistrement
- 44 trades, AUCUNE elimination des chevauchements (mission : aucune limite de positions)

**Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 2** (`cascade_v1_entree_A_h15_stab2`, run `65fa1d306d76`) — champs du moteur :

- S1 · Benjamini-Hochberg : p_brute = 1,0000 ; seuil_BH = 0,1000 ; signif_BH = non ; m_declare = 12
- S2 · Sharpe dégonflé : sharpe = −0,3881 ; sharpe_seuil = 0,4116 ; n_essais = 112 ; dsr = 0,0005
- S3 · bootstrap par blocs : p_value (ell = 5) = 0,9955 ; p_value (ell = 20) = 1,0000 ; p_value (ell = 50) = 1,0000
- S4 · Monte-Carlo : permutation.p_perte = 1,0000 ; permutation.p_ruine = 0,0000 ; permutation.p_drawdown_pire_que_seuil = 0,0190
- S6 · walk-forward purgé : ancre.is_moyen = −0,4798 ; ancre.oos_moyen = −0,2641 ; ancre.efficacite = 0,5505 ; ancre.plis_positifs = 1 ; cpcv.part_chemins_perdants = 0,9333
- S7 · reality check : p_value = 0,8302 ; meilleure = cascade_v1_entree_C_h15_stab1 ; n_candidates = 12
- S8 · buy-and-hold : hold.rendement_total_pct = 96,8611 ; candidate.rendement_total_pct = −28,6235 ; ecart_rendement_pct = −125,4846 ; ecart_sharpe = −4,6292
- S9 · diversification : correlation_max = 0,9416 ; avec = cascade_v1_entree_A_h15_stab1 ; seuil = 0,7000
- S10 · PBO (CSCV) : seuil = 0,2000 ; n_configs = 12 ; raison = PBO incalculable : ecart-type nul ou non fini sur une moitie : Sharpe indefini

Réserves du moteur, mot pour mot :

- effet observe (-0.3777 R) sous le MDE (0.4840 R) : l'echantillon ne permet pas de le distinguer de zero
- bootstrap instable ou non significatif — l=5: p=0.996, l=20: p=1.000, l=50: p=1.000
- Sharpe -0.388 contre 0.412 attendu du maximum de 112 essais
- 100 % des chronologies simulees ont un drawdown au moins aussi severe que l'observe : la chronologie reelle a ete chanceuse, le drawdown publie sous-estime le risque
- R moyen in-sample -0.4798 <= 0 : efficacite OOS/IS sans objet, S6 echoue
- 93% des chemins CPCV finissent en perte
- ne bat pas le hold : ecart de rendement -125.5 pts, ecart de Sharpe -4.63
- correlee a 0.94 avec cascade_v1_entree_A_h15_stab1 : n'apporte pas de diversification
- S10 non executee : PBO incalculable : ecart-type nul ou non fini sur une moitie : Sharpe indefini
- S5 non executable : aucun generateur de BETA ne simule ensemble prix, mark, OI et carnet — declare au preenregistrement
- 40 trades, AUCUNE elimination des chevauchements (mission : aucune limite de positions)

**Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 1** (`cascade_v1_entree_B_h5_stab1`, run `39547c8942fd`) — champs du moteur :

- S1 · Benjamini-Hochberg : p_brute = 0,9440 ; seuil_BH = 0,0417 ; signif_BH = non ; m_declare = 12
- S2 · Sharpe dégonflé : sharpe = −0,0763 ; sharpe_seuil = 0,7420 ; n_essais = 112 ; dsr = 0,0030
- S3 · bootstrap par blocs : p_value (ell = 5) = 0,6987 ; p_value (ell = 20) = 0,8561 ; p_value (ell = 50) = 0,9440
- S4 · Monte-Carlo : permutation.p_perte = 1,0000 ; permutation.p_ruine = 0,0000 ; permutation.p_drawdown_pire_que_seuil = 0,0000
- S7 · reality check : p_value = 0,8302 ; meilleure = cascade_v1_entree_C_h15_stab1 ; n_candidates = 12
- S8 · buy-and-hold : hold.rendement_total_pct = 96,8611 ; candidate.rendement_total_pct = −0,1697 ; ecart_rendement_pct = −97,0307 ; ecart_sharpe = −1,6873
- S9 · diversification : correlation_max = 0,9688 ; avec = cascade_v1_entree_B_h5_stab2 ; seuil = 0,7000
- S10 · PBO (CSCV) : seuil = 0,2000 ; n_configs = 12 ; raison = PBO incalculable : ecart-type nul ou non fini sur une moitie : Sharpe indefini

Réserves du moteur, mot pour mot :

- 13 trades : sous 30, aucune porte n'est informative — le resultat est indecidable par construction
- effet observe (-0.0930 R) sous le MDE (1.0633 R) : l'echantillon ne permet pas de le distinguer de zero
- bootstrap instable ou non significatif — l=5: p=0.699, l=20: p=0.856, l=50: p=0.944
- Sharpe -0.076 contre 0.742 attendu du maximum de 112 essais
- ne bat pas le hold : ecart de rendement -97.0 pts, ecart de Sharpe -1.69
- correlee a 0.97 avec cascade_v1_entree_B_h5_stab2 : n'apporte pas de diversification
- S10 non executee : PBO incalculable : ecart-type nul ou non fini sur une moitie : Sharpe indefini
- S5 non executable : aucun generateur de BETA ne simule ensemble prix, mark, OI et carnet — declare au preenregistrement
- 13 trades, AUCUNE elimination des chevauchements (mission : aucune limite de positions)

**Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 2** (`cascade_v1_entree_B_h5_stab2`, run `72adac866a3e`) — champs du moteur :

- S1 · Benjamini-Hochberg : p_brute = 0,9825 ; seuil_BH = 0,0500 ; signif_BH = non ; m_declare = 12
- S2 · Sharpe dégonflé : sharpe = −0,2005 ; sharpe_seuil = 0,6636 ; n_essais = 112 ; dsr = 0,0013
- S3 · bootstrap par blocs : p_value (ell = 5) = 0,8621 ; p_value (ell = 20) = 0,9365 ; p_value (ell = 50) = 0,9825
- S4 · Monte-Carlo : permutation.p_perte = 1,0000 ; permutation.p_ruine = 0,0000 ; permutation.p_drawdown_pire_que_seuil = 0,0000
- S7 · reality check : p_value = 0,8302 ; meilleure = cascade_v1_entree_C_h15_stab1 ; n_candidates = 12
- S8 · buy-and-hold : hold.rendement_total_pct = 96,8611 ; candidate.rendement_total_pct = −4,8919 ; ecart_rendement_pct = −101,7530 ; ecart_sharpe = −2,4814
- S9 · diversification : correlation_max = 0,9688 ; avec = cascade_v1_entree_B_h5_stab1 ; seuil = 0,7000
- S10 · PBO (CSCV) : seuil = 0,2000 ; n_configs = 12 ; raison = PBO incalculable : ecart-type nul ou non fini sur une moitie : Sharpe indefini

Réserves du moteur, mot pour mot :

- 16 trades : sous 30, aucune porte n'est informative — le resultat est indecidable par construction
- effet observe (-0.2198 R) sous le MDE (0.8622 R) : l'echantillon ne permet pas de le distinguer de zero
- bootstrap instable ou non significatif — l=5: p=0.862, l=20: p=0.937, l=50: p=0.983
- Sharpe -0.201 contre 0.664 attendu du maximum de 112 essais
- 100 % des chronologies simulees ont un drawdown au moins aussi severe que l'observe : la chronologie reelle a ete chanceuse, le drawdown publie sous-estime le risque
- ne bat pas le hold : ecart de rendement -101.8 pts, ecart de Sharpe -2.48
- correlee a 0.97 avec cascade_v1_entree_B_h5_stab1 : n'apporte pas de diversification
- S10 non executee : PBO incalculable : ecart-type nul ou non fini sur une moitie : Sharpe indefini
- S5 non executable : aucun generateur de BETA ne simule ensemble prix, mark, OI et carnet — declare au preenregistrement
- 16 trades, AUCUNE elimination des chevauchements (mission : aucune limite de positions)

**Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 1** (`cascade_v1_entree_B_h15_stab1`, run `d39e2e7e43b0`) — champs du moteur :

- S1 · Benjamini-Hochberg : p_brute = 0,9935 ; seuil_BH = 0,0583 ; signif_BH = non ; m_declare = 12
- S2 · Sharpe dégonflé : sharpe = −0,2292 ; sharpe_seuil = 0,4773 ; n_essais = 112 ; dsr = 0,0007
- S3 · bootstrap par blocs : p_value (ell = 5) = 0,9320 ; p_value (ell = 20) = 0,9845 ; p_value (ell = 50) = 0,9935
- S4 · Monte-Carlo : permutation.p_perte = 1,0000 ; permutation.p_ruine = 0,0000 ; permutation.p_drawdown_pire_que_seuil = 0,0000
- S6 · walk-forward purgé : ancre.is_moyen = −0,2558 ; ancre.oos_moyen = −0,1933 ; ancre.efficacite = 0,7555 ; ancre.plis_positifs = 1 ; cpcv.part_chemins_perdants = 0,8667
- S7 · reality check : p_value = 0,8302 ; meilleure = cascade_v1_entree_C_h15_stab1 ; n_candidates = 12
- S8 · buy-and-hold : hold.rendement_total_pct = 96,8611 ; candidate.rendement_total_pct = −13,0618 ; ecart_rendement_pct = −109,9229 ; ecart_sharpe = −3,2440
- S9 · diversification : correlation_max = 0,9821 ; avec = cascade_v1_entree_B_h15_stab2 ; seuil = 0,7000
- S10 · PBO (CSCV) : seuil = 0,2000 ; n_configs = 12 ; raison = PBO incalculable : ecart-type nul ou non fini sur une moitie : Sharpe indefini

Réserves du moteur, mot pour mot :

- effet observe (-0.2503 R) sous le MDE (0.6273 R) : l'echantillon ne permet pas de le distinguer de zero
- bootstrap instable ou non significatif — l=5: p=0.932, l=20: p=0.985, l=50: p=0.994
- Sharpe -0.229 contre 0.477 attendu du maximum de 112 essais
- 93 % des chronologies simulees ont un drawdown au moins aussi severe que l'observe : la chronologie reelle a ete chanceuse, le drawdown publie sous-estime le risque
- R moyen in-sample -0.2558 <= 0 : efficacite OOS/IS sans objet, S6 echoue
- 87% des chemins CPCV finissent en perte
- ne bat pas le hold : ecart de rendement -109.9 pts, ecart de Sharpe -3.24
- correlee a 0.98 avec cascade_v1_entree_B_h15_stab2 : n'apporte pas de diversification
- S10 non executee : PBO incalculable : ecart-type nul ou non fini sur une moitie : Sharpe indefini
- S5 non executable : aucun generateur de BETA ne simule ensemble prix, mark, OI et carnet — declare au preenregistrement
- 30 trades, AUCUNE elimination des chevauchements (mission : aucune limite de positions)

**Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 2** (`cascade_v1_entree_B_h15_stab2`, run `f667cc5affb8`) — champs du moteur :

- S1 · Benjamini-Hochberg : p_brute = 0,9980 ; seuil_BH = 0,0750 ; signif_BH = non ; m_declare = 12
- S2 · Sharpe dégonflé : sharpe = −0,3027 ; sharpe_seuil = 0,4616 ; n_essais = 112 ; dsr = 0,0007
- S3 · bootstrap par blocs : p_value (ell = 5) = 0,9790 ; p_value (ell = 20) = 0,9955 ; p_value (ell = 50) = 0,9980
- S4 · Monte-Carlo : permutation.p_perte = 1,0000 ; permutation.p_ruine = 0,0000 ; permutation.p_drawdown_pire_que_seuil = 0,0000
- S6 · walk-forward purgé : ancre.is_moyen = −0,3248 ; ancre.oos_moyen = −0,2547 ; ancre.efficacite = 0,7843 ; ancre.plis_positifs = 1 ; cpcv.part_chemins_perdants = 0,9333
- S7 · reality check : p_value = 0,8302 ; meilleure = cascade_v1_entree_C_h15_stab1 ; n_candidates = 12
- S8 · buy-and-hold : hold.rendement_total_pct = 96,8611 ; candidate.rendement_total_pct = −18,2803 ; ecart_rendement_pct = −115,1414 ; ecart_sharpe = −3,9501
- S9 · diversification : correlation_max = 0,9821 ; avec = cascade_v1_entree_B_h15_stab1 ; seuil = 0,7000
- S10 · PBO (CSCV) : seuil = 0,2000 ; n_configs = 12 ; raison = PBO incalculable : ecart-type nul ou non fini sur une moitie : Sharpe indefini

Réserves du moteur, mot pour mot :

- effet observe (-0.3145 R) sous le MDE (0.5777 R) : l'echantillon ne permet pas de le distinguer de zero
- bootstrap instable ou non significatif — l=5: p=0.979, l=20: p=0.996, l=50: p=0.998
- Sharpe -0.303 contre 0.462 attendu du maximum de 112 essais
- R moyen in-sample -0.3248 <= 0 : efficacite OOS/IS sans objet, S6 echoue
- 93% des chemins CPCV finissent en perte
- ne bat pas le hold : ecart de rendement -115.1 pts, ecart de Sharpe -3.95
- correlee a 0.98 avec cascade_v1_entree_B_h15_stab1 : n'apporte pas de diversification
- S10 non executee : PBO incalculable : ecart-type nul ou non fini sur une moitie : Sharpe indefini
- S5 non executable : aucun generateur de BETA ne simule ensemble prix, mark, OI et carnet — declare au preenregistrement
- 32 trades, AUCUNE elimination des chevauchements (mission : aucune limite de positions)

**Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 1** (`cascade_v1_entree_C_h5_stab1`, run `bc9129e06f05`) — champs du moteur :

- S1 · Benjamini-Hochberg : p_brute = 0,9050 ; seuil_BH = 0,0167 ; signif_BH = non ; m_declare = 12
- S2 · Sharpe dégonflé : sharpe = −0,0343 ; sharpe_seuil = 0,6426 ; n_essais = 112 ; dsr = 0,0039
- S3 · bootstrap par blocs : p_value (ell = 5) = 0,5917 ; p_value (ell = 20) = 0,7836 ; p_value (ell = 50) = 0,9050
- S4 · Monte-Carlo : permutation.p_perte = 1,0000 ; permutation.p_ruine = 0,0000 ; permutation.p_drawdown_pire_que_seuil = 0,0000
- S7 · reality check : p_value = 0,8302 ; meilleure = cascade_v1_entree_C_h15_stab1 ; n_candidates = 12
- S8 · buy-and-hold : hold.rendement_total_pct = 96,8611 ; candidate.rendement_total_pct = 0,8946 ; ecart_rendement_pct = −95,9665 ; ecart_sharpe = −1,5222
- S9 · diversification : correlation_max = 0,9915 ; avec = cascade_v1_entree_C_h5_stab2 ; seuil = 0,7000
- S10 · PBO (CSCV) : seuil = 0,2000 ; n_configs = 12 ; raison = PBO incalculable : ecart-type nul ou non fini sur une moitie : Sharpe indefini

Réserves du moteur, mot pour mot :

- 17 trades : sous 30, aucune porte n'est informative — le resultat est indecidable par construction
- effet observe (-0.0405 R) sous le MDE (0.9016 R) : l'echantillon ne permet pas de le distinguer de zero
- bootstrap instable ou non significatif — l=5: p=0.592, l=20: p=0.784, l=50: p=0.905
- Sharpe -0.034 contre 0.643 attendu du maximum de 112 essais
- ne bat pas le hold : ecart de rendement -96.0 pts, ecart de Sharpe -1.52
- correlee a 0.99 avec cascade_v1_entree_C_h5_stab2 : n'apporte pas de diversification
- S10 non executee : PBO incalculable : ecart-type nul ou non fini sur une moitie : Sharpe indefini
- S5 non executable : aucun generateur de BETA ne simule ensemble prix, mark, OI et carnet — declare au preenregistrement
- 17 trades, AUCUNE elimination des chevauchements (mission : aucune limite de positions)

**Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 2** (`cascade_v1_entree_C_h5_stab2`, run `da74a5f1d030`) — champs du moteur :

- S1 · Benjamini-Hochberg : p_brute = 0,9380 ; seuil_BH = 0,0333 ; signif_BH = non ; m_declare = 12
- S2 · Sharpe dégonflé : sharpe = −0,0818 ; sharpe_seuil = 0,6426 ; n_essais = 112 ; dsr = 0,0029
- S3 · bootstrap par blocs : p_value (ell = 5) = 0,6877 ; p_value (ell = 20) = 0,8536 ; p_value (ell = 50) = 0,9380
- S4 · Monte-Carlo : permutation.p_perte = 1,0000 ; permutation.p_ruine = 0,0000 ; permutation.p_drawdown_pire_que_seuil = 0,0000
- S7 · reality check : p_value = 0,8302 ; meilleure = cascade_v1_entree_C_h15_stab1 ; n_candidates = 12
- S8 · buy-and-hold : hold.rendement_total_pct = 96,8611 ; candidate.rendement_total_pct = −0,9634 ; ecart_rendement_pct = −97,8245 ; ecart_sharpe = −1,8104
- S9 · diversification : correlation_max = 0,9915 ; avec = cascade_v1_entree_C_h5_stab1 ; seuil = 0,7000
- S10 · PBO (CSCV) : seuil = 0,2000 ; n_configs = 12 ; raison = PBO incalculable : ecart-type nul ou non fini sur une moitie : Sharpe indefini

Réserves du moteur, mot pour mot :

- 17 trades : sous 30, aucune porte n'est informative — le resultat est indecidable par construction
- effet observe (-0.0940 R) sous le MDE (0.8766 R) : l'echantillon ne permet pas de le distinguer de zero
- bootstrap instable ou non significatif — l=5: p=0.688, l=20: p=0.854, l=50: p=0.938
- Sharpe -0.082 contre 0.643 attendu du maximum de 112 essais
- 91 % des chronologies simulees ont un drawdown au moins aussi severe que l'observe : la chronologie reelle a ete chanceuse, le drawdown publie sous-estime le risque
- ne bat pas le hold : ecart de rendement -97.8 pts, ecart de Sharpe -1.81
- correlee a 0.99 avec cascade_v1_entree_C_h5_stab1 : n'apporte pas de diversification
- S10 non executee : PBO incalculable : ecart-type nul ou non fini sur une moitie : Sharpe indefini
- S5 non executable : aucun generateur de BETA ne simule ensemble prix, mark, OI et carnet — declare au preenregistrement
- 17 trades, AUCUNE elimination des chevauchements (mission : aucune limite de positions)

**Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 1** (`cascade_v1_entree_C_h15_stab1`, run `9bbb248c79e5`) — champs du moteur :

- S1 · Benjamini-Hochberg : p_brute = 0,3143 ; seuil_BH = 0,0083 ; signif_BH = non ; m_declare = 12
- S2 · Sharpe dégonflé : sharpe = 0,1070 ; sharpe_seuil = 0,8128 ; n_essais = 112 ; dsr = 0,0109
- S3 · bootstrap par blocs : p_value (ell = 5) = 0,3143 ; p_value (ell = 20) = 0,1199 ; p_value (ell = 50) = 0,0545
- S4 · Monte-Carlo : permutation.p_perte = 0,0000 ; permutation.p_ruine = 0,0000 ; permutation.p_drawdown_pire_que_seuil = 0,0000
- S7 · reality check : p_value = 0,8302 ; meilleure = cascade_v1_entree_C_h15_stab1 ; n_candidates = 12
- S8 · buy-and-hold : hold.rendement_total_pct = 96,8611 ; candidate.rendement_total_pct = 4,7704 ; ecart_rendement_pct = −92,0907 ; ecart_sharpe = −0,8487
- S9 · diversification : correlation_max = 0,9226 ; avec = cascade_v1_entree_C_h15_stab2 ; seuil = 0,7000
- S10 · PBO (CSCV) : seuil = 0,2000 ; n_configs = 12 ; raison = PBO incalculable : ecart-type nul ou non fini sur une moitie : Sharpe indefini

Réserves du moteur, mot pour mot :

- 11 trades : sous 30, aucune porte n'est informative — le resultat est indecidable par construction
- effet observe (+0.1096 R) sous le MDE (0.9863 R) : l'echantillon ne permet pas de le distinguer de zero
- bootstrap instable ou non significatif — l=5: p=0.314, l=20: p=0.120, l=50: p=0.054
- Sharpe 0.107 contre 0.813 attendu du maximum de 112 essais
- ne bat pas le hold : ecart de rendement -92.1 pts, ecart de Sharpe -0.85
- correlee a 0.92 avec cascade_v1_entree_C_h15_stab2 : n'apporte pas de diversification
- S10 non executee : PBO incalculable : ecart-type nul ou non fini sur une moitie : Sharpe indefini
- S5 non executable : aucun generateur de BETA ne simule ensemble prix, mark, OI et carnet — declare au preenregistrement
- 11 trades, AUCUNE elimination des chevauchements (mission : aucune limite de positions)

**Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 2** (`cascade_v1_entree_C_h15_stab2`, run `34308eba1cbe`) — champs du moteur :

- S1 · Benjamini-Hochberg : p_brute = 0,9295 ; seuil_BH = 0,0250 ; signif_BH = non ; m_declare = 12
- S2 · Sharpe dégonflé : sharpe = −0,0728 ; sharpe_seuil = 0,7420 ; n_essais = 112 ; dsr = 0,0027
- S3 · bootstrap par blocs : p_value (ell = 5) = 0,6332 ; p_value (ell = 20) = 0,8161 ; p_value (ell = 50) = 0,9295
- S4 · Monte-Carlo : permutation.p_perte = 1,0000 ; permutation.p_ruine = 0,0000 ; permutation.p_drawdown_pire_que_seuil = 0,0000
- S7 · reality check : p_value = 0,8302 ; meilleure = cascade_v1_entree_C_h15_stab1 ; n_candidates = 12
- S8 · buy-and-hold : hold.rendement_total_pct = 96,8611 ; candidate.rendement_total_pct = 0,5209 ; ecart_rendement_pct = −96,3402 ; ecart_sharpe = −1,5738
- S9 · diversification : correlation_max = 0,9226 ; avec = cascade_v1_entree_C_h15_stab1 ; seuil = 0,7000
- S10 · PBO (CSCV) : seuil = 0,2000 ; n_configs = 12 ; raison = PBO incalculable : ecart-type nul ou non fini sur une moitie : Sharpe indefini

Réserves du moteur, mot pour mot :

- 13 trades : sous 30, aucune porte n'est informative — le resultat est indecidable par construction
- effet observe (-0.0671 R) sous le MDE (0.8749 R) : l'echantillon ne permet pas de le distinguer de zero
- bootstrap instable ou non significatif — l=5: p=0.633, l=20: p=0.816, l=50: p=0.930
- Sharpe -0.073 contre 0.742 attendu du maximum de 112 essais
- ne bat pas le hold : ecart de rendement -96.3 pts, ecart de Sharpe -1.57
- correlee a 0.92 avec cascade_v1_entree_C_h15_stab1 : n'apporte pas de diversification
- S10 non executee : PBO incalculable : ecart-type nul ou non fini sur une moitie : Sharpe indefini
- S5 non executable : aucun generateur de BETA ne simule ensemble prix, mark, OI et carnet — declare au preenregistrement
- 13 trades, AUCUNE elimination des chevauchements (mission : aucune limite de positions)

### Buy-and-hold du même actif sur la même période (S8)

« Candidate » = la courbe du moteur (capital 100 000, 1 % du capital risqué par trade, non composée) ; elle peut passer sous zéro.

| Variante | Période du hold | Hold : rendement | Hold : Sharpe | Hold : drawdown max | Candidate : rendement | Candidate : Sharpe | Candidate : drawdown max | S8 franchie |
|---|---|---|---|---|---|---|---|---|
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 1 | 01/01/2024 → 31/12/2024 | +96,86 % | 1,65 | −26,26 % | −7,48 % | −1,86 | −10,21 % | non |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 2 | 01/01/2024 → 31/12/2024 | +96,86 % | 1,65 | −26,26 % | −7,85 % | −1,99 | −9,93 % | non |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 1 | 01/01/2024 → 31/12/2024 | +96,86 % | 1,65 | −26,26 % | −31,18 % | −3,13 | −31,18 % | non |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 2 | 01/01/2024 → 31/12/2024 | +96,86 % | 1,65 | −26,26 % | −28,62 % | −2,98 | −28,62 % | non |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 1 | 01/01/2024 → 31/12/2024 | +96,86 % | 1,65 | −26,26 % | −0,17 % | −0,03 | −4,34 % | non |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 2 | 01/01/2024 → 31/12/2024 | +96,86 % | 1,65 | −26,26 % | −4,89 % | −0,83 | −4,89 % | non |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 1 | 01/01/2024 → 31/12/2024 | +96,86 % | 1,65 | −26,26 % | −13,06 % | −1,59 | −15,06 % | non |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 2 | 01/01/2024 → 31/12/2024 | +96,86 % | 1,65 | −26,26 % | −18,28 % | −2,30 | −18,28 % | non |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 1 | 01/01/2024 → 31/12/2024 | +96,86 % | 1,65 | −26,26 % | +0,89 % | 0,13 | −3,92 % | non |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 2 | 01/01/2024 → 31/12/2024 | +96,86 % | 1,65 | −26,26 % | −0,96 % | −0,16 | −4,85 % | non |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 1 | 01/01/2024 → 31/12/2024 | +96,86 % | 1,65 | −26,26 % | +4,77 % | 0,80 | −4,31 % | non |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 2 | 01/01/2024 → 31/12/2024 | +96,86 % | 1,65 | −26,26 % | +0,52 % | 0,08 | −6,73 % | non |

### Épreuve de causalité sur la série mesurée

- Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 1 : non enregistrée avec le run (le moteur l'enregistre depuis le 04/11/2026).
- Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 2 : non enregistrée avec le run (le moteur l'enregistre depuis le 04/11/2026).
- Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 1 : non enregistrée avec le run (le moteur l'enregistre depuis le 04/11/2026).
- Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 2 : non enregistrée avec le run (le moteur l'enregistre depuis le 04/11/2026).
- Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 1 : non enregistrée avec le run (le moteur l'enregistre depuis le 04/11/2026).
- Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 2 : non enregistrée avec le run (le moteur l'enregistre depuis le 04/11/2026).
- Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 1 : non enregistrée avec le run (le moteur l'enregistre depuis le 04/11/2026).
- Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 2 : non enregistrée avec le run (le moteur l'enregistre depuis le 04/11/2026).
- Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 1 : non enregistrée avec le run (le moteur l'enregistre depuis le 04/11/2026).
- Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 2 : non enregistrée avec le run (le moteur l'enregistre depuis le 04/11/2026).
- Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 1 : non enregistrée avec le run (le moteur l'enregistre depuis le 04/11/2026).
- Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 2 : non enregistrée avec le run (le moteur l'enregistre depuis le 04/11/2026).

### Compteur d'essais

- Famille : trading.
- N au préenregistrement : 100 ; N figé pour juger le lot (S2) : 112 ; compteur inscrit à la clôture : 111 ; compteur aujourd'hui : 111.

### Traçabilité

| Run | Candidate | Empreinte du code | Lancé le | RUNS.jsonl |
|---|---|---|---|---|
| `f2e2b47be6a1` | `cascade_v1_entree_A_h5_stab1` | `28783867e8fb` | 06/12/2026 00:04 UTC | 06/12/2026 00:04 UTC |
| `e75e14e02ac1` | `cascade_v1_entree_A_h5_stab2` | `9527886bd6a7` | 06/12/2026 00:04 UTC | 06/12/2026 00:04 UTC |
| `d99d6749911d` | `cascade_v1_entree_A_h15_stab1` | `014dc8b30357` | 06/12/2026 00:04 UTC | 06/12/2026 00:04 UTC |
| `65fa1d306d76` | `cascade_v1_entree_A_h15_stab2` | `2c6ba47f0d19` | 06/12/2026 00:04 UTC | 06/12/2026 00:04 UTC |
| `39547c8942fd` | `cascade_v1_entree_B_h5_stab1` | `5ee8ab32720f` | 06/12/2026 00:04 UTC | 06/12/2026 00:04 UTC |
| `72adac866a3e` | `cascade_v1_entree_B_h5_stab2` | `b975778b7279` | 06/12/2026 00:04 UTC | 06/12/2026 00:04 UTC |
| `d39e2e7e43b0` | `cascade_v1_entree_B_h15_stab1` | `70576c149e2a` | 06/12/2026 00:04 UTC | 06/12/2026 00:04 UTC |
| `f667cc5affb8` | `cascade_v1_entree_B_h15_stab2` | `006b60608796` | 06/12/2026 00:04 UTC | 06/12/2026 00:04 UTC |
| `bc9129e06f05` | `cascade_v1_entree_C_h5_stab1` | `ba78f28816b6` | 06/12/2026 00:04 UTC | 06/12/2026 00:04 UTC |
| `da74a5f1d030` | `cascade_v1_entree_C_h5_stab2` | `46a5712ea93b` | 06/12/2026 00:04 UTC | 06/12/2026 00:04 UTC |
| `9bbb248c79e5` | `cascade_v1_entree_C_h15_stab1` | `ab94356a2ae2` | 06/12/2026 00:04 UTC | 06/12/2026 00:04 UTC |
| `34308eba1cbe` | `cascade_v1_entree_C_h15_stab2` | `26ec2dd5c1d7` | 06/12/2026 00:04 UTC | 06/12/2026 00:04 UTC |

Runs retenus : ceux de la ligne de clôture du registre.

### Contrôles de cohérence (refaits par le programme)

| Variante | Contrôle | Résultat | Détail |
|---|---|---|---|
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 1 | run présent dans data/runs | ok |  |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 1 | run journalisé dans RUNS.jsonl (candidate, empreinte, issue) | ok | 1 ligne(s) |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 1 | R moyen recalculé = verdict.json | ok | écart 0,0e+00 |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 1 | nombre de trades recalculé = verdict.json | ok | 15 contre 15 |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 1 | R net = R brut − coûts, trade par trade | ok | écart maximal 0,0e+00 |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 1 | ligne de clôture = verdict.json (run, issue, R moyen, portes) | ok |  |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 2 | run présent dans data/runs | ok |  |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 2 | run journalisé dans RUNS.jsonl (candidate, empreinte, issue) | ok | 1 ligne(s) |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 2 | R moyen recalculé = verdict.json | ok | écart 0,0e+00 |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 2 | nombre de trades recalculé = verdict.json | ok | 16 contre 16 |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 2 | R net = R brut − coûts, trade par trade | ok | écart maximal 0,0e+00 |
| Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 2 | ligne de clôture = verdict.json (run, issue, R moyen, portes) | ok |  |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 1 | run présent dans data/runs | ok |  |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 1 | run journalisé dans RUNS.jsonl (candidate, empreinte, issue) | ok | 1 ligne(s) |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 1 | R moyen recalculé = verdict.json | ok | écart 0,0e+00 |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 1 | nombre de trades recalculé = verdict.json | ok | 44 contre 44 |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 1 | R net = R brut − coûts, trade par trade | ok | écart maximal 0,0e+00 |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 1 | ligne de clôture = verdict.json (run, issue, R moyen, portes) | ok |  |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 2 | run présent dans data/runs | ok |  |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 2 | run journalisé dans RUNS.jsonl (candidate, empreinte, issue) | ok | 1 ligne(s) |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 2 | R moyen recalculé = verdict.json | ok | écart 0,0e+00 |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 2 | nombre de trades recalculé = verdict.json | ok | 40 contre 40 |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 2 | R net = R brut − coûts, trade par trade | ok | écart maximal 0,0e+00 |
| Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 2 | ligne de clôture = verdict.json (run, issue, R moyen, portes) | ok |  |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 1 | run présent dans data/runs | ok |  |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 1 | run journalisé dans RUNS.jsonl (candidate, empreinte, issue) | ok | 1 ligne(s) |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 1 | R moyen recalculé = verdict.json | ok | écart 0,0e+00 |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 1 | nombre de trades recalculé = verdict.json | ok | 13 contre 13 |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 1 | R net = R brut − coûts, trade par trade | ok | écart maximal 0,0e+00 |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 1 | ligne de clôture = verdict.json (run, issue, R moyen, portes) | ok |  |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 2 | run présent dans data/runs | ok |  |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 2 | run journalisé dans RUNS.jsonl (candidate, empreinte, issue) | ok | 1 ligne(s) |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 2 | R moyen recalculé = verdict.json | ok | écart 0,0e+00 |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 2 | nombre de trades recalculé = verdict.json | ok | 16 contre 16 |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 2 | R net = R brut − coûts, trade par trade | ok | écart maximal 0,0e+00 |
| Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 2 | ligne de clôture = verdict.json (run, issue, R moyen, portes) | ok |  |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 1 | run présent dans data/runs | ok |  |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 1 | run journalisé dans RUNS.jsonl (candidate, empreinte, issue) | ok | 1 ligne(s) |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 1 | R moyen recalculé = verdict.json | ok | écart 0,0e+00 |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 1 | nombre de trades recalculé = verdict.json | ok | 30 contre 30 |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 1 | R net = R brut − coûts, trade par trade | ok | écart maximal 0,0e+00 |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 1 | ligne de clôture = verdict.json (run, issue, R moyen, portes) | ok |  |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 2 | run présent dans data/runs | ok |  |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 2 | run journalisé dans RUNS.jsonl (candidate, empreinte, issue) | ok | 1 ligne(s) |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 2 | R moyen recalculé = verdict.json | ok | écart 0,0e+00 |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 2 | nombre de trades recalculé = verdict.json | ok | 32 contre 32 |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 2 | R net = R brut − coûts, trade par trade | ok | écart maximal 0,0e+00 |
| Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 2 | ligne de clôture = verdict.json (run, issue, R moyen, portes) | ok |  |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 1 | run présent dans data/runs | ok |  |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 1 | run journalisé dans RUNS.jsonl (candidate, empreinte, issue) | ok | 1 ligne(s) |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 1 | R moyen recalculé = verdict.json | ok | écart 0,0e+00 |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 1 | nombre de trades recalculé = verdict.json | ok | 17 contre 17 |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 1 | R net = R brut − coûts, trade par trade | ok | écart maximal 0,0e+00 |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 1 | ligne de clôture = verdict.json (run, issue, R moyen, portes) | ok |  |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 2 | run présent dans data/runs | ok |  |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 2 | run journalisé dans RUNS.jsonl (candidate, empreinte, issue) | ok | 1 ligne(s) |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 2 | R moyen recalculé = verdict.json | ok | écart 0,0e+00 |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 2 | nombre de trades recalculé = verdict.json | ok | 17 contre 17 |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 2 | R net = R brut − coûts, trade par trade | ok | écart maximal 0,0e+00 |
| Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 2 | ligne de clôture = verdict.json (run, issue, R moyen, portes) | ok |  |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 1 | run présent dans data/runs | ok |  |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 1 | run journalisé dans RUNS.jsonl (candidate, empreinte, issue) | ok | 1 ligne(s) |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 1 | R moyen recalculé = verdict.json | ok | écart 0,0e+00 |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 1 | nombre de trades recalculé = verdict.json | ok | 11 contre 11 |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 1 | R net = R brut − coûts, trade par trade | ok | écart maximal 0,0e+00 |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 1 | ligne de clôture = verdict.json (run, issue, R moyen, portes) | ok |  |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 2 | run présent dans data/runs | ok |  |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 2 | run journalisé dans RUNS.jsonl (candidate, empreinte, issue) | ok | 1 ligne(s) |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 2 | R moyen recalculé = verdict.json | ok | écart 0,0e+00 |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 2 | nombre de trades recalculé = verdict.json | ok | 13 contre 13 |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 2 | R net = R brut − coûts, trade par trade | ok | écart maximal 0,0e+00 |
| Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 2 | ligne de clôture = verdict.json (run, issue, R moyen, portes) | ok |  |

Rapport écrit par le programme (`beta/rapport/experience.py`), sans interprétation.
