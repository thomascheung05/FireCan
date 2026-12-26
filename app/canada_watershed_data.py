import io
import logging

import geopandas as gpd
import requests

from data_utils import download_file
from gis_utils import reduce_coord_precision, repojectdata
from paths import (
    CANADA_WATERSHED_DATA_GIT_URL,
    CANADA_WATERSHED_PROCESSED_DATA_JSON_PATH,
    CANADA_WATERSHED_PROCESSED_DATA_PATH,
)

log = logging.getLogger(__name__)


"""
Saves a simplified copy of the watersheds as a geojson for the web map
"""
def save_watershed_geojson(gdf):
    CANADA_WATERSHED_PROCESSED_DATA_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    gdftogeojson = gdf.copy()
    gdftogeojson["geometry"] = gdftogeojson["geometry"].simplify(tolerance=0.01)            # Simplyfying the tolerance for the geojson watershed polygons to reduce server load 
    gdftogeojson.to_file(CANADA_WATERSHED_PROCESSED_DATA_JSON_PATH, driver="GeoJSON")


"""
# raname, reproject, save as parquest AND geojson
"""
def process_canada_watershed_data(gdf):
    gdf = gdf[["WSCSDA_EN", "geometry"]].rename(columns={"WSCSDA_EN": "watershed_name"})

    gdf = repojectdata(gdf, 4326)
    gdf = reduce_coord_precision(gdf)
    
    gdf.to_parquet(CANADA_WATERSHED_PROCESSED_DATA_PATH)
    save_watershed_geojson(gdf)

    return gdf


"""
Returns the watershed data. Loads it from disk if both files are there, otherwise tries the prebuilt data on Git
if download_from_git is True and falls back to downloading and processing from the source
"""
def get_canada_watershed_data(download_from_git):
    if CANADA_WATERSHED_PROCESSED_DATA_PATH.exists() and CANADA_WATERSHED_PROCESSED_DATA_JSON_PATH.exists():
        log.info("Loading watershed data")
        return gpd.read_parquet(CANADA_WATERSHED_PROCESSED_DATA_PATH)

    if download_from_git:
        log.info("Attempting to download watershed data from Git")
        gdf = None
        try:
            download_file(CANADA_WATERSHED_DATA_GIT_URL, CANADA_WATERSHED_PROCESSED_DATA_PATH)
            gdf = gpd.read_parquet(CANADA_WATERSHED_PROCESSED_DATA_PATH)
        except Exception as exc:                                                            # download failed, or the file is unreadable
            log.warning("Could not get watershed data from Git (%s), falling back to the source", exc)
            CANADA_WATERSHED_PROCESSED_DATA_PATH.unlink(missing_ok=True)
        if gdf is not None:
            save_watershed_geojson(gdf)
            log.info("Watershed data downloaded from Git")
            return gdf

    log.info("Downloading the raw watershed data from the source")
    url = ("https://services.arcgis.com/As5CFN3ThbQpy8Ph/arcgis/rest/services/1Watersheds/FeatureServer/0/query"
           "?outFields=*&where=1%3D1&f=geojson&outSR=4326")
    response = requests.get(url, timeout=120)
    response.raise_for_status()
    raw_data = gpd.read_file(io.BytesIO(response.content))
    log.info("Pre-processing the watershed data")
    CANADA_WATERSHED_PROCESSED_DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    gdf = process_canada_watershed_data(raw_data)
    log.info("Watershed pre-processing complete")
    return gdf
