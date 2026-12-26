import logging
import math

import geopandas as gpd
import numpy as np
from shapely.geometry import Point

from gis_utils import parse_polygon_geojson
from master_data import read_fire_geometry
from paths import BBOX_COLUMNS

log = logging.getLogger(__name__)

"""
Makes sure user inputed number is valid
"""
def filter_number(value, label, *, integer=False, minimum=0):
    
    if value is None or value == "":
        return None
    try:
        if isinstance(value, bool):
            raise ValueError
        number = float(value)
        if not math.isfinite(number) or number < minimum or (integer and not number.is_integer()):
            raise ValueError
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{label} must be a finite {'whole ' if integer else ''}number of at least {minimum}.") from exc
    return int(number) if integer else number


"""
Keeps rows where column is between lower and upper, either can be None for no limit
"""
def _filter_by_range(fires, column, lower, upper, label):
    if lower is not None and upper is not None and lower > upper:
        raise ValueError(f"Minimum {label} must not exceed maximum {label}.")
    if lower is not None:
        fires = fires[fires[column] >= lower]
    if upper is not None:
        fires = fires[fires[column] <= upper]
    return fires


"""
Keeps fires that match every (area, predicate) pair in areas. area is a one row GeoSeries, predicate is "intersects" or "within"
If the fires' geometry is the simplified display copy, pass the full detail file as geometry_source so the exact geometry is tested
"""
def _filter_by_areas(fires, areas, geometry_source=None):
    if not areas:
        return fires
    shapes = [(area.to_crs(fires.crs).iloc[0], predicate) for area, predicate in areas]

    if geometry_source is not None:
        # fires geometry is simplified: narrow down with the exact bounds, then test the full detail geometry of what's left
        bounds = fires[BBOX_COLUMNS].to_numpy()
        keep = np.ones(len(fires), dtype=bool)
        for shape_, _ in shapes:
            minx, miny, maxx, maxy = shape_.bounds
            keep &= (bounds[:, 0] <= maxx) & (bounds[:, 2] >= minx) & (bounds[:, 1] <= maxy) & (bounds[:, 3] >= miny)
        fires = fires[keep]
        exact = read_fire_geometry(fires.index, geometry_source).to_crs(fires.crs)
    else:
        exact = fires.geometry

    keep = np.ones(len(fires), dtype=bool)
    for shape_, predicate in shapes:
        if predicate == "within":
            keep &= exact.within(shape_).to_numpy()
        else:
            # Query the spatial index to avoid comparing every fire to a complex boundary.
            hits = np.zeros(len(exact), dtype=bool)
            hits[exact.sindex.query(shape_, predicate="intersects")] = True
            keep &= hits
    return fires[keep]


"""
Turns "latitude, longitude" text and a radius in km into (point, circle), or (None, None) if both are empty
"""
def get_distance_area(coords, radius):
    coords = "" if coords is None else coords
    radius = filter_number(radius, "Radius")
    if not isinstance(coords, str):
        raise ValueError("Coordinates must use latitude, longitude.")
    coords = coords.strip()
    if bool(coords) != (radius is not None):
        raise ValueError("Enter both coordinates and a radius, or leave both empty.")
    if not coords:
        return None, None
    try:
        lat, lon = map(float, coords.split(","))
        if not (math.isfinite(lat) and math.isfinite(lon) and -80 <= lat <= 84 and -180 <= lon <= 180):
            raise ValueError
    except (TypeError, ValueError) as exc:
        raise ValueError("Coordinates must use latitude, longitude within the supported UTM area (-80 to 84 latitude).") from exc
    if radius <= 0:
        raise ValueError("Radius must be greater than zero.")
    point = gpd.GeoSeries([Point(lon, lat)], crs="EPSG:4326")
    circle = point.to_crs(point.estimate_utm_crs()).buffer(radius * 1000).to_crs("EPSG:4326")
    return point, circle


"""
Finds a watershed by name and returns its area, or None if no name is given
"""
def get_watershed_area(watershed_data, watershed_name):
    if not watershed_name:
        return None
    if not isinstance(watershed_name, str):
        raise ValueError("Watershed name must be text.")
    selected_ws = watershed_data[watershed_data["watershed_name"] == watershed_name.strip()]
    if selected_ws.empty:
        raise ValueError(f'No watershed found with name "{watershed_name}".')
    return gpd.GeoSeries([selected_ws.geometry.union_all()], crs=watershed_data.crs)


"""
Validates a user drawn/uploaded polygon and returns its area, or None if there isn't one
"""
def get_polygon_area(polygon_geojson):
    if polygon_geojson is None:
        return None
    return gpd.GeoSeries([parse_polygon_geojson(polygon_geojson)], crs="EPSG:4326")



# The filters. Each one takes fires and returns the fires that match, and leaves them unchanged if its inputs are empty.
# For the three location filters, pass geometry_source if fires is the simplified display copy (see _filter_by_areas)

"""
Keeps fires in the given list of province codes, "ALL" keeps every province
"""
def filter_by_province(fires, provincelist):
    if not isinstance(provincelist, list) or any(not isinstance(p, str) for p in provincelist):
        raise ValueError("Provinces must be a list of province codes.")
    if "ALL" in provincelist:
        return fires
    return fires[fires["province"].isin(provincelist)]


def filter_by_year(fires, min_year=None, max_year=None):
    min_year = filter_number(min_year, "Minimum year", integer=True)
    max_year = filter_number(max_year, "Maximum year", integer=True)
    return _filter_by_range(fires, "fire_year", min_year, max_year, "year")


def filter_by_size(fires, min_size=None, max_size=None):
    min_size = filter_number(min_size, "Minimum size")
    max_size = filter_number(max_size, "Maximum size")
    return _filter_by_range(fires, "fire_size", min_size, max_size, "size")


"""
Keeps fires that touch the circle of radius km around coords ("latitude, longitude")
"""
def filter_by_distance(fires, coords, radius, geometry_source=None):
    _, circle = get_distance_area(coords, radius)
    if circle is None:
        return fires
    return _filter_by_areas(fires, [(circle, "intersects")], geometry_source)


"""
Keeps fires that are completely inside the named watershed
"""
def filter_by_watershed(fires, watershed_data, watershed_name, geometry_source=None):
    area = get_watershed_area(watershed_data, watershed_name)
    if area is None:
        return fires
    return _filter_by_areas(fires, [(area, "within")], geometry_source)


"""
Keeps fires that touch the user's polygon
"""
def filter_by_polygon(fires, polygon_geojson, geometry_source=None):
    area = get_polygon_area(polygon_geojson)
    if area is None:
        return fires
    return _filter_by_areas(fires, [(area, "intersects")], geometry_source)


"""
Applies every filter and returns the filtered fires plus the shapes needed to draw the search area on the map
The returned fires keep fire_data's geometry, use with_full_geometry for full detail
"""
def apply_all_filters(
    fire_data, watershed_data, provincelist,
    min_year=None, max_year=None, min_size=None, max_size=None,
    distance_coords=None, distance_radius=None, watershed_name=None,
    polygon_geojson=None, geometry_source=None,
):
    fires = filter_by_province(fire_data, provincelist)
    fires = filter_by_year(fires, min_year, max_year)
    fires = filter_by_size(fires, min_size, max_size)

    # The location filters run together so the full detail geometry is only read from disk once
    user_point, circle = get_distance_area(distance_coords, distance_radius)
    watershed_area = get_watershed_area(watershed_data, watershed_name)
    polygon_area = get_polygon_area(polygon_geojson)
    areas = [(circle, "intersects"), (watershed_area, "within"), (polygon_area, "intersects")]
    fires = _filter_by_areas(fires, [(area, predicate) for area, predicate in areas if area is not None], geometry_source)

    log.info("Filters kept %s of %s fires", len(fires), len(fire_data))
    return {
        "filtered_gdf": fires.drop(columns=BBOX_COLUMNS, errors="ignore").copy(),
        "user_point": user_point,
        "buffer_geom": circle,
        "watershed_polygon": None if watershed_area is None else watershed_area.iloc[0],
    }
