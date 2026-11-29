# ⛽ FuelWatch France

Pipeline de données **automatisé** qui collecte chaque jour les prix des carburants de toutes les stations-service de France, les historise dans un Data Lake et les expose dans un dashboard.

[![Dashboard](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://fuelwatch-france.streamlit.app)
![Pipeline](https://github.com/nafyssat/fuelwatch-france/actions/workflows/pipeline.yml/badge.svg)
![CI](https://github.com/nafyssat/fuelwatch-france/actions/workflows/ci.yml/badge.svg)

### 👉 [Voir le dashboard en ligne](https://fuelwatch-france.streamlit.app)

**En chiffres** : ~9 800 stations · 6 carburants · un snapshot par jour depuis le 1er janvier 2026 · ~11 millions de prix historisés · 60+ tests de qualité exécutés à chaque run.

---

## Architecture

```mermaid
flowchart LR
    SRC["🌐 prix-carburants.gouv.fr<br/>flux instantané (ZIP/XML)<br/>+ fichiers annuels"]

    subgraph R2["☁️ Cloudflare R2 (Data Lake)"]
        B["🥉 Bronze<br/>ZIP brut, par date"]
        S["🥈 Silver<br/>Parquet typé, 4 tables<br/>par snapshot_date"]
        G["🥇 Gold<br/>Parquet analytique<br/>(dimensions, faits, agrégats)"]
    end

    SRC -->|"Python · requests"| B
    B -->|"Python · XML → Parquet"| S
    S -->|"dbt-duckdb · SQL + tests"| G
    G --> D["📊 Dashboard<br/>Streamlit"]

    GHA["⏰ GitHub Actions<br/>tous les jours 06:00 UTC"] -.orchestre.-> B
    GHA -.-> S
    GHA -.-> G
```

| Couche | Contenu | Produit par |
|---|---|---|
| **Bronze** | Archive ZIP officielle, telle quelle : `bronze/YYYY/MM/DD/prix-carburants.zip` | `Ingestion/ingestion.py` |
| **Silver** | 4 tables Parquet typées (`prices`, `stations`, `services`, `opening_hours`) : `silver/<table>/snapshot_date=YYYY-MM-DD/data.parquet` + un manifeste JSON par snapshot | `Transformation/` |
| **Gold** | Modèle en étoile + agrégats, exportés en Parquet : `gold/<modele>/data.parquet` | `fuelwatch_dbt/` |

## Stack technique

| Domaine | Outil | Pourquoi ce choix |
|---|---|---|
| Collecte | Python, `requests`, `boto3` | Simple, robuste, streaming du téléchargement |
| Data Lake | **Cloudflare R2** | Compatible S3, 10 Go gratuits, **pas de frais de sortie** |
| Infrastructure | **Terraform** | Bucket créé et versionné en code |
| Format | **Parquet** | Colonnaire, compressé, lisible par tous les moteurs |
| Moteur SQL | **DuckDB** | Lit le Parquet directement sur R2, aucun serveur à gérer |
| Transformation | **dbt-duckdb** | Modèles SQL versionnés, lignage, tests, documentation |
| Orchestration | **GitHub Actions** | Gratuit, intégré au repo, suffisant pour un pipeline quotidien |
| Qualité du code | `ruff`, `dbt parse` | Vérifiés à chaque push (workflow CI) |
| Visualisation | **Streamlit** + **ECharts** | Dashboard Python multipage, graphiques interactifs, hébergement gratuit |

> **Pourquoi GitHub Actions plutôt qu'Airflow ?** Le pipeline compte deux étapes et tourne une fois par jour : un orchestrateur dédié (serveur, base de métadonnées) serait surdimensionné. Si le projet grandissait (plusieurs sources, retries par tâche, backfills fréquents), une migration vers Airflow ou Dagster serait l'étape suivante.

## Modèle de données (Gold)

```mermaid
erDiagram
    dim_stations ||--o{ fct_prix : station_id
    dim_carburants ||--o{ fct_prix : fuel_id
    fct_prix ||--o{ agg_prix_departement_jour : agrège
    fct_prix ||--o{ agg_prix_national_jour : agrège
    fct_prix ||--o{ prix_stations_actuels : "dernier snapshot"
```

| Modèle | Grain | Description |
|---|---|---|
| `dim_stations` | 1 station | Adresse, département, région, services, automate 24/24, station active ou non |
| `dim_carburants` | 1 carburant | Libellé et famille (diesel, essence, éthanol, GPL) |
| `fct_prix` | station × carburant × jour | Prix, ancienneté du prix, indicateur « périmé ». **Incrémental** |
| `agg_prix_departement_jour` | département × carburant × jour | Moyenne, médiane, P10, P90, min, max, nombre de stations |
| `agg_prix_national_jour` | carburant × jour | Idem + variation par rapport au jour précédent |
| `agg_prix_type_route_jour` | carburant × type de route × jour | Prix route vs autoroute (surcoût autoroutier) |
| `prix_stations_actuels` | station × carburant | Prix en vigueur aujourd'hui (table de service pour le dashboard) |
| `analyse_concurrence_stations` | station × carburant | Nombre de concurrentes à moins de 5 km et écart de prix avec elles |
| `analyse_changements_prix` | carburant × jour × heure × sens | Nombre de hausses et de baisses de prix |

## Analyses (dashboard)

| Page | Ce qu'on y apprend |
|---|---|
| **Vue d'ensemble** | Prix du jour des 6 carburants, carte de France par département, économies possibles |
| **Évolution des prix** | Moyenne vs médiane avec la fourchette où se trouvent 80 % des stations (P10–P90) et les extrêmes ; comparaison de départements ; diesel vs essence ; écarts entre départements |
| **Analyses** | Effet de la **concurrence locale** (stations à moins de 5 km) ; **surcoût autoroutier** ; **calendrier** des hausses et baisses (jour × heure) |
| **Trouver une station** | Carte et classement des stations les moins chères d'un département |

Quelques résultats (Gazole, novembre 2026) :
- une station sans concurrente à moins de 5 km est **~5 cts/L plus chère** qu'une station entourée de 6 à 10 concurrentes ; dans les centres-villes très denses, le prix remonte ;
- l'autoroute coûte **~18 cts/L de plus** (environ 9 € sur un plein) ;
- **16 %** des changements de prix ont lieu entre minuit et 1h (mises à jour automatiques des grandes surfaces) ; les hausses sont les plus fréquentes le **mardi**, les baisses le **vendredi**, et presque rien ne bouge le dimanche ;
- la moyenne nationale est en général **~1 ct au-dessus de la médiane** : quelques stations très chères la tirent vers le haut.

Lignage dbt : `sources (R2 silver)` → `stg_silver__*` → `dim_* / fct_prix` → `agg_* / prix_stations_actuels`.

### Règles de gestion

- **Prix périmé** : un prix non mis à jour depuis plus de 30 jours (`stale_price_days`) est exclu des agrégats.
- **Département** : déduit du code postal, avec le cas de la Corse (`200xx–201xx` → 2A, `202xx–206xx` → 2B) et de l'outre-mer.
- **Référentiels** : départements, régions et carburants sont versionnés en *seeds* dbt.

### Qualité des données

Plus de 50 tests sont exécutés à chaque run :
- unicité et non-nullité des clés, intégrité référentielle entre faits et dimensions ;
- valeurs autorisées (carburants, types de route, jours) ;
- plage de prix réaliste (0,50 € – 4,00 €), coordonnées situées en France ;
- **fraîcheur du flux** (en *warning*) : signale un snapshot dont le prix le plus récent a plus de 24 h. Ce test a détecté que le flux officiel du 20/11/2026 était figé depuis la veille.

## Historique : le backfill

Le flux instantané n'est qu'une **photo** : le collecter chaque jour ne construit l'historique qu'à partir du premier jour de collecte. Pour disposer immédiatement de l'historique de l'année, `backfill.py` exploite les **fichiers annuels** officiels, qui contiennent *tous* les changements de prix :

> prix du jour D = dernier prix publié avant la fin du jour D, hors rupture de stock en cours

- Les fichiers de l'année précédente servent à amorcer les prix de début janvier.
- Les jours déjà collectés via le flux instantané ne sont jamais écrasés.
- **Validation** : reconstruit à la même heure de coupure, le snapshot du 20/11/2026 est **identique à 100 %** (32 687 prix) au snapshot réellement collecté.

## Lancer le projet

### Prérequis

- Python 3.13
- Un bucket Cloudflare R2 et une clé d'API (voir `Terraform/storage.tf`)

### Installation

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

Créer un fichier `.env` à la racine (jamais commité) :

```env
R2_ACCOUNT_ID="..."
R2_ACCESS_KEY_ID="..."
R2_SECRET_ACCESS_KEY="..."
R2_BUCKET_NAME="..."
```

### Commandes

| Action | Commande |
|---|---|
| Ingestion du jour (Bronze + Silver) | `python pipeline.py` |
| Retraiter un snapshot bronze existant | `python pipeline.py --date 2026-11-20` |
| Backfill d'une année (essai sans écriture) | `python backfill.py --year 2026 --dry-run` |
| Construire et tester la couche Gold | `cd fuelwatch_dbt && dbt build` (dev, local) |
| Idem + export Gold vers R2 | `cd fuelwatch_dbt && dbt build --target prod` |
| Documentation dbt et lignage | `cd fuelwatch_dbt && dbt docs generate && dbt docs serve` |
| Dashboard | `pip install -r dashboard/requirements.txt && streamlit run dashboard/app.py` |

dbt ne lit pas le fichier `.env` : charger les variables avant avec `set -a && source ../.env && set +a`.

### Automatisation

| Workflow | Déclencheur | Rôle |
|---|---|---|
| `.github/workflows/pipeline.yml` | Tous les jours à 06:00 UTC, ou manuel | Met à jour les **données** : Bronze → Silver → Gold |
| `.github/workflows/ci.yml` | Chaque push / pull request | Vérifie le **code** : `ruff`, `dbt parse` |

Les identifiants R2 sont stockés en *secrets* GitHub (`gh secret set -f .env`).

## Organisation du repo

```text
fuelwatch-france/
├── Ingestion/ingestion.py        # téléchargement du flux → Bronze
├── Transformation/
│   ├── extract.py                # XML → listes de dictionnaires
│   ├── load.py                   # Parquet + manifeste → Silver
│   └── inspect_xml.py            # exploration de la structure XML
├── pipeline.py                   # point d'entrée quotidien (Bronze + Silver)
├── backfill.py                   # reconstruction de l'historique (fichiers annuels)
├── fuelwatch_dbt/                # couche Gold
│   ├── models/staging/           # nettoyage, typage (1 modèle par table silver)
│   ├── models/marts/             # dimensions, faits, agrégats
│   ├── macros/                   # département depuis CP, export Gold vers R2
│   ├── seeds/                    # départements, carburants
│   └── tests/                    # tests métier
├── dashboard/app.py              # dashboard Streamlit
├── Terraform/storage.tf          # bucket R2
└── .github/workflows/            # pipeline quotidien + CI
```

## Limites et pistes d'amélioration

- Un snapshot par jour : les variations intrajournalières ne sont pas capturées (sauf via le backfill).
- La qualité dépend du flux officiel, qui est parfois figé (détecté par le test de fraîcheur).
- Pistes : alerting (e-mail/Slack) en cas d'échec, migration vers Dagster, tests unitaires Python, prévision des prix.

## Auteur

Projet personnel de Data Engineering et Analytics Engineering.
