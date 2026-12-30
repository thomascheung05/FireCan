MAX_SIZE_MB = 200
LOCAL_PORT = 5050

import json
import logging
import os
import threading
import webbrowser

import geopandas as gpd
import pandas as pd
from flask import Flask, jsonify, request
from shapely.geometry import mapping
from werkzeug.exceptions import BadRequest, RequestEntityTooLarge

from data_utils import download_csv, download_gpkg, download_json
from filtering import apply_all_filters, filter_number
from gis_utils import POLYGON_MAX_BYTES, convert_m_4326deg, parse_polygon_geojson
from data_utils import with_full_geometry
from paths import FIRE_DISPLAY_TOLERANCE_M, work_dir
from data_serve import FIRE_DATASETS, get_fire_dataset, start_fire_data_loading, unload_fire_data

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)

log = logging.getLogger(__name__)

# Set in the Docker image: every dataset is loaded at startup and shared by all visitors (see gunicorn.conf.py)
SHARED_SERVER = os.environ.get('FIRECAN_LOAD_BEFORE_SERVING') == '1'


app = Flask(__name__, static_folder=str(work_dir / 'static'))                                                     # This starts FLASK which allows me to talk back and forth with my web page and my java script
# Allow the boundary plus a small amount of JSON filter metadata.
app.config["MAX_CONTENT_LENGTH"] = POLYGON_MAX_BYTES + 64 * 1024

@app.errorhandler(RequestEntityTooLarge)
def request_too_large(error):
    return jsonify(error="Boundary upload must be 10 MB or smaller."), 413

@app.route('/validate_polygon', methods=['POST'])
def validate_polygon():
    """Validate a boundary for preview without running a fire query."""
    try:
        if not request.is_json:
            raise ValueError("Send the boundary as a JSON object.")
        params = request.get_json()
        if not isinstance(params, dict):
            raise ValueError("Send the boundary as a JSON object.")
        boundary = parse_polygon_geojson(params.get("polygon_geojson"))
        return jsonify(geometry=mapping(boundary))
    except (ValueError, TypeError, BadRequest) as exc:
        return jsonify(error=str(exc) if not isinstance(exc, BadRequest) else "Could not read the JSON request."), 400


def get_region_selections(params):
    """Return {dataset name: list of region codes} for the datasets a request wants."""
    regions = params.get("regions")
    if regions is None:                                     # no regions: one dataset with a list of provinces
        provinces = params.get("provinces", ["ALL"])
        name = params.get("dataset") or next(name for name, dataset in FIRE_DATASETS.items() if dataset.default)
        return {name: json.loads(provinces) if isinstance(provinces, str) else provinces}
    if isinstance(regions, str):                            # GET requests send it as text
        regions = json.loads(regions)
    if not isinstance(regions, dict) or not regions:
        raise ValueError("Select at least one province or state.")
    return regions


@app.route('/filter_display_fires', methods=['GET', 'POST'])
def filter_display_fires():
    """Filter the fires, then send them back as GeoJSON for the map or as a file to download."""
    try:
        if request.method == "POST":
            if not request.is_json:
                raise ValueError("Send filters as a JSON object.")
            params = request.get_json()
            if not isinstance(params, dict):
                raise ValueError("Send filters as a JSON object.")
        else:
            params = request.args

        # Hold on to the fires now, so unloading a dataset can't pull them away halfway through
        selections = []
        for name, regions in get_region_selections(params).items():
            dataset = get_fire_dataset(name)
            selections.append((name, dataset, dataset.fires, regions))
        download = params.get("download", "0") in ("1", 1, True)
        download_format = params.get("downloadFormat", "csv")
        if download and download_format not in ("json", "csv", "gpkg"):
            raise ValueError("Choose CSV, GeoJSON, or GPKG for download.")
        tolerance = filter_number(params.get("polygon_tol"), "Polygon tolerance")
        if tolerance is None:
            tolerance = FIRE_DISPLAY_TOLERANCE_M
        for _, dataset, fires, _ in selections:
            if dataset.state == "error":
                return jsonify(error=f"Could not download or process the {dataset.label} fire data. Check the server log, then load it again."), 503
            if dataset.state != "ready" or fires is None:
                return jsonify(error=f"The {dataset.label} fire data isn't loaded yet. Try again once it's ready."), 503

        # Watersheds can cross the border, so every dataset is tested against whichever watersheds are loaded
        watersheds = next((d.watersheds for d in FIRE_DATASETS.values() if d.watersheds is not None), None)
        if params.get("watershed_name") and watersheds is None:
            raise ValueError("Load the Canada dataset to filter by watershed.")
        results = [
            apply_all_filters(
                fires, watersheds, regions,
                **{key: params.get(key) for key in (
                    "min_year", "max_year", "min_size", "max_size",
                    "distance_coords", "distance_radius", "watershed_name",
                )},
                polygon_geojson=params.get("polygon_geojson"),
                geometry_source=dataset.full_path,
            )
            for _, dataset, fires, regions in selections
        ]
    except (ValueError, TypeError, BadRequest) as exc:
        return jsonify(error=str(exc) if not isinstance(exc, BadRequest) else "Could not read the JSON request."), 400

    # The in memory geometry is simplified to FIRE_DISPLAY_TOLERANCE_M. Exports keep the original boundaries (a CSV has none),
    # and a finer display tolerance has to start from full detail
    full_geometry = download_format != "csv" if download else tolerance < FIRE_DISPLAY_TOLERANCE_M
    parts = []
    for (name, dataset, _, _), result in zip(selections, results):
        fires = result["filtered_gdf"]
        if full_geometry:
            fires = with_full_geometry(fires, dataset.full_path)
        if not download:
            fires = fires.assign(dataset=name)              # lets the page remove a dataset's fires when it's unloaded
        parts.append(fires)
    if len(parts) > 1:
        parts = [part for part in parts if len(part)] or parts[:1]
    filtered_data = pd.concat([part.to_crs("EPSG:4326") for part in parts], ignore_index=True) if len(parts) > 1 else parts[0]

    if download:
        if download_format == "csv":
            return download_csv(filtered_data)
        if download_format == "json":
            return download_json(filtered_data, MAX_SIZE_MB)
        return download_gpkg(filtered_data, MAX_SIZE_MB)

    # Display simplification must never change the shared dataset or exports.
    display_data = filtered_data.to_crs("EPSG:4326").copy()
    if tolerance != FIRE_DISPLAY_TOLERANCE_M:
        display_data["geometry"] = display_data.geometry.simplify(
            tolerance=convert_m_4326deg(tolerance, 45), preserve_topology=True,
        )
    search_area = results[0]                                # the search shapes are the same for every dataset
    watershed_polygon = search_area["watershed_polygon"]
    combined_geojson = {
        "fires": json.loads(display_data.to_json()),
        "user_point": json.loads(search_area["user_point"].to_json()) if search_area["user_point"] is not None else None,
        "user_buffer": json.loads(search_area["buffer_geom"].to_json()) if search_area["buffer_geom"] is not None else None,
        "watershed_polygon": json.loads(gpd.GeoSeries(
            [watershed_polygon], crs=watersheds.crs,
        ).to_crs("EPSG:4326").to_json()) if watershed_polygon is not None else None,
    }
    size = len(json.dumps(combined_geojson).encode("utf-8"))
    if size > MAX_SIZE_MB * 1024 * 1024:
        return jsonify(error=f"Data too large to load ({size / 1024 / 1024:.2f} MB). Narrow your filters or increase display tolerance."), 413
    return jsonify(combined_geojson)


@app.route('/data_status')
def data_status():
    """List every dataset with its state and region checkboxes, for the sidebar."""
    return jsonify(datasets=[
        dict(name=name, label=d.label, state=d.state, download=d.download, default=d.default,
             regions_label=d.regions_label, all_label=d.all_label, regions=d.regions)
        for name, d in FIRE_DATASETS.items()
    ])


@app.route('/load_dataset', methods=['POST'])
def load_dataset():
    """Start loading a dataset in the background, the page follows its progress with /data_status."""
    return change_dataset(start_fire_data_loading)


@app.route('/unload_dataset', methods=['POST'])
def unload_dataset():
    """Drop a dataset from memory, its files stay on disk."""
    if SHARED_SERVER:                                       # other visitors are using it, the page still clears its own map
        return change_dataset(lambda name: None)
    return change_dataset(unload_fire_data)


def change_dataset(action):
    """Run action on the dataset named in the request and return the dataset's new state."""
    try:
        params = request.get_json()
        if not isinstance(params, dict) or not isinstance(params.get("dataset"), str):
            raise ValueError("Send the name of the dataset.")
        action(params["dataset"])
        return jsonify(state=get_fire_dataset(params["dataset"]).state)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400

@app.route('/')
def serve_html():
    return app.send_static_file('firecan_web.html')


def open_browser():
    webbrowser.open_new(f"http://127.0.0.1:{LOCAL_PORT}")


if __name__ == '__main__':
    # Load in the default dataset (Canada data)
    for name, dataset in FIRE_DATASETS.items():
        if dataset.default:
            start_fire_data_loading(name)


    threading.Timer(1, open_browser).start()  # small delay so server is up first
    app.run(host="127.0.0.1", port=LOCAL_PORT)
