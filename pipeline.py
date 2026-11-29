"""
Point d'entrée du pipeline FuelWatch : Bronze -> Silver.

    python pipeline.py                      # ingestion du jour + silver
    python pipeline.py --date 2026-11-20    # retraite un snapshot bronze existant (sans re-télécharger)

La couche Gold est ensuite construite par dbt (voir fuelwatch_dbt/).
"""

import argparse
import logging
import os
import tempfile
import zipfile
from datetime import date, datetime
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

# Les variables doivent être chargées AVANT l'import d'ingestion.py,
# qui lit la configuration au moment de l'import.
load_dotenv()

from Ingestion.ingestion import BUCKET_NAME, get_r2_client, ingest_fuel_data  # noqa: E402
from Transformation.extract import (  # noqa: E402
    extract_opening_hours,
    extract_prices,
    extract_services,
    extract_stations,
)
from Transformation.load import load_silver_data  # noqa: E402


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)
logger = logging.getLogger("pipeline")

PARIS = ZoneInfo("Europe/Paris")


def bronze_key(snapshot_date: date) -> str:
    return f"bronze/{snapshot_date:%Y/%m/%d}/prix-carburants.zip"


def build_silver(s3_client, snapshot_date: date) -> dict:
    """Télécharge l'archive bronze, extrait le XML et charge les 4 tables silver."""

    key = bronze_key(snapshot_date)
    ingested_at = datetime.now(PARIS)

    with tempfile.TemporaryDirectory() as tmp_dir:
        zip_path = os.path.join(tmp_dir, "archive.zip")

        logger.info("Lecture de l'archive bronze : %s", key)
        s3_client.download_file(BUCKET_NAME, key, zip_path)

        with zipfile.ZipFile(zip_path) as archive:
            xml_files = [f for f in archive.namelist() if f.lower().endswith(".xml")]
            if not xml_files:
                raise ValueError(f"Aucun fichier XML dans {key}")
            xml_path = archive.extract(xml_files[0], tmp_dir)

        logger.info("Extraction du XML")
        prices = extract_prices(xml_path, snapshot_date, ingested_at)
        stations = extract_stations(xml_path, snapshot_date)
        services = extract_services(xml_path, snapshot_date)
        opening_hours = extract_opening_hours(xml_path, snapshot_date)

    return load_silver_data(
        s3_client,
        BUCKET_NAME,
        prices,
        stations,
        services,
        opening_hours,
        snapshot_date,
    )


def main():
    parser = argparse.ArgumentParser(description="Pipeline FuelWatch Bronze -> Silver")
    parser.add_argument(
        "--date",
        type=date.fromisoformat,
        help="Snapshot bronze à retraiter (YYYY-MM-DD). Sans cette option, "
             "le flux du jour est téléchargé.",
    )
    args = parser.parse_args()

    if args.date:
        snapshot_date = args.date
    else:
        now = datetime.now(PARIS)
        ingest_fuel_data(now)
        snapshot_date = now.date()

    manifest = build_silver(get_r2_client(), snapshot_date)

    for name, table in manifest["tables"].items():
        logger.info("%-14s %s (%s lignes)", name, table["status"], table.get("row_count", 0))


if __name__ == "__main__":
    main()
