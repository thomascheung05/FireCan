import io
import json
import logging
import zipfile
from pathlib import Path

import geopandas as gpd
import pandas as pd
import requests
from flask import send_file

from gis_utils import repojectdata
from master_data import build_fire_files
from paths import DATA_FOLDER_PATH

log = logging.getLogger(__name__)

"""
Creates the data folder in directory if not there 
"""
def create_data_folder():
    if not DATA_FOLDER_PATH.exists(): 
        DATA_FOLDER_PATH.mkdir(parents=True, exist_ok=True)

"""
 Download url to dest, creating the folder if needed
"""
def download_file(url: str, dest: Path) -> Path:
    # replacing download_processed_data
    dest.parent.mkdir(parents=True, exist_ok=True)
    log.info("Downloading %s", url)
    response = requests.get(url, timeout=60)
    response.raise_for_status()
    dest.write_bytes(response.content)
    log.info("Saved %s", dest)
    return dest

"""
Download a zip and extract it into the folder it's saved in
"""
def download_and_unzip(url: str, dest: Path) -> Path:
    # replacing fx_download_raw_data
    zip_path = download_file(url, dest)
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(zip_path.parent)
    log.info("Unzipped %s", zip_path.name)
    return zip_path.parent



def download_json(filtered_data, MAX_SIZE_MB):    
    # This function is to dowload the filtered data as a geojson 
    geojson_data = json.loads(filtered_data.to_json())     

    MAX_SIZE_BYTES = MAX_SIZE_MB * 1024 * 1024
    geojson_bytes = len(json.dumps(geojson_data).encode('utf-8'))
    log.info("GeoJSON size: %.2f MB", geojson_bytes / 1024 / 1024)
    if geojson_bytes > MAX_SIZE_BYTES:
        log.warning("GeoJSON is too big (limit is %s MB)", MAX_SIZE_MB)
        return {"error": f"Data too large to load ({geojson_bytes / 1024 / 1024:.2f} MB). Please re-fresh and narrow your filter."}, 413

    geojson_string = json.dumps(geojson_data) 
    geojson_buffer = io.BytesIO(geojson_string.encode('utf-8'))   
    geojson_buffer.seek(0)

    return send_file(                                                                                       # Send the file back to the browser as an attachment

        geojson_buffer,
        
        mimetype='application/json',                   
        as_attachment=True,
        download_name='firecan_filtered_data.geojson'                   

    )





def download_csv(filtered_data):             
    csv_buffer = io.BytesIO()
    filtered_data.drop(columns=['geometry'], errors='ignore').to_csv(csv_buffer, index=False, encoding='utf-8')         # Drops geom column here too 
    csv_buffer.seek(0)
    
    return send_file(                                                   
        csv_buffer,
        mimetype='text/csv',
        as_attachment=True,
        download_name='firecan_filtered_data.csv'
    ) 





def download_gpkg(filtered_data, MAX_SIZE_MB):
    # gpkg download
    gpkg_buffer = io.BytesIO()  

    filtered_data.to_file(gpkg_buffer, driver="GPKG")

    gpkg_buffer.seek(0) 

    MAX_SIZE_BYTES = MAX_SIZE_MB * 1024 * 1024
    gpkg_size = gpkg_buffer.getbuffer().nbytes
    log.info("GPKG size: %.2f MB", gpkg_size / 1024 / 1024)

    if gpkg_size > MAX_SIZE_BYTES:
        log.warning("GPKG is too big (limit is %s MB)", MAX_SIZE_MB)
        return {
            "error": f"Data too large to load ({gpkg_size / 1024 / 1024:.2f} MB). Please re-fresh and narrow your filter."
        }, 413
    
    return send_file(
        gpkg_buffer,
        mimetype='application/geopackage+sqlite3',
        as_attachment=True,
        download_name='firecan_filtered_data.gpkg'
    )


"""
merge_fires([gdf_qc_fires, gdf_can_fires], CANADA_TOTALFIRE_DATA_PATH, CANADA_TOTALFIRE_DISPLAY_DATA_PATH)they should all have the same column names
"""
def merge_fires(fire_datasets, full_path, display_path):
    fire_datasets = [repojectdata(gdf, 4326) for gdf in fire_datasets]                      # they must share a crs to be merged
    merged = gpd.GeoDataFrame(pd.concat(fire_datasets, ignore_index=True), geometry='geometry', crs=4326)
    log.info("Merged %s fire datasets into %s fires", len(fire_datasets), len(merged))
    build_fire_files(merged, full_path, display_path)
