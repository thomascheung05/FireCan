"use strict";
// Collecting filters, running a search and resetting.

function collectFilters() {
  const fields = {
    min_year: 'minYear', max_year: 'maxYear', min_size: 'minSize', max_size: 'maxSize',
    distance_coords: 'distanceCoords', distance_radius: 'distanceRadius',
    watershed_name: 'watershedName', polygon_tol: 'polygonTol',
  };
  const filters = Object.fromEntries(Object.entries(fields).map(([key, id]) => [key, $(id).value.trim()]));
  // { canada: ['BC'], us: ['ALL'] }. A dataset with nothing ticked is left out of the search.
  filters.regions = {};
  for (const section of readySections()) {
    const codes = regionInputs(section).filter(input => input.checked).map(input => input.value);
    if (codes.length) filters.regions[section.dataset.name] = codes;
  }
  if (polygonDocument !== null) filters.polygon_geojson = polygonDocument;
  return filters;
}
// True when the user has narrowed the search for every dataset in it. "All provinces",
// "All states" and the display tolerance don't count as filters.
function hasActiveFilter(filters) {
  const regionFilter = Object.values(filters.regions).every(codes => !codes.includes('ALL'));
  const textFilter = ['min_year', 'max_year', 'min_size', 'max_size', 'distance_coords', 'distance_radius', 'watershed_name']
    .some(key => filters[key] !== '');
  return regionFilter || textFilter || 'polygon_geojson' in filters;
}

async function loadFilteredData(event) {
  if (event) event.preventDefault();
  if (busy) return;
  $('errorMessage').hidden = true;
  const filters = collectFilters();
  if (!hasActiveFilter(filters)) {
    const regions = Object.entries(filters.regions);
    const whole = datasets.find(dataset => filters.regions[dataset.name]?.includes('ALL'));
    showError(regions.some(([, codes]) => !codes.includes('ALL'))
      ? `"${whole.all_label}" is still ticked for ${whole.label}. Untick it or add another filter.`
      : 'Please select at least one filter.');
    return;
  }
  setBusy(true);
  try {
    const response = await postJSON('/filter_display_fires', filters);
    const data = await response.json();
    // Build the replacement before removing existing results so failures preserve them.
    const fireLayer = buildFireLayer(data.fires);
    const layers = [fireLayer.layer];
    const radiusLayer = data.user_buffer ? L.geoJSON(data.user_buffer, { style: areaStyle('radius'), interactive: false }) : null;
    if (radiusLayer) layers.push(radiusLayer);
    if (data.user_point) layers.push(L.geoJSON(data.user_point, {
      pointToLayer: (feature, latlng) => L.marker(latlng, { icon: L.divIcon({ className: 'point-marker', iconSize: [12, 12] }) }),
    }));
    const watershedArea = data.watershed_polygon ? L.geoJSON(data.watershed_polygon, { style: areaStyle('watershed'), interactive: false }) : null;
    if (watershedArea) layers.push(watershedArea);
    const replacement = L.layerGroup(layers).addTo(map);
    if (resultsLayer) map.removeLayer(resultsLayer);
    resultsLayer = replacement;
    if (refreshFireDots) map.off('zoomend', refreshFireDots);
    refreshFireDots = fireLayer.refresh;
    currentFireLayer = fireLayer;
    currentRadiusLayer = radiusLayer;
    currentWatershedLayer = watershedArea;
    applyAreaStyles();
    applyFireStyle();
    map.on('zoomend', refreshFireDots);
    refreshFireDots();
    if (boundaryLayer) boundaryLayer.bringToFront();
    showMatchCount(data.fires.features.length);
  } catch (error) {
    showError(error.message);
  } finally {
    setBusy(false);
  }
}
$('filterForm').addEventListener('submit', loadFilteredData);
// Open a closed section holding an invalid value, so the browser can show its message there.
$('filterForm').addEventListener('invalid', event => {
  const section = event.target.closest('details');
  if (section) section.open = true;
}, true);

$('clearFilters').addEventListener('click', () => {
  if (busy) return;
  $('filterForm').reset();
  removePolygon();
  $('downloadFormat').value = 'csv';
  $('errorMessage').hidden = true;
  if (resultsLayer) map.removeLayer(resultsLayer);
  resultsLayer = null;
  if (refreshFireDots) map.off('zoomend', refreshFireDots);
  refreshFireDots = null;
  currentFireLayer = null;
  currentRadiusLayer = null;
  currentWatershedLayer = null;
  applyFireStyle();
  applyAreaStyles();
  $('foundMessage').textContent = 'Set filters to explore fires.';
});
