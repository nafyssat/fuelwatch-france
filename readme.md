# FuelWatch France — pipeline de données quotidien sur les prix des carburants

[![Dashboard](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://fuelwatch-france.streamlit.app)
![Pipeline](https://github.com/nafyssat/fuelwatch-france/actions/workflows/pipeline.yml/badge.svg)
![CI](https://github.com/nafyssat/fuelwatch-france/actions/workflows/ci.yml/badge.svg)

Chaque jour, le pipeline collecte les prix de ~9 800 stations-service publiés en open data par l'État, les historise dans un Data Lake en architecture Medallion et les expose dans un [dashboard en ligne](https://fuelwatch-france.streamlit.app).

**Python · Cloudflare R2 · Parquet · DuckDB · dbt · GitHub Actions · Terraform · Streamlit**

## Architecture

![Architecture](docs/architecture.png)

| Couche | Contenu | Outil |
|---|---|---|
| **Bronze** | Archive ZIP officielle, telle quelle, par date | Python |
| **Silver** | 4 tables Parquet typées (prix, stations, services, horaires) + manifeste par snapshot | Python, PyArrow |
| **Gold** | Schéma en étoile, agrégats et analyses, exportés en Parquet | dbt, DuckDB |

- **Orchestration** : GitHub Actions, tous les jours à 06:00 UTC. L'export Gold est annulé si un test bloquant échoue : la version publiée reste toujours cohérente.
- **Rejouable** : relancer un jour écrase ses fichiers sans doublon ; `--date` retraite un snapshot depuis Bronze.
- **Historique** : reconstruit depuis le 01/01/2026 à partir des fichiers annuels officiels (`backfill.py`), validé à 100 % contre un snapshot réel.

## Modèle de données

![Modèle de données](docs/modele_donnees.png)

`fct_prix` (une ligne par station × carburant × jour, ~11 M lignes, chargée en incrémental) est reliée aux dimensions `dim_stations` et `dim_carburants`. Les agrégats et analyses du dashboard en dérivent.

## Qualité des données

60+ tests dbt à chaque run : unicité des clés, intégrité référentielle, valeurs autorisées, prix plausibles (0,50 – 4 €), coordonnées en France. Deux tests de surveillance signalent sans bloquer un flux source figé ou des prix aberrants, qui sont exclus de Gold.

## Lancer le projet

```bash
pip install -r requirements.txt
# .env : R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET_NAME

python pipeline.py                                   # Bronze + Silver du jour
cd fuelwatch_dbt && dbt build --target prod          # Gold + tests + export R2
streamlit run dashboard/app.py                       # dashboard
```

## Structure

```text
Ingestion/          téléchargement du flux → Bronze
Transformation/     XML → Parquet → Silver
pipeline.py         point d'entrée quotidien
backfill.py         reconstruction de l'historique
fuelwatch_dbt/      staging, marts, tests, macros, seeds
dashboard/          application Streamlit
Terraform/          bucket R2
.github/workflows/  pipeline quotidien + CI
docs/               schémas (draw.io)
```
