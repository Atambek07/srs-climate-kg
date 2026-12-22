"""Помесячная сетка NASA POWER (MERRA-2, 0,5°×0,625°) по Кыргызстану, 1981–2025.
Сырые ответы кешируются в data/raw: повторный запуск докачивает только недостающее."""
import json
import sys
import time
from pathlib import Path

import requests

RAW = Path(__file__).resolve().parents[1] / "data/raw"
PARAMS = ["T2M", "T2M_MAX", "T2M_MIN", "PRECTOTCORR", "PRECSNOLAND"]
BOXES = {"west": (69.0, 75.0), "east": (75.0, 80.5)}  # лимит POWER: ≤10° на сторону
URL = "https://power.larc.nasa.gov/api/temporal/monthly/regional"


def fetch(param, box, lo, hi):
    out = RAW / f"power_{param}_{box}.json"
    if out.exists():
        return
    q = dict(parameters=param, community="AG", start=1981, end=2025, format="json",
             **{"latitude-min": 39.0, "latitude-max": 43.5, "longitude-min": lo, "longitude-max": hi})
    for attempt in range(5):
        try:
            r = requests.get(URL, params=q, timeout=300)
            r.raise_for_status()
            data = r.json()
            if not data.get("features"):
                raise ValueError(f"пустой ответ: {str(data)[:200]}")
            out.write_text(json.dumps(data))
            print("ok", out.name, len(data["features"]), "точек")
            return
        except (requests.RequestException, ValueError) as e:
            print(f"{param}/{box}: попытка {attempt + 1} — {e}", file=sys.stderr)
            time.sleep(10 * (attempt + 1))
    raise SystemExit(f"не скачалось: {param}/{box}")


if __name__ == "__main__":
    RAW.mkdir(parents=True, exist_ok=True)
    for p in PARAMS:
        for b, (lo, hi) in BOXES.items():
            fetch(p, b, lo, hi)
            time.sleep(2)
