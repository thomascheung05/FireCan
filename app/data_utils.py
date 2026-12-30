import io
import json
import logging
import time
import zipfile
from pathlib import Path
import geopandas as gpd
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import shapely
import pandas as pd
import requests
from flask import send_file

from gis_utils import repojectdata
from paths import DATA_FOLDER_PATH

log = logging.getLogger(__name__)

"""
Creates the data folder in directory if not there 
"""
def create_data_folder():
    if not DATA_FOLDER_PATH.exists(): 
        DATA_FOLDER_PATH.mkdir(parents=True, exist_ok=True)

"""
 Download url to dest, creating the folder if needed. download_percent has the progress of every download that's running
"""
download_percent = {}                               # dest path -> whole percent downloaded
def download_file(url: str, dest: Path) -> Path:
    # replacing download_processed_data
    dest.parent.mkdir(parents=True, exist_ok=True)
    log.info("Downloading %s", url)
    # stream to a temporary name then rename, so big files don't fill memory and an interrupted download never looks finished
    tmp_path = dest.with_name(dest.name + '.tmp')
    try:
        with requests.get(url, timeout=60, stream=True) as response:
            response.raise_for_status()
            total = int(response.headers.get('Content-Length', 0))      # some servers don't send the size, then there is no percent
            done = 0
            with open(tmp_path, 'wb') as file:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    file.write(chunk)
                    done += len(chunk)
                    if total:
                        download_percent[dest] = min(100, done * 100 // total)
        tmp_path.replace(dest)
    finally:
        download_percent.pop(dest, None)
        tmp_path.unlink(missing_ok=True)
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


"""
For downlaoding US data so that we dont break it before downloading or somethign
"""
def wait_for_export(url, timeout_s=1800, poll_s=10, max_errors=5):
    deadline = time.monotonic() + timeout_s
    errors = 0
    while True:
        try:
            response = requests.get(url, params={'redirect': 'false'}, timeout=60)
            response.raise_for_status()
        except requests.RequestException as exc:                                                # ArcGIS sometimes gives a one-off 400 while it is still building
            errors += 1
            if errors >= max_errors or time.monotonic() > deadline:
                raise
            log.warning("Checking the US fire shapefile failed, trying again: %s", exc)
            time.sleep(poll_s)
            continue
        errors = 0
        export = response.json()
        if export.get('resultUrl'):
            return export['resultUrl']
        if 'fail' in str(export.get('status', '')).lower():
            raise RuntimeError(f'ArcGIS could not build the US fire shapefile: {export}')
        if time.monotonic() > deadline:
            raise TimeoutError(f'The US fire shapefile was not ready after {timeout_s} s: {export}')
        log.info("Waiting for ArcGIS to build the US fire shapefile (%s%%)", export.get('progressInPercent', '?'))
        time.sleep(poll_s)




### MASTER DATA
from gis_utils import convert_m_4326deg
from paths import (
    BBOX_COLUMNS,
    CANADA_TOTALFIRE_DATA_PATH,
    CANADA_TOTALFIRE_DISPLAY_DATA_PATH,
    FIRE_DISPLAY_TOLERANCE_M,
    FIRE_ROW_GROUP_SIZE,
)

"""
Saves the fire data as two files that line up row for row:
full_path    - full detail geometry, sorted by location in small row groups so read_fire_geometry only reads the groups holding the fires it needs
display_path - attributes, each fire's exact bounds and geometry simplified to FIRE_DISPLAY_TOLERANCE_M, small enough to keep in memory for filtering and the map
fullpath =CANADA_TOTALFIRE_DATA_PATH
dipaly path =CANADA_TOTALFIRE_DISPLAY_DATA_PATH
"""
def build_fire_files(gdf, full_path, display_path):
    gdf = gdf.iloc[gdf.geometry.hilbert_distance().argsort(kind='stable')].reset_index(drop=True)      # nearby fires end up in the same row groups

    display = gdf.copy()
    display[BBOX_COLUMNS] = gdf.geometry.bounds.to_numpy()
    display["geometry"] = display.geometry.simplify(convert_m_4326deg(FIRE_DISPLAY_TOLERANCE_M, 45), preserve_topology=True)

    # write to temporary names then rename, the display file is written last so its presence means the build finished
    for data, path, options in ((gdf, full_path, {"row_group_size": FIRE_ROW_GROUP_SIZE}), (display, display_path, {})):
        tmp_path = path.with_name(path.name + '.tmp')
        data.to_parquet(tmp_path, **options)
        tmp_path.replace(path)

"""
True if both fire files exist and line up row for row: same number of rows, and a few sample fires' full detail bounds
match the bounds stored in the display copy (catches a full file from a different build, e.g. an unsorted one)
fullpath =CANADA_TOTALFIRE_DATA_PATH
displyapath = =CANADA_TOTALFIRE_DISPLAY_DATA_PATH
"""
def fire_files_ready(full_path, display_path):
    try:
        num_rows = pq.read_metadata(full_path).num_rows
        if num_rows != pq.read_metadata(display_path).num_rows:
            return False
        if num_rows == 0:
            return True
        ids = np.unique(np.linspace(0, num_rows - 1, 5).astype(np.int64))
        stored = pq.read_table(display_path, columns=BBOX_COLUMNS).take(pa.array(ids)).to_pandas().to_numpy()
        actual = read_fire_geometry(ids, full_path).bounds.to_numpy()
        return bool(np.allclose(stored, actual))
    except Exception:                                                                           # missing or unreadable file, or no bbox columns
        return False

"""
Loads the simplified fire data that stays in memory, its index is each fire's row number in the full detail file
input: CANADA_TOTALFIRE_DISPLAY_DATA_PATH
"""
def load_fire_display(display_path):
    return gpd.read_parquet(display_path)

"""
Reads the full detail geometry for the given row numbers, only reading the row groups that hold them. Returns a GeoSeries indexed by ids
input: CANADA_TOTALFIRE_DISPLAY_DATA_PATH
"""
def read_fire_geometry(ids, full_path):
    ids = np.asarray(ids, dtype=np.int64)
    parquet = pq.ParquetFile(full_path)
    geo = json.loads(parquet.schema_arrow.metadata[b'geo'])
    crs = geo['columns'][geo['primary_column']].get('crs', 'OGC:CRS84')                        # GeoParquet leaves crs out when it is OGC:CRS84
    if len(ids) == 0:
        return gpd.GeoSeries([], index=ids, crs=crs)

    group_starts = np.cumsum([0] + [parquet.metadata.row_group(i).num_rows for i in range(parquet.num_row_groups)])
    id_groups = np.searchsorted(group_starts, ids, side='right') - 1
    groups = np.unique(id_groups)
    table = parquet.read_row_groups(groups.tolist(), columns=[geo['primary_column']])
    # position of each id inside the table made of only the groups that were read
    group_offsets = np.cumsum([0] + [group_starts[g + 1] - group_starts[g] for g in groups[:-1]])
    positions = group_offsets[np.searchsorted(groups, id_groups)] + ids - group_starts[id_groups]
    wkb = table.column(0).combine_chunks()
    if isinstance(wkb, pa.ExtensionArray):
        wkb = wkb.storage
    return gpd.GeoSeries(shapely.from_wkb(wkb.take(pa.array(positions)).to_numpy(zero_copy_only=False)), index=ids, crs=crs)

"""
Swaps the simplified geometry of filtered fires for their full detail geometry (for exports and fine display tolerances)
fullpath =CANADA_TOTALFIRE_DATA_PATH
"""
def with_full_geometry(gdf, full_path):
    gdf = gdf.copy()
    gdf["geometry"] = read_fire_geometry(gdf.index, full_path).to_crs(gdf.crs).values
    return gdf