"""
Backfill historique de la couche Silver à partir du fichier ANNUEL officiel.

Le flux instantané n'est qu'une photo. Le fichier annuel, lui, contient TOUS les
changements de prix de l'année. Ce script reconstruit, pour chaque jour manquant,
la photo "comme si" le flux instantané avait été téléchargé ce jour-là :

    prix du jour D = dernier prix publié avant la fin du jour D
                     (hors rupture de stock en cours, et hors prix de plus de 90 jours)

Les snapshots sont écrits au même format que pipeline.py :
    silver/prices/snapshot_date=YYYY-MM-DD/data.parquet
    silver/stations/snapshot_date=YYYY-MM-DD/data.parquet
Les jours qui ont déjà un snapshot Silver (issu du flux instantané) ne sont pas touchés.

Usage :
    python backfill.py --year 2026
    python backfill.py --year 2026 --from 2026-10-01 --to 2026-10-31
    python backfill.py --year 2026 --dry-run
"""

import argparse
import logging
import os
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import duckdb
import pyarrow as pa
import requests
from dotenv import load_dotenv

load_dotenv()

from Ingestion.ingestion import (  # noqa: E402
    ACCESS_KEY_ID,
    ACCOUNT_ID,
    BUCKET_NAME,
    SECRET_ACCESS_KEY,
    get_r2_client,
    validate_configuration,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s - %(message)s")
logger = logging.getLogger("backfill")

ANNUAL_URL = "https://donnees.roulez-eco.fr/opendata/annee/{year}"
MAX_PRICE_AGE_DAYS = 90  # au-delà, on considère que la station ne vend plus ce carburant
PARIS = ZoneInfo("Europe/Paris")


# --------------------------------------------------
# 1. TÉLÉCHARGEMENT ET PARSING DU FICHIER ANNUEL
# --------------------------------------------------

def download_annual(year, dest_dir):
    zip_path = os.path.join(dest_dir, f"annuel_{year}.zip")
    logger.info("Téléchargement du fichier annuel %s", year)
    with requests.get(ANNUAL_URL.format(year=year), stream=True, timeout=(10, 600)) as r:
        r.raise_for_status()
        with open(zip_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                f.write(chunk)

    with zipfile.ZipFile(zip_path) as archive:
        xml_name = next(n for n in archive.namelist() if n.lower().endswith(".xml"))
        return archive.extract(xml_name, dest_dir)


def _coord(value):
    try:
        return float(value) / 100000 if value else None
    except ValueError:
        return None


def _ts(value):
    try:
        return datetime.fromisoformat(value) if value else None
    except ValueError:
        return None


def parse_annual(xml_path):
    """
    Parse le XML en streaming (385 Mo : on ne le charge pas en entier en mémoire).
    Retourne 3 tables Arrow : stations, événements de prix, ruptures.
    """
    stations = {k: [] for k in ("station_id", "address", "city", "postal_code",
                                "latitude", "longitude", "population_type")}
    prices = {k: [] for k in ("station_id", "fuel_id", "fuel_type", "price_eur_l", "maj")}
    ruptures = {k: [] for k in ("station_id", "fuel_id", "debut", "fin")}

    for _, pdv in ET.iterparse(xml_path, events=("end",)):
        if pdv.tag != "pdv":
            continue

        sid = pdv.get("id")
        stations["station_id"].append(sid)
        stations["address"].append(pdv.findtext("adresse"))
        stations["city"].append(pdv.findtext("ville"))
        stations["postal_code"].append(pdv.get("cp"))
        stations["latitude"].append(_coord(pdv.get("latitude")))
        stations["longitude"].append(_coord(pdv.get("longitude")))
        stations["population_type"].append(pdv.get("pop"))

        for p in pdv.findall("prix"):
            try:
                value = float(p.get("valeur"))
            except (TypeError, ValueError):
                continue
            maj = _ts(p.get("maj"))
            if maj is None:
                continue
            prices["station_id"].append(sid)
            prices["fuel_id"].append(p.get("id"))
            prices["fuel_type"].append(p.get("nom"))
            prices["price_eur_l"].append(value)
            prices["maj"].append(maj)

        for r in pdv.findall("rupture"):
            ruptures["station_id"].append(sid)
            ruptures["fuel_id"].append(r.get("id"))
            ruptures["debut"].append(_ts(r.get("debut")))
            ruptures["fin"].append(_ts(r.get("fin")))

        pdv.clear()

    logger.info(
        "Parsing terminé : %s stations, %s prix, %s ruptures",
        len(stations["station_id"]), len(prices["station_id"]), len(ruptures["station_id"]),
    )
    return pa.table(stations), pa.table(prices), pa.table(ruptures)


# --------------------------------------------------
# 2. JOURS À RECONSTRUIRE
# --------------------------------------------------

def existing_silver_dates(s3_client):
    dates = set()
    paginator = s3_client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=BUCKET_NAME, Prefix="silver/prices/"):
        for obj in page.get("Contents", []):
            part = obj["Key"].split("/")[2]  # snapshot_date=YYYY-MM-DD
            dates.add(date.fromisoformat(part.split("=")[1]))
    return dates


def days_to_build(year, start, end, existing):
    start = start or date(year, 1, 1)
    end = end or min(date(year, 12, 31), date.today() - timedelta(days=1))
    day = start
    while day <= end:
        if day not in existing:
            yield day
        day += timedelta(days=1)


# --------------------------------------------------
# 3. RECONSTRUCTION ET ÉCRITURE
# --------------------------------------------------

def build_and_write(con, days, dry_run):
    ingested_at = datetime.now(PARIS)
    con.execute("create or replace temp table days (snapshot_date date)")
    con.executemany("insert into days values (?)", [(d,) for d in days])

    # Pour chaque jour × station × carburant : le dernier prix publié avant minuit (ASOF JOIN).
    con.execute(f"""
        create or replace temp table snapshot_prices as
        with keys as (
            select distinct station_id, fuel_id, fuel_type from price_events
        ),
        grid as (
            select k.*, d.snapshot_date, (d.snapshot_date + interval 1 day)::timestamp as cutoff
            from keys k cross join days d
        ),
        asof_prices as (
            select g.station_id, g.fuel_id, g.fuel_type, g.snapshot_date, g.cutoff,
                   e.price_eur_l, e.maj as price_updated_at
            from grid g
            asof join price_events e
              on e.station_id = g.station_id and e.fuel_id = g.fuel_id and g.cutoff > e.maj
        )
        select a.station_id, a.fuel_id, a.fuel_type, a.price_eur_l, a.price_updated_at,
               a.snapshot_date
        from asof_prices a
        where date_diff('day', a.price_updated_at::date, a.snapshot_date) <= {MAX_PRICE_AGE_DAYS}
          -- exclure si une rupture a commencé après ce prix et est toujours en cours
          and not exists (
              select 1 from rupture_events r
              where r.station_id = a.station_id and r.fuel_id = a.fuel_id
                and r.debut > a.price_updated_at
                and r.debut < a.cutoff
                and (r.fin is null or r.fin >= a.cutoff)
          )
    """)

    total = con.execute("select count(*) from snapshot_prices").fetchone()[0]
    logger.info("%s prix reconstruits sur %s jours", total, len(days))

    if dry_run:
        logger.info("Dry-run : aperçu des 5 premiers jours")
        for row in con.execute("""
            select snapshot_date, count(*), count(distinct station_id), round(avg(price_eur_l), 3)
            from snapshot_prices group by 1 order by 1 limit 5
        """).fetchall():
            logger.info("  %s : %s prix, %s stations, moyenne %s €", *row)
        return

    con.execute(f"""
        create or replace secret r2 (
            type r2, key_id '{ACCESS_KEY_ID}', secret '{SECRET_ACCESS_KEY}', account_id '{ACCOUNT_ID}'
        )
    """)
    con.execute("set variable ingested_at = ?::timestamptz", [ingested_at])

    for i, day in enumerate(days, start=1):
        base = f"r2://{BUCKET_NAME}/silver"
        con.execute(f"""
            copy (
                select station_id, fuel_id, fuel_type, price_eur_l, price_updated_at,
                       snapshot_date, getvariable('ingested_at') as ingested_at
                from snapshot_prices where snapshot_date = '{day}'
            ) to '{base}/prices/snapshot_date={day}/data.parquet' (format parquet)
        """)
        con.execute(f"""
            copy (
                select s.*, '{day}'::date as snapshot_date
                from station_attributes s
                where s.station_id in (
                    select station_id from snapshot_prices where snapshot_date = '{day}'
                )
            ) to '{base}/stations/snapshot_date={day}/data.parquet' (format parquet)
        """)
        if i % 30 == 0 or i == len(days):
            logger.info("Écrit %s/%s jours (dernier : %s)", i, len(days), day)


def main():
    parser = argparse.ArgumentParser(description="Backfill Silver depuis le fichier annuel")
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--from", dest="start", type=date.fromisoformat)
    parser.add_argument("--to", dest="end", type=date.fromisoformat)
    parser.add_argument("--dry-run", action="store_true", help="Calcule sans rien écrire dans R2")
    args = parser.parse_args()

    validate_configuration()
    s3 = get_r2_client()

    existing = existing_silver_dates(s3)
    days = list(days_to_build(args.year, args.start, args.end, existing))
    if not days:
        logger.info("Rien à faire : tous les jours ont déjà un snapshot Silver.")
        return
    logger.info("%s jours à reconstruire (%s → %s)", len(days), days[0], days[-1])

    con = duckdb.connect()

    # On charge aussi l'année précédente : sans elle, les prix fixés en décembre
    # (et toujours valables en janvier) seraient absents des premiers jours.
    for i, year in enumerate((args.year, args.year - 1)):
        with tempfile.TemporaryDirectory() as tmp:
            xml_path = download_annual(year, tmp)
            stations, prices, ruptures = parse_annual(xml_path)

        con.register("s_arrow", stations)
        con.register("p_arrow", prices)
        con.register("r_arrow", ruptures)
        if i == 0:
            con.execute("create temp table station_attributes as select * from s_arrow")
            con.execute("create temp table price_events as select * from p_arrow")
            con.execute("create temp table rupture_events as select * from r_arrow")
        else:
            seed_from = date(args.year, 1, 1) - timedelta(days=MAX_PRICE_AGE_DAYS + 1)
            con.execute("""
                insert into station_attributes
                select * from s_arrow
                where station_id not in (select station_id from station_attributes)
            """)
            con.execute("insert into price_events select * from p_arrow where maj >= ?", [seed_from])
            con.execute("insert into rupture_events select * from r_arrow")
        for name in ("s_arrow", "p_arrow", "r_arrow"):
            con.unregister(name)

    build_and_write(con, days, args.dry_run)
    logger.info("Backfill terminé.")


if __name__ == "__main__":
    main()
