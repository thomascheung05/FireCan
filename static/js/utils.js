"use strict";
// Small helpers used by the other files.

const $ = id => document.getElementById(id);

function showError(message, target = 'errorMessage') {
  $(target).textContent = message;
  $(target).hidden = false;
}

async function postJSON(url, body) {
  const response = await fetch(url, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  });
  if (!response.ok) {
    let message = `Request failed (${response.status}). Please try again.`;
    try { message = (await response.json()).error || message; } catch { /* Non-JSON server response. */ }
    throw new Error(message);
  }
  return response;
}
