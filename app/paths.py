from pathlib import Path

work_dir = Path(__file__).resolve().parent.parent

"""
Local data folder paths
"""
DATA_FOLDER_PATH = work_dir / 'data'

"""
Canada local data folder paths
"""
CANADA_FIRE_PROCESSED_DATA_PATH = DATA_FOLDER_PATH / "can_processed_fire_data.parquet"  # processed data output
CANADA_FIRE_RAW_DATA_FOLDER_PATH = DATA_FOLDER_PATH / "canfire"
CANADA_FIRE_LOCK_PATH = DATA_FOLDER_PATH / '.canada_fire_data.lock'                               # stops two processes downloading the Canada data at once
QC_FIRE_PROCESSED_DATA_PATH = DATA_FOLDER_PATH / 'qc_processed_fire_data.parquet'
QC_FIRE_BEFORE76_RAW_DATA_FOLDER_PATH = DATA_FOLDER_PATH / 'qcfires_before76' 
QC_FIRE_AFTER76_RAW_DATA_FOLDER_PATH = DATA_FOLDER_PATH / 'qcfires_after76' 
QC_FIRE_BEFORE76_RAW_DATA_PATH = QC_FIRE_BEFORE76_RAW_DATA_FOLDER_PATH / 'FEUX_ANCIENS_PROV.gpkg'
QC_FIRE_AFTER76_RAW_DATA_PATH = QC_FIRE_AFTER76_RAW_DATA_FOLDER_PATH / 'FEUX_PROV.gpkg'
CANADA_WATERSHED_PROCESSED_DATA_PATH = DATA_FOLDER_PATH / 'watershed_data.parquet'
CANADA_WATERSHED_PROCESSED_DATA_JSON_PATH = work_dir/ 'static' / 'watershed_data.geojson'
CANADA_TOTALFIRE_DISPLAY_DATA_PATH = DATA_FOLDER_PATH / 'canada_fire_display50m.parquet'
CANADA_TOTALFIRE_DATA_PATH = DATA_FOLDER_PATH / 'canada_fire_data.parquet'

"""
Canada Data URLS
"""
CANADA_WATERSHED_DATA_GIT_URL = 'https://github.com/thomascheung05/FIRECAN-beta/releases/download/DataV1/watershed_data.parquet'
CANADA_TOTALFIRE_DATA_GIT_URL = 'https://github.com/thomascheung05/FIRECAN-beta/releases/download/DataV1/TotalFire_data.parquet'
CANADA_TOTALFIRE_DISPLAY_GIT_URL = 'https://github.com/thomascheung05/FIRECAN-beta/releases/download/DataV1/TotalFire_display50m.parquet'

"""
US local data folder paths
"""
US_FIRE_RAW_DATA_FOLDER_PATH = DATA_FOLDER_PATH / 'usfire'
US_FIRE_RAW_DATA_PATH = US_FIRE_RAW_DATA_FOLDER_PATH / 'us_fire_perimeters.gpkg'
US_FIRE_PROCESSED_DATA_PATH = DATA_FOLDER_PATH / "us_processed_fire_data.parquet"
US_FIRE_LOCK_PATH = DATA_FOLDER_PATH / '.us_fire_data.lock'                                       # stops two processes downloading the US data at once
US_TOTALFIRE_DATA_PATH = DATA_FOLDER_PATH / 'us_fire_data.parquet'
US_TOTALFIRE_DISPLAY_DATA_PATH = DATA_FOLDER_PATH / 'us_fire_display50m.parquet'

"""
US Data URLS
"""
US_FIRE_DATA_URL = 'https://data-nifc.opendata.arcgis.com/api/download/v1/items/5e72b1699bf74eefb3f3aff6f4ba5511/geoPackage?layers=0'
US_TOTALFIRE_DATA_GIT_URL = 'https://github.com/thomascheung05/FIRECAN-beta/releases/download/DataV1/us_fire_data.parquet'
US_TOTALFIRE_DISPLAY_GIT_URL = 'https://github.com/thomascheung05/FIRECAN-beta/releases/download/DataV1/us_fire_display50m.parquet'

"""
Data loading settings
"""
FIRE_DISPLAY_TOLERANCE_M = 50                                                                  # the in memory copy is simplified to this, matches the map's default display tolerance
FIRE_ROW_GROUP_SIZE = 1000                                                                      # small row groups so reading a few fires' full geometry only reads a little of the file
BBOX_COLUMNS = ['bbox_minx', 'bbox_miny', 'bbox_maxx', 'bbox_maxy']                             # exact bounds of the full detail geometry, kept in the display copy
COORD_DECIMALS = 5
