/* Overview Dashboard Controller */

async function loadOverview() {
  const container = document.getElementById("overviewContent");
  if (!AppState.dataset || !AppState.dataset.has_dataset) {
    renderEmptyDatasetState("overviewContent");
    return;
  }

  try {
    const data = await apiFetch(`/api/analytics/overview${locationQuery()}`);
    const k = data.kpis || {};
    const cTemp = ThemeManager.cssVar("--color-temp") || "#f97316";
    const cTempSoft = ThemeManager.cssVar("--color-temp-soft") || "rgba(249,115,22,0.12)";
    const cRain = ThemeManager.cssVar("--color-rain") || "#0ea5e9";
    const cHum = ThemeManager.cssVar("--color-humidity") || "#0d9488";
    const cWind = ThemeManager.cssVar("--color-wind") || "#10b981";
    const cAccent = ThemeManager.cssVar("--accent") || "#2563eb";

    container.innerHTML = `
      <div class="kpi-grid">
        <div class="kpi-card"><div class="kpi-label">Avg Temperature</div><div class="kpi-value">${fmtNum(k.avg_temperature, 1, "°C")}</div><div class="kpi-meta">${k.total_records} records</div></div>
        <div class="kpi-card"><div class="kpi-label">Max Temperature</div><div class="kpi-value">${fmtNum(k.max_temperature, 1, "°C")}</div><div class="kpi-meta">Historical peak</div></div>
        <div class="kpi-card"><div class="kpi-label">Min Temperature</div><div class="kpi-value">${fmtNum(k.min_temperature, 1, "°C")}</div><div class="kpi-meta">Historical low</div></div>
        <div class="kpi-card"><div class="kpi-label">Total Rainfall</div><div class="kpi-value">${fmtNum(k.total_rainfall, 1, " mm")}</div><div class="kpi-meta">Cumulative total</div></div>
        <div class="kpi-card"><div class="kpi-label">Avg Humidity</div><div class="kpi-value">${fmtNum(k.avg_humidity, 1, "%")}</div><div class="kpi-meta">Relative moisture</div></div>
        <div class="kpi-card"><div class="kpi-label">Avg Wind Speed</div><div class="kpi-value">${fmtNum(k.avg_wind_speed, 1, " km/h")}</div><div class="kpi-meta">Mean surface wind</div></div>
      </div>

      <div class="chart-grid">
        <div class="chart-card"><div class="card-header"><div class="card-title">Temperature Over Time</div><span class="badge">°C</span></div><div class="chart-box"><canvas id="ovTempChart"></canvas></div></div>
        <div class="chart-card"><div class="card-header"><div class="card-title">Monthly Temperature Distribution</div><span class="badge">Avg</span></div><div class="chart-box"><canvas id="ovMonthlyTempChart"></canvas></div></div>
        <div class="chart-card"><div class="card-header"><div class="card-title">Rainfall Over Time</div><span class="badge">mm</span></div><div class="chart-box"><canvas id="ovRainChart"></canvas></div></div>
        <div class="chart-card"><div class="card-header"><div class="card-title">Monthly Rainfall Comparison</div><span class="badge">Total</span></div><div class="chart-box"><canvas id="ovMonthlyRainChart"></canvas></div></div>
        <div class="chart-card"><div class="card-header"><div class="card-title">Humidity Trends</div><span class="badge">%</span></div><div class="chart-box"><canvas id="ovHumChart"></canvas></div></div>
        <div class="chart-card"><div class="card-header"><div class="card-title">Wind Speed Trends</div><span class="badge">km/h</span></div><div class="chart-box"><canvas id="ovWindChart"></canvas></div></div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">Automatically Generated Historical Insights</div>
            <div class="card-subtitle">Derived strictly from your active CSV dataset</div>
          </div>
        </div>
        <div class="insights-grid">
          ${(data.insights || []).length ? data.insights.map((ins) => `
            <div class="insight-item">
              <div class="insight-cat">${escapeHtml(ins.category)}</div>
              <div class="insight-title">${escapeHtml(ins.title)}</div>
              <div class="insight-text">${escapeHtml(ins.text)}</div>
            </div>
          `).join("") : `<p class="text-muted">No automated insights available for this dataset.</p>`}
        </div>
      </div>
    `;

    if (data.temperature_series.length) {
      renderChart("ovTemp", "ovTempChart", {
        type: "line",
        data: {
          labels: data.temperature_series.map((p) => p.date),
          datasets: [{ label: "Temperature (°C)", data: data.temperature_series.map((p) => p.value), borderColor: cTemp, backgroundColor: cTempSoft, borderWidth: 2, pointRadius: 0, fill: true, tension: 0.25 }],
        },
        options: { scales: { x: { ticks: { maxTicksLimit: 8 } }, y: {} } },
      });
    }

    if (data.monthly_temperature.length) {
      renderChart("ovMonthlyTemp", "ovMonthlyTempChart", {
        type: "bar",
        data: {
          labels: data.monthly_temperature.map((m) => m.month),
          datasets: [{ label: "Avg Temp (°C)", data: data.monthly_temperature.map((m) => m.avg), backgroundColor: cTemp, borderRadius: 6 }],
        },
        options: { scales: { x: { grid: { display: false } }, y: {} } },
      });
    }

    if (data.rainfall_series.length) {
      renderChart("ovRain", "ovRainChart", {
        type: "bar",
        data: {
          labels: data.rainfall_series.map((p) => p.date),
          datasets: [{ label: "Rainfall (mm)", data: data.rainfall_series.map((p) => p.value), backgroundColor: cRain }],
        },
        options: { scales: { x: { ticks: { maxTicksLimit: 8 }, grid: { display: false } }, y: { beginAtZero: true } } },
      });
    }

    if (data.monthly_rainfall.length) {
      renderChart("ovMonthlyRain", "ovMonthlyRainChart", {
        type: "bar",
        data: {
          labels: data.monthly_rainfall.map((m) => m.month),
          datasets: [{ label: "Total Rainfall (mm)", data: data.monthly_rainfall.map((m) => m.total), backgroundColor: cAccent, borderRadius: 6 }],
        },
        options: { scales: { x: { grid: { display: false } }, y: { beginAtZero: true } } },
      });
    }

    if (data.humidity_series.length) {
      renderChart("ovHum", "ovHumChart", {
        type: "line",
        data: {
          labels: data.humidity_series.map((p) => p.date),
          datasets: [{ label: "Humidity (%)", data: data.humidity_series.map((p) => p.value), borderColor: cHum, borderWidth: 1.8, pointRadius: 0, tension: 0.25 }],
        },
        options: { scales: { x: { ticks: { maxTicksLimit: 8 } }, y: { beginAtZero: true, max: 100 } } },
      });
    }

    if (data.wind_series.length) {
      renderChart("ovWind", "ovWindChart", {
        type: "line",
        data: {
          labels: data.wind_series.map((p) => p.date),
          datasets: [{ label: "Wind Speed (km/h)", data: data.wind_series.map((p) => p.value), borderColor: cWind, borderWidth: 1.8, pointRadius: 0, tension: 0.25 }],
        },
        options: { scales: { x: { ticks: { maxTicksLimit: 8 } }, y: { beginAtZero: true } } },
      });
    }
  } catch (err) {
    container.innerHTML = `<div class="notice notice-danger">${escapeHtml(err.message)}</div>`;
  }
}
