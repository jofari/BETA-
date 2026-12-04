/* BETA — onglet Cascade (04/12). Relit l'Hypothese cascade de liquidation – version 1 :
   registre, CASCADE_LIQUIDATION_V1/RESULTATS.json et trades ecrits par le programme de
   mesure. Rien n'est recalcule ici : les chiffres sont ceux du programme, affiches tels quels
   (seul le format change : separateurs, nombre de decimales). */

const CASCADE = (() => {
  const $$ = (sel) => document.querySelector(sel);
  const etat = { vue: null, charge: false, essai: null };

  const echapper = (t) => String(t ?? "").replace(/[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const manque = (v) => v === null || v === undefined || Number.isNaN(v);
  const nb = (v, d = 3) => manque(v) ? "—" : Number(v).toLocaleString("fr-FR",
    { minimumFractionDigits: d, maximumFractionDigits: d });
  const pc = (v, d = 1) => manque(v) ? "—" : (100 * v).toLocaleString("fr-FR",
    { minimumFractionDigits: d, maximumFractionDigits: d }) + " %";
  const ton = (v) => manque(v) || v === 0 ? "muet" : (v > 0 ? "pos" : "neg");
  const oui = (v) => manque(v) ? "—" : (v ? "oui" : "non");
  const ENTREES = { A: "A — avant le niveau", B: "B — à la cassure", C: "C — pendant la cascade" };
  const ISSUES = { confirmee: "confirmée", infirmee: "infirmée", indecidable: "indécidable" };

  function table(entetes, lignes) {
    const th = entetes.map((t) => `<th>${t}</th>`).join("");
    const tr = lignes.map((l) => `<tr>${l.map((c) =>
      typeof c === "object" && c !== null ? `<td class="${c.cls || ""}">${c.v}</td>` : `<td>${c}</td>`)
      .join("")}</tr>`).join("");
    return `<div class="tableau-wrap"><table><thead><tr>${th}</tr></thead><tbody>${tr}</tbody></table></div>`;
  }

  function carte(titre, sous, corps) {
    return `<div class="carte"><h2>${titre}</h2>${sous ? `<p class="sous">${sous}</p>` : ""}${corps}</div>`;
  }

  function resume(r) {
    if (!r || !r.n) return ["0", "—", "—", "—", "—", "—", "—", "—"];
    return [r.n, { v: nb(r.r_moyen), cls: ton(r.r_moyen) }, { v: nb(r.r_total, 2), cls: ton(r.r_total) },
            pc(r.taux_reussite), nb(r.drawdown_max_r, 2), { v: pc(r.resultat_net_pct_capital / 100, 2),
            cls: ton(r.resultat_net_pct_capital) }, `${r.cascade_n} / ${r.sweep_n}`,
            `${nb(r.cascade_r_moyen)} / ${nb(r.sweep_r_moyen)}`];
  }
  const ENTETE_RESUME = ["trades", "R moyen", "R total", "taux de réussite", "drawdown max (R)",
                         "résultat net (% du capital)", "cascade / sweep (n)", "R moyen cascade / sweep"];

  /* ---------- avant la mesure ------------------------------------------------------------ */
  function rendreAvant(v) {
    const pre = v.preenregistrement;
    const lot = (pre && pre.regles && pre.regles.candidates) || [];
    $$("#cascade-entete").innerHTML = `<h2>Hypothèse cascade de liquidation – version 1</h2>
      <p class="sous">Statut : <strong>${v.statut === "preenregistree" ? "préenregistrée, pas encore mesurée"
        : "pas encore préenregistrée"}</strong>${pre ? ` (le ${echapper(pre.date)}, essai cumulé n° ${pre.n_essais_cumules},
        mesure pas avant le ${echapper(pre.regles && pre.regles.mesure_pas_avant)})` : ""}.
        Les résultats s'afficheront ici après la mesure, écrits par le programme.</p>`;
    $$("#cascade-corps").innerHTML =
      (lot.length ? carte("Les 12 essais", "Entrée × horizon × définition de la stabilisation de l'OI.",
        table(["essai"], lot.map((n) => [echapper(n)]))) : "") +
      (v.texte_fige ? carte("Texte figé du préenregistrement", "CASCADE_LIQUIDATION_V1/PREENREGISTREMENT.md",
        `<pre class="texte-fige" style="white-space:pre-wrap">${echapper(v.texte_fige)}</pre>`) : "");
  }

  /* ---------- apres la mesure ------------------------------------------------------------ */
  function rendreApres(v) {
    const R = v.resultats;
    const essais = R.essais || {};
    const confs = (R.etude && R.etude.configurations) || {};
    const petits = Object.values(essais).filter((e) => e.n_trop_petit).length;
    $$("#cascade-entete").innerHTML = `<h2>Hypothèse cascade de liquidation – version 1 :
      ${echapper(ISSUES[R.verdict] || R.verdict)}</h2>
      <p class="sous">Verdict du programme (batterie de BETA, règle du préenregistrement), mesuré le
      ${echapper(String(R.mesure_le).slice(0, 16).replace("T", " "))} UTC. Compteur trading après la mesure :
      ${R.compteur_trading_apres}.</p>
      ${petits ? `<p class="sous"><strong>⚠ ${petits} essai(s) sur 12 ont moins de 30 trades : n trop petit,
      aucune conclusion possible sur ces essais.</strong></p>` : ""}`;

    let h = "";
    h += carte("Les 12 essais — verdict de la batterie (2024)",
      "Cliquer une ligne pour voir tous ses trades. Critère de Jonas : espérance positive ET résultat net positif après frais.",
      table(["essai", "issue", "trades", "R moyen", "R total", "MDE (R)", "critère de Jonas", "portes échouées", "non exécutées"],
        Object.entries(essais).map(([nom, e]) => [
          `<a href="#cascade" data-essai="${echapper(nom)}">${echapper(e.titre || nom)}</a>`,
          echapper(ISSUES[e.issue] || e.issue), e.n + (e.n_trop_petit ? " ⚠" : ""),
          { v: nb(e.r_moyen), cls: ton(e.r_moyen) }, { v: nb(e.r_total, 2), cls: ton(e.r_total) }, nb(e.mde_r),
          e.critere_de_jonas && e.critere_de_jonas.esperance_positive && e.critere_de_jonas.resultat_net_positif ? "rempli" : "non rempli",
          echapper((e.portes_echouees || []).join(", ")), echapper((e.portes_non_executees || []).join(", "))])));
    h += `<div id="cascade-trades"></div>`;

    h += carte("Détail par essai — 2024 (sortie à la stabilisation de l'OI)", "",
      table(["essai", ...ENTETE_RESUME, "exposition max (× capital)", "positions simultanées max", "filtre d'espérance"],
        Object.entries(confs).map(([nom, c]) => [echapper(nom), ...resume(c.mesure_2024),
          nb(c.exposition_2024 && c.exposition_2024.exposition_max_x_capital, 2),
          c.exposition_2024 ? c.exposition_2024.positions_simultanees_max : "—",
          c.filtre_esperance_applique ? "appliqué" : "non appliqué (moins de 10 trades cascade en 2023)"])));
    h += carte("Stabilisation de l'OI contre sortie au temps (30 min) — 2024",
      "La sortie au temps est une comparaison, pas un essai.",
      table(["essai", "R moyen stabilisation", "R moyen temps", "trades stabilisation", "trades temps"],
        Object.entries(confs).map(([nom, c]) => [echapper(nom),
          { v: nb(c.mesure_2024.r_moyen), cls: ton(c.mesure_2024.r_moyen) },
          { v: nb(c.comparaison_sortie_temps_2024.r_moyen), cls: ton(c.comparaison_sortie_temps_2024.r_moyen) },
          c.mesure_2024.n, c.comparaison_sortie_temps_2024.n])));
    h += carte("Année d'ajustement (2023) — pour mémoire", "Sert au filtre d'espérance ; ce n'est pas la mesure.",
      table(["essai", ...ENTETE_RESUME], Object.entries(confs).map(([nom, c]) => [echapper(nom), ...resume(c.ajustement_2023)])));
    h += carte("Raisons de sortie — 2024", "",
      table(["essai", "raisons"], Object.entries(confs).map(([nom, c]) => [echapper(nom),
        echapper(Object.entries((c.mesure_2024 && c.mesure_2024.raisons_sortie) || {}).map(([k, n]) => `${k} : ${n}`).join(" · ") || "—")])));

    const hz = (R.etude && R.etude.horizons) || {};
    Object.entries(hz).forEach(([h0, x]) => {
      const cal = x.calibration_mesure || {};
      const bloc = Object.entries(cal).map(([quoi, c]) => `<h3>${echapper(quoi.replaceAll("_", " "))} — Brier ${nb(c.brier, 4)}
        (référence fréquence de base ${nb(c.brier_climatologie, 4)}, n = ${c.n}, taux de base ${pc(c.taux_base, 2)})</h3>` +
        table(["tranche", "n", "probabilité annoncée", "fréquence observée"],
          (c.tranches || []).map((t) => [t.tranche, t.n, pc(t.p_annoncee, 1), pc(t.frequence_observee, 1)]))).join("");
      h += carte(`Calibration 2024 — horizon ${h0} minutes`,
        `Échantillon d'ajustement 2023 : ${x.echantillon_ajustement.n} lignes, ${x.echantillon_ajustement.contacts} contacts,
         ${x.echantillon_ajustement.cascades} cascades. Mesure 2024 : ${x.echantillon_mesure.n} lignes,
         ${x.echantillon_mesure.contacts} contacts, ${x.echantillon_mesure.cascades} cascades.`, bloc);
    });

    const nv = R.niveaux_ds1 || {};
    if (nv.erreur) h += carte("Niveaux contre liquidations observées (DS1)", "", `<p class="sous">${echapper(nv.erreur)}</p>`);
    else if (nv.longs_liquides) h += carte("Niveaux reconstruits contre liquidations observées (DS1, période 1)",
      echapper(nv.avertissement || ""), table(["côté", "liquidations", "montant (USD)", "attrapées à ± 0,25 %", "attrapées (en USD)", "attendu au hasard", "rapport au hasard"],
        ["longs_liquides", "shorts_liquides"].map((k) => { const x = nv[k] || {}; return [
          k === "longs_liquides" ? "longs liquidés" : "shorts liquidés", x.n_liquidations, nb(x.usd, 0),
          pc(x.taux_attrapees), pc(x.taux_attrapees_usd), pc(x.reference_hasard), nb(x.lift, 2)]; })));

    const d = R.donnees || {};
    h += carte("Données lues", "", table(["quoi", "valeur"], Object.entries(d).map(([k, x]) =>
      [echapper(k.replaceAll("_", " ")), echapper(Array.isArray(x) ? x.map((y) => nb(y, 4)).join(" ; ") : x)])));
    $$("#cascade-corps").innerHTML = h;
    document.querySelectorAll("#cascade-corps a[data-essai]").forEach((a) =>
      a.addEventListener("click", (ev) => { ev.preventDefault(); chargerTrades(a.dataset.essai); }));
  }

  async function chargerTrades(nom) {
    const el = $$("#cascade-trades");
    el.innerHTML = carte(`Trades de ${echapper(nom)}`, "", `<p class="vide">Chargement…</p>`);
    try {
      const r = await fetch("/api/cascade/trades?essai=" + encodeURIComponent(nom));
      const j = await r.json();
      if (j.erreur) throw new Error(j.erreur);
      if (!j.trades.length) { el.innerHTML = carte(`Trades de ${echapper(nom)}`, echapper(j.message || "aucun trade"), ""); return; }
      const cols = j.colonnes;
      el.innerHTML = carte(`Trades de ${echapper(nom)} — ${j.trades.length} trades (2024)`,
        "Toutes les colonnes écrites par le simulateur. r = R net (frais, slippage, funding déduits).",
        table(cols.map(echapper), j.trades.map((t) => cols.map((c) => {
          const x = t[c];
          if (typeof x === "number") return c === "r" || c === "r_brut" ? { v: nb(x), cls: ton(x) } : nb(x, Math.abs(x) >= 100 ? 1 : 4);
          return echapper(x);
        }))));
      el.scrollIntoView({ behavior: "smooth" });
    } catch (e) {
      el.innerHTML = carte("Trades", "", `<p class="sous">Erreur : ${echapper(e.message)}</p>`);
    }
  }

  async function afficher() {
    if (etat.charge) return;
    try {
      const r = await fetch("/api/cascade");
      const v = await r.json();
      if (v.erreur) throw new Error(v.erreur);
      etat.vue = v; etat.charge = true;
      if (v.resultats) rendreApres(v); else rendreAvant(v);
    } catch (e) {
      $$("#cascade-entete").innerHTML = `<h2>Cascade</h2><p class="sous">Erreur : ${echapper(e.message)}</p>`;
    }
  }

  return { afficher };
})();
