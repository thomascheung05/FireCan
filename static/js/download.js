"use strict";
// Exporting fires.

$('saveButton').addEventListener('click', () => {
  if (busy) return;
  $('downloadStatus').textContent = '';
  $('downloadError').hidden = true;
  $('downloadDialog').showModal();
});

$('downloadButton').addEventListener('click', async () => {
  if (busy || !$('filterForm').reportValidity()) return;
  $('downloadError').hidden = true;
  $('errorMessage').hidden = true;
  const filters = collectFilters();
  if (!hasRegion(filters)) {
    $('downloadStatus').textContent = '';
    showError(NO_REGION_MESSAGE, 'downloadError');
    return;
  }
  $('downloadStatus').textContent = 'Preparing your download…';
  setBusy(true, 'Preparing download…');
  try {
    const format = $('downloadFormat').value;
    const response = await postJSON('/filter_display_fires', { ...filters, download: 1, downloadFormat: format });
    const blob = await response.blob();
    const disposition = response.headers.get('Content-Disposition') || '';
    const match = disposition.match(/filename="?([^";]+)"?/i);
    const filename = match ? match[1] : `firecan_filtered_data.${format === 'json' ? 'geojson' : format}`;
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    $('downloadStatus').textContent = 'Download ready.';
  } catch (error) {
    $('downloadStatus').textContent = '';
    showError(error.message, 'downloadError');
    showError(error.message);
  } finally {
    setBusy(false);
  }
});
