/* CSV Upload, Drag-and-Drop, Quality Report, Manual Column Mapping & Preview */

function initUploadModule() {
  const dropzone = document.getElementById("csvDropzone");
  const input = document.getElementById("csvFileInput");
  const delBtn = document.getElementById("deleteDatasetBtn");

  dropzone.addEventListener("click", () => input.click());
  dropzone.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") input.click();
  });

  ["dragenter", "dragover"].forEach((ev) => {
    dropzone.addEventListener(ev, (e) => {
      e.preventDefault();
      dropzone.classList.add("dragover");
    });
  });

  ["dragleave", "drop"].forEach((ev) => {
    dropzone.addEventListener(ev, (e) => {
      e.preventDefault();
      dropzone.classList.remove("dragover");
    });
  });

  dropzone.addEventListener("drop", (e) => {
    const file = e.dataTransfer.files && e.dataTransfer.files[0];
    if (file) uploadCsvFile(file);
  });

  input.addEventListener("change", () => {
    if (input.files && input.files[0]) uploadCsvFile(input.files[0]);
    input.value = "";
  });

  delBtn.addEventListener("click", async () => {
    if (!confirm("Delete the active dataset and all trained models?")) return;
    try {
      await apiFetch("/api/dataset", { method: "DELETE" });
      toast("Dataset and trained models deleted.");
      await refreshDatasetState();
      loadUploadView();
    } catch (err) {
      toast(err.message, true);
    }
  });
}

function uploadCsvFile(file) {
  if (!file.name.toLowerCase().endsWith(".csv")) {
    toast("Please select a valid .csv file.", true);
    return;
  }

  const wrap = document.getElementById("uploadProgressWrap");
  const fill = document.getElementById("uploadProgressFill");
  const msg = document.getElementById("uploadStatusMsg");

  wrap.style.display = "block";
  fill.style.width = "15%";
  msg.textContent = `Uploading, analysing, and training ML models for ${file.name}...`;

  const formData = new FormData();
  formData.append("file", file);

  const xhr = new XMLHttpRequest();
  xhr.open("POST", "/api/upload", true);

  xhr.upload.onprogress = (ev) => {
    if (ev.lengthComputable) {
      const pct = Math.min(85, Math.round((ev.loaded / ev.total) * 85));
      fill.style.width = pct + "%";
    }
  };

  xhr.onload = async () => {
    let data = {};
    try { data = JSON.parse(xhr.responseText); } catch (_) {}
    if (xhr.status >= 200 && xhr.status < 300) {
      fill.style.width = "100%";
      msg.textContent = `Processed ${data.dataset.total_records} valid records from ${data.dataset.filename}. Redirecting to dashboard...`;
      toast("Dataset uploaded and validated successfully.");
      await refreshDatasetState();
      setTimeout(() => {
        wrap.style.display = "none";
        navigateTo("overview");
      }, 450);
    } else {
      fill.style.width = "0%";
      msg.textContent = data.error || "Upload failed.";
      toast(data.error || "Upload failed.", true);
      setTimeout(() => { wrap.style.display = "none"; }, 900);
    }
  };

  xhr.onerror = () => {
    wrap.style.display = "none";
    msg.textContent = "Network error while uploading CSV.";
    toast("Network error while uploading CSV.", true);
  };

  xhr.send(formData);
}

async function loadUploadView() {
  const qEl = document.getElementById("datasetQualityContainer");
  const mEl = document.getElementById("columnMappingContainer");
  const pEl = document.getElementById("datasetPreviewContainer");

  if (!AppState.dataset || !AppState.dataset.has_dataset) {
    qEl.innerHTML = "";
    mEl.innerHTML = "";
    pEl.innerHTML = "";
    return;
  }

  const ds = AppState.dataset;
  const qr = ds.quality_report || {};
  const warnings = (qr.warnings || []).map((w) => `<div class="notice notice-warning mt-12">${escapeHtml(w)}</div>`).join("");

  qEl.innerHTML = `
    <div class="card">
      <div class="card-header">
        <div>
          <div class="card-title">Dataset Quality Report</div>
          <div class="card-subtitle">${escapeHtml(ds.filename)} · ${escapeHtml(ds.date_range?.start || "N/A")} to ${escapeHtml(ds.date_range?.end || "N/A")} (${escapeHtml(qr.inferred_frequency || "unknown")} frequency)</div>
        </div>
        <span class="badge ${qr.completeness_score >= 90 ? "badge-success" : "badge-warning"}">${escapeHtml(qr.completeness_score)}% complete</span>
      </div>
      <div class="quality-grid">
        <div class="meta-box"><div class="k">Raw Rows</div><div class="v">${qr.raw_rows ?? 0}</div></div>
        <div class="meta-box"><div class="k">Valid Rows</div><div class="v">${qr.cleaned_rows ?? 0}</div></div>
        <div class="meta-box"><div class="k">Duplicates Removed</div><div class="v">${qr.duplicate_records ?? 0}</div></div>
        <div class="meta-box"><div class="k">Invalid Dates</div><div class="v">${qr.invalid_dates ?? 0}</div></div>
        <div class="meta-box"><div class="k">Missing Intervals</div><div class="v">${qr.missing_time_intervals ?? 0}</div></div>
        <div class="meta-box"><div class="k">Units</div><div class="v">${escapeHtml(ds.units?.temperature || "°C")} / ${escapeHtml(ds.units?.rainfall || "mm")}</div></div>
      </div>
      ${warnings}
    </div>
  `;

  // Manual column mapping panel
  const rawCols = ds.columns_raw || [];
  const mapping = (ds.column_mapping && ds.column_mapping.mapping) || {};
  const conf = (ds.column_mapping && ds.column_mapping.confidence) || {};
  const labels = ds.field_labels || {};
  const fields = ds.canonical_fields || Object.keys(labels);

  mEl.innerHTML = `
    <div class="card">
      <div class="card-header">
        <div>
          <div class="card-title">Intelligent Column Mapping</div>
          <div class="card-subtitle">Review auto-detected fields or override mappings manually, then apply.</div>
        </div>
        <button class="btn btn-primary btn-sm" id="applyMappingBtn" type="button">Apply Mapping</button>
      </div>
      <div class="mapping-grid">
        ${fields.map((f) => {
          const cur = mapping[f] || "__none__";
          const cScore = conf[f] !== undefined ? `${Math.round(conf[f] * 100)}%` : "unmapped";
          return `
            <div class="mapping-row">
              <label>
                <span>${escapeHtml(labels[f] || f)}</span>
                <span class="badge">${escapeHtml(cScore)}</span>
              </label>
              <select class="manual-map-select" data-field="${escapeHtml(f)}">
                <option value="__none__">— Not mapped —</option>
                ${rawCols.map((rc) => `<option value="${escapeHtml(rc)}" ${rc === cur ? "selected" : ""}>${escapeHtml(rc)}</option>`).join("")}
              </select>
            </div>
          `;
        }).join("")}
      </div>
    </div>
  `;

  document.getElementById("applyMappingBtn").addEventListener("click", async () => {
    const overrides = {};
    document.querySelectorAll(".manual-map-select").forEach((sel) => {
      overrides[sel.dataset.field] = sel.value;
    });
    try {
      await apiFetch("/api/dataset/remap", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ manual_mapping: overrides }),
      });
      toast("Column mapping updated and dataset reprocessed.");
      await refreshDatasetState();
      loadUploadView();
    } catch (err) {
      toast(err.message, true);
    }
  });

  // Preview first 20 records
  try {
    const preview = await apiFetch("/api/dataset/preview?limit=20");
    const cols = preview.columns || [];
    const rows = preview.rows || [];
    pEl.innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">Dataset Preview (First ${rows.length} of ${preview.total_records} records)</div>
            <div class="card-subtitle">Cleaned, standardized values stored locally</div>
          </div>
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr>${cols.map((c) => `<th>${escapeHtml(c)}</th>`).join("")}</tr></thead>
            <tbody>
              ${rows.map((r) => `<tr>${cols.map((c) => `<td>${r[c] === null || r[c] === undefined ? "—" : escapeHtml(r[c])}</td>`).join("")}</tr>`).join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;
  } catch (err) {
    pEl.innerHTML = `<div class="notice notice-danger">${escapeHtml(err.message)}</div>`;
  }
}
