# Schéma des données

Description de chaque champ des trois fichiers d'une run : `data/<run_id>/snapshots.jsonl`, `events.jsonl` et `interventions.jsonl`. Format **JSON Lines** : une ligne = un enregistrement. Ce document a été écrit à partir des données réelles de la run `R03` et du protocole du kit (version kv2.4).

## Lire ce document

Colonne **Statut** :
- **Renseigné** : le champ contient des valeurs dans `R03`.
- **Partiel** : renseigné dans certains enregistrements seulement (par exemple un relevé de crise incomplet).
- **Vide** : toujours `null` pour l'instant (la valeur n'est pas lisible par le pont de pilotage).
- **kv2.4+** : champ introduit avec la version kv2.4 du kit ; absent des relevés plus anciens, dont ceux de `R03`.

Règles générales :
- **`null`** = valeur inconnue. Elle n'est jamais estimée ni inventée. Ne pas la remplacer par 0.
- **Chaîne vide** (`""`) = « rien à signaler » pour les champs texte (par exemple `mental_state`).
- **Pourcentages** : de 0 à 100.
- **Textes libres** : en français, souvent sans accents.

## Le temps dans les données

- 1 jour de jeu = **60 000 ticks**, 1 heure = 2 500 ticks.
- `game_day` commence à **1** : dans les données de `R03`, le jour est `floor(tick / 60000) + 1`.
- Pour tracer une courbe, utiliser `tick / 60000 + 1` (jour fractionnaire) : plusieurs relevés ou événements peuvent tomber le même jour.
- `hour` est l'heure lue par l'IA dans le jeu ; elle ne correspond pas toujours exactement au `tick`. En cas de doute, se fier au `tick`.

## `snapshots.jsonl` : relevés de la colonie

Un enregistrement par relevé. À partir de kv2.4 : un relevé **minimal** par jour de jeu et un relevé **complet** au début, à la fin, tous les 3 jours et en cas de crise. Un relevé minimal ne contient que les champs marqués « minimal » dans la colonne **Niveau** ; les autres sont absents ou `null`.

### Identification

| Champ | Type | Niveau | Description | Statut |
|---|---|---|---|---|
| `run_id` | texte | minimal | Identifiant de la run (`R03`). | Renseigné |
| `knowledge_version` | texte | minimal | Version du kit qui guidait l'IA à ce moment (`kv2.4`). | kv2.4+ |
| `snap_level` | texte | minimal | `minimal` ou `complet`. | kv2.4+ |
| `snap_reason` | texte | minimal | Raison du relevé : `debut`, `jour`, `crise` ou `fin`. | Renseigné |
| `notes` | texte | complet | Commentaire libre de l'IA sur le relevé (décisions, leçons, constats). | Renseigné |

### Temps

| Champ | Type | Niveau | Description | Statut |
|---|---|---|---|---|
| `tick` | entier | minimal | Temps de jeu écoulé, en ticks depuis le début de la partie. | Renseigné |
| `game_day` | entier | minimal | Jour de jeu, à partir de 1. | Renseigné |
| `hour` | entier | complet | Heure de la journée (0 à 23), lue dans le jeu. | Renseigné |
| `year` | entier | complet | Année du calendrier du jeu. | Renseigné |
| `season`, `quadrum` | texte | complet | Saison et quadrum du calendrier du jeu. | Vide |
| `temp_c` | nombre | complet | Température extérieure en °C. | Vide |
| `paused` | booléen | complet | Le jeu était en pause au moment du relevé. | Renseigné |
| `game_speed` | texte | complet | Vitesse du jeu au moment du relevé (`Paused`, etc.). | Renseigné |

### Colons et population

| Champ | Type | Niveau | Description | Statut |
|---|---|---|---|---|
| `colonists_count` | entier | minimal | Colons vivants dans la colonie. | Renseigné |
| `colonists_downed` | entier | complet | Colons à terre (blessés ou inconscients). | Renseigné |
| `colonists_dead_cum` | entier | minimal | Morts cumulés depuis le début de la run. | Renseigné |
| `prisoners_count` | entier | complet | Prisonniers détenus. | Renseigné |
| `colony_animals_count` | entier | complet | Animaux apprivoisés de la colonie. | Renseigné |
| `idle_count` | entier | complet | Colons sans activité. | Renseigné |
| `colonists` | liste | complet | Détail par colon, voir plus bas. | Renseigné |

### Humeur

| Champ | Type | Niveau | Description | Statut |
|---|---|---|---|---|
| `mood_min` | entier | minimal | Humeur du colon le plus bas, en %. | Renseigné |
| `mood_mean` | entier | complet | Humeur moyenne des colons, en %. | Renseigné |
| `mood_margin_min` | nombre | minimal | Plus petit écart, parmi les colons, entre l'humeur et le seuil de rupture mineure. Négatif : crise mentale probable. | Vide (le seuil n'est pas lisible) |

### Nourriture

| Champ | Type | Niveau | Description | Statut |
|---|---|---|---|---|
| `food_raw_nutrition` | nombre | complet | Nutrition des aliments bruts en stock (viande, légumes). | Partiel |
| `food_meals_count` | entier | complet | Nombre de repas prêts à manger en stock : rations de survie (0,5 de nutrition) **plus** plats simples cuisinés (0,9). Compté en additionnant les tailles de piles dans les zones de stockage et sur les cases du feu de camp. La viande brute n'y entre pas (voir `food_raw_nutrition`). Limites : un repas porté par un colon n'est pas compté, et une zone non scannée fait sous-compter. Méthode vérifiée à partir du jour 6 ; avant, elle n'est pas documentée. | Partiel |
| `food_nutrition_total` | nombre | minimal | Nutrition totale en stock : rations × 0,5 + plats simples × 0,9 + nutrition des aliments bruts (`food_raw_nutrition`). | Partiel |
| `food_days_buffer` | nombre | minimal | Autonomie en jours = `food_nutrition_total` / (1,6 × `colonists_count`). 1,6 est la consommation d'un colon par jour. | Partiel |
| `hungry_count` | entier | minimal | Colons qui ont faim. | Renseigné |

### Infrastructure

| Champ | Type | Niveau | Description | Statut |
|---|---|---|---|---|
| `crop_cells` | entier | complet | Cases cultivées. | Renseigné |
| `blighted_plants` | entier | complet | Plants touchés par le mildiou. | Renseigné |
| `beds_count` | entier | complet | Lits ou lieux de couchage. | Renseigné |
| `walls_count` | entier | complet | Murs construits. | Renseigné |
| `turrets_count` | entier | complet | Tourelles construites. | Renseigné |

### Recherche

| Champ | Type | Niveau | Description | Statut |
|---|---|---|---|---|
| `research_project` | texte | complet | Projet de recherche en cours. | Renseigné |
| `research_progress_pct` | nombre | complet | Avancement du projet en cours, en % (0 à 100). | Partiel |
| `research_completed_cum` | entier | complet | Projets terminés depuis le début de la run. | Partiel |

### Alertes et richesse

| Champ | Type | Niveau | Description | Statut |
|---|---|---|---|---|
| `alerts_count` | entier | minimal | Alertes actives à l'écran. | Renseigné |
| `wealth_total` | nombre | complet | Richesse totale de la colonie. | Vide |
| `wealth_items`, `wealth_buildings`, `wealth_pawns` | nombre | complet | Part de la richesse en objets, bâtiments et colons. | Vide |

La richesse est un indicateur conservé par l'auteur, mais peu probant : elle augmente aussi la difficulté des raids. Elle n'est pas relevée tant que le pont ne sait pas la lire.

### `colonists` : détail par colon

Liste d'objets, un par colon, présents dans les relevés complets. Dans un relevé de crise, plusieurs champs peuvent être à `null` (par exemple `food_pct`, `rest_pct`, `health_pct`) et l'état de santé est alors donné en texte libre dans `health`.

| Champ | Type | Description | Statut |
|---|---|---|---|
| `name` | texte | Nom du colon. | Renseigné |
| `mood_pct` | entier | Humeur, en %. | Renseigné |
| `food_pct` | entier | Niveau de satiété, en %. | Partiel |
| `rest_pct` | entier | Niveau de repos, en %. | Partiel |
| `health_pct` | entier | Santé, en %. | Partiel |
| `break_threshold_minor` | nombre | Seuil d'humeur de rupture mineure, en %. | Vide |
| `mental_state` | texte | État mental (`""` = normal). | Partiel |
| `current_job` | texte | Activité en cours, texte libre. | Renseigné |
| `drafted` | booléen | Colon enrôlé pour un combat. | Renseigné |
| `weapon` | texte | Arme équipée, texte libre. | Partiel |
| `health` | texte | État de santé en texte libre (blessures, à terre…). Rempli quand `health_pct` ne l'est pas. | Partiel |

## `events.jsonl` : événements notables

Un enregistrement par événement (lettre du jeu ou fait marquant).

| Champ | Type | Description | Statut |
|---|---|---|---|
| `run_id` | texte | Identifiant de la run. | Renseigné |
| `tick` | entier | Moment de l'événement, en ticks. | Renseigné |
| `game_day` | entier | Jour de jeu, à partir de 1. | Renseigné |
| `event_type` | texte | Type d'événement (voir ci-dessous). | Renseigné |
| `severity` | entier | Gravité, de 0 (anecdotique) à 3 (critique). | Renseigné |
| `title` | texte | Titre de la lettre ou intitulé de l'événement. | Renseigné |
| `threat_points` | nombre | Points de menace affichés par le jeu (raids, meutes). | Vide |
| `pawn_names` | liste de textes | Colons concernés. | Renseigné |
| `outcome` | texte | Issue (voir ci-dessous). | Renseigné |
| `resolved_tick` | entier | Moment de la résolution. Égal à `tick` si l'événement est instantané. | Renseigné |
| `notes` | texte | Description libre. | Renseigné |

Valeurs de `event_type` prévues : `raid`, `manhunter` (animal enragé), `infestation`, `blight` (mildiou), `kidnapping` (enlèvement), `mental_break` (crise mentale), `death`, `downed` (colon à terre), `disease`, `weather`, `quest`, `trade`, `gift`, `autre`. Dans `R03` : `manhunter`, `gift`, `autre`.

Valeurs de `outcome` : `resolu`, `pertes`, `en_cours`, `ignore`.

## `interventions.jsonl` : interventions humaines

Un enregistrement chaque fois que l'auteur intervient dans la partie. Elles servent à mesurer l'autonomie de l'IA.

| Champ | Type | Description | Statut |
|---|---|---|---|
| `run_id` | texte | Identifiant de la run. | Renseigné |
| `tick` | entier | Moment de l'intervention, en ticks. | Renseigné |
| `type` | texte | Nature de l'intervention (voir ci-dessous). | Renseigné |
| `description` | texte | Ce qui a été fait, en une phrase. | Renseigné |
| `bloquant` | booléen | L'IA était bloquée sans cette intervention. | Renseigné |
| `duree_s` | entier | Durée de l'intervention, en secondes. | Renseigné |

Valeurs de `type` : `clic_ui` (clic sur un panneau), `config_scenario`, `reconnexion_pont`, `indice`, `decision`, `redemarrage`, `rechargement` (chargement d'une sauvegarde), `lecture_ecran` (valeur lue à l'écran par l'auteur). Dans `R03` : `decision`.

## Ce qui n'est pas dans ce dépôt

- Les **appels d'outils de l'IA** (réussites, échecs, durées, retentatives) : ils sont enregistrés côté pont, hors de ce dépôt.
- Le **kit de jeu** lui-même (protocole, playbook, bible, recettes d'outils) : dépôt privé.
