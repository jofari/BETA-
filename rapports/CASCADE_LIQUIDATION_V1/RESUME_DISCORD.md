# 🟠 CASCADE_LIQUIDATION_V1 — rapport du programme — 2026-12-06

**Verdicts au registre : CASCADE_LIQUIDATION_V1 INDÉCIDABLE.**
État du calcul : expérience non close ou indécidable ; 72 contrôles sur 72 passés (pastille = état du calcul, pas jugement du résultat).

## CASCADE_LIQUIDATION_V1 — CASCADE_LIQUIDATION_V1 — INDÉCIDABLE
- Préenregistrée le 05/12/2026 (N = 100) ; close le 06/12/2026 ; conforme à l'issue attendue : non
- Série : BTC 1m
```
variante                                                                                    issue           n   R net  R brut  coûts    MDE  échouées
Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 1         indécidable    15   −0,31   −0,24   0,07   0,92  7/10
Test entree avant niveau - horizon 5 minutes - sortie stabilisation OI definition 2         indécidable    16   −0,31   −0,24   0,07   0,88  7/10
Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 1        infirmée       44   −0,37   −0,30   0,08   0,46  8/10
Test entree avant niveau - horizon 15 minutes - sortie stabilisation OI definition 2        infirmée       40   −0,38   −0,30   0,08   0,48  8/10
Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 1         indécidable    13   −0,09   +0,00   0,09   1,06  7/10
Test entree a la cassure - horizon 5 minutes - sortie stabilisation OI definition 2         indécidable    16   −0,22   −0,12   0,10   0,86  7/10
Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 1        infirmée       30   −0,25   −0,15   0,10   0,63  8/10
Test entree a la cassure - horizon 15 minutes - sortie stabilisation OI definition 2        infirmée       32   −0,31   −0,22   0,10   0,58  8/10
Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 1   indécidable    17   −0,04   +0,05   0,09   0,90  7/10
Test entree pendant la cascade - horizon 5 minutes - sortie stabilisation OI definition 2   indécidable    17   −0,09   −0,00   0,09   0,88  7/10
Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 1  indécidable    11   +0,11   +0,20   0,09   0,99  7/10
Test entree pendant la cascade - horizon 15 minutes - sortie stabilisation OI definition 2  indécidable    13   −0,07   +0,03   0,09   0,87  7/10
```
R net, R brut et coûts : moyennes par trade, en R (R brut et coûts recalculés depuis les trades ; la règle ne porte que sur le R net).
- Buy-and-hold du même actif sur la même période (S8) : +96,86 % ; S8 franchie par 0 variante(s) sur 12
- Épreuve de causalité sur la série mesurée : non enregistrée avec les runs (le moteur l'enregistre depuis le 04/11/2026)

## Compteur d'essais
- CASCADE_LIQUIDATION_V1 (trading) : N = 100 au préenregistrement, lot jugé à N = 112
- Aujourd'hui : trading 111

## Fichiers
- `rapports/CASCADE_LIQUIDATION_V1/RAPPORT.md` (joint) : préenregistrement mot pour mot, batterie porte par porte, sorties, sens, années, contrôles de cohérence
- Code `c3f9dc6` ; runs f2e2b47be6a1, e75e14e02ac1, d99d6749911d, 65fa1d306d76, 39547c8942fd, 72adac866a3e, d39e2e7e43b0, f667cc5affb8, bc9129e06f05, da74a5f1d030, 9bbb248c79e5, 34308eba1cbe

Message écrit par le programme (`beta/rapport/experience.py`), sans interprétation.
