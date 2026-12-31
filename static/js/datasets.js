"use strict";
// Loading and unloading datasets, and following their progress.

// The sidebar's Datasets list: one row per dataset with a button to load or unload it.
const DATASET_BUTTON_TEXT = { not_loaded: 'Load dataset', checking: 'Loading…', downloading: 'Downloading…', ready: 'Unload dataset', error: 'Try again' };
function renderDatasetList() {
  for (const dataset of datasets) {
    let row = document.querySelector(`.dataset-row[data-name="${dataset.name}"]`);
    if (!row) {
      row = document.createElement('div');
      row.className = 'dataset-row';
      row.dataset.name = dataset.name;
      const label = document.createElement('span');
      label.textContent = dataset.label;
      const button = document.createElement('button');
      button.type = 'button';
      button.addEventListener('click', () => changeDataset(dataset.name));
      row.append(label, button);
      $('datasetList').appendChild(row);
    }
    const button = row.querySelector('button');
    button.textContent = DATASET_BUTTON_TEXT[dataset.state];
    button.setAttribute('aria-label', `${button.textContent}: ${dataset.label}`);
    button.disabled = ['checking', 'downloading'].includes(dataset.state) || (busy && dataset.state === 'ready');
  }
}
async function changeDataset(name) {
  $('errorMessage').hidden = true;
  const dataset = datasets.find(item => item.name === name);
  const unload = dataset.state === 'ready';
  if (!unload) dataset.state = 'checking';
  renderDatasetList();
  renderRegions();
  try {
    await postJSON(unload ? '/unload_dataset' : '/load_dataset', { dataset: name });
    if (unload) removeDatasetFires(name);
  } catch (error) {
    showError(error.message);
  }
  watchFireData();
}

// Text for the popup. There is only a percent while a file is downloading, not while it's being processed.
function downloadText({ label, download }) {
  if (!download) return `Preparing ${label} fire data…`;
  return `Downloading ${label} fire data: ${download.percent}% (file ${download.file} of ${download.files})`;
}

// Follow the datasets that are loading, and update the sidebar as they become ready.
let watchTimer;
let watchRun = 0;
const sawDownload = new Set();
async function watchFireData() {
  clearTimeout(watchTimer);
  const run = ++watchRun;
  let latest = null;
  try {
    const response = await fetch('/data_status');
    if (response.ok) latest = (await response.json()).datasets;
  } catch { /* Server busy or restarting; check again. */ }
  if (run !== watchRun) return;    // a newer check has started
  if (!latest) {
    watchTimer = setTimeout(watchFireData, 5000);
    return;
  }
  const before = Object.fromEntries(datasets.map(dataset => [dataset.name, dataset.state]));
  datasets = latest;
  fireDataReady = datasets.some(dataset => dataset.state === 'ready');
  renderDatasetList();
  renderRegions();
  setBusy(busy, $('loadingText').textContent);

  const changed = datasets.filter(dataset => dataset.state !== before[dataset.name]);
  const downloading = datasets.filter(dataset => dataset.state === 'downloading');
  downloading.forEach(dataset => sawDownload.add(dataset.name));
  const failed = changed.find(dataset => dataset.state === 'error');
  const finished = changed.filter(dataset => dataset.state === 'ready' && sawDownload.delete(dataset.name));
  if (failed) {
    showDataStatus(`Couldn't load the ${failed.label} fire data. Check the terminal for details, then press Try again under Datasets.`, { error: true, dismissable: true });
  } else if (downloading.length) {
    // Keep the percent moving, but don't cover another dataset's error or a message that was closed.
    const showingProgress = !$('dataStatus').hidden && !$('dataStatusSpinner').hidden;
    if (changed.length || showingProgress) showDataStatus(downloading.map(downloadText).join(' · '), { spinner: true });
  } else if (finished.length) {
    showDataStatus(`${finished.map(dataset => dataset.label).join(' and ')} fire data is ready. You can now filter and export fires.`, { dismissable: true });
    dataStatusTimer = setTimeout(() => { $('dataStatus').hidden = true; }, 10000);
  }
  if (datasets.some(dataset => ['checking', 'downloading'].includes(dataset.state))) watchTimer = setTimeout(watchFireData, 1000);
}
