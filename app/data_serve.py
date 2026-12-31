import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import geopandas as gpd

from data_fire_canada import get_canada_fire_data
from data_watershed_canada import get_canada_watershed_data
from data_utils import download_percent, fire_files_ready, load_fire_display
from paths import (
    CANADA_TOTALFIRE_DATA_PATH,
    CANADA_TOTALFIRE_DISPLAY_DATA_PATH,
    US_TOTALFIRE_DATA_PATH,
    US_TOTALFIRE_DISPLAY_DATA_PATH,
    EU_TOTALFIRE_DATA_PATH,
    EU_TOTALFIRE_DISPLAY_DATA_PATH,
)
from data_fire_us import get_us_fire_data
from data_fire_eu import get_eu_fire_data

log = logging.getLogger(__name__)

"""
Everything needed to load and serve one fire dataset. Only the simplified copy of the fires is kept in memory,
full detail geometry is read from full_path for just the fires that need it
"""
@dataclass
class FireDataset:
    label: str                                      # name shown in the sidebar
    full_path: Path                                 # full detail file, pass this as geometry_source when filtering
    display_path: Path                              # simplified file that gets loaded into memory
    map_view: tuple[float, float, float]            # latitude, longitude, zoom the map moves to when its region tab is clicked
    get_data: Callable[[], object]                  # makes sure both files are on disk
    get_watersheds: Callable[[], gpd.GeoDataFrame] | None = None      # returns the watersheds
    regions: list[str] = field(default_factory=list)                  # codes to show as checkboxes, they match the "province" column
    default: bool = False                           # True: load when the app starts, and use when a request doesn't name a dataset
    fires: gpd.GeoDataFrame | None = None           # filled in once the data is loaded
    watersheds: gpd.GeoDataFrame | None = None      # filled in once the data is loaded
    state: str = "not_loaded"                       # not_loaded -> checking -> ready, or checking -> downloading -> ready / error

    """The file being downloaded (1 = full detail, 2 = simplified) and its percent, None when neither is downloading"""
    @property
    def download(self):
        for number, path in enumerate((self.full_path, self.display_path), start=1):
            percent = download_percent.get(path)
            if percent is not None:
                return dict(file=number, files=2, percent=percent)
        return None


# To add a dataset: write its get data function, add its paths to paths.py, then add it here
FIRE_DATASETS = {
    "canada": FireDataset(
        label="Canada",
        regions=["BC", "AB", "SK", "MB", "ON", "QC", "NB", "NS", "PE", "NL", "YT", "NT", "NU", "PC"],      # PC = Parks Canada, fires in national parks
        default=True,
        full_path=CANADA_TOTALFIRE_DATA_PATH,
        display_path=CANADA_TOTALFIRE_DISPLAY_DATA_PATH,
        map_view=(61, -96, 3.5),
        get_data=get_canada_fire_data,
        get_watersheds=get_canada_watershed_data,
    ),
    "us": FireDataset(
        label="US",
        regions=[
            "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA",
            "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR",
            "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY", "GU", "PR", "VI",
        ],
        default=False,
        full_path=US_TOTALFIRE_DATA_PATH,
        display_path=US_TOTALFIRE_DISPLAY_DATA_PATH,
        map_view=(39, -96, 4.25),
        get_data=get_us_fire_data,
    ),
    "eu": FireDataset(
        label="EU",
        regions=[                                   # EFFIS country codes, it also covers countries around the EU (EL = Greece, UK = United Kingdom, KS = Kosovo)
            "AL", "AT", "BA", "BE", "BG", "CH", "CY", "CZ", "DE", "DK", "DZ", "EE", "EG", "EL", "ES", "FI", "FR",
            "GE", "HR", "HU", "IE", "IL", "IT", "JO", "KS", "LB", "LT", "LV", "LY", "MA", "MD", "ME", "MK", "MT",
            "NL", "NO", "PL", "PS", "PT", "RO", "RS", "RU", "SE", "SI", "SK", "SY", "TN", "TR", "UA", "UK",
        ],
        default=False,
        full_path=EU_TOTALFIRE_DATA_PATH,
        display_path=EU_TOTALFIRE_DISPLAY_DATA_PATH,
        map_view=(49, 14, 4),
        get_data=get_eu_fire_data,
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
Does nothing if the dataset is already loading or loaded, and tries again if it failed last time
Call once per dataset in each serving process (threads don't survive a Gunicorn fork, so each worker starts its own)
"""
_start_lock = threading.Lock()
def start_fire_data_loading(name):
    dataset = get_fire_dataset(name)                # a wrong name fails here instead of inside the thread
    with _start_lock:                               # two clicks at once must not start two loads
        if dataset.state not in ("not_loaded", "error"):
            return None
        dataset.state = "checking"
    thread = threading.Thread(target=prepare_fire_data, args=(name,), daemon=True)
    thread.start()
    return thread


"""
Drops a loaded dataset from memory. Its files stay on disk, so loading it again is quick
Does nothing if the dataset isn't loaded
"""
def unload_fire_data(name):
    dataset = get_fire_dataset(name)
    with _start_lock:
        if dataset.state == "ready":
            dataset.state = "not_loaded"
            dataset.fires = None
            dataset.watersheds = None
