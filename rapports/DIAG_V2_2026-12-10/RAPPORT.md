# Diagnostic v2 — DIAG_V2_2026-12-10

Écrit par `scripts/diagnostic_v2.py`. **Diagnostic, coffre fermé** : aucune issue n'est un verdict, le compteur n'a pas bougé, le coffre (2025+) n'a pas été ouvert. « Coffre » = toutes les phases 0 à 2 franchies : candidate à un vrai préenregistrement v2.

| Candidate | Origine | Réglages | Type | Trades | R moyen | Sharpe (marqué) | p placebo (seuil) | Phase atteinte | Portes échouées | Mentions |
|---|---|---|---|---|---|---|---|---|---|---|
| `auto_r7_01` | R7 | BTC/ETH/SOL/BNB/LINK/XRP 4h, cible 2 R, 96 bougies (run R7 d'origine) | multi_paires | 2961 | -0.1078 | -0.91 | — (—) | filtres | F1_couts_x2, F2_sharpe_annuel | BIAIS DE SURVIE NON VERIFIE : aucune paire retiree de la cote dans les donnees, sur une strategie a 6 paires |
| `auto_r7_03` | R7 | BTC/ETH/SOL/BNB/LINK/XRP 4h, cible 2 R, 96 bougies (run R7 d'origine) | multi_paires | 102 | +0.3705 | 0.96 | — (—) | justesse | J6_puissance | BIAIS DE SURVIE NON VERIFIE : aucune paire retiree de la cote dans les donnees, sur une strategie a 6 paires |
| `liquidity_ny_stop_050` | R8 | BTC/ETH/SOL/BNB/LINK/XRP 5m, cible 3 R, 72 bougies (run R8 d'origine) | multi_paires | 10744 | -0.2193 | -3.56 | — (—) | filtres | F1_couts_x2, F2_sharpe_annuel | BIAIS DE SURVIE NON VERIFIE : aucune paire retiree de la cote dans les donnees, sur une strategie a 6 paires |
| `liquidity_ny_stop_100` | R8 | BTC/ETH/SOL/BNB/LINK/XRP 5m, cible 3 R, 72 bougies (run R8 d'origine) | multi_paires | 10744 | -0.1435 | -2.96 | — (—) | filtres | F1_couts_x2, F2_sharpe_annuel | BIAIS DE SURVIE NON VERIFIE : aucune paire retiree de la cote dans les donnees, sur une strategie a 6 paires |
| `liquidity_ny_stop_150` | R8 | BTC/ETH/SOL/BNB/LINK/XRP 5m, cible 3 R, 72 bougies (run R8 d'origine) | multi_paires | 10744 | -0.1138 | -2.94 | — (—) | filtres | F1_couts_x2, F2_sharpe_annuel | BIAIS DE SURVIE NON VERIFIE : aucune paire retiree de la cote dans les donnees, sur une strategie a 6 paires |
| `r10_conjonction` | R10 | BTC/ETH/SOL/BNB/LINK/XRP 4h, cible 2 R, 96 bougies (defaut du moteur) | multi_paires | 326 | -0.0872 | -0.32 | — (—) | justesse | J6_puissance | BIAIS DE SURVIE NON VERIFIE : aucune paire retiree de la cote dans les donnees, sur une strategie a 6 paires |
| `r10_disjonction` | R10 | BTC/ETH/SOL/BNB/LINK/XRP 4h, cible 2 R, 96 bougies (defaut du moteur) | multi_paires | 1507 | -0.0564 | -0.39 | — (—) | filtres | F1_couts_x2, F2_sharpe_annuel | BIAIS DE SURVIE NON VERIFIE : aucune paire retiree de la cote dans les donnees, sur une strategie a 6 paires |
| `r2_mean_reversion` | R2 | BTC/ETH 4h, cible 2 R, 96 bougies (CHANTIERS (R2)) | multi_paires | 790 | -0.2299 | -1.70 | — (—) | filtres | F1_couts_x2, F2_sharpe_annuel | BIAIS DE SURVIE NON VERIFIE : aucune paire retiree de la cote dans les donnees, sur une strategie a 2 paires |
| `r4_fear_greed_contrarian` | R4 | BTC/ETH/SOL/BNB/LINK/XRP 4h, cible 2 R, 96 bougies (defaut du moteur) | multi_paires | 801 | -0.0705 | -0.32 | — (—) | justesse | J6_puissance | BIAIS DE SURVIE NON VERIFIE : aucune paire retiree de la cote dans les donnees, sur une strategie a 6 paires |
| `r9_funding_contrarian` | R9 | BTC/ETH/SOL/BNB/LINK/XRP 4h, cible 2 R, 96 bougies (defaut du moteur) | multi_paires | 1118 | -0.0476 | -0.32 | — (—) | filtres | F1_couts_x2, F2_sharpe_annuel | BIAIS DE SURVIE NON VERIFIE : aucune paire retiree de la cote dans les donnees, sur une strategie a 6 paires |

## Non mesurables sur cette machine

- `r11_credit_contrarian` : aucun trade : une donnee d'entree de la candidate manque probablement sur cette machine (serie macro non jointe)
- `r13_ny_or_stop_050` : series absentes du lake de cette machine : ['XAU_SPOT']
- `r13_ny_or_stop_100` : series absentes du lake de cette machine : ['XAU_SPOT']
- `r13_ny_or_stop_150` : series absentes du lake de cette machine : ['XAU_SPOT']
- `r14_ny_ndx1h_stop_050` : series absentes du lake de cette machine : ['NDX']
- `r14_ny_ndx1h_stop_100` : series absentes du lake de cette machine : ['NDX']
- `r14_ny_ndx1h_stop_150` : series absentes du lake de cette machine : ['NDX']
