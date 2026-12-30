<div align="center">

<img src="frontend/assets/kumo-logo.svg" alt="Kumo Logo" width="96" height="96" />

# Kumo — Local Weather Lab

**AI-based historical weather analytics, leakage-free machine learning forecasting, and offline conversational chat — running 100% locally in Python.**

<p>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.10%20%7C%203.11%20%7C%203.12-2563eb?style=flat-square&logo=python&logoColor=white" />
  <img alt="Flask" src="https://img.shields.io/badge/Flask-3.x-0ea5e9?style=flat-square&logo=flask&logoColor=white" />
  <img alt="Scikit-Learn" src="https://img.shields.io/badge/Scikit--learn-ML%20Engine-7c3aed?style=flat-square&logo=scikitlearn&logoColor=white" />
  <img alt="Pandas" src="https://img.shields.io/badge/Pandas-Analytics-0d9488?style=flat-square&logo=pandas&logoColor=white" />
  <img alt="License" src="https://img.shields.io/badge/License-MIT-10b981?style=flat-square" />
  <img alt="Offline First" src="https://img.shields.io/badge/External%20APIs-None-f97316?style=flat-square" />
</p>

[Quick Start](#-quick-start) · [Screenshots](#-screenshots) · [PDF Guide](docs/Kumo_End_to_End_Documentation.pdf) · [Architecture](#-architecture) · [CSV Template](#-csv-template-format) · [API Reference](#-api-reference) · [Contributing](CONTRIBUTING.md)

</div>

---

## ✨ Why Kumo?

Most weather dashboards rely on paid weather APIs or external LLMs. **Kumo** keeps the entire intelligence pipeline on your machine:

- **Zero External APIs** — No OpenAI, no Gemini, no Claude, no weather API keys, no MongoDB required.
- **Smart CSV Ingestion** — Drag-and-drop any historical weather CSV with auto column detection, manual mapping overrides, unit normalization (`°F → °C`, `in → mm`, `mph/m/s → km/h`), duplicate removal, outlier checks, and a downloadable template.
- **Leakage-Free Time-Series ML** — Strict chronological `80/20` train/test splits with causal lagged & rolling features. Compares **Random Forest**, **Gradient Boosting**, **Linear Regression**, **Decision Tree**, and a **Random Forest Classifier**.
- **Progressive Minimal UI** — Clean landing page, Light Mode default with Dark Mode toggle, airy semantic weather colors, and sidebar options that unlock automatically once you upload a dataset.
- **Offline AI Weather Assistant** — Ask natural-language questions (including follow-ups like *"How much?"* or *"Compare it with July"*) powered by TF-IDF, regex, fuzzy matching, Pandas, and your trained models.
- **Publication-Ready Reports** — One-click 13-section PDF reports with embedded Matplotlib charts and structured CSV exports.

> [!NOTE]
> All forecasts produced by Kumo are **historical-data-based machine learning estimates** derived solely from your uploaded CSV — **not** official live meteorological forecasts.

---

## 🚀 Quick Start

```bash
# 1. Clone the repository
git clone https://github.com/thundergod-vicky/kumo-weather-lab.git
cd kumo-weather-lab

# 2. Create & activate a virtual environment (Python 3.10–3.12 recommended)
python3 -m venv .venv
source .venv/bin/activate        # macOS / Linux
# .venv\Scripts\activate         # Windows (PowerShell / CMD)

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run locally
python app.py
```

Open **http://127.0.0.1:5050** in your browser *(port `5050` avoids macOS AirPlay Receiver on port `5000`)*.

Want to try it right away? Click **Get Started →**, then upload `sample_data/sample_historical_weather.csv`.

---

## 📸 Screenshots

> 📘 **Need a non-technical walkthrough for a presentation or viva?** Open the full illustrated guide: **[Kumo_End_to_End_Documentation.pdf](docs/Kumo_End_to_End_Documentation.pdf)**.

| Landing Page & Interactive Preview | Upload & Quality Report |
| :---: | :---: |
| ![Kumo Landing Page](docs/screenshots/01_landing_page.jpg) | ![Upload & Quality Report](docs/screenshots/03_upload_quality_report.jpg) |

| Historical Weather Overview | Machine Learning Models |
| :---: | :---: |
| ![Overview Dashboard](docs/screenshots/04_overview_dashboard.jpg) | ![ML Models Evaluation](docs/screenshots/05_ml_models.jpg) |

---

## 🏗 Architecture

```mermaid
flowchart LR
    U["CSV Upload / Browser UI"] --> F["Flask REST API (app.py)"]
    F --> C["CSV Processor & Column Mapper"]
    C --> A["Pandas & NumPy Analytics Engine"]
    C --> FE["Causal Feature Engineering"]
    FE --> ML["Scikit-learn Training & Evaluation"]
    ML --> P["Recursive Multi-Step Forecaster"]
    A --> CB["Local AI Chatbot (TF-IDF + Rules)"]
    P --> CB
    A --> PDF["ReportLab + Matplotlib PDF Generator"]
    ML --> PDF
```

---

## 📄 CSV Template Format

You can download the ready-to-fill CSV directly inside the app or via `GET /api/dataset/template`.

| Column | Required | Example | Accepted Units |
| :--- | :---: | :--- | :--- |
| `Date` | **Yes** | `2025-01-01` | ISO / common date formats |
| `Temperature` | Recommended | `18.5` | `°C` or `°F` (auto-converted) |
| `Max Temperature` | Optional | `23.0` | `°C` or `°F` |
| `Min Temperature` | Optional | `14.2` | `°C` or `°F` |
| `Humidity` | Optional | `62` | `%` (0–100) |
| `Rainfall` | Optional | `4.6` | `mm` or `in` (auto-converted) |
| `Wind Speed` | Optional | `11.4` | `km/h`, `mph`, or `m/s` |
| `Wind Direction` | Optional | `NE` or `45` | Compass label or degrees |
| `Atmospheric Pressure` | Optional | `1015.2` | `hPa` / `mb` |
| `Cloud Cover` | Optional | `25` | `%` |
| `Visibility` | Optional | `10.0` | `km` |
| `UV Index` | Optional | `5.2` | `0–20` |
| `Location` | Optional | `Your City` | Multi-location filtering supported |
| `Weather Condition` | Optional | `Sunny` | Enables Random Forest Classifier |

<details>
<summary><b>🧠 Machine Learning Methodology & Supported Horizons</b></summary>

- **Zero Data Leakage**: Every lagged feature (`lag_1`, `lag_2`, `lag_3`, `lag_7`, `lag_14`) and rolling statistic (`roll_mean`, `roll_std`) uses strictly past observations (`shift(k)` with `k >= 1`). Forward-fill never looks into the future.
- **Chronological Splitting**: Always splits the first 80% of daily observations for training and the latest unseen 20% for testing.
- **Model Selection**: Automatically selects the best algorithm per target using lowest validation `RMSE`.
- **Forecast Horizons**:
  - `1 day`: ≥ 30 daily records
  - `7 days`: ≥ 45 daily records
  - `15 days`: ≥ 90 daily records
  - `30 days`: ≥ 180 daily records
- **Uncertainty Intervals**: Approximate 80% prediction bands computed empirically from chronological validation residual standard deviation.

</details>

<details>
<summary><b>🔌 API Reference</b></summary>

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service health check |
| `POST` | `/api/upload` | Upload & validate historical weather CSV |
| `GET` | `/api/dataset` | Active dataset metadata & quality report |
| `GET` | `/api/dataset/preview` | First 20 cleaned records |
| `GET` | `/api/dataset/template` | Download acceptable CSV template |
| `POST` | `/api/dataset/remap` | Apply manual column mapping overrides |
| `DELETE` | `/api/dataset` | Delete active dataset & invalidate models |
| `POST` | `/api/reset` | Reset dataset, models, predictions, chat & reports |
| `GET` | `/api/analytics/overview` | KPIs, time series, monthly stats, insights |
| `GET` | `/api/analytics/temperature` | Temperature extremes, anomalies, trends |
| `GET` | `/api/analytics/rainfall` | Rainfall distribution, rainy/dry split, heavy events |
| `GET` | `/api/analytics/humidity` | Humidity trends & temp correlation |
| `GET` | `/api/analytics/wind` | Wind distribution & directional counts |
| `GET` | `/api/analytics/seasonal` | Seasonal & year-over-year comparisons |
| `POST` | `/api/models/train` | Train & evaluate all ML models chronologically |
| `GET` | `/api/models` | Summary of trained models |
| `GET` | `/api/models/performance` | Full metrics, error dist, feature importance |
| `POST` | `/api/predictions/generate` | Generate 1/7/15/30-day recursive forecasts |
| `GET` | `/api/predictions` | Retrieve latest generated predictions |
| `POST` | `/api/chat` | Query the offline AI Weather Assistant |
| `DELETE` | `/api/chat/history` | Clear local conversation history |
| `POST` | `/api/reports/generate` | Build downloadable 13-section PDF report |
| `GET` | `/api/reports/export/summary-csv` | Export seasonal summary CSV |
| `GET` | `/api/reports/export/predictions-csv` | Export forecast table CSV |

</details>

<details>
<summary><b>📁 Project Structure</b></summary>

```text
app.py                      # Flask entry point (default port 5050)
requirements.txt            # Python dependencies
.env.example                # Optional environment variables
LICENSE                     # MIT License
CONTRIBUTING.md             # Contributor guidelines
backend/
  routes/                   # REST API blueprints
  services/                 # CSV, analytics, ML, chatbot, PDF services
  utils/                    # Validators, helpers, JSON/state persistence
frontend/
  index.html                # Landing page + Kumo dashboard shell
  assets/kumo-logo.svg      # Custom vector logo
  css/                      # Light/Dark airy multi-color theme
  js/                       # Modular vanilla JavaScript controllers
sample_data/                # Optional 2-year sample CSV for testing
uploads/                    # Active cleaned dataset (gitignored)
models/                     # Persisted .joblib ML artifacts (gitignored)
generated_reports/          # Generated PDF reports (gitignored)
```

</details>

<details>
<summary><b>🛠 Troubleshooting</b></summary>

- **`403 Access Denied` on port `5000` (macOS)**: macOS AirPlay Receiver uses port `5000`. Kumo defaults to **`5050`** to prevent this conflict.
- **Python version**: Use Python `3.10`, `3.11`, or `3.12` for prebuilt NumPy/Pandas/Scikit-learn wheels.
- **No dataset showing**: Click **Get Started →**, then upload a CSV formatted like the template.

</details>

---

## 🤝 Contributing & License

Contributions are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md).
Released under the [MIT License](LICENSE).
