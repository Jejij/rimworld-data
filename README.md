# RimWorld Data (RimVibe)

Données brutes des runs du projet **"Vibe joue à RimWorld"** : une IA (Vibe/Mistral) pilote une colonie RimWorld 1.7 via un pont MCP. Chaque partie est une **run** (identifiant `R01`, `R02`, `R03`…) menée avec des conditions de départ fixes, afin de mesurer l'effet des améliorations du "kit" de jeu (protocole, playbook, bible du jeu).

## Tableau de bord (Streamlit + DuckDB)

Le dépôt contient un tableau de bord prêt à l'emploi :

```
app.py                  # dashboard Streamlit
requirements.txt        # streamlit, duckdb, pandas
.streamlit/config.toml  # thème
data/<run_id>/          # données JSONL
```

- **En local** : `pip install -r requirements.txt && streamlit run app.py`
- **Déployé (Streamlit Community Cloud)** : new app → repo `Jejij/rimworld-data`, branche `main`, main file `app.py`. L'app se met à jour à chaque push (nouvelle run, nouveaux snapshots).

Le tableau de bord affiche : indicateurs clés du dernier relevé (jour, colons, au sol, humeur, tampon nourriture), courbes humeur/nourriture et santé de la colonie, humeur par colon, tableaux des événements et des interventions, et les snapshots bruts. Le sélecteur latéral permet de changer de run.

## Structure

```
data/<run_id>/
├── snapshots.jsonl       # un relevé d'état de la colonie par jour de jeu + début/fin + crises
├── events.jsonl          # événements notables (attaques, visites, animaux, incidents)
└── interventions.jsonl   # interventions manuelles de John (pause, corrections, décisions)
```

Format : **JSON Lines** (une ligne JSON = un enregistrement). Les clés absentes valent `null` : elles ne sont jamais inventées.

## Schéma

### snapshots.jsonl
Relevé global de la colonie. Champs principaux : `run_id`, `snap_reason` (`debut` | `jour` | `crise` | `fin`), `tick`, `game_day`, `hour`, `year`, compteurs (`colonists_count`, `colonists_downed`, `colonists_dead_cum`, `prisoners_count`, `colony_animals_count`), humeur (`mood_min`, `mood_mean`, 0-100), nourriture (`food_raw_nutrition`, `food_meals_count`, `food_nutrition_total`, `food_days_buffer` = jours d'autonomie, `hungry_count`), infrastructure (`crop_cells`, `blighted_plants`, `beds_count`, `walls_count`, `turrets_count`), recherche (`research_project`, `research_progress_pct`, `research_completed_cum`), `alerts_count`, `paused`, `game_speed`, plus `colonists` (tableau imbriqué : `name`, `mood_pct`, `food_pct`, `rest_pct`, `health_pct`, `mental_state`, `current_job`, `drafted`, `weapon`, parfois `health` en texte libre) et `notes` (texte libre du superviseur).

### events.jsonl
`run_id`, `tick`, `game_day`, `event_type` (`manhunter` | `raid` | `gift` | `autre`…), `severity` (0-3), `title`, `threat_points`, `pawn_names` (tableau), `outcome` (`resolu` | `ignore`…), `resolved_tick`, `notes`.

### interventions.jsonl
`run_id`, `tick`, `type`, `description`, `bloquant` (booléen), `duree_s` (durée de pause).

## Lire les données

DuckDB lit le JSONL nativement, sans transformation :

```sql
SELECT game_day, food_days_buffer, mood_mean, colonists_downed
FROM read_json_auto('data/R03/snapshots.jsonl')
ORDER BY tick;
```

Exemple Streamlit + DuckDB :

```python
import duckdb, streamlit as st
df = duckdb.sql("SELECT * FROM read_json_auto('data/R03/snapshots.jsonl')").df()
st.line_chart(df.set_index("game_day")[["mood_mean", "food_days_buffer"]])
```

## Licence / usage

Données de recherche personnelles, publiées pour consultation et analyse (graphiques, dashboards, comparaison entre runs). Source : dépôt privé `Jejij/rimworld-lab` (kit complet) ; ce dépôt ne contient que les données `data/`.
