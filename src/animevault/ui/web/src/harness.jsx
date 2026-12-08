import React, { useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import Dashboard26 from "./Dashboard26.jsx";
import fixture from "./dashboard-fixture.json";

const params = new URLSearchParams(window.location.search);
const variant = params.get("variant") || "classic";
const delay = params.has("delay") ? Number(params.get("delay")) : 120;

window.__dashboardFixture = fixture;
window.__getDashboardCalls = 0;
window.__lastFilterKey = "";
window.__refreshed = 0;

const api = {
  getDashboard(filterKey, callback) {
    window.__getDashboardCalls += 1;
    window.__lastFilterKey = filterKey;
    window.setTimeout(() => {
      window.__lastResponse = JSON.stringify(window.__dashboardFixture);
      callback(JSON.stringify(window.__dashboardFixture));
    }, delay);
  },
  dashboardChanged: {
    connect(fn) {
      window.__dashboardChanged = fn;
    },
    disconnect(fn) {
      if (window.__dashboardChanged === fn) window.__dashboardChanged = null;
    },
  },
  refreshDashboard() {
    window.__refreshed += 1;
    window.__dashboardChanged?.();
  },
  getLibrary: () => JSON.stringify([]),
  openRecommendations() {},
  openRecord() {},
  closeSettings() {},
};

window.__harness = {
  api,
  fixture,
  setData(value) {
    window.__dashboardFixture = value;
    window.__dashboardChanged?.();
  },
  params: Object.fromEntries(params.entries()),
};

createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <Dashboard26 api={api} variant={variant} />
  </React.StrictMode>,
);