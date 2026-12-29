# Schéma des données

Description de chaque champ des fichiers d'une run : `data/<run_id>/snapshots.jsonl`, `events.jsonl`, `interventions.jsonl` et, à partir du kit kv2.6, `tool_calls.jsonl`. Format **JSON Lines** : une ligne = un enregistrement. Ce document a été écrit à partir des données réelles de la run `R03` et du protocole du kit (version kv2.4).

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
| `wealth_total` | nombre | complet | Richesse totale de la colonie. Renseignée dans les relevés complets à partir du jour 8 de `R03` (kit kv2.6) ; `null` avant. | Partiel |
| `wealth_items`, `wealth_buildings`, `wealth_pawns` | nombre | complet | Part de la richesse en objets, bâtiments et colons. Même disponibilité que `wealth_total`. | Partiel |

La richesse est un indicateur conservé par l'auteur, mais peu probant : elle augmente aussi la difficulté des raids. Elle n'est lisible que depuis le kit kv2.6 (outil de résumé de la carte) : les relevés plus anciens ont `null`, jamais une valeur estimée.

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

Valeurs de `event_type` prévues : `raid`, `manhunter` (animal enragé), `infestation`, `blight` (mildiou), `kidnapping` (enlèvement), `mental_break` (crise mentale), `death`, `downed` (colon à terre), `disease`, `weather`, `quest`, `trade`, `gift`, `autre`, `incident_pont` (blocage ou erreur au niveau du pont de pilotage, noté ici et non dans les interventions). Autres valeurs vues dans `R03` : `season`, `animal`, `trap`, `fin_run`. À partir du kit kv2.8, une famine durable (`food_days_buffer` sous 1 jour sur 5 relevés consécutifs) est notée par un événement `event_type = autre` avec `title = famine installée`.

**Format de `R04`.** Les relevés, événements et interventions de `R04` ont d'abord été écrits en champs libres (`kind`, `colony`, `base`, `label`, `detail`). Ils ont été migrés le 2026-12-17 vers le schéma plat décrit ici, sans valeur inventée : un champ qui n'existait pas dans l'écriture d'origine vaut `null` (par exemple `mood_min`, `hungry_count`, `severity`, `outcome`). Les courbes d'humeur et de santé de `R04` sont donc largement vides. L'onglet « Conformité » du tableau de bord mesure cet écart. Le kit kv2.9 impose le format et sa validation en code pour les runs suivantes.

**Événements reconstitués après coup.** Pour `R03`, neuf événements manquants (crise de colère, enlèvement, alerte d'hypothermie, morts, crise psychotique, animal enragé) ont été ajoutés après la fin de la run. Leur champ `notes` commence par « reconstitué après coup ». Leur `tick` et leur `game_day` sont ceux du **premier relevé qui constate le changement**, pas ceux de l'événement réel : la date indiquée peut donc être postérieure d'un à deux jours à la date réelle (par exemple une mort notée J55 alors qu'elle a eu lieu au J54). Pour dater un événement avec précision, on peut exclure ces lignes avec `notes NOT LIKE 'reconstitué après coup%'`.

Valeurs de `outcome` : `resolu`, `pertes`, `en_cours`, `ignore`.

## `interventions.jsonl` : interventions humaines

Un enregistrement chaque fois que l'auteur intervient dans la partie. Elles servent à mesurer l'autonomie de l'IA : n'y noter que ce que fait un humain. Une erreur d'outil que l'IA résout seule va dans `events.jsonl`.

| Champ | Type | Description | Statut |
|---|---|---|---|
| `run_id` | texte | Identifiant de la run. | Renseigné |
| `tick` | entier | Moment de l'intervention, en ticks. | Renseigné |
| `type` | texte | Nature de l'intervention (voir ci-dessous). | Renseigné |
| `description` | texte | Ce qui a été fait, en une phrase. | Renseigné |
| `bloquant` | booléen | L'IA était bloquée sans cette intervention. | Renseigné |
| `duree_s` | entier | Durée de l'intervention, en secondes. | Renseigné |

Valeurs de `type` : `clic_ui` (clic sur un panneau), `config_scenario`, `reconnexion_pont`, `indice`, `decision`, `redemarrage`, `rechargement` (chargement d'une sauvegarde), `lecture_ecran` (valeur lue à l'écran par l'auteur). Dans `R03` : `decision`.

## `tool_calls.jsonl` : appels d'outils (à partir de kv2.6)

Journal des opérations exécutées par le pont de pilotage : une ligne par appel d'outil. Il est exporté automatiquement à chaque relevé à partir du journal interne du mod, sans que l'IA ait à noter ses appels. **Ce fichier n'existe pas encore pour `R03`** : tout le champ est donc « kv2.6+ ». Les anciennes lignes écrites à la main avec un autre schéma restent dans le dépôt privé et ne sont pas publiées.

| Champ | Type | Description | Statut |
|---|---|---|---|
| `session` | texte | Session de jeu (`R03-S1`, `R03-S2`…) : un nouveau numéro à chaque lancement du jeu, car le journal du mod repart à zéro. | kv2.6+ |
| `OperationId` | texte | Identifiant de l'opération. L'unicité se vérifie avec `session` : le couple (`session`, `OperationId`) est la clé. | kv2.6+ |
| `CapabilityId` | texte | Outil appelé, par exemple `rimbridge.core/lifecycle/play-for`. La partie avant le dernier `/` regroupe les outils par famille. | kv2.6+ |
| `Status` | entier | 1 = en cours, 2 = terminée. | kv2.6+ |
| `Success` | booléen | Réussite technique de l'opération (voir « Pièges »). | kv2.6+ |
| `StartedAtUtc` | texte | Début de l'opération, ISO 8601 en UTC. | kv2.6+ |
| `DurationMs` | entier | Durée en millisecondes (`null` si l'opération est encore en cours). | kv2.6+ |
| `args_hash` | texte | Empreinte courte (8 caractères hexadécimaux) des arguments de l'appel. Les arguments eux-mêmes ne sont jamais publiés. Deux appels aux arguments identiques ont la même empreinte. | kv2.6+ |
| `warnings_count` | entier | Nombre d'avertissements renvoyés par l'opération (leur texte n'est pas publié). | kv2.6+ |
| `export_tick` | entier | Tick de jeu au moment de l'export. | kv2.6+ |
| `game_day` | entier | `export_tick // 60000 + 1` : le jour du relevé auquel l'appel est rattaché, donc l'activité depuis le relevé précédent. | kv2.6+ |
| `seq` | entier | Numéro d'ordre cumulatif des lignes du fichier. | kv2.6+ |
| `buffer_full` | booléen | Vrai si le journal du mod était plein (1 000 opérations) à l'export : des appels plus anciens ont pu être perdus. | kv2.6+ |

Le champ `run_id` n'est pas dans les lignes : il est donné par le dossier `data/<run_id>/` et par le préfixe de `session`.

Contenu du fichier :
- Seules les opérations **terminées** (`Status` 2) sont exportées, plus celles qui sont **en cours depuis plus de 120 secondes** (appel probablement bloqué). Une opération en cours qui se termine ensuite est exportée de nouveau : **la dernière ligne par (`session`, `OperationId`) fait foi**.
- Les appels de listage du journal lui-même sont exclus.

Pièges :
- **`Success` est un minimum.** Un échec fonctionnel (par exemple une capacité indisponible) revient comme opération terminée avec `Success = true` : l'erreur est dans un contenu qui n'est pas exporté. Un taux d'échec calculé sur ce champ est donc un **plancher**.
- **Les blocages au niveau de la passerelle** (appel perdu entre l'IA et le jeu) n'atteignent jamais le mod et n'apparaissent pas ici. Ils sont notés dans `events.jsonl` avec `event_type = incident_pont`.
- **Un seul rattachement au temps de jeu** : le jour du relevé, pas le tick de chaque appel. Pour l'ordre fin, utiliser `StartedAtUtc`.
- **Le journal du mod garde 1 000 opérations en mémoire.** Si `buffer_full` est vrai, le fichier peut avoir des trous.

Exemples de lectures utiles : taux d'opérations avec `Success = false` par outil et par `game_day` ; appels de `DurationMs` très élevée ou encore en cours (`Status` 1) ; appels répétés avec le même `args_hash` peu après un échec (retentatives) ; nombre d'appels par jour de jeu.

## `ancres.jsonl` : lieux nommés (à partir de kv2.9.3)

Fichier d'**état** (pas un journal) : une ligne par lieu nommé de la colonie, réécrite en entier à chaque mise à jour. Le modèle désigne ainsi un lieu par un nom stable plutôt que par des coordonnées recopiées de mémoire. Absent des runs antérieures.

| Champ | Type | Obligatoire | Description |
|---|---|---|---|
| `run_id` | texte | oui | Identifiant de la run |
| `tick` | entier | oui | Tick de la dernière vérification réussie |
| `nom` | texte | oui | Nom stable (`hall`, `stock-int`, `champ-riz:1`) |
| `type` | texte | oui | `case`, `rectangle`, `batiment` ou `zone` |
| `cells` | liste | oui | Paires `[x, z]` ; pour un `rectangle`, les deux coins opposés |
| `zoneId` | nombre ou texte | non | Identifiant de la zone, pour `type = zone` |
| `defName` | texte | non | Type de bâtiment attendu, pour `type = batiment` |
| `notes` | texte | non | Commentaire libre |
| `ts` | texte | non | Heure locale Europe/Paris avec décalage réel |

## Ce qui n'est pas dans ce dépôt

- Les **appels d'outils avant le kit kv2.6** : notés à la main avec un autre schéma, ils restent dans le dépôt privé.
- Les **arguments et les résultats des appels d'outils** : jamais publiés (seulement une empreinte des arguments).
- Le **kit de jeu** lui-même (protocole, playbook, bible, recettes d'outils) : dépôt privé.
