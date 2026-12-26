from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import geopandas as gpd

from canada_fire_data import get_canada_fire_data
from canada_watershed_data import get_canada_watershed_data
from paths import CANADA_TOTALFIRE_DATA_PATH, CANADA_TOTALFIRE_DISPLAY_DATA_PATH

"""
Everything needed to load and serve one fire dataset. Only the simplified copy of the fires is kept in memory,
full detail geometry is read from full_path for just the fires that need it
"""
@dataclass
class FireDataset:
    full_path: Path                                 # full detail file, pass this as geometry_source when filtering
    display_path: Path                              # simplified file that gets loaded into memory
    get_data: Callable[[bool], object]              # makes sure both files are on disk, takes download_from_git
    get_watersheds: Callable[[bool], gpd.GeoDataFrame] | None = None      # returns the watersheds, takes download_from_git
    default: bool = False                           # True: load when the app starts, and use when a request doesn't name a dataset
    fires: gpd.GeoDataFrame | None = None           # filled in once the data is loaded
    watersheds: gpd.GeoDataFrame | None = None      # filled in once the data is loaded
    state: str = "checking"                         # checking -> ready, or checking -> downloading -> ready / error


# To add a dataset: write its get data function, add its paths to paths.py, then add it here
FIRE_DATASETS = {
    "canada": FireDataset(
        default=True,
        full_path=CANADA_TOTALFIRE_DATA_PATH,
        display_path=CANADA_TOTALFIRE_DISPLAY_DATA_PATH,
        get_data=get_canada_fire_data,
        get_watersheds=get_canada_watershed_data,
    ),
}
