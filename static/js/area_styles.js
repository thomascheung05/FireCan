"use strict";
// Styling for the search radius, watershed, custom polygon and marker.

// Fill, outline and fill opacity controls for the search radius, watershed and custom polygon.
const AREA_LAYERS = { radius: () => currentRadiusLayer, watershed: () => currentWatershedLayer, boundary: () => boundaryLayer };
function areaStyle(area) {
  return { color: $(`${area}OutlineColor`).value, fillColor: $(`${area}FillColor`).value, fillOpacity: Number($(`${area}Opacity`).value) / 100, weight: 2 };
}
function applyAreaStyles() {
  for (const [area, layer] of Object.entries(AREA_LAYERS)) {
    $(`${area}OpacityValue`).textContent = `${$(`${area}Opacity`).value}%`;
    layer()?.setStyle(areaStyle(area));
  }
  $('map').style.setProperty('--marker-fill', $('markerFillColor').value);
  $('map').style.setProperty('--marker-outline', $('markerOutlineColor').value);
}
for (const area of Object.keys(AREA_LAYERS)) {
  for (const control of ['FillColor', 'OutlineColor', 'Opacity']) $(area + control).addEventListener('input', applyAreaStyles);
}
for (const id of ['markerFillColor', 'markerOutlineColor']) $(id).addEventListener('input', applyAreaStyles);
applyAreaStyles();
