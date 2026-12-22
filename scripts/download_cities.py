"""Суточные ряды ERA5 (Open-Meteo Archive) для 7 областных центров, 1940–2025.
Один город за 86 лет стоит ~670 «вызовов» при лимите 600/мин, 5000/ч, 10000/сут,
поэтому — по одному запросу с паузами, ожиданием при 429 и докачкой по кешу."""
import json
import sys
import time
from pathlib import Path

import requests

RAW = Path(__file__).resolve().parents[1] / "data/raw"
CITIES = {  # координаты областных центров
    "Бишкек": (42.87, 74.59), "Ош": (40.53, 72.80), "Нарын": (41.43, 75.99),
    "Каракол": (42.49, 78.39), "Джалал-Абад": (40.93, 73.00), "Талас": (42.52, 72.24),
    "Баткен": (40.06, 70.82),
}
URL = "https://archive-api.open-meteo.com/v1/archive"
DAILY = "temperature_2m_mean,precipitation_sum,snowfall_sum"
# только ERA5: best_match с 2017 г. подмешивает ECMWF IFS 9 км, что даёт ложный скачок t в горах


def fetch(name, lat, lon):
    out = RAW / f"era5_city_{name}.json"
    if out.exists():
        return
    q = dict(latitude=lat, longitude=lon, start_date="1940-01-01", end_date="2025-12-31",
             daily=DAILY, timezone="GMT", models="era5")
    for attempt in range(40):
        try:
            r = requests.get(URL, params=q, timeout=300)
            if r.status_code == 429:
                reason = r.json().get("reason", "")
                if "Daily" in reason:
                    raise SystemExit(f"{name}: суточный лимит Open-Meteo исчерпан, запустите скрипт завтра — докачает")
                wait = 65 if "Minutely" in reason else 300
                print(f"{name}: {reason} — жду {wait} с", file=sys.stderr, flush=True)
                time.sleep(wait)
                continue
            r.raise_for_status()
            d = r.json()
            if not d.get("daily", {}).get("time"):
                raise ValueError("пустой ответ")
            out.write_text(json.dumps(d))
            print("ok", name, r.headers.get("X-RateLimit-Cost"), flush=True)
            return
        except (requests.RequestException, ValueError) as e:
            print(f"{name}: попытка {attempt + 1} — {e}", file=sys.stderr, flush=True)
            time.sleep(60)
    raise SystemExit(f"не скачалось: {name}")


if __name__ == "__main__":
    RAW.mkdir(parents=True, exist_ok=True)
    for n, (la, lo) in CITIES.items():
        fetch(n, la, lo)
        time.sleep(75)
