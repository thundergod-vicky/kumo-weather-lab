/* Weather Predictions Dashboard Controller */

let activeHorizon = 7;

function initPredictionsModule() {
  document.querySelectorAll("#horizonGroup .horizon-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (btn.disabled) return;
      activeHorizon = Number(btn.dataset.horizon);
      document.querySelectorAll("#horizonGroup .horizon-btn").forEach((b) => b.classList.toggle("active", b === btn));
      // Automatically regenerate forecast when switching horizon
      document.getElementById("generatePredBtn").click();
    });
  });

  document.getElementById("generatePredBtn").addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    if (!AppState.dataset || !AppState.dataset.has_dataset) {
      toast("Upload a dataset first.", true);
      navigateTo("upload");
      return;
    }
    btn.disabled = true;
    btn.textContent = "Generating...";
    try {
      await apiFetch("/api/predictions/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ horizon_days: activeHorizon, location: AppState.activeLocation || null }),
      });
      toast(`Generated ${activeHorizon}-day ML weather estimates.`);
      await loadPredictionsView();
    } catch (err) {
      toast(err.message, true);
    } finally {
      btn.disabled = false;
      btn.textContent = "Generate Predictions";
    }
  });
}

async function loadPredictionsView() {
  const el = document.getElementById("predictionsContent");
  if (!AppState.dataset || !AppState.dataset.has_dataset) return renderEmptyDatasetState("predictionsContent");

  try {
    const [modelsInfo, preds] = await Promise.all([
      apiFetch("/api/models"),
      apiFetch("/api/predictions"),
    ]);

    const supported = modelsInfo.supported_horizons || [1];
    document.querySelectorAll("#horizonGroup .horizon-btn").forEach((btn) => {
      const h = Number(btn.dataset.horizon);
      btn.disabled = !modelsInfo.models_trained || !supported.includes(h);
      if (btn.disabled && h === activeHorizon) {
        activeHorizon = supported[0];
      }
      btn.classList.toggle("active", Number(btn.dataset.horizon) === activeHorizon);
    });

    if (!modelsInfo.models_trained) {
      el.innerHTML = `
        <div class="empty-state">
          <h3>Preparing models &amp; forecasts automatically...</h3>
          <p>Training Scikit-learn models on your dataset and generating your first forecast.</p>
        </div>
      `;
      try {
        await apiFetch("/api/models/train", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ location: AppState.activeLocation || null }),
        });
        await refreshDatasetState();
        return await loadPredictionsView();
      } catch (err) {
        el.innerHTML = `<div class="notice notice-warning">${escapeHtml(err.message)}</div>`;
        return;
      }
    }

    if (!preds.has_predictions) {
      el.innerHTML = `
        <div class="empty-state">
          <h3>Generating weather predictions automatically...</h3>
          <p>Running recursive multi-step forecasting (${activeHorizon}-day horizon).</p>
        </div>
      `;
      try {
        await apiFetch("/api/predictions/generate", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ horizon_days: supported.includes(activeHorizon) ? activeHorizon : supported[0], location: AppState.activeLocation || null }),
        });
        return await loadPredictionsView();
      } catch (err) {
        el.innerHTML = `<div class="notice notice-warning">${escapeHtml(err.message)}</div>`;
        return;
      }
    }

    const targets = preds.targets || {};
    const histTail = preds.historical_tail || {};
    const ds = AppState.dataset;
    const primary = ThemeManager.cssVar("--chart-primary") || "#0a0a0a";
    const predColor = ThemeManager.cssVar("--chart-pred") || "#3f3f46";
    const bandFill = ThemeManager.cssVar("--chart-band") || "rgba(63,63,70,0.12)";

    const cardDefs = [
      ["temperature", "Predicted Temperature"],
      ["temp_max", "Predicted Max Temp"],
      ["temp_min", "Predicted Min Temp"],
      ["rainfall", "Predicted Rainfall"],
      ["humidity", "Predicted Humidity"],
      ["wind_speed", "Predicted Wind Speed"],
    ].filter(([k]) => targets[k]);

    el.innerHTML = `
      <div class="notice notice-warning mb-16">${escapeHtml(preds.disclaimer || "")}</div>

      <div class="meta-strip">
        <div class="meta-box"><div class="k">Dataset Location</div><div class="v">${escapeHtml(AppState.activeLocation && AppState.activeLocation !== "__all__" ? AppState.activeLocation : ds.primary_location || "Unspecified")}</div></div>
        <div class="meta-box"><div class="k">Historical Range</div><div class="v">${escapeHtml(ds.date_range?.start || "N/A")} → ${escapeHtml(ds.date_range?.end || "N/A")}</div></div>
        <div class="meta-box"><div class="k">Total Observations</div><div class="v">${ds.total_records}</div></div>
        <div class="meta-box"><div class="k">Last Model Training</div><div class="v">${escapeHtml((modelsInfo.trained_at || "").slice(0, 10))}</div></div>
      </div>

      <div class="kpi-grid">
        ${cardDefs.map(([k, title]) => {
          const fc = targets[k].forecasts[0];
          return `
            <div class="kpi-card">
              <div class="kpi-label">${escapeHtml(title)}</div>
              <div class="kpi-value">${fmtNum(fc.predicted, 1, " " + targets[k].unit)}</div>
              <div class="kpi-meta">Day 1 (${escapeHtml(fc.date)}) · Hist. avg: ${fmtNum(fc.historical_monthly_avg, 1)}</div>
            </div>
          `;
        }).join("")}
        ${preds.predicted_condition ? `
          <div class="kpi-card">
            <div class="kpi-label">Predicted Condition</div>
            <div class="kpi-value" style="font-size:20px;">${escapeHtml(preds.predicted_condition.condition)}</div>
            <div class="kpi-meta">${escapeHtml(preds.predicted_condition.date)} · RF Classifier</div>
          </div>
        ` : ""}
      </div>

      <div class="chart-grid">
        ${targets.temperature ? `<div class="chart-card"><div class="card-header"><div class="card-title">Historical vs Predicted Temperature</div><span class="badge">Solid: Actual · Dashed: ML</span></div><div class="chart-box"><canvas id="predTempChart"></canvas></div></div>` : ""}
        ${targets.rainfall ? `<div class="chart-card"><div class="card-header"><div class="card-title">Historical vs Predicted Rainfall</div><span class="badge">mm</span></div><div class="chart-box"><canvas id="predRainChart"></canvas></div></div>` : ""}
        ${targets.humidity ? `<div class="chart-card"><div class="card-header"><div class="card-title">Humidity Projection</div><span class="badge">%</span></div><div class="chart-box"><canvas id="predHumChart"></canvas></div></div>` : ""}
        ${targets.wind_speed ? `<div class="chart-card"><div class="card-header"><div class="card-title">Wind Speed Projection</div><span class="badge">km/h</span></div><div class="chart-box"><canvas id="predWindChart"></canvas></div></div>` : ""}
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">Forecast Table vs Historical Monthly Averages</div>
            <div class="card-subtitle">Approximate 80% uncertainty intervals estimated from validation residuals</div>
          </div>
          <select id="predTableTarget">
            ${Object.keys(targets).map((k) => `<option value="${escapeHtml(k)}">${escapeHtml(targets[k].label)} (${escapeHtml(targets[k].unit)})</option>`).join("")}
          </select>
        </div>
        <div id="predTableWrap" class="table-wrap"></div>
      </div>
    `;

    function buildForecastChart(key, canvasId, targetKey, fillBand = false) {
      if (!targets[targetKey]) return;
      const tail = (histTail[targetKey] || []).slice(-16);
      const fcs = targets[targetKey].forecasts || [];
      const labels = tail.map((x) => x.date).concat(fcs.map((x) => x.date));
      const histData = tail.map((x) => x.value).concat(fcs.map(() => null));
      const bridge = tail.length ? tail[tail.length - 1].value : null;
      const predData = tail.map((_, idx) => (idx === tail.length - 1 ? bridge : null)).concat(fcs.map((x) => x.predicted));
      const datasets = [
        { label: "Historical", data: histData, borderColor: primary, borderWidth: 1.8, pointRadius: 0, tension: 0.25 },
        { label: "ML Estimate", data: predData, borderColor: predColor, borderDash: [5, 4], borderWidth: 2, pointRadius: 2.5, tension: 0.25 },
      ];
      if (fillBand) {
        const low = tail.map(() => null).concat(fcs.map((x) => x.lower_bound));
        const high = tail.map(() => null).concat(fcs.map((x) => x.upper_bound));
        datasets.push({ label: "Upper (~80%)", data: high, borderColor: "transparent", backgroundColor: bandFill, pointRadius: 0, fill: "+1" });
        datasets.push({ label: "Lower (~80%)", data: low, borderColor: "transparent", pointRadius: 0, fill: false });
      }
      renderChart(key, canvasId, { type: "line", data: { labels, datasets }, options: { scales: { x: { ticks: { maxTicksLimit: 9 } }, y: {} } } });
    }

    buildForecastChart("predTemp", "predTempChart", "temperature", true);
    buildForecastChart("predRain", "predRainChart", "rainfall", false);
    buildForecastChart("predHum", "predHumChart", "humidity", true);
    buildForecastChart("predWind", "predWindChart", "wind_speed", false);

    function renderPredTable(tKey) {
      const info = targets[tKey];
      const wrap = document.getElementById("predTableWrap");
      wrap.innerHTML = `
        <table>
          <thead><tr><th>Date</th><th>ML Estimate (${escapeHtml(info.unit)})</th><th>Lower Bound</th><th>Upper Bound</th><th>Historical Monthly Avg</th><th>Difference</th></tr></thead>
          <tbody>
            ${info.forecasts.map((f) => {
              const diff = f.predicted - f.historical_monthly_avg;
              return `<tr><td>${escapeHtml(f.date)}</td><td><strong>${fmtNum(f.predicted, 2)}</strong></td><td>${fmtNum(f.lower_bound, 2)}</td><td>${fmtNum(f.upper_bound, 2)}</td><td>${fmtNum(f.historical_monthly_avg, 2)}</td><td>${diff >= 0 ? "+" : ""}${fmtNum(diff, 2)}</td></tr>`;
            }).join("")}
          </tbody>
        </table>
      `;
    }
    const sel = document.getElementById("predTableTarget");
    renderPredTable(sel.value);
    sel.addEventListener("change", () => renderPredTable(sel.value));
  } catch (err) {
    el.innerHTML = `<div class="notice notice-danger">${escapeHtml(err.message)}</div>`;
  }
}
