/* Core SPA navigation, shared state, API helper, chart registry, and reports view */

const AppState = {
  dataset: null,
  activeLocation: "",
  activeView: "overview",
  charts: {},
};

const VIEW_TITLES = {
  overview: "Overview",
  upload: "Upload Weather Dataset",
  historical: "Historical Weather Analysis",
  temperature: "Temperature Analysis",
  rainfall: "Rainfall Analysis",
  "humidity-wind": "Humidity & Wind Analysis",
  predictions: "Weather Predictions",
  models: "Machine Learning Models",
  chatbot: "AI Weather Assistant",
  reports: "Reports & Exports",
  settings: "Settings",
};

function toast(message, isError = false) {
  const container = document.getElementById("toastContainer");
  if (!container) return;
  const el = document.createElement("div");
  el.className = "toast" + (isError ? " error" : "");
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    setTimeout(() => el.remove(), 220);
  }, 3600);
}

function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function fmtNum(val, decimals = 1, suffix = "") {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
  return `${Number(val).toFixed(decimals)}${suffix}`;
}

async function apiFetch(url, options = {}) {
  const res = await fetch(url, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data;
}

function destroyChart(key) {
  if (AppState.charts[key]) {
    AppState.charts[key].destroy();
    delete AppState.charts[key];
  }
}

function renderChart(key, canvasId, config) {
  if (typeof Chart === "undefined") {
    const el = document.getElementById(canvasId);
    if (el && el.parentElement) {
      el.parentElement.innerHTML = `<div class="notice">Chart.js could not be loaded (offline environment). Numerical tables and summaries remain fully active.</div>`;
    }
    return null;
  }
  const canvas = document.getElementById(canvasId);
  if (!canvas) return null;
  destroyChart(key);

  const textColor = ThemeManager.cssVar("--text-secondary") || "#52525b";
  const gridColor = ThemeManager.cssVar("--chart-grid") || "rgba(0,0,0,0.07)";

  config.options = config.options || {};
  config.options.responsive = true;
  config.options.maintainAspectRatio = false;
  config.options.animation = { duration: 280 };
  config.options.plugins = config.options.plugins || {};
  config.options.plugins.legend = Object.assign({
    display: true,
    labels: { color: textColor, boxWidth: 10, font: { size: 11 } },
  }, config.options.plugins.legend || {});

  if (config.options.scales) {
    Object.values(config.options.scales).forEach((sc) => {
      sc.ticks = Object.assign({ color: textColor, font: { size: 11 } }, sc.ticks || {});
      sc.grid = Object.assign({ color: gridColor }, sc.grid || {});
    });
  }

  AppState.charts[key] = new Chart(canvas.getContext("2d"), config);
  return AppState.charts[key];
}

function locationQuery() {
  return AppState.activeLocation ? `?location=${encodeURIComponent(AppState.activeLocation)}` : "";
}

function renderEmptyDatasetState(targetId, customTitle = "No dataset loaded yet") {
  const el = document.getElementById(targetId);
  if (!el) return;
  el.innerHTML = `
    <div class="empty-state">
      <h3>${escapeHtml(customTitle)}</h3>
      <p>Upload a historical weather CSV file to unlock analytics, local Scikit-learn models, AI chat, forecasts, and PDF reports.</p>
      <div class="flex items-center justify-between gap-10" style="justify-content:center; flex-wrap:wrap;">
        <button class="btn btn-primary" type="button" onclick="navigateTo('upload')">Upload Weather Dataset</button>
        <a class="btn" href="/api/dataset/template">Download Template CSV</a>
      </div>
    </div>

    <div class="template-card">
      <div class="template-card-head">
        <div>
          <div class="card-title">Acceptable CSV Template Format</div>
          <div class="card-subtitle">Organize your weather CSV like this before uploading. Column names are auto-detected (synonyms &amp; °F/in/mph supported).</div>
        </div>
        <a class="btn btn-sm" href="/api/dataset/template">Download .csv</a>
      </div>
      <div class="template-pills">
        <span class="badge badge-accent">Required: Date</span>
        <span class="badge" style="color:var(--color-temp); background:var(--color-temp-soft); border-color:transparent;">Temperature / Max / Min (°C or °F)</span>
        <span class="badge" style="color:var(--color-rain); background:var(--color-rain-soft); border-color:transparent;">Rainfall (mm or in)</span>
        <span class="badge" style="color:var(--color-humidity); background:var(--color-humidity-soft); border-color:transparent;">Humidity (%)</span>
        <span class="badge" style="color:var(--color-wind); background:var(--color-wind-soft); border-color:transparent;">Wind Speed &amp; Direction</span>
        <span class="badge" style="color:var(--color-ml); background:var(--color-ml-soft); border-color:transparent;">Optional: Pressure, Cloud, UV, Location, Condition</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Date</th>
              <th>Location</th>
              <th>Temperature</th>
              <th>Max Temperature</th>
              <th>Min Temperature</th>
              <th>Humidity</th>
              <th>Rainfall</th>
              <th>Wind Speed</th>
              <th>Wind Direction</th>
              <th>Weather Condition</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td class="mono">2025-01-01</td>
              <td>Your City</td>
              <td>18.5</td>
              <td>23.0</td>
              <td>14.2</td>
              <td>62</td>
              <td>0.0</td>
              <td>11.4</td>
              <td>NE</td>
              <td>Sunny</td>
            </tr>
            <tr>
              <td class="mono">2025-01-02</td>
              <td>Your City</td>
              <td>17.8</td>
              <td>21.5</td>
              <td>13.9</td>
              <td>71</td>
              <td>4.6</td>
              <td>14.8</td>
              <td>E</td>
              <td>Rainy</td>
            </tr>
            <tr>
              <td class="mono">2025-01-03</td>
              <td>Your City</td>
              <td>19.2</td>
              <td>24.1</td>
              <td>15.0</td>
              <td>58</td>
              <td>0.0</td>
              <td>9.6</td>
              <td>NW</td>
              <td>Cloudy</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="text-muted mt-12" style="font-size:12px;">
        <strong>Tip:</strong> Only <code>Date</code> + at least one weather measurement is strictly required. For ML forecasting, include at least 30 daily rows (180+ rows unlocks 30-day predictions).
      </p>
    </div>
  `;
}

function updateDatasetStatusUI() {
  const dot = document.getElementById("datasetStatusDot");
  const txt = document.getElementById("datasetStatusText");
  const locSel = document.getElementById("globalLocationSelect");
  const delBtn = document.getElementById("deleteDatasetBtn");
  const hasData = Boolean(AppState.dataset && AppState.dataset.has_dataset);

  // Show/hide dataset-dependent sidebar options cleanly
  document.querySelectorAll(".requires-dataset").forEach((el) => {
    el.classList.toggle("hidden-until-upload", !hasData);
  });

  if (hasData) {
    dot.classList.add("online");
    txt.textContent = `${AppState.dataset.filename} · ${AppState.dataset.total_records} rows`;
    if (delBtn) delBtn.style.display = "inline-flex";

    const locs = AppState.dataset.locations || [];
    if (locs.length > 1) {
      locSel.style.display = "inline-block";
      const cur = AppState.activeLocation || locs[0];
      locSel.innerHTML = `<option value="__all__">All Locations</option>` +
        locs.map((l) => `<option value="${escapeHtml(l)}" ${l === cur ? "selected" : ""}>${escapeHtml(l)}</option>`).join("");
    } else {
      locSel.style.display = "none";
    }
  } else {
    dot.classList.remove("online");
    txt.textContent = "No dataset loaded";
    if (delBtn) delBtn.style.display = "none";
    locSel.style.display = "none";
    // If user is currently on a locked view after delete/reset, bounce to Overview
    const lockedViews = ["historical", "temperature", "rainfall", "humidity-wind", "predictions", "models", "chatbot", "reports"];
    if (lockedViews.includes(AppState.activeView)) {
      AppState.activeView = "overview";
      document.querySelectorAll(".nav-item").forEach((btn) => btn.classList.toggle("active", btn.dataset.view === "overview"));
      document.querySelectorAll(".view-section").forEach((sec) => sec.classList.toggle("active", sec.id === "view-overview"));
      const titleEl = document.getElementById("topbarTitle");
      if (titleEl) titleEl.textContent = VIEW_TITLES.overview;
    }
  }
}

async function refreshDatasetState() {
  try {
    const info = await apiFetch("/api/dataset");
    AppState.dataset = info;
    if (info.has_dataset && info.locations && info.locations.length > 1 && !AppState.activeLocation) {
      AppState.activeLocation = info.active_location || "__all__";
    } else if (!info.has_dataset) {
      AppState.activeLocation = "";
    }
    updateDatasetStatusUI();
  } catch (err) {
    console.error("Failed to fetch dataset state:", err);
  }
}

let _navTransitionTimer = null;

function navigateTo(view) {
  if (view === AppState.activeView && document.getElementById(`view-${view}`)?.classList.contains("active")) {
    return;
  }

  const prevView = AppState.activeView;
  const prevSec = document.getElementById(`view-${prevView}`);
  const nextSec = document.getElementById(`view-${view}`);
  AppState.activeView = view;

  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === view);
  });

  const titleEl = document.getElementById("topbarTitle");
  if (titleEl) {
    titleEl.textContent = VIEW_TITLES[view] || "Kumo";
    titleEl.classList.remove("title-swap");
    void titleEl.offsetWidth;
    titleEl.classList.add("title-swap");
  }

  // Close mobile sidebar
  document.getElementById("sidebar").classList.remove("open");
  document.getElementById("sidebarOverlay").classList.remove("show");

  if (_navTransitionTimer) {
    clearTimeout(_navTransitionTimer);
    _navTransitionTimer = null;
  }

  const finishSwitch = () => {
    document.querySelectorAll(".view-section").forEach((sec) => {
      sec.classList.remove("active", "leaving");
    });
    if (nextSec) {
      nextSec.classList.add("active");
    }
    window.scrollTo({ top: 0, behavior: "smooth" });
    loadActiveView();
  };

  if (prevSec && prevSec !== nextSec && prevSec.classList.contains("active")) {
    prevSec.classList.remove("active");
    prevSec.classList.add("leaving");
    _navTransitionTimer = setTimeout(finishSwitch, 130);
  } else {
    finishSwitch();
  }
}

function loadActiveView() {
  switch (AppState.activeView) {
    case "overview": loadOverview(); break;
    case "upload": loadUploadView(); break;
    case "historical": loadHistoricalView(); break;
    case "temperature": loadTemperatureView(); break;
    case "rainfall": loadRainfallView(); break;
    case "humidity-wind": loadHumidityWindView(); break;
    case "predictions": loadPredictionsView(); break;
    case "models": loadModelsView(); break;
    case "chatbot": loadChatHistory(); break;
    case "reports": loadReportsView(); break;
    default: break;
  }
}

async function loadReportsView() {
  const listEl = document.getElementById("reportsList");
  if (!listEl) return;
  try {
    const data = await apiFetch("/api/reports");
    const reports = data.reports || [];
    if (!reports.length) {
      listEl.innerHTML = `<p class="text-muted" style="font-size:13px;">No PDF reports generated yet. Click <strong>Generate PDF Report</strong> above to create one.</p>`;
      return;
    }
    listEl.innerHTML = reports.map((r) => `
      <div class="report-item">
        <div>
          <div style="font-weight:600; font-size:13px;" class="mono">${escapeHtml(r.filename)}</div>
          <div class="text-muted" style="font-size:11.5px;">${(r.size_bytes / 1024).toFixed(1)} KB · Local PDF</div>
        </div>
        <a class="btn btn-sm" href="${escapeHtml(r.download_url)}">Download PDF</a>
      </div>
    `).join("");
  } catch (err) {
    listEl.innerHTML = `<div class="notice notice-danger">${escapeHtml(err.message)}</div>`;
  }
}

document.addEventListener("DOMContentLoaded", async () => {
  ThemeManager.init();

  const landingPage = document.getElementById("landingPage");
  const appShell = document.getElementById("appShell");

  function openDashboard() {
    if (landingPage) landingPage.style.display = "none";
    if (appShell) appShell.style.display = "flex";
    sessionStorage.setItem("kumo_entered", "1");
    loadActiveView();
  }

  function openLanding() {
    if (appShell) appShell.style.display = "none";
    if (landingPage) landingPage.style.display = "flex";
    sessionStorage.removeItem("kumo_entered");
  }

  ["getStartedBtn", "landingNavGetStarted", "landingBottomGetStarted"].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.addEventListener("click", openDashboard);
  });

  const brandHome = document.getElementById("sidebarBrandHome");
  if (brandHome) brandHome.addEventListener("click", openLanding);

  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => navigateTo(btn.dataset.view));
  });

  document.getElementById("quickUploadBtn").addEventListener("click", () => navigateTo("upload"));

  document.getElementById("resetAppBtn").addEventListener("click", async (e) => {
    if (!confirm("Reset the entire application? This will clear the active dataset, trained models, predictions, chat history, and generated PDF reports.")) {
      return;
    }
    const btn = e.currentTarget;
    btn.disabled = true;
    btn.textContent = "Resetting...";
    try {
      await apiFetch("/api/reset", { method: "POST" });
      AppState.activeLocation = "";
      Object.keys(AppState.charts).forEach((k) => destroyChart(k));
      toast("Application reset. Ready for a fresh CSV upload.");
      await refreshDatasetState();
      navigateTo("overview");
    } catch (err) {
      toast(err.message, true);
    } finally {
      btn.disabled = false;
      btn.textContent = "Reset App";
    }
  });

  const mobBtn = document.getElementById("mobileMenuBtn");
  const sidebar = document.getElementById("sidebar");
  const overlay = document.getElementById("sidebarOverlay");
  mobBtn.addEventListener("click", () => {
    sidebar.classList.toggle("open");
    overlay.classList.toggle("show");
  });
  overlay.addEventListener("click", () => {
    sidebar.classList.remove("open");
    overlay.classList.remove("show");
  });

  document.getElementById("globalLocationSelect").addEventListener("change", (e) => {
    AppState.activeLocation = e.target.value;
    loadActiveView();
  });

  document.getElementById("generatePdfBtn").addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    btn.disabled = true;
    btn.textContent = "Generating...";
    try {
      const res = await apiFetch("/api/reports/generate", { method: "POST" });
      toast("PDF report generated successfully.");
      await loadReportsView();
      window.open(res.download_url, "_blank");
    } catch (err) {
      toast(err.message, true);
    } finally {
      btn.disabled = false;
      btn.textContent = "Generate PDF Report";
    }
  });

  window.addEventListener("themechanged", () => {
    if (AppState.dataset && AppState.dataset.has_dataset) {
      loadActiveView();
    }
  });

  initUploadModule();
  initChatbotModule();
  initModelsModule();
  initPredictionsModule();

  await refreshDatasetState();
  if (sessionStorage.getItem("kumo_entered") === "1") {
    openDashboard();
  }
});
