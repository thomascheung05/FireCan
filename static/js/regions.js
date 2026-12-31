"use strict";
// The Regions section: one tab per dataset, each showing that dataset's province/state/country checkboxes.
// Every tab is always there. A dataset that isn't loaded shows a button to load it instead of its checkboxes.
// Ticks are kept when switching tabs, and a search uses the ticked regions from every tab.

let activeRegionTab = null;    // name of the dataset whose tab is open
function regionPanels() { return Array.from(document.querySelectorAll('.region-panel')); }
function readyPanels() {
  return regionPanels().filter(panel => datasets.find(dataset => dataset.name === panel.dataset.name)?.state === 'ready');
}
function regionInputs(panel) { return Array.from(panel.querySelectorAll('input')); }

// Move the map to a dataset's region, centred in the part of the map the sidebar doesn't cover.
function showRegionOnMap(dataset) {
  const [lat, lng, zoom] = dataset.map_view;
  const covered = map.getSize().x > 700 ? $('filterPanel').getBoundingClientRect().right : 0;    // 0 when the sidebar is collapsed
  const center = map.unproject(map.project([lat, lng], zoom).subtract([covered / 2, 0]), zoom);
  map.flyTo(center, zoom, { duration: 1, animate: !matchMedia('(prefers-reduced-motion: reduce)').matches });
}

function addRegionTab(dataset) {
  const tab = document.createElement('button');
  tab.type = 'button';
  tab.className = 'region-tab';
  tab.dataset.name = dataset.name;
  tab.addEventListener('click', () => {
    activeRegionTab = dataset.name;
    updateRegionTabs();
    showRegionOnMap(dataset);
  });
  $('regionTabs').appendChild(tab);

  const panel = document.createElement('div');
  panel.className = 'region-panel';
  panel.dataset.name = dataset.name;
  const load = document.createElement('button');
  load.type = 'button';
  load.className = 'region-load';
  load.addEventListener('click', () => changeDataset(dataset.name));
  const grid = document.createElement('div');
  grid.className = 'province-grid';
  for (const code of dataset.regions) {
    const label = document.createElement('label');
    label.className = 'province-choice';
    const input = document.createElement('input');
    input.type = 'checkbox';
    input.value = code;
    const text = document.createElement('span');
    text.textContent = code;
    label.append(input, text);
    grid.appendChild(label);
  }
  panel.append(load, grid);
  panel.addEventListener('change', updateRegionTabs);
  $('regionPanels').appendChild(panel);
}

const REGION_LOAD_TEXT = { not_loaded: 'Load', checking: 'Loading', downloading: 'Downloading', error: 'Try again:' };
function renderRegions() {
  for (const dataset of datasets) {
    if (!regionPanels().some(panel => panel.dataset.name === dataset.name)) addRegionTab(dataset);
    const panel = regionPanels().find(item => item.dataset.name === dataset.name);
    const ready = dataset.state === 'ready';
    const load = panel.querySelector('.region-load');
    load.hidden = ready;
    load.disabled = ['checking', 'downloading'].includes(dataset.state);
    if (!ready) load.textContent = `${REGION_LOAD_TEXT[dataset.state]} ${dataset.label} dataset${load.disabled ? '…' : ''}`;
    panel.querySelector('.province-grid').hidden = !ready;
    if (!ready) for (const input of regionInputs(panel)) input.checked = false;
  }
  activeRegionTab ??= (datasets.find(dataset => dataset.default) ?? datasets[0])?.name ?? null;
  updateRegionTabs();
}
// Show the open tab's checkboxes, and how many regions are ticked in each tab.
function updateRegionTabs() {
  for (const panel of regionPanels()) panel.hidden = panel.dataset.name !== activeRegionTab;
  for (const tab of document.querySelectorAll('.region-tab')) {
    const { name } = tab.dataset;
    const count = regionInputs(regionPanels().find(panel => panel.dataset.name === name)).filter(input => input.checked).length;
    tab.textContent = datasets.find(dataset => dataset.name === name).label + (count ? ` (${count})` : '');
    tab.setAttribute('aria-pressed', String(name === activeRegionTab));
  }
}
