import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import geopandas as gpd

from data_fire_canada import get_canada_fire_data
from data_watershed_canada import get_canada_watershed_data
from data_utils import fire_files_ready, load_fire_display
from paths import (
    CANADA_TOTALFIRE_DATA_PATH,
    CANADA_TOTALFIRE_DISPLAY_DATA_PATH,
    US_TOTALFIRE_DATA_PATH,
    US_TOTALFIRE_DISPLAY_DATA_PATH,
)
from data_fire_us import get_us_fire_data

log = logging.getLogger(__name__)

"""
Everything needed to load and serve one fire dataset. Only the simplified copy of the fires is kept in memory,
full detail geometry is read from full_path for just the fires that need it
"""
@dataclass
class FireDataset:
    full_path: Path                                 # full detail file, pass this as geometry_source when filtering
    display_path: Path                              # simplified file that gets loaded into memory
    get_data: Callable[[], object]                  # makes sure both files are on disk
    get_watersheds: Callable[[], gpd.GeoDataFrame] | None = None      # returns the watersheds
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
    "us": FireDataset(
        default=False,
        full_path=US_TOTALFIRE_DATA_PATH,
        display_path=US_TOTALFIRE_DISPLAY_DATA_PATH,
        get_data=get_us_fire_data,
    ),
}


"""
Returns the dataset with this name, or the default dataset if no name is given
"""
def get_fire_dataset(name=None):
    if name is None:
        return next(dataset for dataset in FIRE_DATASETS.values() if dataset.default)
    if name not in FIRE_DATASETS:
        raise ValueError(f'Unknown dataset "{name}". Choose from: {", ".join(FIRE_DATASETS)}.')
    return FIRE_DATASETS[name]


"""
Downloads/processes a dataset if its files aren't on disk, then loads it into memory. Check the dataset's state to see how it went
"""
def prepare_fire_data(name):
    dataset = get_fire_dataset(name)
    try:
        if not fire_files_ready(dataset.full_path, dataset.display_path):
            dataset.state = "downloading"
            dataset.full_path.parent.mkdir(parents=True, exist_ok=True)
            dataset.get_data()
        log.info("Loading the simplified %s fire data", name)
        dataset.fires = load_fire_display(dataset.display_path)
        if dataset.get_watersheds:
            dataset.watersheds = dataset.get_watersheds()
        dataset.state = "ready"
        log.info("%s fire data ready (%s fires)", name, len(dataset.fires))
    except Exception:
        log.exception("Could not get the %s fire data", name)
        dataset.state = "error"


"""
Loads a dataset in the background so the page can open and show progress meanwhile
Call once per dataset in each serving process (threads don't survive a Gunicorn fork, so each worker starts its own)
"""
def start_fire_data_loading(name):
    get_fire_dataset(name)                          # a wrong name fails here instead of inside the thread
    thread = threading.Thread(target=prepare_fire_data, args=(name,), daemon=True)
    thread.start()
    return thread
