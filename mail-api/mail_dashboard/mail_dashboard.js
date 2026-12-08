"use strict";

const labels = {
  needs_reply: "Wymaga odpowiedzi",
  suspected_spam: "Podejrzenie spamu",
  no_reply: "Nie wymaga odpowiedzi",
  needs_review: "Do sprawdzenia",
  shipment_status: "Status paczki",
};
const filter = document.querySelector("#filter");
const statusLine = document.querySelector("#status");
const table = document.querySelector("#results");
const body = document.querySelector("#rows");
const refreshButton = document.querySelector("#refresh");
let results = [];
let lastUpdate = null;
let failed = false;

function render() {
  const visible = filter.value === "all" ? results :
    results.filter((row) => row.category === filter.value);
  const items = document.createDocumentFragment();
  for (const row of visible) {
    const tr = document.createElement("tr");
    for (const value of [row.category, row.intent]) {
      const td = document.createElement("td");
      td.textContent = value === null ? "—" :
        (Object.hasOwn(labels, value) ? labels[value] : value);
      tr.append(td);
    }
    items.append(tr);
  }
  body.replaceChildren(items);
  table.hidden = visible.length === 0;
  if (!lastUpdate && !failed) return;
  const time = lastUpdate && new Intl.DateTimeFormat("pl-PL", {timeStyle: "medium"}).format(lastUpdate);
  statusLine.classList.toggle("error", failed);
  if (failed) {
    statusLine.textContent = time
      ? "Nie udało się odświeżyć. Dane z ostatniego odczytu: " + time + "."
      : "Nie można odczytać wyników. Sprawdź, czy baza pilota jest dostępna.";
  } else {
    statusLine.textContent = (visible.length ? "Wyniki: " + visible.length : "Brak wyników dla tego filtra")
      + " · Odczyt: " + time;
  }
}

async function refresh() {
  if (refreshButton.disabled) return;
  refreshButton.disabled = true;
  try {
    const response = await fetch("/api/mail-results", {cache: "no-store", signal: AbortSignal.timeout(8000)});
    if (!response.ok) throw new Error("Cannot load results");
    results = await response.json();
    lastUpdate = new Date();
    failed = false;
  } catch {
    failed = true;
  } finally {
    refreshButton.disabled = false;
    render();
  }
}

filter.addEventListener("change", render);
refreshButton.addEventListener("click", refresh);
refresh();
setInterval(refresh, 15000);
