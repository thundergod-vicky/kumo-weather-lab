/* Machine Learning Models Training, Comparison, Evaluation & Feature Importance */

let selectedModelTarget = null;

function initModelsModule() {
  const btn = document.getElementById("trainModelsBtn");
  btn.addEventListener("click", async () => {
    if (!AppState.dataset || !AppState.dataset.has_dataset) {
      toast("Please upload a weather dataset first.", true);
      navigateTo("upload");
      return;
    }
    btn.disabled = true;
    btn.textContent = "Training Models...";
    try {
      await apiFetch("/api/models/train", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ location: AppState.activeLocation || null }),
      });
      toast("Models trained and evaluated chronologically.");
      await refreshDatasetState();
      await loadModelsView();
    } catch (err) {
      toast(err.message, true);
    } finally {
      btn.disabled = false;
      btn.textContent = "Train Models";
    }
  });
}

async function loadModelsView() {
  const el = document.getElementById("modelsContent");
  if (!AppState.dataset || !AppState.dataset.has_dataset) return renderEmptyDatasetState("modelsContent");

  try {
    const data = await apiFetch("/api/models/performance");
    if (!data.models_trained) {
      el.innerHTML = `
        <div class="empty-state">
          <h3>Training machine learning models automatically...</h3>
          <p>Running chronological 80/20 evaluation across Random Forest, Gradient Boosting, Linear Regression, and Decision Tree.</p>
        </div>
      `;
      try {
        await apiFetch("/api/models/train", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ location: AppState.activeLocation || null }),
        });
        await refreshDatasetState();
        return await loadModelsView();
      } catch (trainErr) {
        el.innerHTML = `<div class="notice notice-warning">${escapeHtml(trainErr.message)}</div>`;
        return;
      }
    }

    const targets = data.targets || {};
    const targetKeys = Object.keys(targets);
    if (!selectedModelTarget || !targets[selectedModelTarget]) {
      selectedModelTarget = targetKeys[0];
    }

    const active = targets[selectedModelTarget];
    const primary = ThemeManager.cssVar("--chart-primary") || "#0a0a0a";
    const secondary = ThemeManager.cssVar("--chart-secondary") || "#71717a";
    const clf = data.classification;

    el.innerHTML = `
      <div class="meta-strip">
        <div class="meta-box"><div class="k">Last Trained</div><div class="v">${escapeHtml((data.trained_at || "").replace("T", " ").replace("Z", ""))}</div></div>
        <div class="meta-box"><div class="k">Daily Observations</div><div class="v">${data.daily_records}</div></div>
        <div class="meta-box"><div class="k">Supported Horizons</div><div class="v">${(data.supported_horizons || []).join("d, ")}d</div></div>
        <div class="meta-box"><div class="k">Trained Targets</div><div class="v">${targetKeys.length}${clf ? " + Classifier" : ""}</div></div>
      </div>

      <div class="card mb-16">
        <div class="card-header">
          <div>
            <div class="card-title">Model Evaluation Summary (Unseen Chronological Test Split)</div>
            <div class="card-subtitle">Best model per target is selected by lowest validation RMSE</div>
          </div>
          <select id="modelTargetSelect" aria-label="Select target variable">
            ${targetKeys.map((k) => `<option value="${escapeHtml(k)}" ${k === selectedModelTarget ? "selected" : ""}>${escapeHtml(targets[k].label)}</option>`).join("")}
          </select>
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Target</th><th>Model Algorithm</th><th>Train</th><th>Test</th><th>MAE</th><th>RMSE</th><th>R²</th><th>Status</th></tr></thead>
            <tbody>
              ${(data.comparison_table || []).filter((r) => r.target === selectedModelTarget).map((r) => `
                <tr>
                  <td>${escapeHtml(r.target_label)}</td>
                  <td><strong>${escapeHtml(r.model_name)}</strong></td>
                  <td>${r.training_records}</td>
                  <td>${r.testing_records}</td>
                  <td>${fmtNum(r.mae, 3)}</td>
                  <td>${fmtNum(r.rmse, 3)}</td>
                  <td>${r.r2 !== null ? fmtNum(r.r2, 3) : "—"}</td>
                  <td>${r.is_selected ? `<span class="badge badge-accent">Selected</span>` : `<span class="badge">Evaluated</span>`}</td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="chart-grid">
        <div class="chart-card"><div class="card-header"><div class="card-title">Actual vs Predicted (${escapeHtml(active.label)})</div><span class="badge">${escapeHtml(active.selected_model)}</span></div><div class="chart-box"><canvas id="mlActualPredChart"></canvas></div></div>
        <div class="chart-card"><div class="card-header"><div class="card-title">Prediction Error Distribution</div><span class="badge">Residuals</span></div><div class="chart-box"><canvas id="mlErrDistChart"></canvas></div></div>
      </div>

      <div class="chart-grid">
        <div class="chart-card"><div class="card-header"><div class="card-title">RMSE Model Comparison</div><span class="badge">Lower is better</span></div><div class="chart-box"><canvas id="mlCompareChart"></canvas></div></div>
        <div class="card">
          <div class="card-header"><div><div class="card-title">Feature Importance</div><div class="card-subtitle">Top historical drivers for ${escapeHtml(active.label)}</div></div></div>
          <div class="feat-list">
            ${(active.feature_importance || []).slice(0, 8).map((f) => {
              const pct = Math.min(100, Math.round((f.importance / (active.feature_importance[0]?.importance || 1)) * 100));
              return `
                <div class="feat-item">
                  <div class="feat-head"><span class="feat-name">${escapeHtml(f.feature)}</span><span class="feat-val">${(f.importance * 100).toFixed(1)}%</span></div>
                  <div class="feat-bar-bg"><div class="feat-bar-fill" style="width:${pct}%;"></div></div>
                </div>
              `;
            }).join("") || `<p class="text-muted">Feature importance unavailable for this estimator.</p>`}
          </div>
        </div>
      </div>

      ${clf ? `
        <div class="card mt-16">
          <div class="card-header">
            <div><div class="card-title">Weather Condition Classification — ${escapeHtml(clf.selected_model)}</div><div class="card-subtitle">Accuracy ${(clf.metrics.accuracy * 100).toFixed(1)}% · Precision ${(clf.metrics.precision * 100).toFixed(1)}% · Recall ${(clf.metrics.recall * 100).toFixed(1)}% · F1 ${clf.metrics.f1_score.toFixed(3)}</div></div>
            <span class="badge badge-success">Trained</span>
          </div>
          <div class="table-wrap">
            <table class="cm-table">
              <thead><tr><th>Actual \\ Pred</th>${clf.metrics.labels.map((l) => `<th>${escapeHtml(l)}</th>`).join("")}</tr></thead>
              <tbody>
                ${clf.metrics.confusion_matrix.map((row, i) => `
                  <tr><th>${escapeHtml(clf.metrics.labels[i])}</th>${row.map((val, j) => `<td class="${i === j ? "cm-diag" : ""}">${val}</td>`).join("")}</tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      ` : ""}
    `;

    document.getElementById("modelTargetSelect").addEventListener("change", (e) => {
      selectedModelTarget = e.target.value;
      loadModelsView();
    });

    const avp = active.actual_vs_predicted || [];
    renderChart("mlActualPred", "mlActualPredChart", {
      type: "line",
      data: {
        labels: avp.map((x) => x.date),
        datasets: [
          { label: "Actual", data: avp.map((x) => x.actual), borderColor: primary, borderWidth: 1.8, pointRadius: 0, tension: 0.2 },
          { label: "Predicted", data: avp.map((x) => x.predicted), borderColor: secondary, borderDash: [5, 3], borderWidth: 1.8, pointRadius: 0, tension: 0.2 },
        ],
      },
      options: { scales: { x: { ticks: { maxTicksLimit: 8 } }, y: {} } },
    });

    const errD = active.error_distribution || [];
    renderChart("mlErrDist", "mlErrDistChart", {
      type: "bar",
      data: {
        labels: errD.map((e) => e.bin),
        datasets: [{ label: "Count", data: errD.map((e) => e.count), backgroundColor: primary, borderRadius: 3 }],
      },
      options: { scales: { x: { grid: { display: false }, ticks: { maxRotation: 30, font: { size: 10 } } }, y: { beginAtZero: true } } },
    });

    const cands = active.candidates || [];
    renderChart("mlCompare", "mlCompareChart", {
      type: "bar",
      data: {
        labels: cands.map((c) => c.model_name.replace(" Regressor", "")),
        datasets: [{ label: `RMSE (${active.unit})`, data: cands.map((c) => c.rmse), backgroundColor: cands.map((c) => (c.is_selected ? primary : secondary)), borderRadius: 4 }],
      },
      options: { scales: { x: { grid: { display: false } }, y: { beginAtZero: true } } },
    });
  } catch (err) {
    el.innerHTML = `<div class="notice notice-danger">${escapeHtml(err.message)}</div>`;
  }
}
