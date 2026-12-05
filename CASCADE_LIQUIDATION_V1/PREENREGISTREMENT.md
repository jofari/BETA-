# Hypothèse cascade de liquidation – version 1 — préenregistrement

- **Écrit le** : 04/12/2026 (UTC), **modifié le 05/12/2026 avant le gel** (option 2 de Jonas sur
  le seuil de 70 %, voir « Ce qui était déjà connu »), avant toute mesure sur l'année d'ajustement (2023) et sur
  l'année de mesure (2024). Mission de Jonas du 04/12/2026 ; réponses de Jonas aux questions 1 à 5
  du même jour (`DECISIONS.md`, section « Hypothèse cascade de liquidation – version 1 »).
  Spécification : `/root/rapports/2026-12-04_cascade-liquidation-v1_specification.md`.
- **Id au registre** : `CASCADE_LIQUIDATION_V1`, famille **trading actif**, **12 essais**
  (accord de Jonas, question 4). Compteur trading au préenregistrement : 99 → 100 ; après la
  mesure : 99 + 12 = 111.
- **Code** : `beta/cascade_liquidation/` (paramètres figés dans `parametres.py`), lancé par
  `scripts/mesurer_cascade_liquidation_v1.py`. Les empreintes SHA-256 de ce texte et du code sont
  écrites au registre ; le script de mesure refuse de tourner si l'une a changé.
- **Issue attendue** : **infirmée** (Jonas : « je pense qu'elle va être infirmée car très peu
  détaillée »), ou indécidable faute de trades (voir « Ce qui était déjà connu »).
- **Mesure** : pas avant le 06/12/2026 (une nuit entre le gel et le lancement).

## Hypothèse

Sur le perpétuel BTCUSDT de Binance, quand le mark price est proche d'un niveau de liquidation
reconstruit (cluster), que la probabilité estimée qu'il touche le niveau dans l'horizon (5 ou
15 minutes) atteint 70 %, et que l'espérance estimée avec la probabilité que la cascade parte
est positive,
une position dans le sens de la cascade, avec bascule en sweep (retour à la moyenne) si la
cascade ne part pas dans les 30 minutes, a une espérance strictement positive en R après frais
VIP 0, slippage et funding, en 2024, modèles ajustés sur 2023 et gelés.

## Les 12 essais (grille fermée)

Entrée A (avant le niveau), B (à la cassure), C (pendant la cascade) × horizon 5 / 15 minutes ×
sortie par stabilisation de l'OI, définition 1 / 2. Noms : `cascade_v1_entree_<A|B|C>_h<5|15>_stab<1|2>`.
La sortie au temps (30 minutes après la confirmation) est calculée pour chaque essai en
**comparaison seulement** : elle ne compte pas comme essai et ne décide de rien.

## Données (toutes OBSERVÉES sauf mention)

- Dernier prix : aggTrades Binance agrégés à la minute (lake `vision`). Mark : markPriceKlines
  1 minute (lake `vision`, ajouté le 04/12/2026 ; trous uniquement avant 2022).
- OI : metrics 5 minutes, supposé connu 1 minute après son horodatage.
- Profondeur ± 1 % : bookDepth (depuis le 01/01/2023). Funding : dernier taux réglé.
- DVOL Deribit horaire : dernière heure **terminée**.
- Niveaux de liquidation : **ESTIMÉS** (solution 3 de la mission : reconstruction à partir de
  l'OI, du prix et d'une répartition supposée des leviers 10/25/50/100× = 30/30/25/15 %, moitié
  longs moitié shorts, marge de maintenance 0,4 %). Aucune solution gratuite existante ne donne
  un historique (solution 1) ; les positions publiques Hyperliquid (solution 2) n'existent que
  depuis leur collecte du 04/12/2026 (DS1) : elles serviront en paper, pas ici.
- Rien n'est rempli : une minute sans transaction ne porte aucune décision.

## Périodes

- HAR-RV ajusté sur 2020-2022. Niveaux amorcés depuis le 01/10/2022.
- **Ajustement** (modèles de probabilité, gain et perte moyens pour l'espérance) : 2023.
- **Mesure** (12 essais, calibration, batterie) : 2024, modèles gelés. Hold-out de BETA (2025 et
  après) jamais lu.
- **Diagnostic des niveaux** contre les liquidations réellement observées par DS1 : période 1
  (amorçage dès le 02/10/2026, validation du 19/10 au 19/11/2026). **Période 2 (20/11 → 04/12/2026)
  = hold-out**, ouverte une seule fois plus tard, sur décision de Jonas (question 1).

## Règles (comment le code les lit, écrites avant tout calcul)

Le détail de chaque convention est dans les docstrings de `simulation.py`, `probabilites.py`,
`niveaux.py` et `donnees.py` ; leurs empreintes sont au registre. Résumé :

1. **Décision** à la clôture de la minute ; un ordre au marché s'exécute à l'ouverture suivante.
2. **P(toucher)** = principe de réflexion 2(1 − Φ(d / σ√T)) avec σ par minute tiré du HAR, puis
   correction logistique (logit de la base, z, écart volatilité réalisée prévue − DVOL, log du
   rapport vol de la dernière heure / σ). **P(casser | toucher)** = logistique sur variation d'OI
   sur 1 h, taille du cluster / OI en USD, funding signé, part de la profondeur du côté traversé.
   Ajustées sur une minute sur cinq de 2023. Le produit des deux (P combinée) n'est plus une règle
   (option 2, 05/12) : il reste affiché dans la calibration.
3. **Cascade** : après le premier contact du mark avec le niveau, dans les 30 minutes, le mark
   dépasse le niveau de 0,25 % ET l'OI connu a baissé d'au moins 0,5 % depuis le contact.
4. **Signal** (option 2 de Jonas, 05/12/2026) : P(toucher) ≥ 70 % ET p × gain moyen − (1 − p) ×
   perte moyenne > 0, avec p = P(casser | toucher) (gain et perte
   moyens des trades cascade de l'essai en 2023 ; moins de 10 trades cascade en 2023 → filtre non
   appliqué, réserve écrite au rapport). Un signal par côté toutes les 30 minutes.
5. **Entrées** : A = limite au dernier prix, 5 minutes, remplie seulement si le prix la traverse,
   maker sans slippage ; B = au marché à l'ouverture qui suit le contact ; C = au marché à
   l'ouverture qui suit la confirmation ; B et C : taker + 10 pb de slippage (cas pessimiste).
6. **Stop** posé à l'entrée : 2 σ √30 ; touché sur le dernier prix ; stop et sortie dans la même
   minute → le stop d'abord. Sortie au stop : taker + 5 pb.
7. **Sorties cascade** : non confirmée 30 minutes après le contact (ou pas de contact dans les
   30 minutes après le signal) → au marché ; confirmée → à la stabilisation de l'OI (définition 1 :
   |variation| sur un pas de 5 min < 0,1 % ; définition 2 : sur 15 min < 0,2 %), au plus tard
   120 minutes après l'entrée. Sorties au marché : taker + 5 pb.
8. **Sweep** : contact sans cascade dans les 30 minutes et mark revenu du bon côté → position
   inverse au marché, objectif = 0,5 × amplitude des 3 dernières heures (limite maker), même stop,
   sortie au marché au bout de 30 minutes.
9. **Risque** : 2 % du capital initial (100 000) par trade, taille = 2 % / distance du stop ;
   aucune limite de positions (mission) ; pause de 24 h après 5 pertes d'affilée (durée :
   proposition de Claude, la mission ne la donne pas) ; exposition maximale affichée. Funding payé
   si la position traverse 00, 08 ou 16 h UTC.
10. **Frais** Binance VIP 0 : maker 0,02 %, taker 0,05 % (question 5).

## Métrique primaire et règle de décision

- **Métrique primaire** : R moyen net par trade de chaque essai en 2024 (cascade et sweep
  ensemble).
- **Verdict par essai** : celui de la batterie de BETA (`batterie.issue`), comme pour tous les
  tests : S0-S10, N figé = compteur trading + 12, Benjamini-Hochberg sur la famille de 12, S7, S9
  et S10 (PBO du choix parmi les 12, seuil 20 %) sur le lot, S8 contre le buy-and-hold du BTC
  (perpétuel, 1 h) sur 2024.
- **Verdict de l'expérience** (même règle que R13/R14) : confirmée si au moins un essai est
  confirmé ; sinon indécidable si au moins un est indécidable ; sinon infirmée.
- **Critère de validation de Jonas**, affiché essai par essai : espérance positive ET résultat
  net positif après frais. Il ne remplace pas la batterie.
- **Plafond déclaré** : S5 (marchés synthétiques) n'est pas exécutable — aucun générateur de BETA
  ne simule ensemble prix, mark, OI et carnet. Une porte non exécutée interdit « confirmée » :
  **l'issue de chaque essai est au mieux INDÉCIDABLE.** Un essai à moins de 30 trades est
  indécidable (règle du banc) : le rapport l'écrit en tête.
- **Différence déclarée avec le moteur** : aucune élimination des chevauchements (aucune limite de
  positions) ; la courbe somme les R de positions simultanées.

## À rapporter (écrit par le programme)

Nombre de trades, taux de réussite, drawdown maximal, R moyen et total, résultat net ; courbes de
calibration et Brier (base de réflexion, corrigée, casser | toucher, combinée) sur 2024 ; cascade
contre sweep ; A / B / C ; 5 / 15 minutes ; stabilisation contre temps ; raisons de sortie ;
exposition maximale ; diagnostic des niveaux (part des liquidations observées à ± 0,25 % d'un
cluster, contre la part attendue au hasard) ; avertissement si n est petit.

## Ce qui était déjà connu au moment d'écrire ceci

- Pendant l'inventaire des données (04/12), les montants quotidiens de liquidations BTC de DS1
  ont été affichés pour toute la période de DS1, période 2 comprise (écrit dans `DECISIONS.md`).
  Ils n'ont servi à fixer aucun paramètre.
- **Essai de fonctionnement** sur la période d'amorçage seulement (01/10 → 31/12/2022, hors
  ajustement et hors mesure), profondeur remplacée par une valeur fixe (bookDepth n'existe pas en
  2022) : 132 480 minutes ; niveau du dessous trouvé 55,2 % des minutes, du dessus 40,9 % ;
  coefficients HAR sur 2020-2022 [0,0007 ; 0,4217 ; 0,1261 ; 0,0843] ; horizon 15 min : 25 460
  lignes d'échantillon, 237 contacts, 87 cascades ; **2 minutes seulement avec P combinée ≥ 70 %**
  en trois mois ; un trade par essai dont le R n'a pas été regardé. Conséquence attendue :
  **très peu de trades en 2024, n probablement trop petit** (indécidable). Le seuil de 70 % n'a pas
  été touché : c'est celui de la mission, et le changer après avoir vu ce compte serait un réglage.
- **Option 2 (05/12/2026)** : après l'essai ci-dessus, Claude a demandé à Jonas où porte le
  seuil de 70 %. Jonas (05/12) : « option 2 », et « les 70 pourcent [sont] une estimation
  grossière ». Le seuil reste 70 % ; il porte sur P(toucher) seul, P(casser | toucher) ne décide
  que par l'espérance. **Ce choix suit un COMPTE de minutes sur l'amorçage, aucun R n'a été
  regardé.** Recompté le 05/12 sur la même période d'amorçage, modèles ajustés sur elle,
  profondeur fixe, avant filtre d'espérance : horizon 5 min, 10 minutes (bas) et 4 (haut) avec
  P(toucher) ≥ 70 %, **6 signaux** ; horizon 15 min, 25 et 18 minutes, **14 signaux** (contre
  0 et 2 minutes avec le produit dans chaque cas). Conséquence attendue : n reste petit en 2024,
  plusieurs essais probablement sous 30 trades (indécidables).
- Aucune donnée de 2023 ou 2024 n'a été lue pour autre chose que vérifier la couverture des
  séries (dates, jours manquants du mark price).
- Tests du module (14) sur données synthétiques ; essai de plomberie de la batterie sur des trades
  aléatoires dans un registre temporaire.
