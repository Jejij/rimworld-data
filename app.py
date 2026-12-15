"""Tableau de bord RimVibe : données des runs RimWorld du projet "Vibe joue à RimWorld".

Stack : Streamlit + DuckDB. Les données sont lues directement depuis les
fichiers JSONL du dépôt (data/<run_id>/{snapshots,events,interventions}.jsonl),
sans conversion ni base de données à maintenir.

Lancement local :
    streamlit run app.py
Déploiement Streamlit Community Cloud :
    repo = Jejij/rimworld-data, main file = app.py, python 3.11+
"""

from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

DATA_DIR = Path(__file__).parent / "data"

st.set_page_config(page_title="RimVibe - Tableau de bord", page_icon="🎮", layout="wide")

TITLE = "🎮 RimVibe - Tableau de bord des runs"
SUBTITLE = (
    "Données du projet « Vibe joue à RimWorld » : une IA pilote une colonie "
    "RimWorld via un pont MCP, chaque partie est une run menée à conditions "
    "de départ fixes. Source : dépôt GitHub Jejij/rimworld-data."
)


@st.cache_data(ttl=300)
def load_snapshots() -> pd.DataFrame:
    """Tous les snapshots de toutes les runs (data/*/snapshots.jsonl)."""
    return duckdb.sql(
        f"""
        SELECT * FROM read_json_auto('{DATA_DIR.as_posix()}/*/snapshots.jsonl',
                                    union_by_name = true)
        ORDER BY run_id, tick
        """
    ).df()


@st.cache_data(ttl=300)
def load_events() -> pd.DataFrame:
    """Tous les événements (attaques, visites, incidents...)."""
    return duckdb.sql(
        f"""
        SELECT * FROM read_json_auto('{DATA_DIR.as_posix()}/*/events.jsonl',
                                    union_by_name = true)
        ORDER BY run_id, tick
        """
    ).df()


@st.cache_data(ttl=300)
def load_interventions() -> pd.DataFrame:
    """Interventions manuelles de John (pauses, corrections)."""
    return duckdb.sql(
        f"""
        SELECT * FROM read_json_auto('{DATA_DIR.as_posix()}/*/interventions.jsonl',
                                    union_by_name = true)
        ORDER BY run_id, tick
        """
    ).df()


def main() -> None:
    st.title(TITLE)
    st.caption(SUBTITLE)

    if not DATA_DIR.exists() or not any(DATA_DIR.glob("*/snapshots.jsonl")):
        st.error(
            "Aucune donnée trouvée : le dossier `data/<run_id>/` est absent du "
            "dépôt. Clonez le dépôt complet ou ajoutez les fichiers JSONL."
        )
        return

    snaps = load_snapshots()
    events = load_events()
    interv = load_interventions()

    # --- Sélecteur de run ---------------------------------------------
    runs = sorted(snaps["run_id"].unique())
    run = st.sidebar.selectbox("Run", runs)
    s = snaps[snaps["run_id"] == run].sort_values("tick")
    e = events[events["run_id"] == run].sort_values("tick") if not events.empty else events
    i = interv[interv["run_id"] == run] if not interv.empty else interv

    st.sidebar.divider()
    st.sidebar.markdown("**Légende**")
    st.sidebar.markdown(
        "- `snap_reason` : `debut`, `jour`, `crise`, `fin`\n"
        "- `severity` (événements) : 0 anecdotique → 3 critique\n"
        "- Champs absents = `null` (jamais inventés)"
    )

    if s.empty:
        st.warning(f"Pas de snapshots pour {run}.")
        return

    last = s.iloc[-1]
    st.header(f"Run {run}", divider="grey")

    # --- Indicateurs clés (dernier relevé) -----------------------------
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Jour de jeu", f"J{int(last['game_day'])}")
    k2.metric(
        "Colons",
        f"{int(last['colonists_count'])}",
        f"{int(last['colonists_dead_cum'])} morts (cumul)" if last["colonists_dead_cum"] else "0 mort",
    )
    k3.metric(
        "Au sol",
        f"{int(last['colonists_downed'])}",
        "🚨" if last["colonists_downed"] else "",
    )
    k4.metric(
        "Humeur moyenne",
        f"{last['mood_mean']:.0f} %" if pd.notna(last["mood_mean"]) else "n/a",
        f"min {last['mood_min']:.0f} %" if pd.notna(last["mood_min"]) else "",
    )
    k5.metric(
        "Tampon nourriture",
        f"{last['food_days_buffer']:.1f} j" if pd.notna(last["food_days_buffer"]) else "n/a",
    )

    # --- Courbes temporelles --------------------------------------------
    c1, c2 = st.columns(2)

    with c1:
        st.subheader("Humeur et nourriture")
        st.line_chart(
            s.set_index("game_day")[["mood_mean", "mood_min", "food_days_buffer"]],
            height=280,
        )
        st.caption(
            "Humeur moyenne et minimale (0-100 %), tampon nourriture (jours "
            "d'autonomie) en fonction du jour de jeu."
        )

    with c2:
        st.subheader("Santé de la colonie")
        st.line_chart(
            s.set_index("game_day")[["colonists_downed", "hungry_count", "idle_count"]],
            height=280,
        )
        st.caption("Colons au sol, affamés, inactifs.")

    # --- Humeur individuelle --------------------------------------------
    colonists = (
        duckdb.sql(
            f"""
            SELECT UNNEST(colonists) AS c FROM read_json_auto(
                '{DATA_DIR.as_posix()}/{run}/snapshots.jsonl', union_by_name = true)
            """
        ).df()
    )
    if not colonists.empty and "name" in colonists.columns:
        st.subheader("Humeur par colon")
        rows = []
        for idx, rec in colonists.iterrows():
            c = rec["c"]
            if isinstance(c, dict) and c.get("mood_pct") is not None:
                rows.append(
                    {
                        "snapshot #": idx + 1,
                        "colon": c.get("name"),
                        "humeur %": c["mood_pct"],
                        "santé %": c.get("health_pct"),
                        "état": c.get("health") if c.get("health_pct") is None else "",
                        "tâche": c.get("current_job"),
                        "arme": c.get("weapon"),
                    }
                )
        if rows:
            st.dataframe(pd.DataFrame(rows).set_index("snapshot #"), use_container_width=True)

    # --- Événements ------------------------------------------------------
    st.subheader("Événements de la run")
    if e.empty:
        st.caption("Aucun événement relevé.")
    else:
        cols = [
            c for c in ["game_day", "tick", "event_type", "severity", "title",
                        "outcome", "pawn_names", "notes"]
            if c in e.columns
        ]
        st.dataframe(e[cols].set_index("tick"), use_container_width=True, height=240)

    # --- Interventions ----------------------------------------------------
    st.subheader("Interventions manuelles (John)")
    if i.empty:
        st.caption("Aucune intervention relevée.")
    else:
        cols = [c for c in ["game_day", "tick", "type", "bloquant", "duree_s", "description"]
                if c in i.columns]
        st.dataframe(i[cols].set_index("tick"), use_container_width=True)

    # --- Historique complet ------------------------------------------------
    with st.expander("📦 Tous les snapshots (brut)"):
        st.dataframe(s.T, use_container_width=True)

    st.divider()
    st.caption(
        "Format des données : JSON Lines, schéma décrit dans le README du dépôt "
        "(snapshot par jour de jeu + début/fin/crises, événements, interventions)."
    )


if __name__ == "__main__":
    main()
