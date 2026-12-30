"use strict";
// Watershed explorer dialog.

let watershedMap = null;
let watershedLayer = null;
let watershedLoading = false;

$('watershedExplorerButton').addEventListener('click', async () => {
  $('watershedDialog').showModal();
  if (watershedLayer) {
    requestAnimationFrame(() => watershedMap.invalidateSize());
    return;
  }
  if (watershedLoading) return;
  watershedLoading = true;
  $('watershedStatus').textContent = 'Loading watershed boundaries…';
  try {
    const response = await fetch('/static/watershed_data.geojson');
    if (!response.ok) throw new Error('Could not load watershed boundaries. Try again.');
    const data = await response.json();
    if (!watershedMap) {
      watershedMap = L.map('watershedMap', { center: [52.5, -69.8], zoom: 5 });
      L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', { maxZoom: 18, attribution: 'Tiles © Esri' }).addTo(watershedMap);
    }
    watershedLayer = L.geoJSON(data, {
      style: { color: '#a7bbeb', weight: 1, fillOpacity: .12 },
      onEachFeature: (feature, layer) => {
        const content = document.createElement('div');
        const name = feature.properties?.watershed_name || '';
        const heading = document.createElement('h3');
        heading.textContent = name;
        const button = document.createElement('button');
        button.textContent = 'Use watershed';
        button.type = 'button';
        button.addEventListener('click', () => {
          $('watershedName').value = name;
          $('watershedDialog').close();
          setPanelOpen(true);
          $('watershedName').focus();
        });
        content.append(heading, button);
        layer.bindPopup(content);
      },
    }).addTo(watershedMap);
    watershedMap.invalidateSize();
    watershedMap.fitBounds(watershedLayer.getBounds());
    $('watershedStatus').textContent = '';
  } catch (error) {
    $('watershedStatus').textContent = error.message;
  } finally {
    watershedLoading = false;
  }
});
