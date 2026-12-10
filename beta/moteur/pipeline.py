"""Le chemin complet d'une candidate : donnees -> signaux -> trades -> batterie -> verdict.

C'est le seul endroit du projet ou les trois etages se rencontrent. Il est volontairement
mince : tout ce qui est decision statistique vit dans `beta.stats`, tout ce qui est
geometrie vit dans `beta.moteur.espace_r`, et rien de tout cela ne remonte ici.

Un run ne peut pas exister sans preenregistrement (`contrats.Run` s'en charge), et le
verdict qui en sort ne peut pas etre CONFIRMEE si une porte a echoue ou n'a pas tourne
(`contrats.Verdict` s'en charge). Le pipeline n'a donc aucun moyen de contourner le
protocole, meme par erreur — c'est ce qui permet de le lancer en boucle sur des dizaines de
candidates sans le relire a chaque fois.

Depuis le 04/11/2026, aucun chiffre ne sort non plus d'une candidate que l'epreuve de
causalite n'a pas passee SUR LES SERIES DU RUN (`eprouver_le_run`) : l'epreuve de l'atelier
tournait sur une serie temoin, et une candidate posee a la main dans `beta/candidates/` n'en
passait aucune. Son rapport est ecrit avec le run (`epreuve.json`).
"""

from __future__ import annotations

import dataclasses
import functools
import inspect
import json
import logging
from datetime import UTC, datetime

import numpy as np
import pandas as pd

from beta import config
from beta.lake import lecture, univers
from beta.moteur import causalite, espace_r
from beta.moteur.contrats import (
    INDECIDABLE,
    TOUCHE,
    TRAVERSE,
    Candidate,
    ContratError,
    Run,
    Verdict,
)
from beta.protocole import experiences, holdout
from beta.stats import batterie, batterie_v2, multitest, synthetique

log = logging.getLogger("beta.moteur.pipeline")

RESULTATS = config.DATA / "runs"
N_CHEMINS_SYNTHETIQUES = 200
CAPITAL = 100_000.0
RISQUE_PAR_TRADE_PCT = 1.0
# Batterie v2, plateau : les parametres de la barriere que le moteur fait varier lui-meme. Tout
# autre cran preenregistre designe un argument nomme de `signaux()` de la candidate.
PARAMETRES_DU_RUN = ("take_profit_r", "horizon_bougies", "stop_atr")
# Batterie v2, plateau : un voisin sans effet est rejoue une fois a cran x ce facteur avant
# d'etre dit non informatif (Jonas 10/12/2026, V2-13).
ELARGISSEMENT_CRAN = 2


def _bornes_du_split(run: Run) -> tuple[str | None, str | None]:
    """Traduit le split en bornes de dates. Le hold-out n'est pas une option par defaut.

    Passer par des bornes plutot que par un filtre pose apres coup evite de charger en
    memoire des donnees qu'on n'a pas le droit de regarder : ce qui n'est pas lu ne peut
    pas fuiter dans une moyenne.
    """
    debut, fin = run.debut, run.fin
    coupure = holdout.DEBUT.date().isoformat()
    if run.split == holdout.TRAIN:
        # Bornes INCLUSIVES : la fin s'arrete juste avant DEBUT (audit du 13/10 : couper a
        # DEBUT lisait la premiere bougie du hold-out).
        fin = holdout.borner_train(fin)
    else:
        debut = max(debut, coupure) if debut else coupure
    return debut, fin


def series_du_run(run: Run) -> dict[str, pd.DataFrame]:
    """OHLCV de chaque paire du run, deja borne au split autorise.

    Le funding rate est joint comme colonne `funding_rate` (chantier D5) : la colonne vaut
    le taux dont le reglement est STRICTEMENT anterieur a l'ouverture de la bougie — donc
    connu au moment de l'entree, sans look-ahead. Une paire sans funding reste utilisable :
    la colonne est simplement absente, et les candidates qui n'en ont pas besoin l'ignorent.
    """
    debut, fin = _bornes_du_split(run)
    return charger_series(run.paires, run.timeframe, debut=debut, fin=fin)


def charger_series(paires: tuple[str, ...], timeframe: str, debut: str | None = None,
                   fin: str | None = None) -> dict[str, pd.DataFrame]:
    """Les series telles qu'une mesure les lit, SANS Run : bornes donnees par l'appelant.

    Sert a l'epreuve de l'atelier sur la serie reelle (04/11/2026), qui tourne avant le
    preenregistrement et ne peut donc pas construire de Run : elle lit ainsi exactement ce
    que lira la mesure — memes colonnes jointes, meme tick. Le split n'est PAS applique ici :
    l'appelant passe `holdout.borner_train(fin)` pour rester dans le train.
    """
    series = {}
    for paire in paires:
        try:
            df = lecture.load(paire, timeframe, debut=debut, fin=fin)
            df = _joindre_funding(df, paire)
            df = _joindre_macro(df, paire)
            # Le tick se lit dans les prix REELS : une colonne, pour que le temoin
            # synthetique (prix hors grille) paie le meme spread que la serie mere.
            df["tick"] = espace_r.pas_de_cotation(df)
            series[paire] = df
        except lecture.DataError as exc:
            log.error("%s %s indisponible : %s", paire, timeframe, exc)
    return series


def _est_indice(paire: str) -> bool:
    """Vrai pour SP500, XAUUSD... Un nom inconnu n'est pas un indice : on laisse la lecture
    le refuser avec son propre message plutot que de le decider ici."""
    try:
        return univers.est_indice(univers.resoudre(paire))
    except KeyError:
        return False


def _joindre_funding(df: pd.DataFrame, paire: str) -> pd.DataFrame:
    """Joint la colonne funding_rate a l'OHLCV, sans look-ahead.

    merge_asof direction backward + allow_exact_matches=False : pour chaque bougie, le taux
    retenu est celui dont le reglement est STRICTEMENT avant l'ouverture de la bougie. Un
    taux regle exactement a l'ouverture est ecarte (il n'est pas encore certain a cet
    instant). Si le funding est absent, rend df inchange — et un indice n'en a jamais
    (le funding est propre aux perpetuels) : il ressort tel quel, sans meme le chercher.
    """
    if _est_indice(paire):
        return df
    try:
        f = lecture.funding(paire)
    except lecture.DataError:
        return df
    if f.empty or df.empty:
        return df
    df = df.sort_values("date")
    # Le lake (DuckDB) rend du datetime64[us], le feather du [ms] : merge_asof exige le
    # meme dtype. On aligne le funding sur l'OHLCV.
    f = f.copy()
    f["date"] = f["date"].astype(df["date"].dtype)
    joint = pd.merge_asof(df, f, on="date", direction="backward",
                          allow_exact_matches=False)
    return joint


def _joindre_macro(df: pd.DataFrame, paire: str | None = None) -> pd.DataFrame:
    """Joint les colonnes macro (fng + series globales FRED) a l'OHLCV, decalees d'un jour.

    Toutes les series macro sont quotidiennes et publiees en fin de journee : on decale leur
    date d'un jour puis merge_asof backward (allow_exact_matches=False). Une bougie ne voit
    donc que la valeur de la veille ou d'avant — jamais celle du jour en cours. Macro absente
    => df inchange.

    Pour un indice (`paire` = SP500, XAUUSD...), le Fear & Greed est ignore — c'est un
    indicateur du sentiment CRYPTO — et seules les series globales FRED (VIX, spreads de
    credit, dollar, courbe, fed funds) sont jointes, exactement comme pour une paire.
    """
    if paire is not None and _est_indice(paire):
        fng = pd.DataFrame({"date": [], "fng": []})
    else:
        try:
            fng = lecture.fear_greed()
        except lecture.DataError:
            fng = pd.DataFrame({"date": [], "fng": []})
    globales = lecture.macro_globales()
    if df.empty or (fng.empty and globales.empty):
        return df

    fng_i = fng.set_index("date") if "date" in fng.columns else fng
    if fng_i.empty:
        macro = globales
    elif globales.empty:
        macro = fng_i
    else:
        macro = fng_i.join(globales, how="outer")
    # Le F&G est quotidien (week-end compris) mais FRED ne l'est pas : le join externe cree
    # des lignes week-end avec NaN sur les colonnes FRED. On les forward-fill (valeur de
    # vendredi) AVANT le decalage, sinon le NaN du week-end se propage au lundi via le lag.
    macro = macro.rename_axis("date").ffill()
    macro = macro.reset_index()
    macro["date"] = pd.to_datetime(macro["date"], utc=True) + pd.Timedelta(days=1)
    macro["date"] = macro["date"].astype(df["date"].dtype)
    df = df.sort_values("date")
    return pd.merge_asof(df, macro, on="date", direction="backward",
                         allow_exact_matches=False)


def eprouver_le_run(run: Run, series: dict[str, pd.DataFrame]) -> dict:
    """L'epreuve de causalite refaite par le moteur, sur les series memes du run.

    Determinisme et causalite (`causalite.eprouver_serie`) sur chaque serie, bornee au split :
    c'est exactement ce que la mesure va lire. Un refus leve `causalite.EpreuveRefusee` AVANT
    tout calcul de trade : rien n'est mesure, rien n'est journalise, le compteur ne bouge pas.
    Une serie sans signal n'est PAS un refus ici : c'est la batterie qui rend INDECIDABLE faute
    de signaux, comme avant. Le rapport (comptes de signaux par serie compris) part avec le
    run, dans `epreuve.json`.
    """
    par_serie: dict[str, dict] = {}
    refus: list[str] = []
    reserves: list[str] = []
    for paire, df in series.items():
        if df.empty:
            continue
        epreuve = causalite.eprouver_serie(run.candidate, df)
        par_serie[paire] = epreuve["mesures"]
        refus += [f"{paire} {run.timeframe} : {x}" for x in epreuve["refus"]]
        reserves += [f"{paire} {run.timeframe} : {x}" for x in epreuve["reserves"]]
    rapport = {"candidate": run.candidate.nom, "empreinte": run.candidate.empreinte,
               "timeframe": run.timeframe, "split": run.split, "ok": not refus,
               "refus": refus, "reserves": reserves, "series": par_serie,
               "le": datetime.now(UTC).isoformat()}
    if refus:
        raise causalite.EpreuveRefusee(rapport)
    return rapport


def _traverse(run) -> bool:
    """La cible doit-elle etre traversee (v2) ? Un run sans le champ est un run d'avant : non."""
    return getattr(run, "remplissage_tp", TOUCHE) == TRAVERSE


def _funding_pire(run) -> bool:
    """Un trou de funding paie-t-il le pire observe (v2, V2-9) ? Un run v1 : non, zero. Un
    diagnostic v2 (`scripts/diagnostic_v2.py`) le declare au preenregistrement."""
    return getattr(run, "batterie", "v1") == "v2" or bool(
        (getattr(run, "preenregistrement", None) or {}).get("funding_manquant_pire"))


def trades_du_run(run: Run, series: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Applique la candidate a chaque paire et empile les trades. Une ligne = un signal."""
    morceaux = []
    for paire, df in series.items():
        if df.empty:
            continue
        signaux = run.candidate.appliquer(df)
        trades = espace_r.evaluer(
            df, signaux, take_profit_r=run.take_profit_r,
            horizon_bougies=run.horizon_bougies, stop_atr=run.stop_atr,
            cout_aller_retour_pct=run.cout_aller_retour_pct,
            spread=run.spread, funding=run.funding, paire=paire,
            spread_modele=run.spread_modele,
            tp_traverse=_traverse(run), funding_manquant_pire=_funding_pire(run))
        if not trades.empty:
            morceaux.append(trades)
    if not morceaux:
        return espace_r._vide()
    return pd.concat(morceaux, ignore_index=True).sort_values("ts_entree") \
        .reset_index(drop=True)


def _resultats_synthetiques(run: Run, series: dict[str, pd.DataFrame],
                            generateur: str, n_chemins: int) -> list[float]:
    """Rejoue la candidate sur des marches fabriques. Retourne le R total de chaque chemin.

    Le rejeu se fait sur la PREMIERE paire seulement : le cout est lineaire en nombre de
    paires, et le temoin n'a pas besoin d'etre plus riche que la question qu'il pose
    (« cette forme de signal gagne-t-elle sur une serie sans structure ? »). C'est une
    limite assumee, elle est ecrite dans les reserves du verdict.

    Le R total d'un chemin est celui de la sequence ENCHAINEE (`espace_r.enchainer`, une
    position a la fois), comme le reel, et le reel est lu sur la meme paire
    (`batterie.evaluer(paire_synthetique=...)`). Jusqu'au 05/11/2026, le temoin sommait
    tous ses signaux, chevauchements compris, face au reel enchaine de toutes les paires :
    deux grandeurs sans rapport (audit du 05/11/2026).

    Le temoin paie les MEMES couts que le reel : le spread, au tick de la serie mere, et le
    funding, que `_reconstruire_ohlcv` recopie tous deux de la serie mere sur les memes dates.
    Sans cette recopie, l'ecart reel/synthetique contenait un cout de detention au lieu de
    ne contenir qu'un edge, et une candidate qui tient longtemps gagnait la porte par sa
    duree. Les colonnes exogenes qui ne sont pas des couts (fng, macro) ne sont pas
    recopiees : une candidate qui en depend ne signale donc pas sur le temoin.
    """
    if not series:
        return []
    paire, df = next(iter(series.items()))
    fabrique = synthetique.GENERATEURS[generateur]
    totaux = []
    for i, faux in enumerate(fabrique(df, n_chemins, graine=run.graine)):
        try:
            signaux = run.candidate.appliquer(faux)
            trades = espace_r.evaluer(
                faux, signaux, take_profit_r=run.take_profit_r,
                horizon_bougies=run.horizon_bougies, stop_atr=run.stop_atr,
                cout_aller_retour_pct=run.cout_aller_retour_pct,
                spread=run.spread, funding=run.funding, paire=f"{paire}~{i}",
                spread_modele=run.spread_modele,
                tp_traverse=_traverse(run), funding_manquant_pire=_funding_pire(run))
        except Exception as exc:                     # noqa: BLE001 - un chemin ne doit pas
            log.debug("chemin synthetique %d ecarte : %s", i, exc)   # tuer le temoin entier
            continue
        sequence = espace_r.enchainer(trades) if not trades.empty else trades
        totaux.append(float(sequence["r"].dropna().sum()) if not sequence.empty else 0.0)
    return totaux


def executer(run: Run, *, equities_voisines: dict[str, pd.DataFrame] | None = None,
             univers_candidates: dict[str, np.ndarray] | None = None,
             famille: pd.DataFrame | None = None, n_essais: int | None = None,
             trades_lot: dict[str, pd.DataFrame] | None = None,
             generateur_synthetique: str = "phase",
             n_chemins: int = N_CHEMINS_SYNTHETIQUES,
             enregistrer: bool = True, epreuve: dict | None = None,
             juger_v2: bool = True) -> tuple[Verdict, dict]:
    """Le run complet. Rend (verdict, artefacts) — artefacts contient trades et courbes.

    Batterie v2 (preenregistrement `batterie="v2"`, Jonas 09/12/2026) : `batterie_v2.evaluer`
    remplace S1-S10, sans chemins synthetiques. `juger_v2=False` (premier passage de
    `cribler`) mesure les trades sans juger : ni plateau, ni hors echantillon — ce passage ne
    sert qu'a reunir le lot, et ouvrir le hors echantillon la le bruler pour rien.

    `famille` ferme la dette T9. Sans elle, `batterie.evaluer` laissait
    `portes["S1_benjamini_hochberg"]` a `None`, et comme `issue()` n'accorde CONFIRMEE que
    si TOUTES les portes ont tourne (dix depuis S10, le 26/10), le plafond du banc etait
    INDECIDABLE : aucune candidate ne pouvait etre confirmee, jamais. Elle se construit dans
    `cribler()`, parce qu'une correction de tests multiples sur une famille d'un seul
    element ne corrige rien. `trades_lot` (S10) aussi : la PBO juge le choix dans le lot.

    `n_essais` fige N pour tout un lot. Depuis A1, chaque run journalise fait monter le
    compteur ; laisser chaque candidate lire `compteur()` a son tour jugerait la derniere
    du lot plus severement que la premiere, pour la seule raison qu'elle est passee apres.

    `epreuve` : le rapport d'une epreuve deja passee sur ces memes series (second passage de
    `cribler`). Absent, l'epreuve tourne ici, avant tout calcul (`eprouver_le_run`).
    """
    if run.batterie == "v2":
        _garder_v2(run, juger_v2, enregistrer)
    series = series_du_run(run)
    if not series:
        raise lecture.DataError(f"aucune serie disponible pour {run.paires} "
                                f"en {run.timeframe} — construire le lake d'abord")
    if epreuve is None:
        epreuve = eprouver_le_run(run, series)

    tous = trades_du_run(run, series)
    sequence = espace_r.enchainer(tous)
    courbe = espace_r.equity(sequence, CAPITAL, RISQUE_PAR_TRADE_PCT)
    n = experiences.n_essais_pour(run.id_experience) if n_essais is None else int(n_essais)

    if run.batterie == "v2":
        return _executer_v2(run, series, tous, sequence, courbe, n=n, epreuve=epreuve,
                            trades_lot=trades_lot, juger=juger_v2, enregistrer=enregistrer)

    synthetiques = _resultats_synthetiques(run, series, generateur_synthetique, n_chemins) \
        if n_chemins else []

    resultat = batterie.evaluer(
        sequence, equity=courbe, series_marche=series,
        n_essais=n, cout_aller_retour_pct=run.cout_aller_retour_pct,
        spread=run.spread, funding=run.funding, spread_modele=run.spread_modele,
        resultats_synthetiques=synthetiques, equities_voisines=equities_voisines,
        nom=run.candidate.nom, univers_candidates=univers_candidates,
        famille=famille, trades_lot=trades_lot,
        paire_synthetique=next(iter(series)) if synthetiques else None,
        graine=run.graine)

    reserves = list(resultat["reserves"])
    reserves.append(f"chemins synthetiques rejoues sur {next(iter(series))} seulement "
                    f"({generateur_synthetique}, {len(synthetiques)} chemins), compares au "
                    f"R total reel de {next(iter(series))}")
    reserves.append(f"{len(tous)} signaux mesures, {len(sequence)} retenus apres "
                    "elimination des chevauchements")

    if famille is None:
        reserves.append("S1 non executee : run hors lot, donc sans famille declaree — "
                        "l'issue ne peut pas depasser INDECIDABLE")
    if trades_lot is None:
        reserves.append("S10 non executee : run hors lot, la PBO juge un choix entre "
                        "plusieurs candidates — l'issue ne peut pas depasser INDECIDABLE")

    verdict = Verdict(
        run=run, issue=batterie.issue(resultat["portes"], len(sequence)),
        metriques=resultat["metriques"], portes=resultat["portes"],
        reserves=tuple(reserves), n_essais_cumules=n)

    artefacts = {"trades": tous, "sequence": sequence, "equity": courbe,
                 "detail": resultat["detail"], "series": list(series), "epreuve": epreuve}
    if enregistrer:
        _ecrire(verdict, artefacts)
    log.info("%s", verdict.texte())
    return verdict, artefacts


# =========================================================================================
# Batterie v2 (Jonas, 09/12/2026) : ce que le moteur fournit a `batterie_v2.evaluer`
# =========================================================================================

def _garder_v2(run: Run, juger: bool, enregistrer: bool) -> None:
    """Ce qu'un run v2 doit respecter AVANT qu'une seule bougie soit lue (relecture critique
    du 09/12/2026).

    - Il se mesure en train : un preenregistrement v2 autorise le coffre pour la seule
      phase 3, que la batterie ouvre elle-meme (`_ouvrir_hors_echantillon`). Un run v2 lance
      dans le coffre le lirait comme un echantillon, avant toute phase.
    - Il juge en s'enregistrant : un jugement peut ouvrir le hors echantillon, et une
      ouverture ne reste jamais sans la mesure qui l'a payee.
    - Il garde la cible preenregistree : elle fixe la puissance calculee avant le test.
    """
    if run.split != holdout.TRAIN:
        raise ContratError(f"'{run.id_experience}' (batterie v2) : un run se mesure en train ; "
                           "le hors echantillon ne s'ouvre que par la batterie, une fois, "
                           "apres les phases 0 a 2")
    if juger and not enregistrer:
        raise ContratError(f"'{run.id_experience}' (batterie v2) : un jugement s'enregistre "
                           "(il peut ouvrir le hors echantillon) — enregistrer=False "
                           "n'est permis qu'avec juger_v2=False")
    cible = run.preenregistrement.get("take_profit_r")
    if cible is not None and abs(float(cible) - float(run.take_profit_r)) > 1e-12:
        raise ContratError(f"'{run.id_experience}' (batterie v2) : cible du run "
                           f"{run.take_profit_r:g} R, preenregistree {float(cible):g} R — la "
                           "puissance a ete calculee pour celle-la")


def _executer_v2(run: Run, series: dict[str, pd.DataFrame], tous: pd.DataFrame,
                 sequence: pd.DataFrame, courbe: pd.DataFrame, *, n: int,
                 epreuve: dict | None, trades_lot: dict[str, pd.DataFrame] | None,
                 juger: bool, enregistrer: bool) -> tuple[Verdict, dict]:
    """Juge un run deja mesure en echantillon avec la batterie v2.

    Les trois fonctions passees a la batterie (plateau, hors echantillon, BTC) ne tournent que
    si leur phase est atteinte : c'est la batterie qui decide, pas le moteur. Si le hors
    echantillon a ete ouvert et que la suite casse, le run en echantillon est journalise
    quand meme (INDECIDABLE) avant de laisser remonter l'erreur : une ouverture ne reste
    jamais sans la mesure qui l'a payee.
    """
    signaux = (f"{len(tous)} signaux mesures, {len(sequence)} retenus apres elimination des "
               "chevauchements")
    artefacts = {"trades": tous, "sequence": sequence, "equity": courbe, "detail": {},
                 "series": list(series), "epreuve": epreuve, "hors_echantillon": None}
    if not juger:
        # Premier passage d'un criblage : on reunit le lot, on ne juge rien, on n'ecrit rien.
        if enregistrer:
            log.warning("%s : mesure v2 sans jugement, non enregistree", run.id)
        verdict = Verdict(run=run, issue=INDECIDABLE, metriques={"n": len(sequence)},
                          reserves=("mesure sans jugement (premier passage du criblage)",
                                    signaux), n_essais_cumules=n)
        return verdict, artefacts

    ouverture = {"tentee": False}

    def ouvrir() -> dict:
        ouverture["tentee"] = True
        return _ouvrir_hors_echantillon(run)

    try:
        resultat = batterie_v2.evaluer(
            sequence, series_marche=series, n_essais=n,
            preenregistrement=run.preenregistrement, execution=_execution_du_run(run),
            epreuve=epreuve, rendements_marche=lambda actif: _rendements_actif(run, actif),
            voisins=lambda: _voisins_du_plateau(run, series, sequence),
            trades_lot=trades_lot, hors_echantillon=ouvrir,
            jours_hors_echantillon=_jours_hors_echantillon(run),
            taille_lot=_taille_du_lot(run, trades_lot), graine=run.graine)
    except Exception:
        if ouverture["tentee"] and enregistrer:
            log.error("%s : la batterie v2 casse apres l'ouverture du hors echantillon ; le run "
                      "est journalise INDECIDABLE", run.id)
            experiences.enregistrer_run(run.id, run.id_experience, run.candidate.nom,
                                        run.candidate.empreinte, INDECIDABLE)
            experiences.marquer_mesuree(run.id_experience, run.id, INDECIDABLE)
        raise

    verdict = Verdict(run=run, issue=resultat["issue"], metriques=resultat["metriques"],
                      portes=resultat["portes"],
                      reserves=tuple(resultat["reserves"]) + (signaux,),
                      n_essais_cumules=n, mentions=tuple(resultat["mentions"]))
    artefacts["detail"] = {**resultat["detail"], "batterie": batterie_v2.VERSION,
                           "phase_atteinte": resultat["phase_atteinte"]}
    artefacts["hors_echantillon"] = resultat.get("hors_echantillon_trades")
    if enregistrer:
        _ecrire(verdict, artefacts)
    log.info("%s", verdict.texte())
    return verdict, artefacts


def _execution_du_run(run: Run) -> dict:
    """La politique de couts et d'execution du run, telle que la batterie v2 la verifie (J1, J4).

    Aucun perpetuel retire de la cote n'est dans le lake (six paires encore cotees, plus les
    TradFi) : le biais de survie est donc toujours « non verifie » ici, et le verdict le dit.
    """
    return {"frais_pct": run.frais_pct, "slippage_pct": run.slippage_pct,
            "spread": run.spread, "funding": run.funding, "spread_modele": run.spread_modele,
            "remplissage_tp": run.remplissage_tp, "take_profit_r": run.take_profit_r,
            "cout_aller_retour_pct": run.cout_aller_retour_pct,
            "funding_manquant_pire": _funding_pire(run),
            "perpetuels": [p for p in run.paires if not _est_indice(p)],
            "paires_retirees_incluses": False}


def _taille_du_lot(run: Run, trades_lot: dict[str, pd.DataFrame] | None) -> int:
    """Entre combien de candidates l'experience choisit (C7) : jamais moins que le lot mesure
    ensemble, que les tailles declarees au preenregistrement, ni que les candidates distinctes
    deja journalisees sous cette experience (relecture critique du 09/12/2026 : dix runs
    separes evitaient la PBO). Les voisins du plateau ne sont pas journalises : ils n'y sont
    pas."""
    declarees = []
    for champ in ("famille_taille", "n_configurations"):
        try:
            declarees.append(int(run.preenregistrement.get(champ) or 0))
        except (TypeError, ValueError):
            continue
    empreintes = {e.get("empreinte") for e in experiences.runs_journalises()
                  if e.get("experience") == run.id_experience and e.get("empreinte")
                  and e.get("split") != holdout.HOLDOUT}
    empreintes.add(run.candidate.empreinte)
    return max([len(trades_lot or {}), len(empreintes), *declarees])


def _rendements_actif(run: Run, actif: str) -> pd.Series | None:
    """Rendements journaliers de `actif` (cloture a cloture) sur la periode du run : la
    reference de la phase 4 v2 (le BTC, ou l'actif trade d'une strategie sur un seul actif)."""
    debut, fin = _bornes_du_split(run)
    try:
        df = lecture.load(actif, "1d", debut=debut, fin=fin)
    except (lecture.DataError, KeyError) as exc:
        log.warning("reference %s indisponible pour la phase 4 : %s", actif, exc)
        return None
    if df.empty:
        return None
    jours = pd.DatetimeIndex(pd.to_datetime(df["date"], utc=True)).as_unit("ns")
    clotures = pd.Series(df["close"].to_numpy(dtype=float), index=jours)
    return clotures.resample("1D").last().dropna().pct_change().dropna()


def _fin_hors_echantillon(run: Run) -> pd.Timestamp | None:
    """Derniere bougie hors echantillon disponible, SANS lire un prix (colonne `date` seule).

    Au timeframe du run (ce qu'on lira), a defaut en 1d (stocke pour toute paire et tout
    indice).
    """
    debut = holdout.DEBUT.date().isoformat()
    fins = []
    for paire in run.paires:
        for timeframe in dict.fromkeys((run.timeframe, "1d")):
            try:
                dates = lecture.load(paire, timeframe, debut=debut, colonnes=())
            except (lecture.DataError, KeyError, ValueError):
                continue
            if not dates.empty:
                fins.append(pd.to_datetime(dates["date"], utc=True).max())
                break
    return max(fins) if fins else None


def _jours_hors_echantillon(run: Run) -> float | None:
    """Duree du hors echantillon, en jours, SANS en lire un seul prix : la puissance attendue
    de la phase 3 se calcule avant d'ouvrir quoi que ce soit. Deja ouvert par CE run : la
    duree figee a l'ouverture (un rejeu ne voit pas les bougies arrivees depuis)."""
    deja = experiences.hors_echantillon_ouvert(run.id_experience, run.candidate.empreinte)
    if deja and deja.get("run_echantillon") == run.id and deja.get("fin_hors_echantillon"):
        fin = pd.Timestamp(deja["fin_hors_echantillon"], tz="UTC")
    else:
        fin = _fin_hors_echantillon(run)
    if fin is None:
        return None
    return float((fin - holdout.DEBUT) / pd.Timedelta(days=1)) + 1.0


def _valeur_de_base(run: Run, parametre: str):
    """La valeur d'un parametre du plateau : champ du run, ou argument nomme de `signaux()`."""
    if parametre in PARAMETRES_DU_RUN:
        return getattr(run, parametre)
    try:
        signature = inspect.signature(run.candidate.signaux)
    except (TypeError, ValueError):
        return None
    argument = signature.parameters.get(parametre)
    if argument is None or argument.default is inspect.Parameter.empty:
        return None
    return argument.default


def _voisin(run: Run, parametre: str, valeur) -> Run:
    """Le run voisin : un seul parametre deplace d'un cran, tout le reste identique."""
    if parametre in PARAMETRES_DU_RUN:
        return dataclasses.replace(run, **{parametre: valeur})
    candidate = run.candidate
    voisine = dataclasses.replace(
        candidate, nom=f"{candidate.nom}[{parametre}={valeur}]",
        signaux=functools.partial(candidate.signaux, **{parametre: valeur}),
        parametres={**candidate.parametres, parametre: valeur})
    return dataclasses.replace(run, candidate=voisine)


def _valeurs_voisines(base, cran) -> list[tuple[int, object, str | None]]:
    """(signe, valeur, raison) pour base - cran et base + cran. `raison` dit pourquoi le voisin
    n'existe pas : cran non entier sur un parametre entier, ou signe de la base franchi."""
    entier = isinstance(base, int) and not isinstance(base, bool)
    voisins = []
    for signe in (-1, 1):
        if entier and not float(cran).is_integer():
            voisins.append((signe, None, f"cran {cran} non entier sur un parametre entier"))
            continue
        valeur = base + signe * (int(cran) if entier else float(cran))
        if (base > 0 and valeur <= 0) or (base < 0 and valeur >= 0):
            voisins.append((signe, valeur, f"hors domaine : {valeur} change le signe de {base}"))
            continue
        voisins.append((signe, valeur, None))
    return voisins


def _r_de(sequence: pd.DataFrame) -> np.ndarray:
    if sequence is None or sequence.empty or "r" not in sequence.columns:
        return np.empty(0, dtype=float)
    return pd.to_numeric(sequence["r"], errors="coerce").to_numpy(dtype=float)


def _voisins_du_plateau(run: Run, series: dict[str, pd.DataFrame],
                        base: pd.DataFrame) -> list[dict]:
    """Rejoue la candidate a +/-1 cran de chaque parametre preenregistre (`crans`).

    Un parametre a la fois, DEUX voisins prevus par parametre, toujours dits : un voisin qui
    ne peut pas exister porte une `raison` et compte du mauvais cote (`batterie_v2.plateau`).
    Un voisin sans effet est rejoue une fois a cran x ELARGISSEMENT_CRAN ; toujours sans effet,
    il est `non_informatif` (parametre inerte, Jonas 10/12/2026) et sort du compte. Memes
    series, memes couts, meme remplissage ; l'epreuve de
    causalite n'est pas refaite (meme code, deja eprouve sur ces series). Les voisins ne sont
    ni journalises ni comptes : ils ne creent aucune candidate, ils ne peuvent que retirer un
    verdict (decision a confirmer, `DECISIONS.md`).
    """
    crans = run.preenregistrement.get("crans") or {}
    r_base = _r_de(base)
    voisins: list[dict] = []
    for parametre, cran in crans.items():
        valeur_base = _valeur_de_base(run, parametre)
        if valeur_base is None or isinstance(valeur_base, bool) \
                or not isinstance(valeur_base, (int, float)):
            voisins += [{"parametre": parametre, "signe": signe,
                         "raison": "parametre inconnu du run et de signaux(), ou sans valeur "
                                   "numerique par defaut"} for signe in (-1, 1)]
            continue
        larges = {s: (v, x) for s, v, x in _valeurs_voisines(valeur_base,
                                                              cran * ELARGISSEMENT_CRAN)}
        for signe, valeur, raison in _valeurs_voisines(valeur_base, cran):
            ligne = {"parametre": parametre, "signe": signe, "base": valeur_base,
                     "valeur": valeur}
            if raison:
                voisins.append({**ligne, "raison": raison})
                continue
            mesure = _rejouer_voisin(run, series, parametre, valeur, r_base)
            if mesure.get("sans_effet"):
                valeur_large, raison_large = larges[signe]
                if raison_large:
                    mesure = {"non_informatif": True,
                              "raison": f"sans effet, et cran double impossible : {raison_large}"}
                else:
                    ligne = {**ligne, "valeur": valeur_large,
                             "cran_elargi": cran * ELARGISSEMENT_CRAN}
                    mesure = _rejouer_voisin(run, series, parametre, valeur_large, r_base)
                    if mesure.get("sans_effet"):
                        mesure = {"non_informatif": True,
                                  "raison": "sans effet meme a cran double : parametre inerte "
                                            "(plateau plat, non compte)"}
            voisins.append({**ligne, **mesure})
    return voisins


def _rejouer_voisin(run: Run, series: dict[str, pd.DataFrame], parametre: str, valeur,
                    r_base: np.ndarray) -> dict:
    """Mesure d'un voisin : `{n, r_moyen}`, `{sans_effet: True}` (sequence identique a la
    base) ou `{raison}` (rejeu casse)."""
    try:
        sequence = espace_r.enchainer(trades_du_run(_voisin(run, parametre, valeur), series))
    except Exception as exc:                         # noqa: BLE001 - un voisin casse est dit
        return {"raison": f"rejeu impossible : {exc}"}
    r = _r_de(sequence)
    if len(r) == len(r_base) and np.allclose(r, r_base, rtol=0.0, atol=1e-12, equal_nan=True):
        return {"sans_effet": True}
    finis = r[np.isfinite(r)]
    return {"n": int(len(finis)), "r_moyen": float(finis.mean()) if len(finis) else float("nan")}


def _ouvrir_hors_echantillon(run: Run) -> dict:
    """Ouvre le hors echantillon pour CETTE candidate, une seule fois, et le mesure.

    Le hors echantillon est le coffre, la periode scellee de BETA (`holdout.DEBUT`), jusqu'a la
    derniere
    bougie disponible a l'ouverture, lue sur la seule colonne `date` puis FIGEE. L'ouverture
    est journalisee dans RUNS.jsonl AVANT toute lecture de prix, par une ecriture qui leve
    (`experiences.journaliser_ouverture`) : si elle echoue, rien n'est lu. Elle porte le run
    en echantillon qui l'a payee. Une seconde ouverture pour la meme experience et la meme
    empreinte est refusee, sauf le rejeu de CE run (meme identifiant, graine comprise), qui
    relit la meme periode figee : meme chiffre, rien de nouveau n'est vu.
    """
    deja = experiences.hors_echantillon_ouvert(run.id_experience, run.candidate.empreinte)
    if deja and deja.get("run_echantillon") != run.id:
        return {"raison": f"hors echantillon deja ouvert le {str(deja.get('date'))[:10]} pour "
                          f"cette candidate par le run {deja.get('run_echantillon')} : il ne "
                          "sert qu'une fois"}
    if deja:
        fin = deja.get("fin_hors_echantillon")
    else:
        derniere = _fin_hors_echantillon(run)
        if derniere is None:
            return {"raison": "aucune bougie hors echantillon"}
        fin = derniere.strftime("%Y-%m-%dT%H:%M:%S")
    try:
        oos = dataclasses.replace(run, split=holdout.HOLDOUT, debut=None, fin=fin)
    except (ContratError, experiences.ProtocoleError) as exc:
        return {"raison": str(exc)}
    if deja and deja.get("run_id") != oos.id:
        return {"raison": f"rejeu different de l'ouverture (run {deja.get('run_id')}, ici "
                          f"{oos.id}) : refuse"}
    if not deja:
        try:
            experiences.journaliser_ouverture(
                oos.id, run.id_experience, run.candidate.nom, run.candidate.empreinte,
                run_echantillon=run.id, fin=fin, graine=run.graine)
        except experiences.ProtocoleError as exc:
            return {"raison": f"ouverture non journalisee, hors echantillon NON lu : {exc}"}
    try:
        series = series_du_run(oos)
        if not any(not df.empty for df in series.values()):
            return {"raison": "aucune bougie hors echantillon"}
        epreuve = eprouver_le_run(oos, series)
        sequence = espace_r.enchainer(trades_du_run(oos, series))
    except causalite.EpreuveRefusee as exc:
        return {"raison": f"epreuve de causalite refusee hors echantillon : {exc}"}
    except Exception as exc:                         # noqa: BLE001 - l'ouverture est journalisee
        log.error("%s : mesure hors echantillon impossible : %s", oos.id, exc)
        return {"raison": f"mesure hors echantillon impossible : {exc}"}
    dates = [pd.to_datetime(df["date"], utc=True) for df in series.values() if not df.empty]
    return {"trades": sequence, "run_id": oos.id, "epreuve": epreuve,
            "debut": str(min(d.min() for d in dates).date()),
            "fin": str(max(d.max() for d in dates).date())}


def _ecrire(verdict: Verdict, artefacts: dict) -> None:
    """Un dossier par run : le verdict, le detail de la batterie, les trades.

    Ecrit sous `data/`, donc jetable (invariant n° 7). Ce qui doit survivre a un effacement
    de `data/` est le PREENREGISTREMENT, qui vit dans EXPERIMENTS.jsonl a la racine.
    """
    # Le journal des runs vit a la RACINE, pas ici : il doit survivre a un effacement de
    # `data/`, sinon le nombre de mesures effectuees redevient inconnu au premier nettoyage.
    experiences.enregistrer_run(
        verdict.run.id, verdict.run.id_experience, verdict.run.candidate.nom,
        verdict.run.candidate.empreinte, verdict.issue)

    # T10 : sans cette ligne, EXPERIMENTS.jsonl continuait d'annoncer `preenregistre` une
    # hypothese deja mesuree. La CLOTURE reste un geste separe — sous une meme hypothese,
    # l'atelier mesure plusieurs candidates, et clore a la premiere interdirait les autres.
    experiences.marquer_mesuree(verdict.run.id_experience, verdict.run.id, verdict.issue)

    dossier = RESULTATS / verdict.run.id
    try:
        dossier.mkdir(parents=True, exist_ok=True)
        (dossier / "verdict.json").write_text(
            json.dumps(verdict.dict(), indent=2, ensure_ascii=False, default=str),
            encoding="utf-8")
        (dossier / "batterie.json").write_text(
            json.dumps(artefacts["detail"], indent=2, ensure_ascii=False, default=str),
            encoding="utf-8")
        artefacts["sequence"].to_parquet(dossier / "trades.parquet", index=False)
        artefacts["equity"].to_parquet(dossier / "equity.parquet", index=False)
        hors = artefacts.get("hors_echantillon")
        if hors is not None and not hors.empty:
            hors.to_parquet(dossier / "trades_hors_echantillon.parquet", index=False)
        if artefacts.get("epreuve"):
            (dossier / "epreuve.json").write_text(
                json.dumps(artefacts["epreuve"], indent=2, ensure_ascii=False, default=str),
                encoding="utf-8")
    except (OSError, ValueError) as exc:
        log.warning("resultats du run %s non ecrits (%s)", verdict.run.id, exc)


def _p_representative(detail: dict) -> float:
    """La p-value d'une candidate pour S1 : la PIRE des trois longueurs de bloc.

    `bootstrap.sensibilite` rend une p par longueur, et `bootstrap.stable` exige qu'elles
    passent TOUTES. Nourrir Benjamini-Hochberg avec la meilleure des trois contredirait la
    porte d'a cote et choisirait un chiffre apres l'avoir vu — la fraude que S1 est
    justement la pour empecher.
    """
    lignes = detail.get("S3_bootstrap") or []
    valeurs = [float(x["p_value"]) for x in lignes
               if x.get("p_value") is not None and np.isfinite(float(x["p_value"]))]
    return max(valeurs) if valeurs else float("nan")


def _famille_du_lot(premiers: dict[str, tuple[Verdict, dict]]) -> pd.DataFrame:
    """La famille declaree du lot, complete par des lignes a p = 1 si elle est incomplete.

    Meme construction que `scripts/mesurer.py` et pour la meme raison : BH a besoin du m de
    la famille DECLAREE, pas du nombre de tests qui ont abouti. Sans ce remplissage, ne
    mesurer que les deux candidates les plus prometteuses d'un lot de dix relacherait
    mecaniquement le seuil des deux — il suffirait d'abandonner les huit autres en cours de
    route pour se donner raison.
    """
    lignes = [{"nom": verdict.run.candidate.nom, "p_brute": _p_representative(art["detail"])}
              for _, (verdict, art) in premiers.items()]
    lignes = [x for x in lignes if np.isfinite(x["p_brute"])]
    if not lignes:
        return pd.DataFrame()

    declare = 0
    for _, (verdict, _) in premiers.items():
        taille = verdict.run.preenregistrement.get("famille_taille") or 0
        declare = max(declare, int(taille))
    declare = max(declare, len(premiers))

    for i in range(len(lignes), declare):
        lignes.append({"nom": f"(non mesuree {i + 1})", "p_brute": 1.0})
    table = pd.DataFrame(lignes)
    table["m_declare"] = declare
    return table


def cribler(candidates: dict[str, Candidate], paires: tuple[str, ...], timeframe: str,
            **options) -> dict[str, Verdict]:
    """Passe un lot de candidates a la batterie, puis leur applique S1, S7, S9 et S10 ENSEMBLE.

    Le second passage n'est pas une elegance : les quatre portes qui comparent les candidates
    entre elles (correction BH sur la famille, reality check du maximum, correlation des
    equity, PBO du choix dans le lot) n'ont aucun sens candidate par candidate. Les calculer
    au premier passage donnerait des resultats faux dans le sens flatteur — chaque candidate
    se croirait seule au monde.

    **N est fige avant le premier passage** (A1) : compteur de la famille du lot + taille du
    lot. Le lot est donc paye d'avance, avant qu'aucun resultat ne soit connu, et les dix
    candidates d'un meme lot sont jugees au meme seuil. Sur-estimer legerement N quand une
    candidate est re-criblee a l'identique est le sens conservateur : cela durcit, cela ne
    flatte pas. Un lot ne melange pas trading actif et invest (deux compteurs depuis le
    23/10) : il n'aurait pas de N unique.
    """
    familles = {experiences.famille_de(options.get("id_experience") or c.hypothese)
                for c in candidates.values()}
    if len(familles) > 1:
        raise experiences.ProtocoleError(
            f"un lot ne melange pas les familles de compteur : {sorted(familles)}")
    registre = experiences.etat()
    batteries = {(registre.get(options.get("id_experience") or c.hypothese) or {})
                 .get("batterie") or "v1" for c in candidates.values()}
    if len(batteries) > 1:
        raise experiences.ProtocoleError(
            f"un lot ne melange pas les batteries : {sorted(batteries)}")
    famille_compteur = familles.pop() if familles else "trading"
    n_lot = experiences.compteur(famille=famille_compteur) + len(candidates)
    log.info("criblage de %d candidate(s) a N = %d essais cumules figes",
             len(candidates), n_lot)

    premiers: dict[str, tuple[Verdict, dict]] = {}
    for nom, candidate in candidates.items():
        try:
            run = Run(candidate=candidate, paires=paires, timeframe=timeframe, **options)
            # v2 : le premier passage mesure sans juger — ni plateau, ni hors echantillon.
            premiers[nom] = executer(run, n_chemins=0, n_essais=n_lot, enregistrer=False,
                                     juger_v2=False)
        except Exception as exc:                     # noqa: BLE001 - une candidate cassee
            log.error("candidate '%s' ecartee du criblage : %s", nom, exc)

    equities = {nom: art["equity"] for nom, (_, art) in premiers.items()}
    famille = _famille_du_lot(premiers)
    # S10 : toutes les candidates mesurees, meme sans trade — elles faisaient partie du choix.
    trades_lot = {nom: art["sequence"] for nom, (_, art) in premiers.items()}
    # S7 : le P&L journalier sur le calendrier commun du lot, la base de S10. Les R par trade
    # n'etaient pas alignes entre candidates (audit du 05/11/2026).
    univers = multitest.univers_journalier(trades_lot)

    verdicts = {}
    for nom, (verdict, art) in premiers.items():
        run = verdict.run
        try:
            final, _ = executer(run, equities_voisines={k: v for k, v in equities.items()
                                                        if k != nom},
                                univers_candidates=univers, famille=famille,
                                n_essais=n_lot, trades_lot=trades_lot,
                                epreuve=art.get("epreuve"))
            verdicts[nom] = final
        except Exception as exc:                     # noqa: BLE001
            log.error("second passage de '%s' echoue : %s", nom, exc)
            verdicts[nom] = verdict
    return verdicts
