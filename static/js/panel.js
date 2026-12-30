"use strict";
// Sidebar, dialogs, busy state and the data status message.

function setPanelOpen(open) {
  $('filterPanel').hidden = !open;
  $('filterToggle').setAttribute('aria-expanded', String(open));
  $('filterToggle').setAttribute('aria-label', open ? 'Collapse sidebar' : 'Expand sidebar');
  $('filterToggle').textContent = open ? '−' : '+';
  if (!open && $('filterPanel').contains(document.activeElement)) $('filterToggle').focus();
  map.invalidateSize();
}
$('filterToggle').addEventListener('click', () => setPanelOpen($('filterPanel').hidden));

for (const dialog of document.querySelectorAll('dialog')) {
  dialog.querySelector('[data-close]')?.addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', event => {
    const rect = dialog.getBoundingClientRect();
    if (event.target === dialog && (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom)) dialog.close();
  });
}
$('aboutButton').addEventListener('click', () => {
  $('aboutDialog').showModal();
});
$('gitButton').addEventListener('click', () => {
  window.open("https://github.com/thomascheung05/FIRECAN", "_blank", "noopener,noreferrer");
});

function setBusy(active, message = 'Loading fires…') {
  busy = active;
  $('loadingMessage').hidden = !active;
  $('loadingText').textContent = message;
  $('filterPanel').setAttribute('aria-busy', String(active));
  for (const id of ['polygonFile', 'removePolygon', 'clearFilters']) $(id).disabled = active;
  for (const id of ['filterButton', 'saveButton', 'downloadButton']) $(id).disabled = active || !fireDataReady;
  renderDatasetList();
}
let dataStatusTimer;
function showDataStatus(message, { spinner = false, error = false, dismissable = false } = {}) {
  clearTimeout(dataStatusTimer);
  $('dataStatusText').textContent = message;
  $('dataStatusSpinner').hidden = !spinner;
  $('dataStatusClose').hidden = !dismissable;
  $('dataStatus').classList.toggle('is-error', error);
  $('dataStatus').hidden = false;
}
$('dataStatusClose').addEventListener('click', () => { $('dataStatus').hidden = true; });
