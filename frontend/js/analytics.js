/* Dedicated Analytics Views: Seasonal/Historical, Temperature, Rainfall, Humidity & Wind */

async function loadHistoricalView() {
  const el = document.getElementById("historicalContent");
  if (!AppState.dataset || !AppState.dataset.has_dataset) return renderEmptyDatasetState("historicalContent");

  try {
    const data = await apiFetch(`/api/analytics/seasonal${locationQuery()}`);
    if (!data.available) {
      el.innerHTML = `<div class="notice notice-warning">${escapeHtml(data.message)}</div>`;
      return;
    }

    const primary = ThemeManager.cssVar("--chart-primary") || "#0a0a0a";
    const secondary = ThemeManager.cssVar("--chart-secondary") || "#71717a";
    const seasons = data.seasons || [];
    const years = data.yearly_comparison || [];
    const atmos = data.atmospheric || {};

    el.innerHTML = `
      <div class="chart-grid">
        <div class="chart-card"><div class="card-header"><div class="card-title">Seasonal Temperature Profile</div><span class="badge">°C</span></div><div class="chart-box"><canvas id="seaTempChart"></canvas></div></div>
        <div class="chart-card"><div class="card-header"><div class="card-title">Seasonal Cumulative Rainfall</div><span class="badge">mm</span></div><div class="chart-box"><canvas id="seaRainChart"></canvas></div></div>
      </div>

      <div class="card mb-16">
        <div class="card-header"><div class="card-title">Seasonal Breakdown</div></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Season</th><th>Records</th><th>Avg Temp (°C)</th><th>Max Temp (°C)</th><th>Min Temp (°C)</th><th>Total Rain (mm)</th><th>Avg Humidity (%)</th><th>Avg Wind (km/h)</th></tr></thead>
            <tbody>
              ${seasons.map((s) => `
                <tr>
                  <td><strong>${escapeHtml(s.season)}</strong></td>
                  <td>${s.records}</td>
                  <td>${fmtNum(s.avg_temperature, 1)}</td>
                  <td>${fmtNum(s.max_temperature, 1)}</td>
                  <td>${fmtNum(s.min_temperature, 1)}</td>
                  <td>${fmtNum(s.total_rainfall, 1)}</td>
                  <td>${fmtNum(s.avg_humidity, 1)}</td>
                  <td>${fmtNum(s.avg_wind_speed, 1)}</td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>

      ${years.length ? `
        <div class="card mb-16">
          <div class="card-header"><div class="card-title">Year-over-Year Comparison</div></div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Year</th><th>Records</th><th>Avg Temp (°C)</th><th>Total Rain (mm)</th><th>Avg Humidity (%)</th><th>Avg Wind (km/h)</th></tr></thead>
              <tbody>
                ${years.map((y) => `
                  <tr>
                    <td><strong>${y.year}</strong></td>
                    <td>${y.records}</td>
                    <td>${fmtNum(y.avg_temperature, 2)}</td>
                    <td>${fmtNum(y.total_rainfall, 1)}</td>
                    <td>${fmtNum(y.avg_humidity, 1)}</td>
                    <td>${fmtNum(y.avg_wind_speed, 1)}</td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      ` : ""}

      ${Object.keys(atmos).length ? `
        <div class="kpi-grid">
          ${Object.values(atmos).map((a) => `
            <div class="kpi-card">
              <div class="kpi-label">${escapeHtml(a.label)}</div>
              <div class="kpi-value">${fmtNum(a.avg, 1)}</div>
              <div class="kpi-meta">Range: ${fmtNum(a.min, 1)} – ${fmtNum(a.max, 1)}</div>
            </div>
          `).join("")}
        </div>
      ` : ""}
    `;

    renderChart("seaTemp", "seaTempChart", {
      type: "bar",
      data: {
        labels: seasons.map((s) => s.season),
        datasets: [
          { label: "Avg Temp (°C)", data: seasons.map((s) => s.avg_temperature), backgroundColor: primary, borderRadius: 4 },
          { label: "Avg Humidity (%)", data: seasons.map((s) => s.avg_humidity), backgroundColor: secondary, borderRadius: 4 },
        ],
      },
      options: { scales: { x: { grid: { display: false } }, y: {} } },
    });

    renderChart("seaRain", "seaRainChart", {
      type: "bar",
      data: {
        labels: seasons.map((s) => s.season),
        datasets: [{ label: "Total Rainfall (mm)", data: seasons.map((s) => s.total_rainfall), backgroundColor: primary, borderRadius: 4 }],
      },
      options: { scales: { x: { grid: { display: false } }, y: { beginAtZero: true } } },
    });
  } catch (err) {
    el.innerHTML = `<div class="notice notice-danger">${escapeHtml(err.message)}</div>`;
  }
}

async function loadTemperatureView() {
  const el = document.getElementById("temperatureContent");
  if (!AppState.dataset || !AppState.dataset.has_dataset) return renderEmptyDatasetState("temperatureContent");

  try {
    const data = await apiFetch(`/api/analytics/temperature${locationQuery()}`);
    if (!data.available) {
      el.innerHTML = `<div class="notice notice-warning">${escapeHtml(data.message)}</div>`;
      return;
    }
    const s = data.summary;
    const primary = ThemeManager.cssVar("--chart-primary") || "#0a0a0a";
    const secondary = ThemeManager.cssVar("--chart-secondary") || "#71717a";

    el.innerHTML = `
      <div class="kpi-grid">
        <div class="kpi-card"><div class="kpi-label">Mean</div><div class="kpi-value">${fmtNum(s.avg, 1, "°C")}</div><div class="kpi-meta">Median: ${fmtNum(s.median, 1, "°C")}</div></div>
        <div class="kpi-card"><div class="kpi-label">Maximum</div><div class="kpi-value">${fmtNum(s.max, 1, "°C")}</div><div class="kpi-meta">Peak recorded</div></div>
        <div class="kpi-card"><div class="kpi-label">Minimum</div><div class="kpi-value">${fmtNum(s.min, 1, "°C")}</div><div class="kpi-meta">Lowest recorded</div></div>
        <div class="kpi-card"><div class="kpi-label">Avg Daily Variation</div><div class="kpi-value">${fmtNum(s.avg_daily_variation, 1, "°C")}</div><div class="kpi-meta">Std dev: ${fmtNum(s.std_dev, 2)}</div></div>
      </div>

      <div class="chart-grid-1">
        <div class="chart-card"><div class="card-header"><div class="card-title">Temperature Range Over Time</div><span class="badge">Avg / Max / Min</span></div><div class="chart-box tall"><canvas id="tempRangeChart"></canvas></div></div>
      </div>

      <div class="chart-grid">
        <div class="chart-card"><div class="card-header"><div class="card-title">Monthly Temperature Anomalies</div><span class="badge">Deviation from Mean</span></div><div class="chart-box"><canvas id="tempAnomChart"></canvas></div></div>
        <div class="chart-card"><div class="card-header"><div class="card-title">Yearly Average Temperature</div></div><div class="chart-box"><canvas id="tempYearlyChart"></canvas></div></div>
      </div>

      <div class="chart-grid">
        <div class="card">
          <div class="card-title mb-12">Hottest Recorded Days</div>
          <div class="table-wrap"><table><thead><tr><th>Date</th><th>Temperature (°C)</th></tr></thead><tbody>${(data.hottest_periods || []).map((r) => `<tr><td>${escapeHtml(r.date)}</td><td>${fmtNum(r.temperature, 2)}</td></tr>`).join("")}</tbody></table></div>
        </div>
        <div class="card">
          <div class="card-title mb-12">Coldest Recorded Days</div>
          <div class="table-wrap"><table><thead><tr><th>Date</th><th>Temperature (°C)</th></tr></thead><tbody>${(data.coldest_periods || []).map((r) => `<tr><td>${escapeHtml(r.date)}</td><td>${fmtNum(r.temperature, 2)}</td></tr>`).join("")}</tbody></table></div>
        </div>
      </div>
    `;

    const ts = data.time_series || [];
    const datasets = [{ label: "Avg Temp (°C)", data: ts.map((p) => p.temperature), borderColor: primary, borderWidth: 1.7, pointRadius: 0, tension: 0.2 }];
    if (ts.some((p) => p.temp_max !== null)) datasets.push({ label: "Max (°C)", data: ts.map((p) => p.temp_max), borderColor: secondary, borderDash: [4, 3], borderWidth: 1.1, pointRadius: 0 });
    if (ts.some((p) => p.temp_min !== null)) datasets.push({ label: "Min (°C)", data: ts.map((p) => p.temp_min), borderColor: secondary, borderDash: [2, 2], borderWidth: 1.1, pointRadius: 0 });
    renderChart("tempRange", "tempRangeChart", { type: "line", data: { labels: ts.map((p) => p.date), datasets }, options: { scales: { x: { ticks: { maxTicksLimit: 10 } }, y: {} } } });

    renderChart("tempAnom", "tempAnomChart", {
      type: "bar",
      data: {
        labels: (data.monthly || []).map((m) => m.month),
        datasets: [{ label: "Anomaly (°C)", data: (data.monthly || []).map((m) => m.anomaly), backgroundColor: (data.monthly || []).map((m) => (m.anomaly >= 0 ? primary : secondary)), borderRadius: 3 }],
      },
      options: { scales: { x: { grid: { display: false } }, y: {} } },
    });

    renderChart("tempYearly", "tempYearlyChart", {
      type: "line",
      data: {
        labels: (data.yearly || []).map((y) => y.year),
        datasets: [{ label: "Yearly Avg (°C)", data: (data.yearly || []).map((y) => y.avg), borderColor: primary, borderWidth: 2, tension: 0.2 }],
      },
      options: { scales: { x: { grid: { display: false } }, y: {} } },
    });
  } catch (err) {
    el.innerHTML = `<div class="notice notice-danger">${escapeHtml(err.message)}</div>`;
  }
}

async function loadRainfallView() {
  const el = document.getElementById("rainfallContent");
  if (!AppState.dataset || !AppState.dataset.has_dataset) return renderEmptyDatasetState("rainfallContent");

  try {
    const data = await apiFetch(`/api/analytics/rainfall${locationQuery()}`);
    if (!data.available) {
      el.innerHTML = `<div class="notice notice-warning">${escapeHtml(data.message)}</div>`;
      return;
    }
    const s = data.summary;
    const primary = ThemeManager.cssVar("--chart-primary") || "#0a0a0a";
    const secondary = ThemeManager.cssVar("--chart-secondary") || "#71717a";

    el.innerHTML = `
      <div class="kpi-grid">
        <div class="kpi-card"><div class="kpi-label">Total Rainfall</div><div class="kpi-value">${fmtNum(s.total, 1, " mm")}</div><div class="kpi-meta">Peak: ${fmtNum(s.max, 1, " mm")}</div></div>
        <div class="kpi-card"><div class="kpi-label">Avg per Record</div><div class="kpi-value">${fmtNum(s.avg, 2, " mm")}</div><div class="kpi-meta">Historical mean</div></div>
        <div class="kpi-card"><div class="kpi-label">Rainy Days</div><div class="kpi-value">${s.rainy_days}</div><div class="kpi-meta">${s.rainy_percentage}% of observations</div></div>
        <div class="kpi-card"><div class="kpi-label">Heavy Rain Events</div><div class="kpi-value">${s.heavy_rainfall_days}</div><div class="kpi-meta">≥ ${fmtNum(s.heavy_rainfall_threshold, 1, " mm")}</div></div>
      </div>

      <div class="chart-grid">
        <div class="chart-card"><div class="card-header"><div class="card-title">Monthly Rainfall Distribution</div><span class="badge">mm</span></div><div class="chart-box"><canvas id="rainMonthlyChart"></canvas></div></div>
        <div class="chart-card"><div class="card-header"><div class="card-title">Rainy vs Dry Days</div></div><div class="chart-box"><canvas id="rainSplitChart"></canvas></div></div>
      </div>

      <div class="card">
        <div class="card-header"><div class="card-title">Heaviest Rainfall Events</div></div>
        <div class="table-wrap"><table><thead><tr><th>Date</th><th>Rainfall (mm)</th></tr></thead><tbody>${(data.heavy_events || []).map((e) => `<tr><td>${escapeHtml(e.date)}</td><td>${fmtNum(e.rainfall, 2)}</td></tr>`).join("") || `<tr><td colspan="2">No measurable rainfall recorded.</td></tr>`}</tbody></table></div>
      </div>
    `;

    renderChart("rainMonthly", "rainMonthlyChart", {
      type: "bar",
      data: {
        labels: (data.monthly || []).map((m) => m.month),
        datasets: [{ label: "Total Rainfall (mm)", data: (data.monthly || []).map((m) => m.total), backgroundColor: primary, borderRadius: 4 }],
      },
      options: { scales: { x: { grid: { display: false } }, y: { beginAtZero: true } } },
    });

    renderChart("rainSplit", "rainSplitChart", {
      type: "doughnut",
      data: {
        labels: ["Rainy Days (>0.1 mm)", "Dry Days"],
        datasets: [{ data: [s.rainy_days, s.dry_days], backgroundColor: [primary, secondary], borderWidth: 0 }],
      },
      options: { cutout: "64%" },
    });
  } catch (err) {
    el.innerHTML = `<div class="notice notice-danger">${escapeHtml(err.message)}</div>`;
  }
}

async function loadHumidityWindView() {
  const el = document.getElementById("humidityWindContent");
  if (!AppState.dataset || !AppState.dataset.has_dataset) return renderEmptyDatasetState("humidityWindContent");

  try {
    const [hum, wind] = await Promise.all([
      apiFetch(`/api/analytics/humidity${locationQuery()}`),
      apiFetch(`/api/analytics/wind${locationQuery()}`),
    ]);

    if (!hum.available && !wind.available) {
      el.innerHTML = `<div class="notice notice-warning">Neither humidity nor wind speed data is available in the active dataset.</div>`;
      return;
    }

    const primary = ThemeManager.cssVar("--chart-primary") || "#0a0a0a";
    const secondary = ThemeManager.cssVar("--chart-secondary") || "#71717a";

    el.innerHTML = `
      <div class="kpi-grid">
        ${hum.available ? `
          <div class="kpi-card"><div class="kpi-label">Avg Humidity</div><div class="kpi-value">${fmtNum(hum.summary.avg, 1, "%")}</div><div class="kpi-meta">${fmtNum(hum.summary.min, 0)}% – ${fmtNum(hum.summary.max, 0)}%</div></div>
          <div class="kpi-card"><div class="kpi-label">Humidity–Temp Corr</div><div class="kpi-value">${fmtNum(hum.summary.temp_correlation, 2)}</div><div class="kpi-meta">Pearson r</div></div>
        ` : ""}
        ${wind.available ? `
          <div class="kpi-card"><div class="kpi-label">Avg Wind Speed</div><div class="kpi-value">${fmtNum(wind.summary.avg, 1, " km/h")}</div><div class="kpi-meta">Mean surface wind</div></div>
          <div class="kpi-card"><div class="kpi-label">Peak Wind Speed</div><div class="kpi-value">${fmtNum(wind.summary.max, 1, " km/h")}</div><div class="kpi-meta">Highest gust/obs</div></div>
        ` : ""}
      </div>

      <div class="chart-grid">
        ${hum.available ? `<div class="chart-card"><div class="card-header"><div class="card-title">Monthly Humidity Trends</div><span class="badge">%</span></div><div class="chart-box"><canvas id="hwHumMonthly"></canvas></div></div>` : ""}
        ${hum.available && (hum.humidity_vs_temperature || []).length ? `<div class="chart-card"><div class="card-header"><div class="card-title">Humidity vs Temperature</div></div><div class="chart-box"><canvas id="hwScatter"></canvas></div></div>` : ""}
        ${wind.available ? `<div class="chart-card"><div class="card-header"><div class="card-title">Wind Speed Distribution</div><span class="badge">km/h</span></div><div class="chart-box"><canvas id="hwWindDist"></canvas></div></div>` : ""}
        ${wind.available && (wind.directions || []).length ? `<div class="chart-card"><div class="card-header"><div class="card-title">Wind Direction Frequency</div></div><div class="chart-box"><canvas id="hwWindDir"></canvas></div></div>` : ""}
      </div>
    `;

    if (hum.available) {
      renderChart("hwHumMonthly", "hwHumMonthly", {
        type: "line",
        data: {
          labels: (hum.monthly || []).map((m) => m.month),
          datasets: [{ label: "Avg Humidity (%)", data: (hum.monthly || []).map((m) => m.avg), borderColor: primary, borderWidth: 2, tension: 0.25 }],
        },
        options: { scales: { x: { grid: { display: false } }, y: { beginAtZero: true, max: 100 } } },
      });
      if ((hum.humidity_vs_temperature || []).length) {
        renderChart("hwScatter", "hwScatter", {
          type: "scatter",
          data: {
            datasets: [{ label: "Temp vs Humidity", data: hum.humidity_vs_temperature, backgroundColor: primary, pointRadius: 3 }],
          },
          options: { scales: { x: { title: { display: true, text: "Temperature (°C)" } }, y: { title: { display: true, text: "Humidity (%)" } } } },
        });
      }
    }

    if (wind.available) {
      renderChart("hwWindDist", "hwWindDist", {
        type: "bar",
        data: {
          labels: (wind.distribution || []).map((d) => d.label),
          datasets: [{ label: "Frequency", data: (wind.distribution || []).map((d) => d.count), backgroundColor: secondary, borderRadius: 4 }],
        },
        options: { scales: { x: { grid: { display: false } }, y: { beginAtZero: true } } },
      });
      if ((wind.directions || []).length) {
        renderChart("hwWindDir", "hwWindDir", {
          type: "radar",
          data: {
            labels: wind.directions.map((d) => d.direction),
            datasets: [{ label: "Direction Count", data: wind.directions.map((d) => d.count), borderColor: primary, backgroundColor: ThemeManager.cssVar("--chart-fill"), borderWidth: 1.8 }],
          },
          options: {},
        });
      }
    }
  } catch (err) {
    el.innerHTML = `<div class="notice notice-danger">${escapeHtml(err.message)}</div>`;
  }
}
