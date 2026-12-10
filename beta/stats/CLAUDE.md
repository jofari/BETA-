# CLAUDE.md — `beta/stats/` : les portes, et les outils qui ne sont pas des portes

> Famille 2 (utile dans ce dossier) : se charge quand on travaille ici. Écrit le 15/11/2026.

## Deux sortes de modules, à ne jamais mélanger

**Les dix portes** rendent l'issue d'une candidate (`batterie.evaluer`, `batterie.issue`).

| Porte | Module | Ce qu'elle demande | Seuil (`batterie.py`) |
|---|---|---|---|
| S0 | `descriptif` | le plus petit effet détectable, avant toute p-value | réserve, pas un seuil |
| S1 | `multitest.benjamini_hochberg` | reste-t-il quelque chose sur la famille déclarée ? | FDR 10 % |
| S2 | `multitest.sharpe_degonfle` | le Sharpe survit-il aux N essais du compteur ? | DSR ≥ 0,95 |
| S3 | `bootstrap` | l'écart survit-il à la dépendance temporelle, sur 3 longueurs de bloc ? | p ≤ 0,05 partout |
| S4 | `montecarlo` | la séquence observée était-elle chanceuse ? | P(perte) ≤ 10 % |
| S5 | `synthetique` | gagne-t-elle plus que sur un marché sans structure ? | 95ᵉ centile |
| S6 | `walkforward` | l'edge tient-il par sous-période ? (test de stabilité, pas une validation croisée) | efficacité ≥ 0,5, couples perdants ≤ 35 % |
| S7 | `multitest.reality_check` | la meilleure du lot bat-elle zéro ? | p ≤ 0,05 |
| S8 | `reference` | bat-elle le hold, mêmes coûts, en rendement ET en Sharpe ? | écarts > 0 |
| S9 | `diversification` | est-elle autre chose qu'une copie ? | corrélation < 0,70 |
| S10 | `pbo`, `cscv` | choisir la meilleure du lot, est-ce du surapprentissage ? | PBO < 20 % |

**Les outils informatifs** (15/11/2026) donnent des chiffres à lire à côté. Aucun seuil, aucun
verdict, rien dans `batterie.issue`.

| Module | Ce qu'il donne |
|---|---|
| `sharpe` | erreur-type du Sharpe, PSR, longueur minimale (MinTRL), durée minimale de backtest après N essais (MinBTL), annualisation corrigée de l'autocorrélation (Lo), écart de deux Sharpe (Memmel, bootstrap apparié) |
| `risque` | Sortino, Omega, VaR et CVaR, VaR de Cornish-Fisher, table des drawdowns, Ulcer, CDaR, drawdown rejoué par blocs, alpha et bêta contre une référence (Newey-West), comparaison à volatilité égale |
| `robustesse` | concentration des gains, stress des coûts et multiple qui annule le R moyen, R par année, R sans une paire |
| `selection` | SPA de Hansen (trois p-values), p-values ajustées de Romano-Wolf |
| `fiche` | assemble le tout pour un run enregistré ; `scripts/fiche_robustesse.py <run_id>` |

## Batterie v2 (Jonas, 09/12/2026, corrigée le 10/12)

`batterie_v2.py` ne juge que les expériences préenregistrées avec `batterie="v2"` ; toutes les
autres restent jugées par S1-S10. Cinq phases (0 à 4), **arrêt au premier échec de phase**,
cinq verdicts : INVALIDE, INDÉCIDABLE, INFIRMÉE, NEUTRE, VALIDÉE, plus des **mentions** à côté
(funding, biais de survie multi-paires) qui ne changent jamais l'issue. Seuils en constantes du
module. Texte de Jonas, défauts tranchés le 10/12 : `DECISIONS.md` § Batterie v2.

| Phase | Porte | Ce qu'elle demande | Seuil |
|---|---|---|---|
| 0 | J1 coûts inclus | frais, slippage, spread et funding facturés ; funding connu, trous au pire funding observé | couverture ≥ 99 % |
| 0 | J2 causalité | l'épreuve du moteur sur les séries du run | ok |
| 0 | J3 biais de survie | **statut**, pas une porte ; « non vérifié » en mention si plusieurs paires | — |
| 0 | J4 ordres limites | cible remplie seulement si traversée (`Run.remplissage_tp`) | `traverse` |
| 0 | J5 journal des essais | expérience au registre, compteur ≥ 1 | — |
| 0 | J7 type de stratégie | le type préenregistré colle aux trades (long seul, un actif, plusieurs paires, neutre) | — |
| 0 | J6 puissance (`puissance`) | n effectif ≥ ⌈(2,487 · σ / edge)²⌉, σ borné par la cible préenregistrée | — |
| 1 | F1 coûts × 2 | espérance à frais + slippage + spread doublés (pas le funding) | > 0 |
| 1 | F2 Sharpe annualisé | P&L journalier **marqué au marché** (la même série que la phase 4), √365 | > 0,5 |
| — | funding (mention) | hors funding, et stressé (payé × 2, encaissé × 0,5) : ≤ 0 = mention, jamais une porte | — |
| 2 | C1 placebo (`placebo`) | bat des entrées tirées au hasard (un décalage commun du calendrier, bruit à la volatilité du moment réel) — **le test central** | p ≤ 0,05 ; ≤ 0,04 si la volatilité saute |
| 2 | C2 Sharpe dégonflé | `multitest.sharpe_degonfle` au N du compteur | ≥ 0,95 |
| 2 | C3 IC bootstrap | borne basse de l'IC à 95 %, trois longueurs de bloc | > 0 |
| 2 | C4 concentration | sans le meilleur mois, sans la meilleure paire | > 0 |
| 2 | C5 plateau | voisins à ±1 cran, rejoués par le moteur ; un voisin impossible compte contre, un voisin sans effet (même à cran × 2) est non informatif et sort du compte | ≥ 70 % des voisins informatifs |
| 2 | C6 stabilité | majorité stricte des années et des paires | — |
| 2 | C7 PBO | dès 10 candidates dans l'expérience (lot, tailles déclarées, candidates journalisées) | < 0,20 |
| 3 | H1 puissance hors échantillon | attendue (sur la durée seule), puis réalisée | n requis |
| 3 | H2 hors échantillon | ouvert une fois, seulement si les phases 0 à 2 passent | > 0 et ≥ 50 % de l'IS |
| 4 | A1 alpha actif | un actif, long et short : `risque.alpha_beta` contre cet actif, Newey-West | constante et borne basse > 0 |
| 4 | A1 alpha BTC | plusieurs paires : la même régression contre le BTC | constante et borne basse > 0 |
| 4 | A2 buy-and-hold | long seul : hold des mêmes paires à volatilité égale | écart > 0 |
| 4 | A3 neutralité | neutre au marché : corrélation au BTC, alpha et bêta affichés | ≤ 0,20 en valeur absolue |

Une porte **sans objet** (C7 sous 10 candidates, les références de la phase 4 qui ne sont pas
celle du type)
n'est pas dans `portes` : elle est expliquée dans `detail["sans_objet"]`. Une porte requise et
non exécutée vaut `None` et interdit VALIDÉE. Le plateau, l'ouverture du hors échantillon et
les rendements du BTC sont fournis par le moteur (`pipeline`) sous forme de fonctions, que la
batterie appelle au plus une fois et seulement si leur phase est atteinte : le module ne
connaît toujours que des séries (règle n° 3).

## Règles du dossier

1. **Un seuil de porte ne change que par décision de Jonas**, consignée dans `DECISIONS.md`. Un
   défaut de CALCUL se corrige (avec un test qui le montre, et la date dans le commentaire) ; une
   RÈGLE ne se corrige pas, elle se propose. Huit propositions attendent (`DECISIONS.md`,
   « Portes 2 à 9 »).
2. **Un outil informatif ne devient jamais une porte en silence.** Pas de `passe`, pas de seuil,
   pas d'adjectif dans sa sortie. S'il doit devenir une porte, c'est une décision.
3. **Tout module ici ne connaît que des séries** (R par trade, P&L journalier, courbe) : jamais
   une stratégie, jamais le lake. C'est ce qui permet de juger un backtest freqtrade, un rejeu du
   moteur ou une série venue d'ailleurs.
4. **Un paramètre de méthode est fixé AVANT de voir le résultat** et vit en constante de module
   (longueurs de bloc, nombre de tirages, nombre de plis). On ne le règle pas run par run.
5. **Une porte non exécutée vaut `None`, jamais `True`.** Un outil sans ses données rend
   `{"raison": ...}`, jamais un zéro de remplissage.
6. **La courbe du moteur est à risque fixe, non composée** : elle peut passer sous zéro. Tout
   P&L journalier se calcule par différence (`diff`) ou en somme des R clôturés
   (`pbo.rendements_lot`), jamais par `pct_change` — défaut corrigé trois fois (S8 le 15/10, S9 le
   05/11, comparaison le 15/11).
7. **Chaque formule a un test contre une valeur faite à la main ou une propriété connue**
   (calibration sous H0, cas limite), pas contre sa propre sortie. `tests/test_stats.py`,
   `test_audit_portes_0511.py`, `test_outils_stats.py`, `test_pbo.py`, `test_cscv.py`.
8. Après une mesure, les chiffres et le verdict sortent du programme
   (`scripts/rapport_experience.py`), pas de Claude.

## Ce qui a été relu et quand

- 13/10 : coûts du moteur (spread d'un tick, frais des deux côtés).
- 15/10 : S6 (in-sample négatif), S8 (Sharpe par différence).
- 05/11 : S4, S5, S6, S7, S9, MDE (rapport `/root/rapports/2026-11-05_audit-portes-batterie.md`
  sur le VPS). S3 vérifiée bien calibrée, non modifiée.
- 15/11 : prix de sortie du moteur, comparaison à AritV1 ; ajout des outils informatifs.
