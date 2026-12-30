# Gunicorn settings for FIRECAN. Run from the repo root with:  gunicorn main:app
# Any setting here can be overridden on the command line, e.g.  gunicorn -b 0.0.0.0:8000 -w 2 main:app
from pathlib import Path
import os

pythonpath = str(Path(__file__).resolve().parent / 'app')     # main.py imports its neighbours as top level modules
# Defaults to the same local address as the dev server; the Docker image sets HOST=0.0.0.0 and Cloud Run sets PORT
bind = f"{os.environ.get('HOST', '127.0.0.1')}:{os.environ.get('PORT', '5050')}"

# Each worker keeps its own copy of the fire data in memory, so scale with threads first and add workers only if there's RAM for it.
# Loading a dataset from the sidebar also only reaches the worker that got the request, so more than one worker needs FIRECAN_LOAD_BEFORE_SERVING=1
workers = 1
worker_class = 'gthread'
threads = 8
timeout = 120                   # large exports read full detail geometry from disk and can take a while

# Import the app once in the master before forking
preload_app = True


# FIRECAN_LOAD_BEFORE_SERVING=1 (set in the Docker image) loads every dataset in the master before Gunicorn starts listening.
# On Cloud Run that matters: the instance gets full CPU until it opens its port, but almost none between requests after that,
# so loading in the background once traffic is accepted can take minutes. Workers inherit the loaded data through the fork.
# It also means every instance has the same datasets, whichever one a visitor's request lands on (main.py ignores unloading in this mode).
LOAD_BEFORE_SERVING = os.environ.get('FIRECAN_LOAD_BEFORE_SERVING') == '1'


def on_starting(server):
    # Runs in the master after the app is preloaded and before any socket is opened
    if LOAD_BEFORE_SERVING:
        from data_serve import FIRE_DATASETS, prepare_fire_data
        for name in FIRE_DATASETS:
            prepare_fire_data(name)


def post_fork(server, worker):
    # Threads don't survive the fork, so each worker starts its own loaders (downloads are shared through a file lock).
    # start_fire_data_loading does nothing for a dataset the master already loaded, and retries one that failed
    from data_serve import FIRE_DATASETS, start_fire_data_loading
    for name, dataset in FIRE_DATASETS.items():
        if dataset.default or LOAD_BEFORE_SERVING:
            start_fire_data_loading(name)
