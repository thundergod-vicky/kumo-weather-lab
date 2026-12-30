"""Natural-language response builder for the local AI Weather Assistant."""

from typing import Any, Dict, List


def generate_response(intent: str, data: Dict[str, Any]) -> Dict[str, Any]:
    """Convert structured analytical / ML results into clear, factual natural language."""
    source_tag = "Historical Dataset Analysis"

    if intent == "greeting":
        return {
            "reply": (
                "Hello! I am your local Weather Analysis Assistant. Everything I calculate runs directly "
                "through Python, Pandas, and Scikit-learn on your uploaded dataset — no external APIs are used.\n\n"
                "You can ask me things like:\n"
                "• Which month received the highest rainfall?\n"
                "• What was the hottest day in the dataset?\n"
                "• Predict the temperature for the next 7 days.\n"
                "• Explain the performance of the prediction model."
            ),
            "source_type": "system",
            "source_label": "Local Assistant",
        }

    if intent == "live_weather_refusal":
        return {
            "reply": (
                "I do not have access to live or real-time weather data and do not call external weather APIs. "
                "I can only analyse your uploaded historical weather dataset and provide ML-based future estimates "
                "trained on that data."
            ),
            "source_type": "system",
            "source_label": "Offline Policy",
        }

    if intent == "out_of_scope":
        return {
            "reply": (
                "I am focused specifically on analysing your historical weather dataset and its machine learning predictions. "
                "Please ask a question about temperature, rainfall, humidity, wind, seasonal patterns, model performance, or forecasts."
            ),
            "source_type": "system",
            "source_label": "Scope Guard",
        }

    if intent == "no_dataset":
        return {
            "reply": (
                "No historical weather dataset is currently loaded. Please go to **Upload Weather Dataset** "
                "to upload a CSV file so I can analyse it and train prediction models."
            ),
            "source_type": "system",
            "source_label": "Action Required",
        }

    if data.get("missing_data"):
        return {
            "reply": f"The active dataset does not contain usable `{data['missing_data']}` data, so I cannot calculate that metric.",
            "source_type": "observation",
            "source_label": "Missing Data",
        }

    if data.get("models_not_trained"):
        return {
            "reply": (
                "No machine learning models have been trained on the active dataset yet. "
                "Open **Machine Learning Models** or **Weather Predictions** and click **Train Models** first."
            ),
            "source_type": "system",
            "source_label": "Models Not Trained",
        }

    if intent == "dataset_summary":
        m = data["metadata"]
        dr = m.get("date_range") or {}
        locs = ", ".join(m.get("locations") or []) or "Unspecified"
        params = ", ".join(m.get("parameters") or [])
        status = "Trained" if m.get("models_trained") else "Not trained yet"
        return {
            "reply": (
                f"**Active Dataset Summary**\n"
                f"• File: {m.get('filename')}\n"
                f"• Total Records: {m.get('records')}\n"
                f"• Date Range: {dr.get('start') or 'N/A'} to {dr.get('end') or 'N/A'}\n"
                f"• Locations: {locs}\n"
                f"• Completeness: {m.get('completeness', 'N/A')}%\n"
                f"• Available Parameters: {params}\n"
                f"• ML Models Status: {status}"
            ),
            "source_type": "observation",
            "source_label": source_tag,
        }

    if intent == "avg_temperature":
        return {
            "reply": (
                f"For **{data['scope']}**, the observed average temperature was **{data['avg']:.2f}°C** "
                f"(ranging from {data['min']:.2f}°C to {data['max']:.2f}°C across {data['count']} records)."
            ),
            "source_type": "observation",
            "source_label": source_tag,
        }

    if intent == "hottest_record":
        msg = f"The hottest recorded observation in the dataset was **{data['temperature']:.2f}°C** on **{data['date']}**."
        if data.get("hottest_month"):
            hm = data["hottest_month"]
            msg += f" On a monthly basis, **{hm['name']}** was the warmest month with an average of **{hm['avg']:.2f}°C**."
        return {"reply": msg, "source_type": "observation", "source_label": source_tag}

    if intent == "coldest_record":
        msg = f"The coldest recorded observation in the dataset was **{data['temperature']:.2f}°C** on **{data['date']}**."
        if data.get("coldest_month"):
            cm = data["coldest_month"]
            msg += f" On a monthly basis, **{cm['name']}** was the coolest month with an average of **{cm['avg']:.2f}°C**."
        return {"reply": msg, "source_type": "observation", "source_label": source_tag}

    if intent == "rainfall_summary":
        s = data["summary"]
        lines = [
            f"Total recorded rainfall across the dataset is **{s['total']:.2f} mm** (average **{s['avg']:.2f} mm** per record, peak **{s['max']:.2f} mm**).",
            f"There were **{s['rainy_days']}** rainy days (>0.1 mm) and **{s['dry_days']}** dry days ({s['rainy_percentage']}% rainy).",
        ]
        if data.get("wettest"):
            lines.append(f"**{data['wettest']['month_full']}** received the highest total rainfall (**{data['wettest']['total']:.2f} mm**).")
        if data.get("driest"):
            lines.append(f"**{data['driest']['month_full']}** was the driest month (**{data['driest']['total']:.2f} mm**).")
        return {"reply": "\n".join(lines), "source_type": "observation", "source_label": source_tag}

    if intent == "followup_amount":
        if data.get("no_context"):
            return {
                "reply": "Could you clarify which weather metric or month you are asking about?",
                "source_type": "system",
                "source_label": "Clarification",
            }
        subject = f"{data['month_name']} " if data.get("month_name") else ""
        return {
            "reply": f"The recorded {subject}{data['metric']} value was **{data['value']:.2f} {data['unit']}**.",
            "source_type": "observation",
            "source_label": source_tag,
        }

    if intent == "compare_months":
        if data.get("need_two_months"):
            return {
                "reply": "Please specify two months to compare (for example: *Compare June and July*).",
                "source_type": "system",
                "source_label": "Clarification",
            }
        if data["val_a"] is None or data["val_b"] is None:
            return {
                "reply": f"There is not enough data to compare **{data['month_a']}** and **{data['month_b']}** for {data['metric']}.",
                "source_type": "observation",
                "source_label": "Missing Data",
            }
        diff = data["val_b"] - data["val_a"]
        direction = "higher" if diff > 0 else "lower"
        return {
            "reply": (
                f"**{data['month_a']} vs {data['month_b']} ({data['agg_label']} {data['metric'].title()})**\n"
                f"• {data['month_a']}: **{data['val_a']:.2f} {data['unit']}**\n"
                f"• {data['month_b']}: **{data['val_b']:.2f} {data['unit']}**\n"
                f"• {data['month_b']} is **{abs(diff):.2f} {data['unit']} {direction}** than {data['month_a']}."
            ),
            "source_type": "observation",
            "source_label": source_tag,
        }

    if intent == "compare_years":
        if "insufficient_years" in data:
            return {
                "reply": "The active dataset only spans a single year, so a year-over-year comparison is not available.",
                "source_type": "observation",
                "source_label": source_tag,
            }
        diff = data["avg_b"] - data["avg_a"]
        word = "warmer" if diff > 0 else "cooler"
        return {
            "reply": (
                f"**Year-over-Year Temperature Comparison**\n"
                f"• {data['year_a']}: **{data['avg_a']:.2f}°C**\n"
                f"• {data['year_b']}: **{data['avg_b']:.2f}°C**\n"
                f"• {data['year_b']} was **{abs(diff):.2f}°C {word}** on average than {data['year_a']}."
            ),
            "source_type": "observation",
            "source_label": source_tag,
        }

    if intent == "temperature_trend":
        if not data.get("available"):
            return {"reply": "No temperature series is available in the active dataset.", "source_type": "observation", "source_label": "Missing Data"}
        s = data["summary"]
        slope = s["trend_slope_per_obs"]
        dir_text = "upward (warming)" if slope > 0.001 else ("downward (cooling)" if slope < -0.001 else "relatively stable")
        return {
            "reply": (
                f"**Historical Temperature Trend**\n"
                f"• Mean Temperature: **{s['avg']:.2f}°C** (Range: {s['min']:.2f}°C to {s['max']:.2f}°C)\n"
                f"• Linear Trend: **{dir_text}** (slope: {slope:+.4f}°C per observation)\n"
                f"• Avg Daily Variation: **{(s.get('avg_daily_variation') or 0):.2f}°C**\n"
                f"• Detected Anomalies (>2σ): **{len(data.get('anomalies', []))}**"
            ),
            "source_type": "observation",
            "source_label": source_tag,
        }

    if intent == "humidity_wind":
        lines: List[str] = []
        h = data.get("humidity", {})
        w = data.get("wind", {})
        if h.get("available"):
            hs = h["summary"]
            corr = hs.get("temp_correlation")
            corr_txt = f" (correlation with temperature: r = {corr:.2f})" if corr is not None else ""
            lines.append(f"• **Humidity**: Avg **{hs['avg']:.1f}%**, range {hs['min']:.1f}%–{hs['max']:.1f}%{corr_txt}.")
        if w.get("available"):
            ws = w["summary"]
            lines.append(f"• **Wind Speed**: Avg **{ws['avg']:.1f} km/h**, peak **{ws['max']:.1f} km/h**.")
        if not lines:
            return {"reply": "Neither humidity nor wind speed data is present in this dataset.", "source_type": "observation", "source_label": "Missing Data"}
        return {"reply": "\n".join(lines), "source_type": "observation", "source_label": source_tag}

    if intent == "seasonal_analysis":
        if not data.get("available") or not data.get("seasons"):
            return {"reply": "Seasonal analysis requires a valid Date column.", "source_type": "observation", "source_label": "Missing Data"}
        lines = ["**Seasonal Weather Summary**"]
        rain_best = None
        for s in data["seasons"]:
            parts = [f"**{s['season']}**"]
            if s.get("avg_temperature") is not None:
                parts.append(f"Temp {s['avg_temperature']:.1f}°C")
            if s.get("total_rainfall") is not None:
                parts.append(f"Rain {s['total_rainfall']:.1f} mm")
                if rain_best is None or s["total_rainfall"] > rain_best["total_rainfall"]:
                    rain_best = s
            if s.get("avg_humidity") is not None:
                parts.append(f"Humidity {s['avg_humidity']:.1f}%")
            lines.append("• " + " | ".join(parts))
        if rain_best:
            lines.append(f"\n**{rain_best['season']}** received the highest cumulative rainfall (**{rain_best['total_rainfall']:.1f} mm**).")
        return {"reply": "\n".join(lines), "source_type": "observation", "source_label": source_tag}

    if intent == "anomalies":
        t_anom = data.get("temp_anomalies", [])
        h_rain = data.get("heavy_rain", [])
        lines = ["**Unusual Weather Patterns Detected**"]
        if t_anom:
            lines.append(f"• Found **{len(t_anom)}** notable temperature anomalies (>2σ from mean):")
            for a in t_anom[:4]:
                lines.append(f"  – {a['date']}: {a['temperature']:.1f}°C ({a['type']}, {a['deviation']:+.1f}°C)")
        else:
            lines.append("• No extreme temperature anomalies (>2σ) were flagged.")
        if h_rain:
            top = h_rain[0]
            lines.append(f"• Peak rainfall event: **{top['rainfall']:.1f} mm** on **{top['date']}**.")
        return {"reply": "\n".join(lines), "source_type": "observation", "source_label": source_tag}

    if intent == "predict_weather":
        preds = data["predictions"]
        h = preds["horizon_days"]
        lines = [
            f"**{h}-Day Historical-Data-Based ML Estimate** (from {preds.get('last_historical_date')})",
            "_Note: Generated by locally trained Scikit-learn models, not an official live weather forecast._",
        ]
        targets = preds.get("targets", {})
        if "temperature" in targets:
            fcs = targets["temperature"]["forecasts"]
            avg_p = sum(x["predicted"] for x in fcs) / len(fcs)
            lines.append(f"• **Temperature** ({targets['temperature']['model_name']}): avg **{avg_p:.1f}°C**, Day 1 **{fcs[0]['predicted']:.1f}°C** (range {fcs[0]['lower_bound']:.1f}–{fcs[0]['upper_bound']:.1f}°C).")
        if "rainfall" in targets:
            fcs = targets["rainfall"]["forecasts"]
            tot_p = sum(x["predicted"] for x in fcs)
            lines.append(f"• **Rainfall** ({targets['rainfall']['model_name']}): cumulative est. **{tot_p:.1f} mm** over {h} day(s).")
        if "humidity" in targets:
            fcs = targets["humidity"]["forecasts"]
            avg_h = sum(x["predicted"] for x in fcs) / len(fcs)
            lines.append(f"• **Humidity** ({targets['humidity']['model_name']}): avg **{avg_h:.1f}%**.")
        if preds.get("predicted_condition"):
            pc = preds["predicted_condition"]
            lines.append(f"• **Next-Day Condition Estimate ({pc['date']})**: **{pc['condition']}**.")
        return {"reply": "\n".join(lines), "source_type": "prediction", "source_label": f"ML Prediction ({h}-day)"}

    if intent == "model_performance":
        mr = data["model_results"]
        lines = ["**Machine Learning Model Performance (Chronological Test Split)**"]
        for t_key, info in (mr.get("targets") or {}).items():
            mt = info["metrics"]
            r2_str = f"{mt['r2']:.3f}" if mt.get("r2") is not None else "N/A"
            lines.append(
                f"• **{info['label']}** — *{info['selected_model']}* | "
                f"MAE: **{mt['mae']:.3f}** | RMSE: **{mt['rmse']:.3f}** | R²: **{r2_str}** "
                f"(train {info['training_records']} / test {info['testing_records']})"
            )
        clf = mr.get("classification")
        if clf:
            cm = clf["metrics"]
            lines.append(
                f"• **Condition Classifier** — *{clf['selected_model']}* | "
                f"Accuracy: **{cm['accuracy']*100:.1f}%** | F1: **{cm['f1_score']:.3f}**"
            )
        return {"reply": "\n".join(lines), "source_type": "model", "source_label": "Model Evaluation"}

    if intent == "full_report":
        ov = data["overview"]
        k = ov["kpis"]
        dr = data.get("date_range") or {}
        lines = [
            f"**Weather Analysis Report — {data.get('filename')}**",
            f"• Period: {dr.get('start') or 'N/A'} to {dr.get('end') or 'N/A'} ({k['total_records']} records)",
        ]
        if k.get("avg_temperature") is not None:
            lines.append(f"• Temperature: Avg **{k['avg_temperature']:.1f}°C** (Max {k['max_temperature']:.1f}°C / Min {k['min_temperature']:.1f}°C)")
        if k.get("total_rainfall") is not None:
            lines.append(f"• Rainfall: Total **{k['total_rainfall']:.1f} mm**")
        if k.get("avg_humidity") is not None:
            lines.append(f"• Humidity: Avg **{k['avg_humidity']:.1f}%**")
        if k.get("avg_wind_speed") is not None:
            lines.append(f"• Wind Speed: Avg **{k['avg_wind_speed']:.1f} km/h**")
        insights = ov.get("insights") or []
        if insights:
            lines.append("\n**Key Insights:**")
            for ins in insights[:5]:
                lines.append(f"• {ins['title']}: {ins['text']}")
        lines.append("\nYou can download the complete formatted PDF with charts from **Reports & Exports**.")
        return {"reply": "\n".join(lines), "source_type": "observation", "source_label": "Analytical Report"}

    return {
        "reply": (
            "I could not match that question to a specific calculation. Try asking about average temperature, "
            "hottest/coldest days, highest rainfall month, seasonal patterns, anomalies, 7-day predictions, or model accuracy."
        ),
        "source_type": "system",
        "source_label": "Fallback",
    }
