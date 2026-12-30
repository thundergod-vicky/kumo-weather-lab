"""Local intent classification using TF-IDF similarity, keywords, regex, and fuzzy matching."""

import re
from difflib import SequenceMatcher
from typing import Dict, List, Tuple

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

INTENT_EXAMPLES: Dict[str, List[str]] = {
    "greeting": [
        "hello", "hi", "hey", "good morning", "help", "what can you do", "who are you",
    ],
    "dataset_summary": [
        "tell me about the dataset", "dataset summary", "how many records", "what columns are available",
        "date range", "data quality", "overview of weather data",
    ],
    "avg_temperature": [
        "what was the average temperature", "average temperature last month", "mean temperature",
        "avg temp in june", "typical temperature", "temperature summary",
    ],
    "hottest_record": [
        "what was the hottest day", "highest recorded temperature", "maximum temperature",
        "warmest month", "hottest month", "peak heat", "hottest period",
    ],
    "coldest_record": [
        "what was the coldest day", "lowest recorded temperature", "minimum temperature",
        "coolest month", "coldest month", "lowest temperature ever",
    ],
    "rainfall_summary": [
        "which month received the highest rainfall", "total rainfall", "expected rainfall",
        "wettest month", "driest month", "rainy days", "rainfall analysis", "how much rain",
    ],
    "humidity_wind": [
        "average humidity", "wind speed", "strongest wind", "maximum wind speed",
        "humidity and temperature correlation", "humidity trends", "wind analysis",
    ],
    "temperature_trend": [
        "show historical temperature trends", "temperature trend", "is it getting warmer",
        "temperature over time", "monthly temperature", "temperature pattern",
    ],
    "predict_weather": [
        "predict the temperature for the next 7 days", "forecast next week",
        "predict weather", "next day temperature prediction", "expected temperature tomorrow",
        "30 day forecast", "15 day prediction", "what will the weather be",
    ],
    "compare_years": [
        "compare this year's temperature with last year", "compare years", "year over year comparison",
        "compare 2024 and 2025", "difference between years",
    ],
    "compare_months": [
        "compare it with july", "compare june and july", "difference between march and april",
        "how does it compare with", "versus",
    ],
    "followup_amount": [
        "how much", "what was the value", "give me the exact number", "how many", "tell me the amount",
    ],
    "seasonal_analysis": [
        "which season receives the highest rainfall", "seasonal weather patterns",
        "summer vs winter", "seasonal temperature", "rainiest season",
    ],
    "anomalies": [
        "identify unusual weather patterns", "anomalies", "outliers", "extreme weather",
        "strange temperature spikes", "heavy rainfall events",
    ],
    "model_performance": [
        "explain the performance of the prediction model", "model accuracy", "rmse", "mae",
        "r squared", "which model is best", "how accurate is the model", "model evaluation",
    ],
    "full_report": [
        "give me a detailed weather analysis report", "full weather report",
        "complete analysis summary", "summarize everything",
    ],
    "live_weather_refusal": [
        "what is the weather right now", "live weather today", "current temperature outside",
        "real time weather", "weather right now in london",
    ],
}

OFF_TOPIC_KEYWORDS = {
    "recipe", "football", "movie", "stock", "bitcoin", "crypto", "election",
    "president", "write a poem", "tell a joke", "python code", "javascript",
    "homework", "song", "music", "car price",
}

WEATHER_DOMAIN_KEYWORDS = {
    "weather", "temp", "temperature", "hot", "hottest", "cold", "coldest", "warm",
    "rain", "rainfall", "precip", "precipitation", "wet", "wettest", "dry", "driest",
    "humidity", "humid", "wind", "windy", "gust", "pressure", "cloud", "uv", "visibility",
    "season", "summer", "winter", "spring", "autumn", "fall", "monsoon",
    "month", "year", "day", "week", "trend", "anomaly", "anomalies", "unusual", "extreme",
    "predict", "prediction", "forecast", "estimate", "expected", "next", "tomorrow",
    "model", "accuracy", "rmse", "mae", "r2", "dataset", "record", "data", "report",
    "compare", "comparison", "much", "many", "jan", "feb", "mar", "apr", "may", "jun",
    "jul", "aug", "sep", "oct", "nov", "dec", "january", "february", "march", "april",
    "june", "july", "august", "september", "october", "november", "december",
    "hi", "hello", "hey", "help", "summary",
}


class IntentClassifier:
    """Combines TF-IDF cosine similarity with explicit rules for reliable local intent routing."""

    def __init__(self) -> None:
        self._sentences: List[str] = []
        self._labels: List[str] = []
        for intent, examples in INTENT_EXAMPLES.items():
            for ex in examples:
                self._sentences.append(ex.lower())
                self._labels.append(intent)
        self._vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
        self._matrix = self._vectorizer.fit_transform(self._sentences)

    def is_in_domain(self, query: str) -> bool:
        q = query.lower().strip()
        if any(bad in q for bad in OFF_TOPIC_KEYWORDS):
            return False
        tokens = set(re.findall(r"[a-z]+", q))
        if tokens & WEATHER_DOMAIN_KEYWORDS:
            return True
        # Short follow-ups (e.g. "how much?", "compare with july", "and wind?")
        if len(tokens) <= 4 and any(w in q for w in ("how", "what", "which", "compare", "more", "why")):
            return True
        # Fuzzy match against core weather keywords
        for tok in tokens:
            if len(tok) >= 4:
                for kw in WEATHER_DOMAIN_KEYWORDS:
                    if len(kw) >= 4 and SequenceMatcher(None, tok, kw).ratio() >= 0.82:
                        return True
        return False

    def classify(self, query: str, has_context: bool = False) -> Tuple[str, float]:
        q = query.lower().strip()
        if not q:
            return "greeting", 1.0

        # Explicit high-priority rules
        if re.search(r"\b(right now|live weather|real[- ]?time|currently outside|current weather today)\b", q):
            return "live_weather_refusal", 0.98
        if re.match(r"^(how much|what was the amount|exact amount|exact value|how many)\??$", q) and has_context:
            return "followup_amount", 0.95
        if re.search(r"\b(compare it with|compare that with|versus|vs\.?)\b", q) and has_context:
            if re.search(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)", q):
                return "compare_months", 0.94
        if re.search(r"\b(detailed|full|complete)\b.*\breport\b", q):
            return "full_report", 0.95
        if re.search(r"\b(model|rmse|mae|r2|r-squared|accuracy|f1|confusion)\b", q):
            return "model_performance", 0.93
        if re.search(r"\b(predict|forecast|estimate|next \d+ day|tomorrow)\b", q):
            return "predict_weather", 0.92
        if re.search(r"\b(anomal|unusual|outlier|extreme)\b", q):
            return "anomalies", 0.90
        if re.search(r"\b(season|summer|winter|spring|autumn)\b", q):
            return "seasonal_analysis", 0.88
        if re.search(r"\b(hottest|warmest|highest.*temp|max.*temp)\b", q):
            return "hottest_record", 0.91
        if re.search(r"\b(coldest|coolest|lowest.*temp|min.*temp)\b", q):
            return "coldest_record", 0.91
        if re.search(r"\b(compare.*year|this year.*last year|year over year)\b", q):
            return "compare_years", 0.90

        if not self.is_in_domain(q):
            return "out_of_scope", 0.90

        # TF-IDF cosine similarity fallback
        vec = self._vectorizer.transform([q])
        sims = cosine_similarity(vec, self._matrix)[0]
        best_idx = int(sims.argmax())
        best_score = float(sims[best_idx])
        if best_score < 0.18:
            if "rain" in q or "precip" in q or "wet" in q or "dry" in q:
                return "rainfall_summary", 0.7
            if "humid" in q or "wind" in q:
                return "humidity_wind", 0.7
            if "temp" in q or "warm" in q or "cool" in q:
                return "avg_temperature", 0.65
            return "unknown", best_score

        return self._labels[best_idx], round(best_score, 3)
