"""Tableau de bord RimVibe : données des runs RimWorld du projet "Vibe joue à RimWorld".

Stack : Streamlit + DuckDB. Les données sont lues directement depuis les
fichiers JSONL du dépôt (data/<run_id>/{snapshots,events,interventions,tool_calls}.jsonl),
sans conversion ni base de données à maintenir.

Lancement local :
    pip install -r requirements.txt
    streamlit run app.py
Déploiement Streamlit Community Cloud :
    repo = Jejij/rimworld-data, main file = app.py
"""

from __future__ import annotations

from pathlib import Path

import altair as alt
import duckdb
import numpy as np
import pandas as pd
import streamlit as st

DATA_DIR = Path(__file__).parent / "data"
TICKS_PER_DAY = 60_000  # 1 jour de jeu = 60 000 ticks

st.set_page_config(page_title="RimVibe - Tableau de bord", page_icon="🎮", layout="wide")

TITLE = "🎮 RimVibe - Tableau de bord des runs"
SUBTITLE = (
    "Données du projet « Vibe joue à RimWorld » : une IA pilote une colonie "
    "RimWorld via un pont MCP, chaque partie est une run menée à conditions "
    "de départ fixes. Source : dépôt GitHub Jejij/rimworld-data."
)

# Colonnes numériques attendues dans les relevés. Si une colonne manque ou est
# entièrement vide (ce qui arrive : les clés absentes valent null), on la crée
# à NaN pour que l'affichage ne plante jamais.
SNAP_NUM = [
    "tick", "game_day", "colonists_count", "colonists_downed", "colonists_dead_cum",
    "mood_min", "mood_mean", "mood_margin_min", "food_nutrition_total",
    "food_days_buffer", "hungry_count", "idle_count", "wealth_total", "alerts_count",
]
COMPARE_METRICS = {
    "Humeur minimale (%)": "mood_min",
    "Humeur moyenne (%)": "mood_mean",
    "Tampon nourriture (jours)": "food_days_buffer",
    "Colons vivants": "colonists_count",
    "Morts cumulés": "colonists_dead_cum",
    "Colons au sol": "colonists_downed",
    "Affamés": "hungry_count",
    "Richesse totale": "wealth_total",
}


# --------------------------------------------------------------------------
# Chargement
# --------------------------------------------------------------------------
def _read_jsonl(kind: str) -> pd.DataFrame:
    """Lit data/*/<kind>.jsonl ; renvoie un tableau vide s'il n'y a aucun fichier."""
    if not any(DATA_DIR.glob(f"*/{kind}.jsonl")):
        return pd.DataFrame()
    pattern = f"{DATA_DIR.as_posix()}/*/{kind}.jsonl"
    return duckdb.execute(
        "SELECT * FROM read_json_auto(?, union_by_name = true)", [pattern]
    ).df()


@st.cache_data(ttl=300)
def load_snapshots() -> pd.DataFrame:
    df = _read_jsonl("snapshots")
    if df.empty:
        return df
    for c in SNAP_NUM:
        df[c] = pd.to_numeric(df[c], errors="coerce") if c in df.columns else np.nan
    for c, default in (("knowledge_version", "inconnue"), ("snap_reason", ""), ("notes", "")):
        df[c] = df[c].fillna(default) if c in df.columns else default
    # RimWorld affiche le jour à partir de 1 : jour 1 = ticks 0 à 59 999.
    df["jour"] = df["tick"] / TICKS_PER_DAY + 1
    return df.sort_values(["run_id", "tick"]).reset_index(drop=True)


@st.cache_data(ttl=300)
def load_events() -> pd.DataFrame:
    df = _read_jsonl("events")
    if df.empty:
        return df
    df["tick"] = pd.to_numeric(df["tick"], errors="coerce")
    df["severity"] = pd.to_numeric(df.get("severity"), errors="coerce")
    df["jour"] = df["tick"] / TICKS_PER_DAY + 1
    return df.sort_values(["run_id", "tick"]).reset_index(drop=True)


@st.cache_data(ttl=300)
def load_interventions() -> pd.DataFrame:
    df = _read_jsonl("interventions")
    if df.empty:
        return df
    df["tick"] = pd.to_numeric(df["tick"], errors="coerce")
    df["duree_s"] = pd.to_numeric(df.get("duree_s"), errors="coerce")
    df["jour"] = df["tick"] / TICKS_PER_DAY + 1
    return df.sort_values(["run_id", "tick"]).reset_index(drop=True)


@st.cache_data(ttl=300)
def load_tool_calls() -> pd.DataFrame:
    """Journal des appels d'outils (kit kv2.6+). Absent pour les runs plus anciennes."""
    df = _read_jsonl("tool_calls")
    if df.empty:
        return df
    for c in ("OperationId", "CapabilityId", "args_hash", "session"):
        if c not in df.columns:
            df[c] = ""
    for c in ("Status", "DurationMs", "warnings_count", "export_tick", "game_day", "seq"):
        df[c] = pd.to_numeric(df[c], errors="coerce") if c in df.columns else np.nan
    ok = df["Success"] if "Success" in df.columns else pd.Series(True, index=df.index)
    df["Success"] = ok.map(lambda v: bool(v) if isinstance(v, (bool, np.bool_)) else True)
    # Le run_id n'est pas dans les lignes : il préfixe `session` (ex. "R03-S2" -> "R03").
    df["run_id"] = df["session"].astype(str).str.replace(r"-S\d+$", "", regex=True)
    # Une opération peut être exportée deux fois (1 -> 2) : la dernière ligne fait foi.
    df = df.sort_values("seq").drop_duplicates(["session", "OperationId"], keep="last")
    cap = df["CapabilityId"].astype(str)
    df["famille"] = cap.str.rsplit("/", n=1).str[0].str.replace("rimbridge.", "", regex=False)
    df["outil"] = cap.str.rsplit("/", n=1).str[-1]
    df["lecture"] = df["outil"].str.match(r"^(get|list|is|read)[-_]")
    df["jour_export"] = df["export_tick"] / TICKS_PER_DAY + 1
    if "buffer_full" not in df.columns:
        df["buffer_full"] = False
    df["buffer_full"] = df["buffer_full"].map(lambda v: bool(v) if isinstance(v, (bool, np.bool_)) else False)
    return df.reset_index(drop=True)


# --------------------------------------------------------------------------
# Petits utilitaires d'affichage
# --------------------------------------------------------------------------
def last_valid(df: pd.DataFrame, col: str):
    """Dernière valeur non vide d'une colonne (un relevé de crise peut être incomplet)."""
    if col not in df.columns:
        return np.nan
    s = df[col].dropna()
    return s.iloc[-1] if not s.empty else np.nan


def fmt(value, template: str = "{:.0f}", empty: str = "n/a") -> str:
    return empty if value is None or pd.isna(value) else template.format(value)


def line_chart(df, ys: dict[str, str], ytitle: str, events: pd.DataFrame | None = None,
               height: int = 280, y_domain: tuple[float, float] | None = None,
               y_int: bool = False) -> None:
    """Courbe(s) en fonction du jour de jeu, avec les événements graves en repères verticaux."""
    cols = [c for c in ys if c in df.columns]
    data = df[["jour", *cols]].melt("jour", var_name="col", value_name="valeur").dropna()
    if data.empty:
        st.caption("Pas de données pour ce graphique.")
        return
    data["série"] = data["col"].map(ys)
    y_enc = alt.Y("valeur:Q", title=ytitle,
                  scale=alt.Scale(domain=list(y_domain)) if y_domain else alt.Undefined,
                  axis=alt.Axis(tickMinStep=1) if y_int else alt.Axis())
    chart = (
        alt.Chart(data)
        .mark_line(point=True)
        .encode(
            x=alt.X("jour:Q", title="Jour de jeu", axis=alt.Axis(tickMinStep=1)),
            y=y_enc,
            color=alt.Color("série:N", legend=alt.Legend(orient="bottom", title=None)),
            tooltip=[alt.Tooltip("jour:Q", format=".1f"), "série:N", alt.Tooltip("valeur:Q", format=".1f")],
        )
    )
    if events is not None and not events.empty:
        grave = events[events["severity"] >= 2]
        if not grave.empty:
            rules = (
                alt.Chart(grave)
                .mark_rule(strokeDash=[4, 4], color="#e07a5f")
                .encode(x="jour:Q", tooltip=[alt.Tooltip("jour:Q", format=".1f"), "event_type:N", "title:N"])
            )
            chart = chart + rules
    st.altair_chart(chart.properties(height=height), width="stretch")


def colonists_long(s: pd.DataFrame) -> pd.DataFrame:
    """Un enregistrement par colon et par relevé (le tableau imbriqué `colonists` mis à plat)."""
    rows = []
    for _, r in s.iterrows():
        lst = r.get("colonists")
        if not isinstance(lst, (list, np.ndarray)):
            continue
        for c in lst:
            if isinstance(c, dict):
                rows.append({
                    "jour": r["jour"], "colon": c.get("name"),
                    "humeur %": c.get("mood_pct"), "santé %": c.get("health_pct"),
                    "état (texte)": c.get("health"), "tâche": c.get("current_job"),
                    "arme": c.get("weapon"),
                })
    out = pd.DataFrame(rows)
    for c in ("humeur %", "santé %"):
        if c in out.columns:
            out[c] = pd.to_numeric(out[c], errors="coerce")
    return out


# --------------------------------------------------------------------------
# Vue d'une run
# --------------------------------------------------------------------------
def view_run(run: str, snaps: pd.DataFrame, events: pd.DataFrame, interv: pd.DataFrame) -> None:
    s = snaps[snaps["run_id"] == run]
    e = events[events["run_id"] == run] if not events.empty else events
    i = interv[interv["run_id"] == run] if not interv.empty else interv
    kv = ", ".join(sorted(s["knowledge_version"].unique()))
    st.header(f"Run {run}", divider="grey")
    st.caption(f"Version(s) du kit : {kv}  ·  {len(s)} relevés  ·  jusqu'au jour "
               f"{fmt(s['jour'].max(), '{:.0f}')}")
    jours = np.floor(s["jour"].dropna()).astype(int)
    if not jours.empty:
        span = jours.max() - jours.min() + 1
        st.caption(f"Couverture : des relevés pour {jours.nunique()} jour(s) de jeu sur {span} "
                   f"entre J{jours.min()} et J{jours.max()}. Les jours sans relevé ne sont pas "
                   "visibles sur les courbes.")

    # --- Indicateurs clés : dernière valeur connue de chaque mesure ---------
    dead = last_valid(s, "colonists_dead_cum")
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Jour de jeu", f"J{fmt(np.floor(s['jour'].iloc[-1]), '{:.0f}')}")
    k2.metric("Colons", fmt(last_valid(s, "colonists_count")),
              f"{int(dead)} mort(s) cumulés" if pd.notna(dead) and dead else "0 mort",
              delta_color="off", delta_arrow="off")
    down = last_valid(s, "colonists_downed")
    k3.metric("Au sol", fmt(down), "🚨" if pd.notna(down) and down else "",
              delta_color="off", delta_arrow="off")
    k4.metric("Humeur moyenne", fmt(last_valid(s, "mood_mean"), "{:.0f} %"),
              f"min {fmt(last_valid(s, 'mood_min'), '{:.0f}')} %",
              delta_color="off", delta_arrow="off")
    k5.metric("Tampon nourriture", fmt(last_valid(s, "food_days_buffer"), "{:.1f} j"))
    if "mood_mean" in s.columns and s["mood_mean"].notna().any():
        jour_humeur = s.loc[s["mood_mean"].notna(), "jour"].iloc[-1]
        if jour_humeur < s["jour"].max() - 1:
            st.caption(f"L'humeur affichée date du jour {jour_humeur:.0f} : les relevés suivants "
                       "ne la contiennent pas.")
    st.caption("Chaque indicateur affiche sa dernière valeur connue : un relevé de crise "
               "incomplet ne masque plus les valeurs des relevés précédents.")

    # --- Courbes : une échelle par graphique ------------------------------------
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Humeur")
        line_chart(s, {"mood_mean": "Humeur moyenne", "mood_min": "Humeur minimale"},
                   "Humeur (%)", e, y_domain=(0, 100))
    with c2:
        st.subheader("Nourriture")
        line_chart(s, {"food_days_buffer": "Tampon (jours)"}, "Jours", e)
    c3, c4 = st.columns(2)
    with c3:
        st.subheader("Santé de la colonie")
        line_chart(s, {"colonists_downed": "Au sol", "hungry_count": "Affamés",
                       "idle_count": "Inactifs"}, "Colons", e, y_int=True)
    with c4:
        st.subheader("Richesse")
        if s["wealth_total"].notna().any():
            line_chart(s, {"wealth_total": "Richesse totale"}, "Richesse", e)
        else:
            st.caption("Richesse non relevée pour cette run (le pont ne la lit pas encore).")
    st.caption("Traits verticaux pointillés : événements de gravité 2 ou 3.")

    # --- Humeur individuelle -------------------------------------------------
    cl = colonists_long(s)
    if not cl.empty and cl["humeur %"].notna().any():
        st.subheader("Humeur par colon")
        piv = cl.dropna(subset=["humeur %"]).pivot_table(
            index="jour", columns="colon", values="humeur %", aggfunc="last").reset_index()
        line_chart(piv, {c: c for c in piv.columns if c != "jour"}, "Humeur (%)",
                   e, y_domain=(0, 100))
        with st.expander("Détail par colon et par relevé"):
            st.dataframe(cl.round({"jour": 1}), width="stretch", hide_index=True)

    # --- Événements et interventions ----------------------------------------------
    st.subheader("Événements de la run")
    if e.empty:
        st.caption("Aucun événement relevé.")
    else:
        cols = [c for c in ["jour", "event_type", "severity", "title", "outcome", "pawn_names", "notes"]
                if c in e.columns]
        st.dataframe(e[cols].round({"jour": 1}), width="stretch", hide_index=True)

    st.subheader("Interventions manuelles (John)")
    if i.empty:
        st.caption("Aucune intervention relevée.")
    else:
        cols = [c for c in ["jour", "type", "bloquant", "duree_s", "description"] if c in i.columns]
        st.dataframe(i[cols].round({"jour": 1}), width="stretch", hide_index=True)

    with st.expander("📦 Tous les relevés (brut)"):
        st.dataframe(s.drop(columns=["colonists"], errors="ignore"), width="stretch", hide_index=True)


# --------------------------------------------------------------------------
# Appels d'outils (kit kv2.6+)
# --------------------------------------------------------------------------
def view_tools(run: str, tools: pd.DataFrame, snaps: pd.DataFrame) -> None:
    st.header(f"Appels d'outils : run {run}", divider="grey")
    t = tools[tools["run_id"] == run] if not tools.empty else tools
    if t.empty:
        st.info("Pas de journal d'appels d'outils pour cette run : il est exporté "
                "automatiquement à partir du kit kv2.6.")
        return

    dur = t["DurationMs"].dropna()
    rep = (t.groupby(["session", "export_tick", "CapabilityId", "args_hash"], dropna=False)
             .size().rename("n").reset_index())
    redundant = int((rep["n"] - 1).sum())
    fails = int((~t["Success"]).sum())
    stuck = int((t["Status"] == 1).sum())

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Appels exportés", f"{len(t)}")
    k2.metric("Outils distincts", f"{t['CapabilityId'].nunique()}")
    k3.metric("Durée médiane", fmt(dur.median() if not dur.empty else np.nan, "{:.0f} ms"),
              f"max {fmt(dur.max() if not dur.empty else np.nan, '{:.0f}')} ms",
              delta_color="off", delta_arrow="off")
    k4.metric("Appels identiques répétés", f"{100 * redundant / len(t):.0f} %",
              f"{redundant} sur {len(t)}", delta_color="off", delta_arrow="off")
    k5.metric("Échecs techniques", f"{fails}", f"{stuck} bloqué(s) > 120 s",
              delta_color="off", delta_arrow="off")
    pleins = sorted(np.floor(t.loc[t["buffer_full"], "jour_export"].dropna().astype(float)).astype(int).unique())
    if pleins:
        st.warning("Le journal du pont était **plein** (1 000 opérations) à l'export du jour "
                   + ", ".join(f"J{j}" for j in pleins)
                   + " : des appels plus anciens ont pu être perdus, les totaux sont des minimums.")
    st.caption("Les échecs techniques sont un **plancher** : un échec fonctionnel revient comme "
               "réussi dans le journal du pont. Les blocages de passerelle n'y apparaissent pas "
               "(voir les événements `incident_pont`).")

    # --- Activité par export ---------------------------------------------------
    s = snaps[snaps["run_id"] == run] if not snaps.empty else snaps
    rows, prev = [], None
    for k, tick in enumerate(sorted(t["export_tick"].dropna().unique())):
        if k == 0:
            before = s.loc[s["tick"] < tick, "tick"] if not s.empty else pd.Series(dtype=float)
            start = before.max() if not before.empty else np.nan
        else:
            start = prev
        n = int((t["export_tick"] == tick).sum())
        days = (tick - start) / TICKS_PER_DAY if pd.notna(start) else np.nan
        rows.append({"jour": tick / TICKS_PER_DAY + 1, "appels": n, "jours de jeu couverts": days,
                     "appels par jour de jeu": n / days if pd.notna(days) and days > 0 else np.nan})
        prev = tick
    act = pd.DataFrame(rows)

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Appels par famille d'outils")
        fam = t.groupby("famille").size().rename("appels").reset_index()
        st.altair_chart(
            alt.Chart(fam).mark_bar()
            .encode(x=alt.X("appels:Q", title="Appels"),
                    y=alt.Y("famille:N", sort="-x", title=None),
                    tooltip=["famille:N", "appels:Q"])
            .properties(height=max(120, 28 * len(fam))), width="stretch")
    with c2:
        st.subheader("Activité à chaque export")
        data = act.dropna(subset=["appels par jour de jeu"])
        if data.empty:
            st.caption("Intervalle de jeu inconnu : pas de relevé avant le premier export.")
        else:
            st.altair_chart(
                alt.Chart(data).mark_bar()
                .encode(x=alt.X("jour:Q", title="Jour de jeu (au moment de l'export)",
                                axis=alt.Axis(tickMinStep=1)),
                        y=alt.Y("appels par jour de jeu:Q", title="Appels par jour de jeu (échelle compressée)",
                                scale=alt.Scale(type="symlog")),
                        tooltip=[alt.Tooltip("jour:Q", format=".1f"), "appels:Q",
                                 alt.Tooltip("jours de jeu couverts:Q", format=".2f"),
                                 alt.Tooltip("appels par jour de jeu:Q", format=".0f")])
                .properties(height=max(120, 28 * len(fam))), width="stretch")
        st.caption("Chaque barre regroupe les appels faits depuis l'export précédent, "
                   "ramenés à une durée d'un jour de jeu.")

    # --- Détail par outil ---------------------------------------------------------
    st.subheader("Détail par outil")
    per = (t.groupby(["famille", "outil"])
             .agg(appels=("OperationId", "size"),
                  durée_médiane_ms=("DurationMs", "median"),
                  durée_max_ms=("DurationMs", "max"),
                  échecs=("Success", lambda v: int((~v).sum())))
             .reset_index())
    extra = rep.assign(outil=rep["CapabilityId"].astype(str).str.rsplit("/", n=1).str[-1])
    extra = (extra.assign(rép=extra["n"] - 1).groupby("outil")["rép"].sum().rename("répétés"))
    per = per.merge(extra, on="outil", how="left").fillna({"répétés": 0})
    per = per.sort_values("appels", ascending=False)
    st.dataframe(per.round(0), width="stretch", hide_index=True)

    st.subheader("Appels identiques les plus répétés")
    top = rep[rep["n"] > 1].copy()
    if top.empty:
        st.caption("Aucun appel répété à l'identique.")
    else:
        top["outil"] = top["CapabilityId"].astype(str).str.rsplit("/", n=1).str[-1]
        top["type"] = np.where(top["outil"].str.match(r"^(get|list|is|read)[-_]"),
                               "lecture", "action")
        top = (top.groupby(["outil", "args_hash", "type"])["n"].sum().reset_index()
                  .sort_values("n", ascending=False).head(10)
                  .rename(columns={"n": "occurrences", "args_hash": "empreinte des arguments"}))
        st.dataframe(top, width="stretch", hide_index=True)
        st.caption("Une lecture répétée est souvent une surveillance normale ; une **action** "
                   "répétée à l'identique peut signaler une retentative. « Lecture » = nom de "
                   "l'outil commençant par get, list, is ou read.")


# --------------------------------------------------------------------------
# Comparaison entre runs
# --------------------------------------------------------------------------
def view_compare(snaps: pd.DataFrame, events: pd.DataFrame, interv: pd.DataFrame) -> None:
    runs = sorted(snaps["run_id"].unique())
    st.header("Comparer les runs", divider="grey")
    if len(runs) < 2:
        st.info("Une seule run pour l'instant : la comparaison apparaîtra dès la deuxième.")
        return
    kv = snaps.groupby("run_id")["knowledge_version"].agg(lambda v: "/".join(sorted(set(v))))
    snaps = snaps.assign(run=snaps["run_id"].map(lambda r: f"{r} ({kv[r]})"))

    metric_label = st.selectbox("Indicateur", list(COMPARE_METRICS))
    col = COMPARE_METRICS[metric_label]
    data = snaps[["jour", "run", col]].dropna()
    if data.empty:
        st.caption("Cet indicateur n'est relevé dans aucune run.")
    else:
        chart = (
            alt.Chart(data).mark_line(point=True)
            .encode(x=alt.X("jour:Q", title="Jour de jeu", axis=alt.Axis(tickMinStep=1)), y=alt.Y(f"{col}:Q", title=metric_label),
                    color=alt.Color("run:N", legend=alt.Legend(orient="bottom", title=None)),
                    tooltip=["run:N", alt.Tooltip("jour:Q", format=".1f"), alt.Tooltip(f"{col}:Q", format=".1f")])
            .properties(height=320)
        )
        st.altair_chart(chart, width="stretch")

    st.subheader("À jour de jeu égal")
    max_day = int(snaps.groupby("run_id")["jour"].max().min())
    day = st.slider("Comparer toutes les runs jusqu'au jour", 1, max(max_day, 2), max(max_day, 2))
    st.caption("Toutes les runs sont coupées au même jour de jeu : on compare ce qui s'est passé "
               "pendant le même temps, pas les parties entières.")
    rows = []
    for r in runs:
        s = snaps[(snaps["run_id"] == r) & (snaps["jour"] < day + 1)]
        ev = events[(events["run_id"] == r) & (events["jour"] < day + 1)] if not events.empty else events
        iv = interv[(interv["run_id"] == r) & (interv["jour"] < day + 1)] if not interv.empty else interv
        rows.append({
            "run": r, "kit": kv[r],
            "relevés": len(s),
            "colons": last_valid(s, "colonists_count"),
            "morts cumulés": last_valid(s, "colonists_dead_cum"),
            "humeur min (plancher)": s["mood_min"].min(),
            "tampon nourriture min (j)": s["food_days_buffer"].min(),
            "jours avec affamés": s.loc[s["hungry_count"] > 0, "jour"].astype(int).nunique(),
            "événements graves (≥2)": int((ev["severity"] >= 2).sum()) if not ev.empty else 0,
            "interventions": len(iv),
            "temps d'intervention (s)": iv["duree_s"].sum() if not iv.empty else 0,
        })
    st.dataframe(pd.DataFrame(rows).round(1), width="stretch", hide_index=True)
    st.caption("Avec une seule run par version du kit, un écart est un signal, pas une preuve : "
               "les événements aléatoires (raids, maladies) ne sont pas fixés par la graine.")


# --------------------------------------------------------------------------
# --------------------------------------------------------------------------
# Onglet « Conformité » : les règles du kit ont-elles été suivies ?
# --------------------------------------------------------------------------
REQUIRED_MIN = [
    "run_id", "knowledge_version", "snap_level", "snap_reason", "tick", "game_day",
    "colonists_count", "colonists_dead_cum", "mood_min", "mood_margin_min",
    "food_nutrition_total", "food_days_buffer", "hungry_count", "alerts_count",
]
REQUIRED_FULL = [
    "hour", "season", "temp_c", "wealth_total", "colonists_downed", "mood_mean",
    "food_meals_count", "idle_count", "crop_cells", "walls_count", "research_project",
    "colonists",
]
REQUIRED_EVENT = ["run_id", "tick", "game_day", "event_type", "severity", "title", "outcome"]
SALVE_MAX_MS = 20_000          # plafond fixe du kit (kv2.8)
SALVE_TOLERANCE_MS = 1_000     # marge de mesure : 20 112 ms n'est pas une infraction
GAP_MAX_TICKS = 90_000         # plus d'un jour et demi entre deux relevés


def _col(df: pd.DataFrame, name: str) -> pd.Series:
    """Colonne `name`, ou une série vide de valeurs manquantes si elle n'existe pas."""
    if df is None or df.empty or name not in df.columns:
        return pd.Series(dtype="object") if df is None or df.empty else pd.Series(np.nan, index=df.index, dtype="object")
    return df[name]


def _filled(series: pd.Series) -> pd.Series:
    """Vrai quand la valeur est renseignée (ni null, ni vide, ni liste vide)."""
    def ok(v) -> bool:
        if v is None:
            return False
        if isinstance(v, (str, list, tuple, dict, np.ndarray)):
            return len(v) > 0
        try:
            return not bool(pd.isna(v))
        except (TypeError, ValueError):
            return True
    return series.map(ok)


def _version_tuple(text: str) -> tuple:
    import re
    m = re.match(r"kv(\d+)\.(\d+)(?:\.(\d+))?", str(text))
    return tuple(int(x) for x in m.groups() if x is not None) if m else (0,)


def _status(ratio: float, ok: float = 0.95, warn: float = 0.7) -> str:
    return "✅" if ratio >= ok else ("⚠️" if ratio >= warn else "❌")


def compute_conformity(run: str, snaps: pd.DataFrame, events: pd.DataFrame,
                       tools: pd.DataFrame) -> list[dict]:
    """Une ligne par règle du kit : ce qu'on mesure, le résultat, un statut."""
    s = snaps[snaps["run_id"] == run].sort_values("tick").copy()
    ev = events[events["run_id"] == run] if not events.empty and "run_id" in events.columns else events
    tl = tools[tools["run_id"] == run] if not tools.empty else tools
    if s.empty:
        return []
    run_version = max((_version_tuple(v) for v in s["knowledge_version"]), default=(0,))
    level = _col(s, "snap_level").copy()
    if "kind" in s.columns:
        level = level.where(_filled(level), s["kind"])
    is_full = level.astype(str).isin(["complet"])
    rows: list[dict] = []

    def add(rule: str, since: str, measure: str, result: str, status: str) -> None:
        applicable = run_version >= _version_tuple(since)
        rows.append({"Règle": rule, "Depuis": since, "Mesure": measure, "Résultat": result,
                     "Statut": status if applicable else "—"})

    # 1. Un relevé par jour de jeu
    days = pd.to_numeric(s["game_day"], errors="coerce").dropna().astype(int)
    if len(days):
        expected = int(days.max() - days.min() + 1)
        present = int(days.nunique())
        add("Un relevé pour chaque jour de jeu", "kv2.4", "jours avec relevé / jours écoulés",
            f"{present} / {expected}", _status(present / expected, 1.0, 0.9))
    # 2. Écart entre deux relevés
    gaps = s["tick"].diff().dropna()
    if len(gaps):
        too_long = int((gaps > GAP_MAX_TICKS).sum())
        add("Pas plus d'un jour et demi entre deux relevés", "kv2.7",
            "paires de relevés espacées de plus de 90 000 ticks",
            f"{too_long} sur {len(gaps)} (écart max {gaps.max() / TICKS_PER_DAY:.1f} j)",
            "✅" if too_long == 0 else ("⚠️" if too_long <= 2 else "❌"))
    # 3. Champs obligatoires du relevé
    fills = pd.DataFrame({c: _filled(_col(s, c)) for c in REQUIRED_MIN})
    row_ok = fills.all(axis=1)
    add("Relevés : tous les champs obligatoires renseignés", "kv2.4",
        "relevés dont les 14 champs du Protocole §3.1 sont renseignés",
        f"{int(row_ok.sum())} sur {len(s)}", _status(row_ok.mean()))
    missing = fills.mean().sort_values()
    worst = [f"{c} ({v:.0%})" for c, v in missing.items() if v < 0.5][:4]
    if worst:
        rows.append({"Règle": "   └ champs les moins renseignés", "Depuis": "", "Mesure": "",
                     "Résultat": ", ".join(worst), "Statut": ""})
    # 4. Relevés complets
    full = s[is_full.values] if len(is_full) == len(s) else s.iloc[0:0]
    if len(full):
        ff = pd.DataFrame({c: _filled(_col(full, c)) for c in REQUIRED_FULL}).mean(axis=1)
        add("Relevés complets : champs clés renseignés", "kv2.4",
            "part moyenne des 12 champs clés renseignés", f"{ff.mean():.0%} sur {len(full)} relevés",
            _status(ff.mean(), 0.9, 0.6))
        walls = _filled(_col(full, "walls_count")).mean()
        add("`walls_count` renseigné dans chaque relevé complet", "kv2.8",
            "relevés complets avec `walls_count`", f"{walls:.0%}", _status(walls, 1.0, 0.5))
    # 5. Événements
    if ev is not None and not ev.empty:
        evf = pd.DataFrame({c: _filled(_col(ev, c)) for c in REQUIRED_EVENT}).all(axis=1)
        add("Événements au format du Protocole §3.2", "kv2.4",
            "événements avec `event_type`, `severity`, `title`, `outcome`…",
            f"{int(evf.sum())} sur {len(ev)}", _status(evf.mean()))
    else:
        add("Événements au format du Protocole §3.2", "kv2.4", "événements trouvés", "aucun", "❌")
    # 6. Événement pour chaque mort / enlèvement
    cc = pd.to_numeric(_col(s, "colonists_count"), errors="coerce")
    dc = pd.to_numeric(_col(s, "colonists_dead_cum"), errors="coerce")
    if cc.notna().sum() >= 2:
        changes = int(((cc.diff() < 0) | (dc.diff() > 0)).sum())
        et = _col(ev, "event_type").astype(str) if ev is not None and not ev.empty else pd.Series(dtype=str)
        n_ev = int(et.isin(["death", "kidnapping"]).sum())
        add("Un événement par mort ou enlèvement", "kv2.8",
            "changements de colons constatés / événements `death` ou `kidnapping`",
            f"{changes} changement(s) / {n_ev} événement(s)",
            "✅" if n_ev >= changes else "❌")
    else:
        add("Un événement par mort ou enlèvement", "kv2.8", "changements de colons constatés",
            "non mesurable (`colonists_count` absent)", "❌")
    # 7. Famine installée
    fb = pd.to_numeric(_col(s, "food_days_buffer"), errors="coerce")
    if fb.notna().sum() >= 5:
        streak = (fb < 1).astype(int).groupby((fb >= 1).cumsum()).cumsum().max()
        titles = _col(ev, "title").astype(str) if ev is not None and not ev.empty else pd.Series(dtype=str)
        declared = bool(titles.str.contains("famine install", case=False).any())
        if streak >= 5:
            add("« Famine installée » déclarée", "kv2.8", f"série max sous 1 jour : {int(streak)} relevés",
                "déclarée" if declared else "non déclarée", "✅" if declared else "❌")
        else:
            add("« Famine installée » déclarée", "kv2.8", f"série max sous 1 jour : {int(streak)} relevés",
                "non requise", "✅")
    # 8. Salves de temps
    if tl is not None and not tl.empty:
        pf = tl[tl["outil"] == "play-for"]
        if len(pf):
            over = int((pf["DurationMs"] > SALVE_MAX_MS + SALVE_TOLERANCE_MS).sum())
            add("Salves `play_for` de 20 000 ms au plus", "kv2.8",
                "salves dépassant 21 000 ms (marge de mesure 1 s)",
                f"{over} sur {len(pf)} (max {pf['DurationMs'].max():,.0f} ms)".replace(",", " "),
                "✅" if over == 0 else ("⚠️" if over <= 3 else "❌"))
        # 9. Export avant saturation
        exports = tl.drop_duplicates(["session", "export_tick"])
        full_n = int(exports["buffer_full"].sum())
        add("Journal exporté avant saturation du tampon", "kv2.8",
            "exports avec `buffer_full` vrai", f"{full_n} sur {len(exports)} exports",
            "✅" if full_n == 0 else ("⚠️" if full_n == 1 else "❌"))
    else:
        add("Journal des appels d'outils exporté", "kv2.6", "lignes dans `tool_calls.jsonl`", "aucune", "❌")
    return rows


def view_conformity(run: str, snaps: pd.DataFrame, events: pd.DataFrame, tools: pd.DataFrame) -> None:
    st.subheader(f"Conformité au protocole : {run}")
    st.caption("Chaque ligne vérifie une règle du kit sur les données de la run. « — » : la règle "
               "n'existait pas encore dans la version du kit utilisée. « Renseigné » veut dire "
               "ni vide ni `null` : un `null` assumé compte donc comme un champ manquant.")
    rows = compute_conformity(run, snaps, events, tools)
    if not rows:
        st.info("Aucun relevé pour cette run.")
        return
    table = pd.DataFrame(rows)
    stat = table["Statut"]
    c1, c2, c3 = st.columns(3)
    c1.metric("Règles respectées", int((stat == "✅").sum()))
    c2.metric("Partiellement", int((stat == "⚠️").sum()))
    c3.metric("Non respectées", int((stat == "❌").sum()))
    st.dataframe(table, hide_index=True, use_container_width=True)

    s = snaps[snaps["run_id"] == run].sort_values("tick")
    gaps = s.assign(ecart_jours=s["tick"].diff() / TICKS_PER_DAY).dropna(subset=["ecart_jours"])
    if len(gaps):
        st.markdown("**Temps écoulé entre deux relevés (jours de jeu)**")
        base = alt.Chart(gaps).mark_bar().encode(
            x=alt.X("game_day:Q", title="Jour de jeu du relevé"),
            y=alt.Y("ecart_jours:Q", title="Jours depuis le relevé précédent"),
            tooltip=["game_day", alt.Tooltip("ecart_jours:Q", format=".2f")])
        limit = alt.Chart(pd.DataFrame({"y": [GAP_MAX_TICKS / TICKS_PER_DAY]})).mark_rule(
            color="red", strokeDash=[4, 4]).encode(y="y:Q")
        st.altair_chart(base + limit, use_container_width=True)

    st.markdown("**Toutes les runs**")
    matrix: dict[str, dict] = {}
    for r in sorted(snaps["run_id"].unique()):
        for row in compute_conformity(r, snaps, events, tools):
            if row["Règle"].startswith("   └"):
                continue
            matrix.setdefault(row["Règle"], {})[r] = row["Statut"]
    if matrix:
        st.dataframe(pd.DataFrame(matrix).T.fillna("n/a"), use_container_width=True)



def main() -> None:
    st.title(TITLE)
    st.caption(SUBTITLE)

    snaps = load_snapshots()
    if snaps.empty:
        st.error("Aucune donnée trouvée : le dossier `data/<run_id>/` est absent du dépôt "
                 "ou ne contient pas de `snapshots.jsonl`.")
        return
    events, interv = load_events(), load_interventions()
    tools = load_tool_calls()

    runs = sorted(snaps["run_id"].unique())
    run = st.sidebar.selectbox("Run", runs, index=len(runs) - 1)
    st.sidebar.divider()
    st.sidebar.markdown("**Légende**")
    st.sidebar.markdown(
        "- `snap_reason` : `debut`, `jour`, `crise`, `fin`\n"
        "- `severity` (événements) : 0 anecdotique → 3 critique\n"
        "- Jour de jeu : jour 1 = ticks 0 à 59 999\n"
        "- Champs absents = `null` (jamais inventés)"
    )

    tab_run, tab_tools, tab_conf, tab_cmp = st.tabs(["Une run", "Outils", "Conformité", "Comparer les runs"])
    with tab_run:
        view_run(run, snaps, events, interv)
    with tab_tools:
        view_tools(run, tools, snaps)
    with tab_conf:
        view_conformity(run, snaps, events, tools)
    with tab_cmp:
        view_compare(snaps, events, interv)

    st.divider()
    st.caption("Format des données : JSON Lines, schéma décrit dans le README du dépôt.")


if __name__ == "__main__":
    main()
