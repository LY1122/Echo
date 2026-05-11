"""Weather tool — mock for MVP.

Real integration: OpenWeather API call by user's geo. Industrial version uses
a circuit breaker + cached daily fetch.

For 1-day demo we deterministically return a "today's weather" so demo videos
are reproducible.
"""
from __future__ import annotations

from datetime import date

from ..core import get_logger

logger = get_logger(__name__)

# Deterministic ROY-G-BIV by day-of-year so the demo is repeatable
_PALETTE = [
    {"summary": "sunny", "temperature_c": 22, "feeling": "明亮"},
    {"summary": "cloudy", "temperature_c": 18, "feeling": "柔和"},
    {"summary": "light rain", "temperature_c": 14, "feeling": "安静"},
    {"summary": "windy", "temperature_c": 16, "feeling": "清冽"},
    {"summary": "foggy", "temperature_c": 15, "feeling": "梦幻"},
]


def today_weather(today: date | None = None) -> dict:
    today = today or date.today()
    weather = _PALETTE[today.toordinal() % len(_PALETTE)]
    out = {
        "date": today.isoformat(),
        "summary": weather["summary"],
        "temperature_c": weather["temperature_c"],
        "feeling": weather["feeling"],
        "day_or_night": "day",  # the daily memory is generated in the morning
    }
    logger.info("weather_resolved", **out)
    return out
