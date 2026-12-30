import logging
import threading

import geopandas as gpd
import requests

try:
    import fcntl                                                                                # lets several Gunicorn workers share one download
except ImportError:                                                                             # Windows, which only runs the dev server
    fcntl = None

from data_utils import download_file, wait_for_export
from gis_utils import reduce_coord_precision, repojectdata
from data_utils import build_fire_files, fire_files_ready
from paths import (
    US_FIRE_DATA_URL,
    US_FIRE_LOCK_PATH,
    US_FIRE_PROCESSED_DATA_PATH,
    US_FIRE_RAW_DATA_PATH,
    US_TOTALFIRE_DATA_GIT_URL,
    US_TOTALFIRE_DATA_PATH,
    US_TOTALFIRE_DISPLAY_DATA_PATH,
    US_TOTALFIRE_DISPLAY_GIT_URL,
)

log = logging.getLogger(__name__)

ACRES_TO_HA = 0.40468564224

# source column -> the name the app uses. States go in "province" because that's the column the filters look for
US_COLUMNS = {
    'attr_FireDiscoveryDateTime': 'fire_year',
    'attr_IncidentSize': 'fire_size',
    'attr_FireCauseGeneral': 'cause',
    'attr_POOState': 'province',
    'poly_MapMethod': 'data_aquisition',
}

"""
Read in the raw perimeters, keep/rename columns, convert units, reproject, save
"""
def process_us_fire_data():
    log.info("Loading US data")
    data = gpd.read_file(US_FIRE_RAW_DATA_PATH, columns=list(US_COLUMNS))
    data = data.rename(columns=US_COLUMNS)
    data['fire_year'] = data['fire_year'].dt.year                                               # the source gives the full discovery date
    data['fire_size'] = data['fire_size'] * ACRES_TO_HA                                         # the source is in acres
    data['province'] = data['province'].str.removeprefix('US-')                                 # US-CA -> CA
    data['data_source'] = 'NIFC'

    data = repojectdata(data, 4326)
    data = reduce_coord_precision(data)
    data.to_parquet(US_FIRE_PROCESSED_DATA_PATH)
    US_FIRE_RAW_DATA_PATH.unlink()
    return data


"""
Makes sure both US fire files are on disk, skipping any step that is already done. Doesn't return the data, the app loads it from the files
"""
_us_fire_lock = threading.Lock()
def get_us_fire_data():
    with _us_fire_lock, open(US_FIRE_LOCK_PATH, 'w') as lock_file:                              # a second caller waits here instead of starting a second download
        if fcntl:
            fcntl.flock(lock_file, fcntl.LOCK_EX)

        # 1. Already built, nothing to do
        if fire_files_ready(US_TOTALFIRE_DATA_PATH, US_TOTALFIRE_DISPLAY_DATA_PATH):
            log.info("US files already ready")
            return

        # 2. Try the prebuilt files on Git
        log.info("Attempting to download US fire data from Git")
        try:
            download_file(US_TOTALFIRE_DATA_GIT_URL, US_TOTALFIRE_DATA_PATH)
            download_file(US_TOTALFIRE_DISPLAY_GIT_URL, US_TOTALFIRE_DISPLAY_DATA_PATH)
            if fire_files_ready(US_TOTALFIRE_DATA_PATH, US_TOTALFIRE_DISPLAY_DATA_PATH):
                log.info("US fire data downloaded from Git")
                return
        except requests.RequestException as exc:
            log.warning("Download from Git failed: %s", exc)
        log.warning("Could not get US fire data from Git, falling back to the source")

        # 3. Download the raw data if we don't have it, then process it
        if not US_FIRE_RAW_DATA_PATH.exists():
            log.info("The raw US data does not exist, downloading now")
            download_file(wait_for_export(US_FIRE_DATA_URL), US_FIRE_RAW_DATA_PATH)
        fires = process_us_fire_data()

        # 4. Build the full detail file and the simplified display file
        log.info("Building the US fire data files")
        build_fire_files(fires, US_TOTALFIRE_DATA_PATH, US_TOTALFIRE_DISPLAY_DATA_PATH)

        US_FIRE_PROCESSED_DATA_PATH.unlink(missing_ok=True)

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    get_us_fire_data()
