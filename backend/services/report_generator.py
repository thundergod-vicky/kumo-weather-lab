"""PDF analytical report generator using ReportLab and Matplotlib (100% local)."""

import io
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

# Configure non-interactive Matplotlib backend & writable cache dir before import
os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib-weather-cache")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from backend.services.weather_analytics import (
    compute_humidity_analysis,
    compute_overview,
    compute_rainfall_analysis,
    compute_seasonal_analysis,
    compute_temperature_analysis,
    compute_wind_analysis,
)
from backend.utils.helpers import REPORTS_DIR, load_state, utc_now_iso


def _fig_to_image(fig, width_in: float = 6.5, height_in: float = 2.6) -> Image:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    buf.seek(0)
    return Image(buf, width=width_in * inch, height=height_in * inch)


def _chart_monthly_temp(monthly: List[Dict[str, Any]]) -> Image:
    labels = [m["month"] for m in monthly]
    avgs = [m["avg"] for m in monthly]
    fig, ax = plt.subplots(figsize=(7, 2.7))
    ax.plot(labels, avgs, color="#111111", marker="o", linewidth=1.8, markersize=4)
    ax.fill_between(range(len(labels)), avgs, min(avgs) - 2, color="#111111", alpha=0.07)
    ax.set_title("Monthly Average Temperature (°C)", fontsize=10, fontweight="bold", color="#111111", pad=10)
    ax.grid(axis="y", color="#E5E5E5", linestyle="--", linewidth=0.7)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.tick_params(colors="#444444", labelsize=8)
    return _fig_to_image(fig)


def _chart_monthly_rain(monthly: List[Dict[str, Any]]) -> Image:
    labels = [m["month"] for m in monthly]
    totals = [m["total"] for m in monthly]
    fig, ax = plt.subplots(figsize=(7, 2.7))
    ax.bar(labels, totals, color="#262626", width=0.6)
    ax.set_title("Monthly Total Rainfall (mm)", fontsize=10, fontweight="bold", color="#111111", pad=10)
    ax.grid(axis="y", color="#E5E5E5", linestyle="--", linewidth=0.7)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.tick_params(colors="#444444", labelsize=8)
    return _fig_to_image(fig)


def _chart_predictions(hist_tail: List[Dict[str, Any]], forecasts: List[Dict[str, Any]], label: str, unit: str) -> Image:
    fig, ax = plt.subplots(figsize=(7, 2.7))
    h_vals = [x["value"] for x in hist_tail if x["value"] is not None][-14:]
    h_x = list(range(len(h_vals)))
    f_vals = [x["predicted"] for x in forecasts]
    f_low = [x["lower_bound"] for x in forecasts]
    f_high = [x["upper_bound"] for x in forecasts]
    f_x = list(range(len(h_vals) - 1, len(h_vals) - 1 + len(f_vals) + 1))

    if h_vals:
        ax.plot(h_x, h_vals, color="#111111", linewidth=1.8, label="Historical")
        ax.plot(f_x, [h_vals[-1]] + f_vals, color="#555555", linestyle="--", marker="o", markersize=3, linewidth=1.8, label="ML Estimate")
        ax.fill_between(
            f_x[1:], f_low, f_high, color="#111111", alpha=0.10, label="~80% Residual Band"
        )
    else:
        ax.plot(range(len(f_vals)), f_vals, color="#555555", linestyle="--", marker="o", label="ML Estimate")

    ax.set_title(f"Historical vs Predicted {label} ({unit})", fontsize=10, fontweight="bold", color="#111111", pad=10)
    ax.grid(axis="y", color="#E5E5E5", linestyle="--", linewidth=0.7)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=False, fontsize=8)
    ax.tick_params(colors="#444444", labelsize=8)
    return _fig_to_image(fig)


def _styled_table(rows: List[List[str]], col_widths=None) -> Table:
    tbl = Table(rows, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#111111")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8.5),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 8),
        ("TEXTCOLOR", (0, 1), (-1, -1), colors.HexColor("#222222")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7F7F7")]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#DDDDDD")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return tbl


def generate_pdf_report(df: pd.DataFrame) -> Dict[str, Any]:
    """Build a complete 13-section PDF report saved locally in generated_reports/."""
    state = load_state()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"weather_analysis_report_{timestamp}.pdf"
    output_path: Path = REPORTS_DIR / filename

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title="AI-Based Weather Prediction Analysis Report",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle", parent=styles["Title"], fontName="Helvetica-Bold",
        fontSize=19, leading=24, textColor=colors.HexColor("#0A0A0A"), spaceAfter=4, alignment=0,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle", parent=styles["Normal"], fontSize=9.5,
        textColor=colors.HexColor("#666666"), spaceAfter=14,
    )
    h1_style = ParagraphStyle(
        "SectionHeading", parent=styles["Heading2"], fontName="Helvetica-Bold",
        fontSize=12, leading=15, textColor=colors.HexColor("#111111"),
        spaceBefore=12, spaceAfter=5,
    )
    body_style = ParagraphStyle(
        "Body", parent=styles["Normal"], fontSize=9, leading=13,
        textColor=colors.HexColor("#333333"), spaceAfter=5,
    )

    story: List[Any] = []

    overview = compute_overview(df)
    temp = compute_temperature_analysis(df)
    rain = compute_rainfall_analysis(df)
    hum = compute_humidity_analysis(df)
    wind = compute_wind_analysis(df)
    seasonal = compute_seasonal_analysis(df)
    model_results = state.get("model_results")
    predictions = state.get("predictions")

    # Header
    story.append(Paragraph("AI-Based Weather Prediction Report", title_style))
    story.append(Paragraph(
        f"Historical Data Analysis &amp; Local Machine Learning Evaluation  |  Generated: {utc_now_iso()}",
        subtitle_style,
    ))

    # 1. Project Overview
    story.append(Paragraph("1. Project Overview", h1_style))
    story.append(Paragraph(
        "This report summarizes historical weather patterns, statistical analyses, and locally trained "
        "Scikit-learn machine learning evaluations derived exclusively from the uploaded CSV dataset. "
        "No external weather APIs or third-party AI services were used.",
        body_style,
    ))

    # 2. Dataset Description
    story.append(Paragraph("2. Dataset Description", h1_style))
    dr = state.get("date_range") or {}
    qr = state.get("quality_report") or {}
    ds_rows = [
        ["Attribute", "Value"],
        ["Source File", str(state.get("filename", "N/A"))],
        ["Valid Observations", str(state.get("total_records", len(df)))],
        ["Date Range", f"{dr.get('start') or 'N/A'} to {dr.get('end') or 'N/A'}"],
        ["Locations", ", ".join(state.get("locations") or []) or "Unspecified"],
        ["Available Parameters", ", ".join(state.get("available_parameters") or [])],
        ["Data Completeness", f"{qr.get('completeness_score', 'N/A')}%"],
        ["Duplicates Removed", str(qr.get("duplicate_records", 0))],
        ["Invalid Dates Excluded", str(qr.get("invalid_dates", 0))],
    ]
    story.append(_styled_table(ds_rows, [2.2 * inch, 4.9 * inch]))

    # 3. Historical Weather Analysis
    story.append(Paragraph("3. Historical Weather Analysis", h1_style))
    insights = overview.get("insights") or []
    if insights:
        for ins in insights[:8]:
            story.append(Paragraph(f"• <b>{ins['title']}:</b> {ins['text']}", body_style))
    else:
        story.append(Paragraph("No additional summary insights available.", body_style))

    # 4. Temperature Analysis
    story.append(Paragraph("4. Temperature Analysis", h1_style))
    if temp.get("available"):
        ts = temp["summary"]
        t_rows = [
            ["Metric", "Value"],
            ["Average Temperature", f"{ts['avg']:.2f} °C"],
            ["Maximum Recorded", f"{ts['max']:.2f} °C"],
            ["Minimum Recorded", f"{ts['min']:.2f} °C"],
            ["Standard Deviation", f"{ts['std_dev']:.2f} °C"],
            ["Avg Daily Variation", f"{(ts.get('avg_daily_variation') or 0):.2f} °C"],
            ["Trend Slope (per obs)", f"{ts['trend_slope_per_obs']:+.4f} °C"],
        ]
        story.append(_styled_table(t_rows, [2.4 * inch, 4.7 * inch]))
        if temp.get("monthly"):
            story.append(Spacer(1, 8))
            story.append(_chart_monthly_temp(temp["monthly"]))
    else:
        story.append(Paragraph("Temperature data was not present in this dataset.", body_style))

    # 5. Rainfall Analysis
    story.append(Paragraph("5. Rainfall Analysis", h1_style))
    if rain.get("available"):
        rs = rain["summary"]
        r_rows = [
            ["Metric", "Value"],
            ["Total Rainfall", f"{rs['total']:.2f} mm"],
            ["Average per Record", f"{rs['avg']:.2f} mm"],
            ["Peak Rainfall", f"{rs['max']:.2f} mm"],
            ["Rainy Days (>0.1 mm)", f"{rs['rainy_days']} ({rs['rainy_percentage']}%)"],
            ["Dry Days", str(rs["dry_days"])],
            ["Heavy Rain Events", f"{rs['heavy_rainfall_days']} (>= {rs['heavy_rainfall_threshold']:.1f} mm)"],
        ]
        story.append(_styled_table(r_rows, [2.4 * inch, 4.7 * inch]))
        if rain.get("monthly"):
            story.append(Spacer(1, 8))
            story.append(_chart_monthly_rain(rain["monthly"]))
    else:
        story.append(Paragraph("Rainfall/precipitation data was not present in this dataset.", body_style))

    # 6. Humidity Analysis
    story.append(Paragraph("6. Humidity Analysis", h1_style))
    if hum.get("available"):
        hs = hum["summary"]
        corr = hs.get("temp_correlation")
        story.append(Paragraph(
            f"Average humidity: <b>{hs['avg']:.1f}%</b> (Min: {hs['min']:.1f}%, Max: {hs['max']:.1f}%). "
            + (f"Correlation with temperature: <b>r = {corr:.2f}</b>." if corr is not None else ""),
            body_style,
        ))
    else:
        story.append(Paragraph("Humidity data was not present in this dataset.", body_style))

    # 7. Wind Analysis
    story.append(Paragraph("7. Wind Analysis", h1_style))
    if wind.get("available"):
        ws = wind["summary"]
        story.append(Paragraph(
            f"Average wind speed: <b>{ws['avg']:.1f} km/h</b> (Min: {ws['min']:.1f} km/h, Peak: {ws['max']:.1f} km/h).",
            body_style,
        ))
    else:
        story.append(Paragraph("Wind speed data was not present in this dataset.", body_style))

    # Seasonal compact table
    if seasonal.get("available") and seasonal.get("seasons"):
        story.append(Spacer(1, 6))
        s_rows = [["Season", "Records", "Avg Temp (°C)", "Total Rain (mm)", "Avg Humidity (%)"]]
        for s in seasonal["seasons"]:
            s_rows.append([
                s["season"],
                str(s["records"]),
                f"{s['avg_temperature']:.1f}" if s.get("avg_temperature") is not None else "N/A",
                f"{s['total_rainfall']:.1f}" if s.get("total_rainfall") is not None else "N/A",
                f"{s['avg_humidity']:.1f}" if s.get("avg_humidity") is not None else "N/A",
            ])
        story.append(_styled_table(s_rows, [1.5 * inch, 1.0 * inch, 1.5 * inch, 1.55 * inch, 1.55 * inch]))

    # 8. Machine Learning Methodology
    story.append(Paragraph("8. Machine Learning Methodology", h1_style))
    story.append(Paragraph(
        "Time-series regression models (Random Forest Regressor, Gradient Boosting Regressor, Linear Regression, "
        "and Decision Tree Regressor) were trained using strictly causal calendar, lagged, and rolling-window features. "
        "An 80/20 chronological split was enforced to prevent future data leakage. When labeled weather conditions "
        "are available with sufficient class support, a Random Forest Classifier is also trained.",
        body_style,
    ))

    # 9 & 10. Model Training Results & Performance Evaluation
    story.append(Paragraph("9. Model Training Results", h1_style))
    story.append(Paragraph("10. Model Performance Evaluation", h1_style))
    if model_results and model_results.get("targets"):
        m_rows = [["Target", "Selected Model", "Train / Test", "MAE", "RMSE", "R²"]]
        for _, info in model_results["targets"].items():
            mt = info["metrics"]
            r2_str = f"{mt['r2']:.3f}" if mt.get("r2") is not None else "N/A"
            m_rows.append([
                info["label"],
                info["selected_model"],
                f"{info['training_records']} / {info['testing_records']}",
                f"{mt['mae']:.3f}",
                f"{mt['rmse']:.3f}",
                r2_str,
            ])
        story.append(_styled_table(m_rows, [1.4 * inch, 1.9 * inch, 1.1 * inch, 0.9 * inch, 0.9 * inch, 0.9 * inch]))
    else:
        story.append(Paragraph("Machine learning models have not been trained on the active dataset yet.", body_style))

    # 11. Weather Predictions
    story.append(Paragraph("11. Weather Predictions", h1_style))
    if predictions and predictions.get("targets"):
        story.append(Paragraph(
            f"Forecast horizon: <b>{predictions['horizon_days']} day(s)</b> generated at {predictions['generated_at']}.",
            body_style,
        ))
        if "temperature" in predictions["targets"]:
            t_fc = predictions["targets"]["temperature"]
            tail = (predictions.get("historical_tail") or {}).get("temperature", [])
            story.append(_chart_predictions(tail, t_fc["forecasts"], "Temperature", "°C"))
            story.append(Spacer(1, 6))
            p_rows = [["Date", "Predicted (°C)", "Lower (~80%)", "Upper (~80%)", "Hist. Month Avg"]]
            for f in t_fc["forecasts"][:15]:
                p_rows.append([
                    f["date"], f"{f['predicted']:.2f}", f"{f['lower_bound']:.2f}",
                    f"{f['upper_bound']:.2f}", f"{f['historical_monthly_avg']:.2f}",
                ])
            story.append(_styled_table(p_rows, [1.4 * inch, 1.4 * inch, 1.4 * inch, 1.4 * inch, 1.5 * inch]))
    else:
        story.append(Paragraph("No weather predictions have been generated yet.", body_style))

    # 12. Prediction Limitations
    story.append(Paragraph("12. Prediction Limitations", h1_style))
    story.append(Paragraph(
        "All predicted values are historical-data-based machine learning estimates, NOT official live meteorological forecasts. "
        "Recursive multi-step forecasting accumulates uncertainty over longer horizons and cannot account for sudden "
        "synoptic events, atmospheric fronts, or unmodeled climate teleconnections absent from the uploaded CSV.",
        body_style,
    ))

    # 13. Conclusion
    story.append(Paragraph("13. Conclusion", h1_style))
    story.append(Paragraph(
        "This report documents a reproducible, offline weather analysis and prediction workflow using Flask, Pandas, "
        "NumPy, and Scikit-learn. For highest reliability, maintain clean, continuous multi-year daily datasets "
        "and retrain models whenever new historical observations are uploaded.",
        body_style,
    ))

    doc.build(story)

    return {
        "filename": filename,
        "path": str(output_path),
        "generated_at": utc_now_iso(),
        "size_bytes": output_path.stat().st_size,
    }
