"use strict";
// Custom polygon upload and removal.

$('polygonFile').addEventListener('change', async event => {
  const file = event.target.files[0];
  if (!file || busy) return;
  $('errorMessage').hidden = true;
  setBusy(true, 'Checking boundary…');
  try {
    if (!/\.(geojson|json)$/i.test(file.name)) throw new Error('Choose a .geojson or .json file.');
    if (file.size > 10 * 1024 * 1024) throw new Error('Boundary must be 10 MB or smaller.');
    let document;
    try { document = JSON.parse(await file.text()); } catch { throw new Error('Could not read the file. Choose valid GeoJSON.'); }
    const response = await postJSON('/validate_polygon', { polygon_geojson: document });
    const data = await response.json();
    const preview = L.geoJSON(data.geometry, { style: areaStyle('boundary'), interactive: false });
    const bounds = preview.getBounds();
    if (!bounds.isValid()) throw new Error('Boundary has no displayable geometry.');
    preview.addTo(map);
    if (boundaryLayer) map.removeLayer(boundaryLayer);
    boundaryLayer = preview;
    polygonDocument = document;
    $('polygonStatus').textContent = `${file.name} · ready to filter.`;
    $('removePolygon').hidden = false;
    map.fitBounds(bounds, { paddingTopLeft: [$('filterPanel').hidden ? 20 : Math.min(360, map.getSize().x / 2), 80], paddingBottomRight: [35, 35], maxZoom: 12 });
  } catch (error) {
    showError(error.message + (polygonDocument ? ' Previous boundary kept.' : ''));
  } finally {
    // Allow choosing the same file again, including after correcting it.
    $('polygonFile').value = '';
    setBusy(false);
  }
});
function removePolygon() {
  if (boundaryLayer) map.removeLayer(boundaryLayer);
  boundaryLayer = null;
  polygonDocument = null;
  $('polygonFile').value = '';
  $('polygonStatus').textContent = 'No boundary selected.';
  $('removePolygon').hidden = true;
}
$('removePolygon').addEventListener('click', () => {
  if (!busy) { removePolygon(); $('errorMessage').hidden = true; }
});
