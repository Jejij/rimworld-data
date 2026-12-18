# RimWorld Data (RimVibe)

Données brutes des runs du projet **« Vibe joue à RimWorld »** : une IA (Vibe, propulsé par Mistral) pilote une colonie **RimWorld 1.7** à travers un pont MCP. Chaque partie est une **run** (`R01`, `R02`, `R03`…), jouée dans des conditions de départ fixes, pour mesurer si les améliorations apportées au « kit » de jeu (protocole, playbook, bible du jeu, recettes d'outils) font mieux jouer l'IA d'une run à l'autre. Le modèle lui-même ne change pas : seul le kit évolue.

Ce dépôt est **public et ne contient que les données**, pour que d'autres personnes ou d'autres modèles puissent les analyser : faire des graphiques, comparer les runs, proposer des recommandations. Le kit complet est dans un dépôt privé.

- **Tableau de bord** : https://rimworld-data-hyusuqdpcnrnjc9bmowza6.streamlit.app/
- **Description de chaque colonne** : [SCHEMA.md](SCHEMA.md)
- **Licence** : données et documentation en [CC BY 4.0](LICENSE) ; code (`app.py`) en [MIT](LICENSE-CODE). Voir « Licence et citation » plus bas.

## Les runs disponibles

| Run | Kit | Contenu | Remarque |
|---|---|---|---|
| `R03` | kv2, puis kv2.1 en cours de run | Relevés des jours 2 à 5, 3 événements, 1 intervention | Première run avec le protocole actuel. Le champ `knowledge_version` n'existe pas encore dans ses relevés. |

Les deux premières sessions de jeu, antérieures au protocole actuel, n'ont pas de données exploitables et ne sont pas dans ce dépôt.

## Conditions de départ (identiques à chaque run)

| Paramètre | Valeur |
|---|---|
| Scénario | Atterrissage forcé (3 colons) |
| Conteur | Phœbe (Phoebe Chillax) |
| Difficulté | Récit d'aventure |
| Mode de sauvegarde | Rechargeable à tout moment |
| Graine du monde | RimVibe |
| Tuile d'atterrissage | 36.37°N 1.79°W |
| Création des colons | 20 relances maximum, au hasard : pour l'instant les colons changent d'une run à l'autre |
| Kit fourni à l'IA | Le kit complet, toujours : une seule run par version du kit |
| Durée visée | 30 jours de jeu |

## Contenu du dépôt

```
app.py                  # tableau de bord Streamlit
requirements.txt        # streamlit, duckdb, pandas
.streamlit/config.toml  # thème
SCHEMA.md               # description de chaque champ
data/<run_id>/
├── snapshots.jsonl     # relevés de l'état de la colonie
├── events.jsonl        # événements notables (raids, visites, animaux, incidents)
├── interventions.jsonl # interventions humaines (clics, pauses, décisions)
└── tool_calls.jsonl    # appels d'outils du pont (à partir du kit kv2.6)
```

Format : **JSON Lines** (une ligne = un enregistrement). Un champ absent vaut `null` : il n'est jamais inventé.

## Conventions à connaître avant d'analyser

- **Temps de jeu** : 60 000 ticks par jour, 2 500 par heure. Dans les données de `R03`, le jour de jeu commence à 1 (jour 1 = ticks 0 à 59 999). Pour tracer une courbe, utiliser `tick / 60000 + 1` plutôt que `game_day` : plusieurs relevés peuvent tomber le même jour.
- **Relevés** : à partir du kit kv2.4, un relevé *minimal* par jour de jeu (`snap_level = minimal`) et un relevé *complet* au début, à la fin, tous les 3 jours et en cas de crise. Avant kv2.4, il n'y a pas de `snap_level`.
- **Nourriture** : `food_days_buffer` = nutrition totale / (1,6 × nombre de colons), en jours d'autonomie.
- **Humeur** : en pourcentage, de 0 à 100.
- **Textes libres** (`notes`, `description`, `title`) : écrits par l'IA ou par John, en français, souvent sans accents.

## Limites des données (à garder en tête)

- **Une seule run par version du kit.** Un écart entre deux runs est un signal, pas une preuve : les événements aléatoires (raids, maladies, météo) et les colons ne sont pas fixés par la graine.
- **Données encore minces.** `R03` couvre les premiers jours seulement, et certains relevés sont incomplets (par exemple un relevé de crise sans données de nourriture).
- **Richesse** (`wealth_*`) : renseignée seulement dans les relevés complets à partir du jour 8 de `R03` (kit kv2.6) ; `null` avant, car elle n'était pas lisible. C'est de toute façon un indicateur peu probant : elle augmente aussi la difficulté des raids.
- **Marge d'humeur** (`mood_margin_min`) : toujours `null`, le seuil de rupture de chaque colon n'est pas lisible.
- **Appels d'outils de l'IA** : un journal automatique (`tool_calls.jsonl`) existe à partir du kit kv2.6 ; il n'y en a pas encore pour `R03`. Le taux d'échec qu'on en tire est un plancher (voir `SCHEMA.md`), et les blocages de passerelle sont notés à part, dans `events.jsonl` (`incident_pont`).
- **Version du kit** : si le kit change en cours de run, la version qui guidait chaque jour est dans `knowledge_version` (à partir de kv2.4).

## Lire les données

DuckDB lit le JSONL directement, sans transformation :

```sql
SELECT run_id, tick / 60000 + 1 AS jour, food_days_buffer, mood_mean, colonists_downed
FROM read_json_auto('data/*/snapshots.jsonl', union_by_name = true)
ORDER BY run_id, tick;
```

```sql
SELECT run_id, event_type, severity, count(*) AS nombre
FROM read_json_auto('data/*/events.jsonl', union_by_name = true)
GROUP BY ALL ORDER BY run_id, severity DESC;
```

Avec Python :

```python
import duckdb
df = duckdb.sql(
    "SELECT * FROM read_json_auto('data/*/snapshots.jsonl', union_by_name = true)"
).df()
```

## Tableau de bord

Le tableau de bord (Streamlit + DuckDB) lit directement les fichiers de `data/`. Il propose quatre onglets :

- **Une run** : indicateurs clés (dernière valeur connue de chaque mesure), courbes d'humeur et de nourriture avec les événements graves en repères, santé de la colonie, humeur par colon, événements, interventions et relevés bruts.
- **Outils** (kit kv2.6 et suivants) : appels d'outils du pont, par famille et par outil, durées, activité à chaque export, appels identiques répétés. Les échecs techniques sont un plancher (voir `SCHEMA.md`).
- **Conformité** : pour chaque run, les règles du kit ont-elles été suivies ? Un relevé par jour, champs obligatoires renseignés, événements au bon format, salves de temps et export du journal. Un tableau compare toutes les runs. « — » veut dire que la règle n'existait pas encore dans la version du kit utilisée.
- **Comparer les runs** : une courbe par run (avec sa version du kit) et un tableau « à jour de jeu égal » (humeur plancher, tampon de nourriture minimum, jours de famine, événements graves, interventions).

Lancer en local :

```
pip install -r requirements.txt
streamlit run app.py
```

Déploiement : Streamlit Community Cloud, dépôt `Jejij/rimworld-data`, branche `main`, fichier `app.py`. L'application se met à jour à chaque nouveau push.

## Si vous êtes une IA ou un analyste qui lit ce dépôt

Ce que le propriétaire attend de vous : des graphiques, des comparaisons entre runs, et des recommandations pour améliorer le kit de jeu. Pour que vos conclusions restent utiles :

- Citez toujours la run et le jour de jeu sur lesquels vous vous appuyez.
- Ne comblez jamais un `null` avec une valeur estimée sans le dire clairement.
- Distinguez ce que les données montrent de ce qu'elles ne peuvent pas prouver (voir « Limites des données »).
- Pour une recommandation sur le kit, utilisez de préférence la forme « Quand … → faire … (parce que …) ».

## Confidentialité

Ce dépôt ne contient aucune clé, adresse de connexion ni chemin de fichier de l'ordinateur de l'auteur. Les textes libres sont relus avant publication. Si vous repérez une information qui n'aurait pas sa place ici, signalez-la au propriétaire du dépôt.

## Source

Données issues des runs du projet RimVibe. Le kit de jeu complet (protocole, playbook, bible, recettes d'outils) est dans le dépôt privé `Jejij/rimworld-lab`.

## Licence et citation

- **Données et documentation** (`data/`, `README.md`, `SCHEMA.md`) : [Creative Commons Attribution 4.0 (CC BY 4.0)](LICENSE). Vous pouvez les copier, les modifier et les réutiliser librement, y compris commercialement, à condition de citer l'auteur et d'indiquer si vous avez fait des modifications.
- **Code** (`app.py`) : [licence MIT](LICENSE-CODE).

Citation suggérée :

> Jejij, *RimWorld Data (RimVibe)*, https://github.com/Jejij/rimworld-data, licence CC BY 4.0.

Ce projet n'est pas affilié à Ludeon Studios. *RimWorld* et ses contenus appartiennent à leurs ayants droit et ne sont pas couverts par ces licences : seules les données produites par les runs et les documents de ce dépôt le sont.
