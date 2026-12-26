import json

import geopandas as gpd
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import shapely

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
