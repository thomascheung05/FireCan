"use strict";
// The main map: startup, sizing, controls and the click-for-coordinates popup.

// Listen before adding the tiles, including when imagery is already cached.
let startupFinished = false;
let startupTimer;
function finishMapStartup() {
  if (startupFinished) return;
  startupFinished = true;
  clearTimeout(startupTimer);
  Esrimap.off('load', finishMapStartup);
  requestAnimationFrame(() => {
    $('map').classList.add('map-ready');
    $('map').setAttribute('aria-busy', 'false');
    $('mapStartup').hidden = true;
  });
}
Esrimap.on('load', finishMapStartup);
const map = L.map('map', { center: [59, -105], zoom: 4, layers: [Esrimap], zoomControl: false, zoomSnap: 0.25, zoomDelta: 0.5, wheelPxPerZoomLevel: 120 });
// Recheck after layout and whenever the container changes, including browser
// restoration and mobile viewport changes that do not fire a window resize.
let mapSizeFrame;
function syncMapSize() {
  cancelAnimationFrame(mapSizeFrame);
  mapSizeFrame = requestAnimationFrame(() => {
    map.invalidateSize({ pan: false, debounceMoveend: true });
  });
}
const mapSizeObserver = new ResizeObserver(syncMapSize);
mapSizeObserver.observe($('map'));
window.addEventListener('load', syncMapSize);
window.addEventListener('pageshow', syncMapSize);
syncMapSize();
// A slow tile service must not leave the map hidden indefinitely.
startupTimer = setTimeout(finishMapStartup, 4000);
L.control.zoom({ position: 'topright' }).addTo(map);
L.control.layers({
  'Satellite': Esrimap, 'Esri topographic': EsriTopo, 'Esri streets': EsriStreets,
  'National Geographic': EsriNatGeo, 'Esri dark gray': EsriDarkGray, 'Esri light gray': EsriLightGray,
  'OpenTopoMap': OpenTopoMap, 'OpenStreetMap': OpenStreetMap_Mapnik,
  'Cycle': OpenCycleMap, 'Transport': Transport, 'Landscape': Landscape,
  'Outdoors': Outdoors, 'Spinal': SpinalMap, 'Transport dark': TransportDark,
  'Pioneer': Pioneer, 'Mobile atlas': MobileAtlas, 'Neighbourhood': Neighbourhood,
}, null, { position: 'topright', collapsed: true }).addTo(map);
L.control.scale({ position: 'bottomright', imperial: false }).addTo(map);

map.on('click', event => {
  const content = document.createElement('div');
  content.textContent = `${event.latlng.lat.toFixed(6)}, ${event.latlng.lng.toFixed(6)}`;
  L.popup().setLatLng(event.latlng).setContent(content).openOn(map);
});
