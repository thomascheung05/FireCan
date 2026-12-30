"use strict";
// Province/state checkboxes.

// Province/state checkboxes: one section per dataset, in the server's order. The default dataset's
// section shows while it loads and unlocks once it's ready, the others appear when they are ready.
// Unloading a dataset removes its section.
function regionSections() { return Array.from(document.querySelectorAll('.region-section')); }
function readySections() {
  return regionSections().filter(section => datasets.find(dataset => dataset.name === section.dataset.name)?.state === 'ready');
}
function regionInputs(section) { return Array.from(section.querySelectorAll('input')); }
function allInput(section) { return section.querySelector('input[value="ALL"]'); }
function renderRegionSections() {
  for (const dataset of datasets) {
    const ready = dataset.state === 'ready';
    let section = document.querySelector(`.region-section[data-name="${dataset.name}"]`);
    if (!section) {
      if (!ready && (!dataset.default || dataset.state === 'not_loaded')) continue;
      section = document.createElement('details');
      section.className = 'filter-group region-section';
      section.dataset.name = dataset.name;
      section.open = true;
      const summary = document.createElement('summary');
      summary.textContent = dataset.regions_label;
      const grid = document.createElement('div');
      grid.className = 'province-grid';
      for (const code of ['ALL', ...dataset.regions]) {
        const label = document.createElement('label');
        label.className = code === 'ALL' ? 'province-choice all-choice' : 'province-choice';
        const input = document.createElement('input');
        input.type = 'checkbox';
        input.value = code;
        input.defaultChecked = code === 'ALL';    // what the Reset button goes back to
        const text = document.createElement('span');
        text.textContent = code === 'ALL' ? dataset.all_label : code;
        label.append(input, text);
        grid.appendChild(label);
      }
      section.append(summary, grid);
      section.addEventListener('change', event => updateRegionChoices(section, event.target));
      const order = name => datasets.findIndex(item => item.name === name);
      const next = regionSections().find(other => order(other.dataset.name) > order(dataset.name));
      $('yearSection').before(section);
      if (next) next.before(section);
    }
    if (dataset.state === 'not_loaded') section.remove();
    for (const input of regionInputs(section)) input.disabled = !ready;
  }
  restoreAllRegions();
}
// Nothing ticked anywhere means no region filter, so go back to everything.
function restoreAllRegions() {
  const sections = readySections();
  if (!sections.some(section => regionInputs(section).some(input => input.checked))) sections.forEach(section => { allInput(section).checked = true; });
}
function updateRegionChoices(section, changed) {
  const all = allInput(section);
  const others = readySections().filter(other => other !== section);
  if (changed === all) {
    if (all.checked) for (const input of regionInputs(section)) input.checked = input === all;
  } else if (changed.checked) {
    // The first specific region picked narrows the whole search to it, so "all" is cleared for the other datasets too.
    if (all.checked && others.every(other => allInput(other).checked)) others.forEach(other => { allInput(other).checked = false; });
    all.checked = false;
  }
  restoreAllRegions();
}
