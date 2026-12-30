MAX_SIZE_MB = 200
LOCAL_PORT = 5050

import json
import logging
import threading
import webbrowser

import geopandas as gpd
from flask import Flask, jsonify, request
from shapely.geometry import mapping
from werkzeug.exceptions import BadRequest, RequestEntityTooLarge

from data_utils import download_csv, download_gpkg, download_json
from filtering import apply_all_filters, filter_number
from gis_utils import POLYGON_MAX_BYTES, convert_m_4326deg, parse_polygon_geojson
from data_utils import with_full_geometry
from paths import FIRE_DISPLAY_TOLERANCE_M, work_dir
from data_serve import FIRE_DATASETS, get_fire_dataset, start_fire_data_loading

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)

log = logging.getLogger(__name__)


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
            selected_provinces = params.get("provinces", ["ALL"])
        else:
            params = request.args
            selected_provinces = json.loads(params.get("provinces", '["ALL"]'))

        dataset = get_fire_dataset(params.get("dataset"))       # the default dataset if the page doesn't send one
        download = params.get("download", "0") in ("1", 1, True)
        download_format = params.get("downloadFormat", "csv")
        if download and download_format not in ("json", "csv", "gpkg"):
            raise ValueError("Choose CSV, GeoJSON, or GPKG for download.")
        tolerance = filter_number(params.get("polygon_tol"), "Polygon tolerance")
        if tolerance is None:
            tolerance = FIRE_DISPLAY_TOLERANCE_M
        if dataset.state == "error":
            return jsonify(error="Could not download or process the fire data. Check the server log and restart the app."), 503
        if dataset.state != "ready":
            return jsonify(error="The fire data is still downloading. Try again once it's ready."), 503
        results = apply_all_filters(
            dataset.fires, dataset.watersheds, selected_provinces,
            **{key: params.get(key) for key in (
                "min_year", "max_year", "min_size", "max_size",
                "distance_coords", "distance_radius", "watershed_name",
            )},
            polygon_geojson=params.get("polygon_geojson"),
            geometry_source=dataset.full_path,
        )
    except (ValueError, TypeError, BadRequest) as exc:
        return jsonify(error=str(exc) if not isinstance(exc, BadRequest) else "Could not read the JSON request."), 400

    filtered_data = results["filtered_gdf"]                # geometry is the in memory copy, simplified to FIRE_DISPLAY_TOLERANCE_M
    if download:
        if download_format == "csv":
            return download_csv(filtered_data)              # no geometry in the CSV, no need to read it
        filtered_data = with_full_geometry(filtered_data, dataset.full_path)    # exports keep the original fire boundaries
        if download_format == "json":
            return download_json(filtered_data, MAX_SIZE_MB)
        return download_gpkg(filtered_data, MAX_SIZE_MB)

    # Display simplification must never change the shared dataset or exports.
    if tolerance < FIRE_DISPLAY_TOLERANCE_M:
        filtered_data = with_full_geometry(filtered_data, dataset.full_path)    # finer than the in memory copy, start from full detail
    display_data = filtered_data.to_crs("EPSG:4326").copy()
    if tolerance != FIRE_DISPLAY_TOLERANCE_M:
        display_data["geometry"] = display_data.geometry.simplify(
            tolerance=convert_m_4326deg(tolerance, 45), preserve_topology=True,
        )
    watershed_polygon = results["watershed_polygon"]
    combined_geojson = {
        "fires": json.loads(display_data.to_json()),
        "user_point": json.loads(results["user_point"].to_json()) if results["user_point"] is not None else None,
        "user_buffer": json.loads(results["buffer_geom"].to_json()) if results["buffer_geom"] is not None else None,
        "watershed_polygon": json.loads(gpd.GeoSeries(
            [watershed_polygon], crs=dataset.watersheds.crs,
        ).to_crs("EPSG:4326").to_json()) if watershed_polygon is not None else None,
    }
    size = len(json.dumps(combined_geojson).encode("utf-8"))
    if size > MAX_SIZE_MB * 1024 * 1024:
        return jsonify(error=f"Data too large to load ({size / 1024 / 1024:.2f} MB). Narrow your filters or increase display tolerance."), 413
    return jsonify(combined_geojson)


@app.route('/data_status')
def data_status():
    return jsonify(state=get_fire_dataset().state)

@app.route('/')
def serve_html():
    return app.send_static_file('firecan_web.html')


@app.route('/serve_us_data', methods=['POST'])
def serve_us_data():
    start_fire_data_loading("us") 

def open_browser():
    webbrowser.open_new(f"http://127.0.0.1:{LOCAL_PORT}")


if __name__ == '__main__':
    # Load in the default dataset (Canada data)
    for name, dataset in FIRE_DATASETS.items():
        if dataset.default:
            start_fire_data_loading(name)


    threading.Timer(1, open_browser).start()  # small delay so server is up first
    app.run(host="127.0.0.1", port=LOCAL_PORT)
