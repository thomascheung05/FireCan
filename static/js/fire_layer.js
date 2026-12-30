"use strict";
// Drawing, styling and removing fires on the map.

function popupDetails(properties) {
  const content = document.createElement('div');
  const heading = document.createElement('h3');
  heading.textContent = 'Fire details';
  content.appendChild(heading);
  for (const [label, key] of [['Year', 'fire_year'], ['Area (ha)', 'fire_size'], ['Source', 'data_source'], ['Acquisition', 'data_aquisition']]) {
    const row = document.createElement('div');
    row.textContent = `${label}: ${properties[key] ?? 'Unavailable'}`;
    content.appendChild(row);
  }
  return content;
}
// Fire styling: bright outline so even tiny perimeters read as a glowing speck.
const FIRE_STYLE = { color: '#ffa552', weight: 1, fillColor: '#7a1410', fillOpacity: .8 };
// Fires whose on-screen footprint is smaller than this (px) also get a dot at their centre.
const MIN_FIRE_PX = 6;
const fireDotRenderer = L.canvas({ padding: .5 });

// Display Detail controls: the opacity slider (0-100%) scales FIRE_STYLE, the pickers replace its colours.
function fireOpacity() { return Number($('fireOpacity').value) / 100; }
function applyFireStyle() {
  const scale = fireOpacity();
  $('fireOpacityValue').textContent = `${Math.round(scale * 100)}%`;
  if (!currentFireLayer) return;
  const colors = { color: $('fireOutlineColor').value, fillColor: $('fireFillColor').value };
  currentFireLayer.polygons.setStyle({ ...colors, opacity: scale, fillOpacity: FIRE_STYLE.fillOpacity * scale });
  for (const { dot } of currentFireLayer.entries) dot.setStyle({ ...colors, opacity: scale, fillOpacity: .9 * scale });
}
for (const id of ['fireOpacity', 'fireFillColor', 'fireOutlineColor']) $(id).addEventListener('input', applyFireStyle);
applyFireStyle();
$('scalePolygons').addEventListener('change', () => { if (refreshFireDots) refreshFireDots(); });

function buildFireLayer(fires) {
  const polygons = L.geoJSON(fires, {
    style: FIRE_STYLE,
    onEachFeature: (feature, layer) => layer.bindPopup(popupDetails(feature.properties || {})),
  });
  const dots = L.layerGroup();
  const entries = [];
  polygons.eachLayer(layer => {
    const bounds = typeof layer.getBounds === 'function' ? layer.getBounds() : null;
    if (!bounds || !bounds.isValid()) return;
    const dot = L.circleMarker(bounds.getCenter(), { ...FIRE_STYLE, renderer: fireDotRenderer, radius: 4, weight: 1.5, fillOpacity: .9 });
    dot.bindPopup(popupDetails(layer.feature.properties || {}));
    entries.push({ bounds, dot, layer });
  });
  const refresh = () => {
    // Ticked: fires too small to see at this zoom also get a dot.
    const showDots = $('scalePolygons').checked;
    for (const { bounds, dot } of entries) {
      const ne = map.latLngToLayerPoint(bounds.getNorthEast());
      const sw = map.latLngToLayerPoint(bounds.getSouthWest());
      const tiny = showDots && Math.max(Math.abs(ne.x - sw.x), Math.abs(ne.y - sw.y)) < MIN_FIRE_PX;
      if (tiny && !dots.hasLayer(dot)) dots.addLayer(dot);
      else if (!tiny && dots.hasLayer(dot)) dots.removeLayer(dot);
    }
  };
  return { layer: L.layerGroup([polygons, dots]), refresh, polygons, dots, entries };
}
function showMatchCount(count) {
  $('foundMessage').textContent = `${count.toLocaleString()} ${count === 1 ? 'fire' : 'fires'} matched.`;
}
// Take an unloaded dataset's fires off the map and leave the rest of the results.
function removeDatasetFires(name) {
  if (!currentFireLayer) return;
  const { polygons, dots, entries } = currentFireLayer;
  const unloaded = layer => layer.feature.properties.dataset === name;
  for (const { dot, layer } of entries) if (unloaded(layer)) dots.removeLayer(dot);
  entries.splice(0, entries.length, ...entries.filter(({ layer }) => !unloaded(layer)));
  for (const layer of polygons.getLayers()) if (unloaded(layer)) polygons.removeLayer(layer);
  showMatchCount(polygons.getLayers().length);
}
