import json
import logging
import math

import shapely
from shapely.geometry import shape
from shapely.ops import unary_union

from paths import COORD_DECIMALS

log = logging.getLogger(__name__)

def repojectdata(data, targetcrs):

    log.info("Reprojecting data to EPSG:%s", targetcrs)

    is_targercrs = data.crs.to_epsg() == targetcrs

    if is_targercrs:
        log.info("Data is already in EPSG:%s", targetcrs)
        return data
    else:
        data = data.to_crs(targetcrs)    
        return data
"""
Snaps polygon coordinates to a grid of 10^-decimals degrees (drops excess decimal places), keeps geometries valid, drops any that collapse to empty
"""
def reduce_coord_precision(gdf, decimals=COORD_DECIMALS):
    log.info("Reducing coordinate precision to %s decimal places", decimals)
    gdf = gdf.copy()
    gdf["geometry"] = shapely.set_precision(gdf.geometry.values, grid_size=10 ** -decimals)
    empty = gdf.geometry.is_empty | gdf.geometry.isna()
    if empty.any():
        log.warning("%s polygons collapsed after reducing precision, dropping them", empty.sum())
    return gdf[~empty]


def convert_m_4326deg(meters, lat):
    deg_lat = meters / 111320.0
    deg_lon = meters / (111320.0 * math.cos(math.radians(lat)))

    larger = max(deg_lat, deg_lon)
    return larger



"""
Take in user inputed polygon json, validate it and combine features into one area
"""
POLYGON_MAX_BYTES = 10 * 1024 * 1024
def parse_polygon_geojson(document):
    try:
        encoded = json.dumps(document, allow_nan=False, ensure_ascii=False, separators=(",", ":"))
        size = len(encoded.encode("utf-8"))
        document = json.loads(encoded)
    except (TypeError, ValueError) as exc:
        raise ValueError("Boundary must contain valid JSON and finite coordinates.") from exc
    if size > POLYGON_MAX_BYTES:
        raise ValueError("Boundary must be 10 MB or smaller.")

    geometries = []

    def read_polygon(item):
        if not isinstance(item, dict):
            raise ValueError("Boundary must be a GeoJSON polygon, feature, or feature collection.")
        crs = item.get("crs")
        if crs is not None:
            # Checks if CRS is not 4326
            if not isinstance(crs, dict) or not isinstance(crs.get("properties"), dict):
                raise ValueError("Boundary coordinates must use EPSG:4326 longitude/latitude.")
            # Checks if CRS is formated properly
            if crs["properties"].get("name") not in {
                "EPSG:4326", "urn:ogc:def:crs:EPSG::4326",
                "urn:ogc:def:crs:OGC:1.3:CRS84", "OGC:CRS84",
            }:
                raise ValueError("Boundary coordinates must use EPSG:4326 longitude/latitude.")
        kind = item.get("type")
        if kind == "FeatureCollection":
            features = item.get("features")
            # Checks if the feature is empty
            if not isinstance(features, list) or not features:
                raise ValueError("Boundary feature collection must not be empty.")
            for feature in features:
                # Makes sure everything in geojson is a feature
                if not isinstance(feature, dict) or feature.get("type") != "Feature":
                    raise ValueError("Feature collections must contain polygon features.")
                read_polygon(feature)
            return
        if kind == "Feature":
            read_polygon(item.get("geometry"))
            return
        # Makes sure the feature is a polygon or multipolygon
        if kind not in {"Polygon", "MultiPolygon"}:
            raise ValueError("Boundary must contain only Polygon or MultiPolygon geometries.")
        # Makes sure geometry column is not empty
        coordinates = item.get("coordinates")
        polygons = [coordinates] if kind == "Polygon" else coordinates
        if not isinstance(polygons, list) or not polygons:
            raise ValueError("Boundary geometry must not be empty.")
        # Verifies polygon rings
        for rings in polygons:
            if not isinstance(rings, list) or not rings:
                raise ValueError("Each polygon must contain an outer ring.")
            for ring in rings:
                if not isinstance(ring, list) or len(ring) < 4 or ring[0] != ring[-1]:
                    raise ValueError("Polygon rings must be closed and contain at least four positions.")
                for position in ring:
                    if not isinstance(position, list) or len(position) not in (2, 3):
                        raise ValueError("Use longitude/latitude positions in the boundary.")
                    if any(isinstance(n, bool) or not isinstance(n, (int, float)) or not math.isfinite(n) for n in position):
                        raise ValueError("Boundary coordinates must be finite numbers.")
                    if not (-180 <= position[0] <= 180 and -90 <= position[1] <= 90):
                        raise ValueError("Boundary coordinates must use EPSG:4326 longitude/latitude.")
        try:
            geometry = shape(item)
        except (TypeError, ValueError) as exc:
            raise ValueError("Could not read the polygon geometry.") from exc
        if geometry.is_empty or not geometry.is_valid:
            raise ValueError("Boundary polygon is empty or invalid; check for crossing edges.")
        geometries.append(geometry)

    read_polygon(document)
    return unary_union(geometries)
