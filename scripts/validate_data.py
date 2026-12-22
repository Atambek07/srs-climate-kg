"""Инварианты собранных данных: ошибка данных останавливает конвейер, а не попадает в выводы.
Запуск: python scripts/validate_data.py (вызывается и в конце build_dataset.py)."""
import sys
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "data"
N_CELLS, GRID_YEARS, N_CITIES, CITY_YEARS = 80, range(1981, 2026), 7, range(1940, 2026)


def problems(data=DATA):
    """Список нарушенных инвариантов (пустой — данные в порядке)."""
    out = []
    g = pd.read_parquet(data / "grid_monthly.parquet")
    c = pd.read_parquet(data / "city_monthly.parquet")
    for name, df, keys, n in (("grid_monthly", g, ["cell", "year", "month"], N_CELLS * len(GRID_YEARS) * 12),
                              ("city_monthly", c, ["city", "year", "month"], N_CITIES * len(CITY_YEARS) * 12)):
        if len(df) != n:
            out.append(f"{name}: {len(df)} строк, ожидалось {n}")
        if df.duplicated(keys).any():
            out.append(f"{name}: дубли по {keys}")
        if df.isna().any().any():
            out.append(f"{name}: пропуски в {df.columns[df.isna().any()].tolist()}")
        t = df.filter(regex="^t(mean|max|min)$")
        if not t.stack().between(-45, 50).all():
            out.append(f"{name}: температура вне −45…+50 °C")
        if (df.precip < 0).any() or (df.snow < 0).any():
            out.append(f"{name}: отрицательные осадки или снег")
        if (df.snow > df.precip + 1).any():
            out.append(f"{name}: снег больше осадков в {(df.snow > df.precip + 1).sum()} месяцах")
    if g.cell.nunique() != N_CELLS or set(g.year) != set(GRID_YEARS):
        out.append("grid_monthly: не та сетка или годы")
    if c.city.nunique() != N_CITIES or set(c.year) != set(CITY_YEARS):
        out.append("city_monthly: не те города или годы")
    if not (g.tmin <= g.tmean + .01).all() or not (g.tmean <= g.tmax + .01).all():
        out.append("grid_monthly: нарушено tmin ≤ tmean ≤ tmax")
    return out


def validate(data=DATA):
    p = problems(data)
    if p:
        sys.exit("Данные не прошли проверку:\n- " + "\n- ".join(p))
    print("данные в порядке")


if __name__ == "__main__":
    validate()
