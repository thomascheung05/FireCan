# Downloads every FIRECAN dataset at Docker build time so it ships inside the image.
# Fails the build if the data can't be fetched, rather than producing an image that can't serve fires.
from pathlib import Path
import logging
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'app'))

from data_serve import FIRE_DATASETS
from data_utils import create_data_folder, fire_files_ready

logging.basicConfig(level=logging.INFO)
create_data_folder()
for name, dataset in FIRE_DATASETS.items():
    dataset.get_data()
    if not fire_files_ready(dataset.full_path, dataset.display_path):
        sys.exit(f'{name} fire data is missing or incomplete after download')
    if dataset.get_watersheds:
        dataset.get_watersheds()
print('Fire and watershed data ready')
