import logging
log = logging.getLogger(__name__)
import threading
import pandas as pd 
import geopandas as gpd
import requests

try:
    import fcntl                                                                                # lets several Gunicorn workers share one download
except ImportError:                                                                             # Windows, which only runs the dev server
    fcntl = None

from data_utils import build_fire_files, download_and_unzip, download_file, fire_files_ready
from paths import EU_FIRE_DATA_SOURCE_URL, EU_FIRE_RAW_DATA_FOLDER_PATH, EU_FIRE_RAW_DATA_PATH, EU_FIRE_PROCESSED_DATA_PATH, EU_FIRE_LOCK_PATH, EU_TOTALFIRE_DATA_PATH, EU_TOTALFIRE_DISPLAY_DATA_PATH, EU_TOTALFIRE_DATA_GIT_URL, EU_TOTALFIRE_DISPLAY_GIT_URL
from gis_utils import repojectdata, reduce_coord_precision


EU_COLUMNS = {
    'FIREDATE': 'fire_date',
    'COUNTRY': 'province',
    'PROVINCE': 'eu_province',
    'AREA_HA': 'fire_size',
}



def process_eu_fire_data(delete_raw_data = False):
    log.info("Loading in raw eu fire data")

    shapefiles = sorted(EU_FIRE_RAW_DATA_FOLDER_PATH.glob('effis_layer/modis.ba.poly.shp'))         # the NFDB zip is split by period (e.g. 1972to2020 and 2021to2024), read every part
    if not shapefiles:
        raise FileNotFoundError(f'No modis.ba.poly.shp files found in {EU_FIRE_RAW_DATA_FOLDER_PATH}')
    parts = []
    for shp in shapefiles:
        log.info("Reading %s", shp.name)
        part = gpd.read_file(shp)
        parts.append(repojectdata(part, 4326))
    gdf = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), geometry='geometry', crs=parts[0].crs)
    gdf = gdf[[*EU_COLUMNS, 'geometry']].rename(columns=EU_COLUMNS)                             # only keep the columns listed in EU_COLUMNS
    gdf['fire_year'] = pd.to_datetime(gdf['fire_date'], format='ISO8601', errors='coerce').dt.year
    gdf['fire_size'] = pd.to_numeric(gdf['fire_size'], errors='coerce')                         # the source stores numbers as text
    gdf['data_source'] = 'EFFIS'
    
    gdf = reduce_coord_precision(gdf)
    gdf.to_parquet(EU_FIRE_PROCESSED_DATA_PATH)
    if delete_raw_data:
        EU_FIRE_RAW_DATA_PATH.unlink()
    return gdf

_eu_fire_lock = threading.Lock()
def get_eu_fire_data():
    with _eu_fire_lock, open(EU_FIRE_LOCK_PATH, 'w') as lock_file:                              # a second caller waits here instead of starting a second download
        if fcntl:
            fcntl.flock(lock_file, fcntl.LOCK_EX)

        # 1. Already built, nothing to do
        if fire_files_ready(EU_TOTALFIRE_DATA_PATH, EU_TOTALFIRE_DISPLAY_DATA_PATH):
            log.info("EU files already ready")
            return

        # 2. Try the prebuilt files on Git
        log.info("Attempting to download EU fire data from Git")
        try:
            download_file(EU_TOTALFIRE_DATA_GIT_URL, EU_TOTALFIRE_DATA_PATH)
            download_file(EU_TOTALFIRE_DISPLAY_GIT_URL, EU_TOTALFIRE_DISPLAY_DATA_PATH)
            if fire_files_ready(EU_TOTALFIRE_DATA_PATH, EU_TOTALFIRE_DISPLAY_DATA_PATH):
                log.info("EU fire data downloaded from Git")
                return
        except requests.RequestException as exc:
            log.warning("Download from Git failed: %s", exc)
        log.warning("Could not get EU fire data from Git, falling back to the source")

        # 3. Download the raw data if we don't have it, then process it
        if not EU_FIRE_RAW_DATA_PATH.exists():
            log.info("The raw EU data does not exist, downloading now")
            download_and_unzip(EU_FIRE_DATA_SOURCE_URL, EU_FIRE_RAW_DATA_FOLDER_PATH / 'effis_layer.zip')
        fires = process_eu_fire_data(delete_raw_data = False)

        # 4. Build the full detail file and the simplified display file
        log.info("Building the EU fire data files")
        build_fire_files(fires, EU_TOTALFIRE_DATA_PATH, EU_TOTALFIRE_DISPLAY_DATA_PATH)

        EU_FIRE_PROCESSED_DATA_PATH.unlink(missing_ok=True)

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    # get_eu_fire_data()
    process_eu_fire_data()
