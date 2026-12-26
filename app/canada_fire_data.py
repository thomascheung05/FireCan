import logging
import shutil
import threading

import geopandas as gpd
import pandas as pd
import requests

try:
    import fcntl                                                                                # lets several Gunicorn workers share one download
except ImportError:                                                                             # Windows, which only runs the dev server
    fcntl = None

from data_utils import download_and_unzip, download_file, merge_fires
from gis_utils import reduce_coord_precision, repojectdata
from master_data import build_fire_files, fire_files_ready
from paths import (
    CANADA_FIRE_LOCK_PATH,
    CANADA_FIRE_PROCESSED_DATA_PATH,
    CANADA_FIRE_RAW_DATA_FOLDER_PATH,
    CANADA_TOTALFIRE_DATA_GIT_URL,
    CANADA_TOTALFIRE_DATA_PATH,
    CANADA_TOTALFIRE_DISPLAY_DATA_PATH,
    CANADA_TOTALFIRE_DISPLAY_GIT_URL,
    QC_FIRE_AFTER76_RAW_DATA_FOLDER_PATH,
    QC_FIRE_AFTER76_RAW_DATA_PATH,
    QC_FIRE_BEFORE76_RAW_DATA_FOLDER_PATH,
    QC_FIRE_BEFORE76_RAW_DATA_PATH,
    QC_FIRE_PROCESSED_DATA_PATH,
)

log = logging.getLogger(__name__)

"""
Read in, drop/rename columns, remove QC fires, reproject, save, delete raw data 
"""
def process_canada_fire_data():
    
    shapefiles = sorted(CANADA_FIRE_RAW_DATA_FOLDER_PATH.glob('NFDB_poly_*.shp'))         # the NFDB zip is split by period (e.g. 1972to2020 and 2021to2024), read every part
    if not shapefiles:
        raise FileNotFoundError(f'No NFDB_poly_*.shp files found in {CANADA_FIRE_RAW_DATA_FOLDER_PATH}')
    parts = []
    for shp in shapefiles:
        log.info("Reading %s", shp.name)
        part = gpd.read_file(shp)
        part = part[['YEAR', 'SIZE_HA', 'SRC_AGENCY', 'MAP_SOURCE', 'geometry']]
        parts.append(repojectdata(part, 4326))
    gdf = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), geometry='geometry', crs=parts[0].crs)

    gdf = gdf.rename(columns={'YEAR': 'fire_year'})
    gdf = gdf.rename(columns={'SIZE_HA': 'fire_size'})
    gdf = gdf.rename(columns={'SRC_AGENCY': 'province'}) 
    gdf["data_source"] = "CWFIS" 
    gdf = gdf.rename(columns={'MAP_SOURCE': 'data_aquisition'}) 

    gdf = gdf[gdf['province'] != 'QC']              # gets ride of all QC fires, but not the ones that are in natinal parks as these ones have province = the national park they are in
        
    gdf = repojectdata(gdf, 4326) 
    gdf = reduce_coord_precision(gdf)
   
    gdf.to_parquet(CANADA_FIRE_PROCESSED_DATA_PATH)
    shutil.rmtree(CANADA_FIRE_RAW_DATA_FOLDER_PATH)   

    return gdf


"""
Merges the two datasets, reprojects it, then saves it as a parquet so we only have to do this once 
"""
def process_qc_fire_data():   
    before_data = gpd.read_file(QC_FIRE_BEFORE76_RAW_DATA_PATH, layer= 'feux_anciens_prov')
    after_data = gpd.read_file(QC_FIRE_AFTER76_RAW_DATA_PATH, layer= 'feux_prov')

    after_data = after_data.drop(columns=['geoc_fmj','exercice', 'origine', 'met_at_str', 'shape_length', 'shape_area'])       
    before_data = before_data.drop(columns=['geoc_fan','exercice', 'origine', 'met_at_str', 'shape_length', 'shape_area'])       

    after_data = after_data.drop(columns=['perturb', 'an_perturb', 'part_str'])
    merged_data = gpd.GeoDataFrame(pd.concat([before_data, after_data], ignore_index=True),geometry='geometry')
    merged_data['an_origine'] = pd.to_numeric(merged_data['an_origine'], errors='coerce')
    merged_data['superficie'] = pd.to_numeric(merged_data['superficie'], errors='coerce')
    merged_data = merged_data.rename(columns={'an_origine': 'fire_year'})
    merged_data = merged_data.rename(columns={'superficie': 'fire_size'})
    merged_data["province"] = "QC"
    merged_data["data_source"] = "DQ"
    merged_data["data_aquisition"] = pd.NA

    merged_data = repojectdata(merged_data, 4326)
    merged_data = reduce_coord_precision(merged_data)
    
    merged_data.to_parquet(QC_FIRE_PROCESSED_DATA_PATH)
    shutil.rmtree(QC_FIRE_BEFORE76_RAW_DATA_FOLDER_PATH) 
    shutil.rmtree(QC_FIRE_AFTER76_RAW_DATA_FOLDER_PATH) 

    return merged_data




"""
Makes sure both fire files are on disk. Rebuilds them from an existing full file (older layout or interrupted build),
otherwise tries the prebuilt data on Git if download_from_git is True and falls back to downloading and processing from the source
"""
_fire_data_lock = threading.Lock()
def get_canada_fire_data(download_from_git):
    with _fire_data_lock, open(CANADA_FIRE_LOCK_PATH, 'w') as lock_file:   # a second caller (thread or Gunicorn worker) waits here instead of starting a second download
        if fcntl:
            fcntl.flock(lock_file, fcntl.LOCK_EX)
        if fire_files_ready(CANADA_TOTALFIRE_DATA_PATH, CANADA_TOTALFIRE_DISPLAY_DATA_PATH):
            return

        if CANADA_TOTALFIRE_DATA_PATH.exists():
            try:
                log.info("Rebuilding the fire data files from the existing dataset (this may take up to 15 minutes)")
                build_fire_files(gpd.read_parquet(CANADA_TOTALFIRE_DATA_PATH), CANADA_TOTALFIRE_DATA_PATH, CANADA_TOTALFIRE_DISPLAY_DATA_PATH)
                return
            except Exception as exc:
                log.warning("Could not rebuild from the existing dataset (%s), downloading again", exc)
                CANADA_TOTALFIRE_DATA_PATH.unlink(missing_ok=True)

        if download_from_git:
            # Git has both files already built, so nothing needs to be sorted or simplified
            log.info("Attempting to download fire data from Git")
            full_ok = False
            try:                                                                                # download_file raises if a download fails
                download_file(CANADA_TOTALFIRE_DATA_GIT_URL, CANADA_TOTALFIRE_DATA_PATH)
                full_ok = True
                download_file(CANADA_TOTALFIRE_DISPLAY_GIT_URL, CANADA_TOTALFIRE_DISPLAY_DATA_PATH)
                if fire_files_ready(CANADA_TOTALFIRE_DATA_PATH, CANADA_TOTALFIRE_DISPLAY_DATA_PATH):
                    log.info("Fire data downloaded from Git")
                    return
            except requests.RequestException as exc:
                log.warning("Download from Git failed: %s", exc)
            CANADA_TOTALFIRE_DISPLAY_DATA_PATH.unlink(missing_ok=True)
            if full_ok:
                try:                                                                            # only the full file came through usable, build the display copy from it
                    log.warning("Could not get both fire files from Git, building them from the downloaded dataset")
                    build_fire_files(gpd.read_parquet(CANADA_TOTALFIRE_DATA_PATH), CANADA_TOTALFIRE_DATA_PATH, CANADA_TOTALFIRE_DISPLAY_DATA_PATH)
                    return
                except Exception:
                    CANADA_TOTALFIRE_DATA_PATH.unlink(missing_ok=True)
            log.warning("Could not get fire data from Git, falling back to the source")

        if not CANADA_FIRE_PROCESSED_DATA_PATH.exists():
            log.info("The raw Canada data does not exist, downloading now")
            download_and_unzip('https://cwfis.cfs.nrcan.gc.ca/downloads/nfdb/fire_poly/current_version/NFDB_poly.zip', CANADA_FIRE_RAW_DATA_FOLDER_PATH / 'NFDB_poly.zip')    
            log.info("Pre-processing the Canada data")
            gdf_can_fires = process_canada_fire_data()
            log.info("Canada pre-processing complete")
        else:
            gdf_can_fires = gpd.read_parquet(CANADA_FIRE_PROCESSED_DATA_PATH)

        if not QC_FIRE_PROCESSED_DATA_PATH.exists():
            log.info("The raw Quebec data does not exist, downloading now (this may take up to 20 minutes)")
            if not QC_FIRE_AFTER76_RAW_DATA_PATH.exists():
                download_and_unzip('https://diffusion.mffp.gouv.qc.ca/Diffusion/DonneeGratuite/Foret/PERTURBATIONS_NATURELLES/Feux_foret/02-Donnees/PROV/FEUX_PROV_GPKG.zip', QC_FIRE_AFTER76_RAW_DATA_FOLDER_PATH / 'FEUX_PROV_GPKG.zip')
            if not QC_FIRE_BEFORE76_RAW_DATA_PATH.exists():
                download_and_unzip('https://diffusion.mffp.gouv.qc.ca/Diffusion/DonneeGratuite/Foret/PERTURBATIONS_NATURELLES/Feux_foret/02-Donnees/PROV/FEUX_ANCIENS_PROV_GPKG.zip', QC_FIRE_BEFORE76_RAW_DATA_FOLDER_PATH / 'FEUX_PROV_GPKG.zip')
            log.info("Pre-processing the QC data")
            gdf_qc_fires = process_qc_fire_data()
            log.info("QC pre-processing complete")
        else:
            gdf_qc_fires = gpd.read_parquet(QC_FIRE_PROCESSED_DATA_PATH)
        log.info("Merging all fire data and building the fire data files")
        merge_fires([gdf_qc_fires, gdf_can_fires], CANADA_TOTALFIRE_DATA_PATH, CANADA_TOTALFIRE_DISPLAY_DATA_PATH)
        CANADA_FIRE_PROCESSED_DATA_PATH.unlink(missing_ok=True)                             # everything is in the merged files now
        QC_FIRE_PROCESSED_DATA_PATH.unlink(missing_ok=True)


