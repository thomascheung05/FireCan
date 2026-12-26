import logging
import threading

from firedatasets import FIRE_DATASETS
from master_data import fire_files_ready, load_fire_display

log = logging.getLogger(__name__)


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
def prepare_fire_data(name, download_from_git=True):
    dataset = get_fire_dataset(name)
    try:
        if not fire_files_ready(dataset.full_path, dataset.display_path):
            dataset.state = "downloading"
            dataset.full_path.parent.mkdir(parents=True, exist_ok=True)
            dataset.get_data(download_from_git)
        log.info("Loading the simplified %s fire data", name)
        dataset.fires = load_fire_display(dataset.display_path)
        if dataset.get_watersheds:
            dataset.watersheds = dataset.get_watersheds(download_from_git)
        dataset.state = "ready"
        log.info("%s fire data ready (%s fires)", name, len(dataset.fires))
    except Exception:
        log.exception("Could not get the %s fire data", name)
        dataset.state = "error"


"""
Loads a dataset in the background so the page can open and show progress meanwhile
Call once per dataset in each serving process (threads don't survive a Gunicorn fork, so each worker starts its own)
"""
def start_fire_data_loading(name, download_from_git=True):
    get_fire_dataset(name)                          # a wrong name fails here instead of inside the thread
    thread = threading.Thread(target=prepare_fire_data, args=(name, download_from_git), daemon=True)
    thread.start()
    return thread
