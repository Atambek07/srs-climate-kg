"""Собирает analysis.ipynb из ячеек ниже. Запуск ноутбука:
.venv/bin/jupyter nbconvert --to notebook --execute --inplace analysis.ipynb
Ноутбук считает всю аналитику, сохраняет рисунки в figures/ и лёгкие данные для приложения в data/app/."""
from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
C = []
md = lambda s: C.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: C.append(nbf.v4.new_code_cell(s.strip()))

md("""
# Анализ и прогнозирование потепления климата в Кыргызстане по открытым данным

**СРС по дисциплине «Научные вычисления с использованием ПО».**

Данные (подробно — `data/SOURCES.md`):
- **сетка NASA POWER (MERRA-2)**, 80 ячеек 0,5° × 0,625° внутри границы, помесячно 1981–2025: средняя, максимальная, минимальная температура, осадки, снегопад;
- **реанализ ERA5 (Open-Meteo)** для 7 областных центров, посуточно 1940–2025: средняя температура, осадки, снегопад.

Методы курса, применённые ниже:
1. описательная статистика;
2. проверка статистических гипотез (t-тест Уэлча, парный t-тест, тест Манна–Уитни, тренд-тест Кендалла);
3. корреляционный анализ (Пирсон, Спирмен);
4. анализ временных рядов (тренд, сезонность, STL-разложение);
5. регрессионный анализ (МНК, statsmodels);
6. кластеризация (KMeans + силуэт);
7. прогноз с машинным обучением (ARIMA, Random Forest, градиентный бустинг, гибрид) в сравнении с базовыми моделями (персистенция, климатология, линейный тренд) по скользящей проверке.

Дополнительно: сравнение двух реанализов и станции Бишкек, сравнение с сушей планеты, ограничения (автокорреляция, множественные сравнения).
""")

code("""
import json, warnings
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
from scipy import stats
import statsmodels.api as sm
from statsmodels.tsa.seasonal import STL
from statsmodels.tsa.arima.model import ARIMA
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score, mean_absolute_error, mean_squared_error, r2_score
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor

warnings.filterwarnings("ignore")
pd.set_option("display.precision", 2)
plt.rcParams.update({"figure.dpi": 110, "figure.figsize": (10, 4), "axes.grid": True, "grid.alpha": .3})
DATA, FIG, APP = Path("data"), Path("figures"), Path("data/app")
FIG.mkdir(exist_ok=True); APP.mkdir(exist_ok=True)

gm = pd.read_parquet(DATA / "grid_monthly.parquet")
ga = pd.read_parquet(DATA / "grid_annual.parquet")
cm = pd.read_parquet(DATA / "city_monthly.parquet")
ca = pd.read_parquet(DATA / "city_annual.parquet")
cities = pd.read_csv(DATA / "cities.csv")
ga["snow_share"] = 100 * ga.snow / ga.precip
ca["snow_share"] = 100 * ca.snow / ca.precip
NORM_G = (1981, 2010)   # норма для сетки (POWER начинается с 1981)
NORM_C = (1951, 1980)   # классическая норма для рядов ERA5
assert ca.city.nunique() == 7, "не все города ERA5 скачаны"
print("сетка:", ga.cell.nunique(), "ячеек,", ga.year.min(), "–", ga.year.max())
print("города ERA5:", sorted(ca.city.unique()), ca.year.min(), "–", ca.year.max())
""")

md("## 1. Описательная статистика")
code("""
country = ga.groupby("year")[["tmean", "tmax", "tmin", "precip", "snow", "snow_share"]].mean()
desc = country.describe().T
desc["CV, %"] = 100 * desc["std"] / desc["mean"].abs()
display(desc.round(2))
print("Ячейки: высота от", ga.elev.min(), "до", ga.elev.max(), "м, медиана", ga.elev.median())
""")
code("""
clim = gm.groupby("month")[["tmean", "tmax", "tmin", "precip", "snow"]].mean()
display(clim.round(1).T)
fig, ax = plt.subplots(1, 2, figsize=(12, 4))
ax[0].plot(clim.index, clim.tmean, "o-", c="C3", label="средняя")
ax[0].fill_between(clim.index, clim.tmin, clim.tmax, alpha=.15, color="C3", label="min–max месяца")
ax[0].set(title="Годовой ход температуры (сетка, 1981–2025)", xlabel="месяц", ylabel="°C"); ax[0].legend()
ax[1].bar(clim.index, clim.precip, color="C0", label="осадки"); ax[1].bar(clim.index, clim.snow, color="C9", label="в т.ч. снег")
ax[1].set(title="Осадки по месяцам", xlabel="месяц", ylabel="мм"); ax[1].legend()
plt.tight_layout(); plt.savefig(FIG / "01_climatology.png"); plt.show()
""")
code("""
city_desc = ca.groupby("city").agg(t_mean=("tmean", "mean"), t_std=("tmean", "std"), t_min=("tmean", "min"),
                                   t_max=("tmean", "max"), precip=("precip", "mean"), snow=("snow", "mean"),
                                   elev=("elev", "first"))
display(city_desc.sort_values("t_mean").round(2))
""")

md("## 2. Тренды и аномалии по каждой ячейке")
code("""
def trend(df, col, by):
    out = {}
    for k, g in df.groupby(by):
        r = stats.linregress(g.year, g[col])
        out[k] = (r.slope * 10, r.pvalue)
    return pd.DataFrame(out, index=[f"tr_{col}", f"p_{col}"]).T

cells = ga.groupby("cell")[["lat", "lon", "elev"]].first()
for col in ["tmean", "tmax", "tmin", "precip", "snow", "snow_share"]:
    cells = cells.join(trend(ga, col, "cell"))
norm = ga[ga.year.between(*NORM_G)].groupby("cell")[["tmean", "precip", "snow", "snow_share"]].mean().add_prefix("norm_")
cells = cells.join(norm)
ga = ga.merge(norm, left_on="cell", right_index=True)
ga["t_anom"] = ga.tmean - ga.norm_tmean
ga["p_anom"] = 100 * (ga.precip / ga.norm_precip - 1)
ga["s_anom"] = 100 * (ga.snow / ga.norm_snow - 1)
ga["ss_anom"] = ga.snow_share - ga.norm_snow_share
print(f"Тренд средней t: от {cells.tr_tmean.min():.2f} до {cells.tr_tmean.max():.2f} °C/10 лет, "
      f"значим (p<0,05) в {(cells.p_tmean < .05).mean():.0%} ячеек")
display(cells[["tr_tmean", "tr_tmin", "tr_tmax", "tr_precip", "tr_snow_share"]].describe().round(3))
fig, ax = plt.subplots(figsize=(11, 4.5))
sc = ax.scatter(cells.lon, cells.lat, c=cells.tr_tmean, cmap="RdBu_r", s=260, marker="s", vmin=-.5, vmax=.5)
ax.scatter(cities.lon, cities.lat, c="k", s=15)
for _, r in cities.iterrows(): ax.annotate(r.city, (r.lon, r.lat), xytext=(3, 3), textcoords="offset points", fontsize=8)
plt.colorbar(sc, label="°C / 10 лет"); ax.set(title="Тренд средней годовой температуры, 1981–2025", xlabel="долгота", ylabel="широта")
ax.set_aspect(1.3); plt.tight_layout(); plt.savefig(FIG / "02_trend_map.png"); plt.show()
""")

md("## 3. Проверка гипотез")
md("""
**H0:** средняя годовая температура в периоды 1951–1980 и 1991–2020 одинакова; **H1:** во втором периоде она выше.
Применяем односторонний t-тест Уэлча (равенство дисперсий не предполагается) и непараметрический тест Манна–Уитни; тренд проверяем тестом τ Кендалла.
""")
code("""
rows = []
for city, g in ca.groupby("city"):
    a = g[g.year.between(1951, 1980)].tmean; b = g[g.year.between(1991, 2020)].tmean
    t = stats.ttest_ind(b, a, equal_var=False, alternative="greater")
    u = stats.mannwhitneyu(b, a, alternative="greater")
    tau = stats.kendalltau(g.year, g.tmean)
    rows.append(dict(city=city, norm_51_80=a.mean(), mean_91_20=b.mean(), delta=b.mean() - a.mean(),
                     t=t.statistic, p_t=t.pvalue, p_mw=u.pvalue, kendall_tau=tau.statistic, p_tau=tau.pvalue))
tests = pd.DataFrame(rows).set_index("city")
display(tests.style.format({"p_t": "{:.1e}", "p_mw": "{:.1e}", "p_tau": "{:.1e}"}, precision=2))
print("H0 отвергается при α = 0,05 во всех городах:", bool((tests.p_t < .05).all()))
""")
code("""
# Парный t-тест по 80 ячейкам: 1981–2000 против 2006–2025
early = ga[ga.year.between(1981, 2000)].groupby("cell").tmean.mean()
late = ga[ga.year.between(2006, 2025)].groupby("cell").tmean.mean()
pt = stats.ttest_rel(late, early, alternative="greater")
d = late - early
print(f"Потепление ячеек: среднее {d.mean():.2f} °C, 95% ДИ [{d.mean() - 1.96 * d.sem():.2f}; {d.mean() + 1.96 * d.sem():.2f}], "
      f"t = {pt.statistic:.1f}, p = {pt.pvalue:.1e}; потеплели {(d > 0).mean():.0%} ячеек")
# Доля снега в осадках, ERA5: 1951–1980 против 1991–2020
for city, g in ca.groupby("city"):
    a = g[g.year.between(1951, 1980)].snow_share; b = g[g.year.between(1991, 2020)].snow_share
    print(f"{city:12s} доля снега: {a.mean():5.1f}% → {b.mean():5.1f}%  p = {stats.ttest_ind(b, a, equal_var=False, alternative='less').pvalue:.3f}")
""")

md("## 4. Корреляционный анализ")
code("""
feat = cells[["tr_tmean", "tr_tmin", "tr_tmax", "tr_precip", "tr_snow_share", "elev", "lat", "lon",
              "norm_tmean", "norm_precip", "norm_snow_share"]]
pear, spear = feat.corr(), feat.corr(method="spearman")
fig, ax = plt.subplots(figsize=(8, 6.5))
im = ax.imshow(pear, cmap="RdBu_r", vmin=-1, vmax=1)
ax.set_xticks(range(len(pear)), pear.columns, rotation=60, ha="right"); ax.set_yticks(range(len(pear)), pear.columns)
for i in range(len(pear)):
    for j in range(len(pear)): ax.text(j, i, f"{pear.iat[i, j]:.2f}", ha="center", va="center", fontsize=7)
plt.colorbar(im); ax.set_title("Корреляции Пирсона по 80 ячейкам"); ax.grid(False)
plt.tight_layout(); plt.savefig(FIG / "03_corr.png"); plt.show()
r_elev, p_elev = stats.pearsonr(cells.elev, cells.tr_tmean)
print(f"Высота ↔ тренд t: r = {r_elev:.2f} (p = {p_elev:.3f}); Спирмен ρ = {spear.loc['elev', 'tr_tmean']:.2f}")
r2, p2 = stats.pearsonr(country.tmean, country.snow_share)
print(f"Годовая t страны ↔ доля снега: r = {r2:.2f} (p = {p2:.1e})")
""")

md("## 5. Временные ряды: тренд, сезонность, STL")
code("""
# STL помесячной температуры Бишкека (ERA5, 1940–2025), период 12 мес
b = cm[cm.city == "Бишкек"].assign(date=lambda d: pd.to_datetime(dict(year=d.year, month=d.month, day=1))).set_index("date").tmean
res = STL(b, period=12, robust=True).fit()
fig = res.plot(); fig.set_size_inches(11, 7); fig.suptitle("STL-разложение: Бишкек, средняя месячная t (ERA5)", y=1.01)
plt.tight_layout(); plt.savefig(FIG / "04_stl_bishkek.png", bbox_inches="tight"); plt.show()
tr = res.trend.resample("YE").mean()
print(f"Трендовая компонента: {tr.loc['1951':'1980'].mean():.2f} °C (1951–1980) → {tr.loc['2016':'2025'].mean():.2f} °C (2016–2025)")
amp = res.seasonal.groupby(res.seasonal.index.year).agg(lambda s: s.max() - s.min())
print(f"Амплитуда сезонности: {amp.loc[1941:1970].mean():.1f} °C (1941–1970) → {amp.loc[1996:2025].mean():.1f} °C (1996–2025)")
""")
code("""
# сезонные тренды по сетке: какое время года теплеет быстрее (декабрь относим к зиме следующего года)
season = {12: "зима", 1: "зима", 2: "зима", 3: "весна", 4: "весна", 5: "весна",
          6: "лето", 7: "лето", 8: "лето", 9: "осень", 10: "осень", 11: "осень"}
s = gm.assign(season=gm.month.map(season), syear=np.where(gm.month == 12, gm.year + 1, gm.year))
s = s[s.syear.between(1982, 2025)].groupby(["season", "syear"]).tmean.mean().reset_index()
season_tr = s.groupby("season").apply(lambda g: stats.linregress(g.syear, g.tmean).slope * 10).rename("°C/10 лет")
display(season_tr.round(2).to_frame())
""")

md("## 6. Регрессионный анализ")
code("""
X = sm.add_constant(cells[["elev", "lat", "lon"]].assign(elev=lambda d: d.elev / 1000))
ols = sm.OLS(cells.tr_tmean, X).fit()
print(ols.summary().tables[1]); print(f"R² = {ols.rsquared:.2f}, F p-value = {ols.f_pvalue:.3g}")
""")
code("""
city_reg = []
for city, g in ca.groupby("city"):
    for start in (1940, 1975):
        h = g[g.year >= start]
        m = sm.OLS(h.tmean, sm.add_constant(h.year)).fit()
        lo, hi = m.conf_int().loc["year"] * 10
        city_reg.append(dict(city=city, period=f"{start}–2025", trend=m.params.year * 10, ci_lo=lo, ci_hi=hi, r2=m.rsquared))
city_reg = pd.DataFrame(city_reg)
display(city_reg.pivot(index="city", columns="period", values="trend").round(2))
""")

md("## 7. Кластеризация ячеек (KMeans)")
code("""
F = ["tr_tmean", "tr_tmin", "elev", "norm_tmean", "norm_precip", "norm_snow_share"]
Z = StandardScaler().fit_transform(cells[F])
sil = {k: silhouette_score(Z, KMeans(k, n_init=20, random_state=0).fit_predict(Z)) for k in range(2, 8)}
print({k: round(v, 3) for k, v in sil.items()})
K = max(range(3, 7), key=sil.get)  # 2 кластера слишком грубо для карты
km = KMeans(K, n_init=50, random_state=0).fit(Z)
order = cells.assign(c=km.labels_).groupby("c").elev.mean().sort_values().index  # 1 — самая низкая зона
cells["cluster"] = pd.Series(km.labels_, index=cells.index).map({c: i + 1 for i, c in enumerate(order)})
prof = cells.groupby("cluster").agg(ячеек=("elev", "size"), высота=("elev", "mean"), t_норма=("norm_tmean", "mean"),
                                    тренд_t=("tr_tmean", "mean"), тренд_tmin=("tr_tmin", "mean"),
                                    осадки=("norm_precip", "mean"), доля_снега=("norm_snow_share", "mean"))
print("K =", K); display(prof.round(2))
""")

md("## 8. Прогноз: базовые модели и скользящая проверка")
md("""
Ряд — средняя годовая температура по 7 областным центрам (ERA5, 1940–2025) в виде аномалии к норме 1951–1980.

**Модели.** Базовые: персистенция (значение последнего года обучения), климатология (среднее последних 10 лет обучения),
линейный тренд с 1940 г. и с 1975 г. Сложные: ARIMA(1,1,1) со сносом, Random Forest и градиентный бустинг на лагах ряда
(рекурсивный прогноз), гибрид «тренд с 1940 + бустинг по остаткам».

**Скользящая проверка (backtest).** Три точки старта: 1990, 2000, 2010. Модель учится только на годах до старта
и прогнозирует следующие 10 лет (для 2010 — 15 лет, до 2025). Лучшая модель — с наименьшей средней MAE по трём окнам,
а не по одному разбиению.

**Интервал прогноза растёт с горизонтом.** Для линейного тренда — интервал предсказания МНК (statsmodels, `obs_ci`).
Для остальных моделей — по ошибкам backtest: средний квадрат ошибки на горизонте h аппроксимируется как
σ²(h) = a + b·h² (a, b ≥ 0: межгодовой шум + ошибка наклона), интервал ±1,96·σ(h).
""")
code("""
from scipy.optimize import nnls
nat = ca.groupby("year").tmean.mean()
nat = (nat - nat.loc[NORM_C[0]:NORM_C[1]].mean()).rename("anom")
H_END, LAGS = 2050, 5
ORIGINS = {1990: 2000, 2000: 2010, 2010: 2025}   # обучение до года старта включительно, проверка — до второго года
BASE = ["Персистенция", "Климатология 10 лет", "Тренд с 1940", "Тренд с 1975"]
ML = ["ARIMA(1,1,1)", "Random Forest", "Градиентный бустинг", "Тренд + бустинг"]

def lag_frame(s):
    df = pd.DataFrame({f"lag{i}": s.shift(i) for i in range(1, LAGS + 1)})
    df["year"] = s.index
    df["roll10"] = s.shift(1).rolling(10).mean()
    return df.dropna()

def recursive(model, hist, years):
    # каждый прогноз становится лагом для следующего года
    h = hist.copy()
    for y in years:
        row = {f"lag{i}": h.iloc[-i] for i in range(1, LAGS + 1)} | {"year": y, "roll10": h.iloc[-10:].mean()}
        h.loc[y] = model.predict(pd.DataFrame([row]))[0]
    return h.loc[years]

def trend_from(s, start):
    h = s.loc[start:]
    return sm.OLS(h.values, sm.add_constant(h.index.values.astype(float))).fit()

def design(years):
    return sm.add_constant(np.asarray(years, dtype=float), has_constant="add")

def fit_predict(s, years):
    out = {"Персистенция": pd.Series(s.iloc[-1], index=years),
           "Климатология 10 лет": pd.Series(s.iloc[-10:].mean(), index=years)}
    for start in (1940, 1975):
        out[f"Тренд с {start}"] = pd.Series(trend_from(s, start).predict(design(years)), index=years)
    ar = ARIMA(s.values, order=(1, 1, 1), trend="t").fit()
    out["ARIMA(1,1,1)"] = pd.Series(ar.forecast(len(years)), index=years)
    L = lag_frame(s)
    rf = RandomForestRegressor(500, min_samples_leaf=3, random_state=0).fit(L, s.loc[L.index])
    out["Random Forest"] = recursive(rf, s, years)
    gb = GradientBoostingRegressor(n_estimators=300, max_depth=2, learning_rate=.05, random_state=0).fit(L, s.loc[L.index])
    out["Градиентный бустинг"] = recursive(gb, s, years)
    # гибрид: тренд объясняет рост (деревья не экстраполируют), бустинг — колебания остатков
    resid = s - trend_from(s, s.index[0]).predict(design(s.index))
    Lr = lag_frame(resid)
    gbr = GradientBoostingRegressor(n_estimators=200, max_depth=2, learning_rate=.05, random_state=0).fit(Lr, resid.loc[Lr.index])
    out["Тренд + бустинг"] = out["Тренд с 1940"] + recursive(gbr, resid, years)
    return out

rows, errs, bt_pred = [], [], {}
for o, end in ORIGINS.items():
    te = nat.loc[o + 1:end]
    bt_pred[o] = fit_predict(nat.loc[:o], list(te.index))
    for m, p in bt_pred[o].items():
        rows.append(dict(model=m, window=f"{o + 1}–{end}", MAE=mean_absolute_error(te, p)))
        errs += [dict(model=m, origin=o, h=int(y - o), err=float(p.loc[y] - te.loc[y])) for y in te.index]
bt, errs = pd.DataFrame(rows), pd.DataFrame(errs)
bt_wide = bt.pivot(index="model", columns="window", values="MAE")
bt_wide["среднее"] = bt_wide.mean(axis=1)
bt_wide = bt_wide.sort_values("среднее")
display(bt_wide.round(3))
best = bt_wide.index[0]
best_ml = bt_wide.loc[ML, "среднее"].idxmin()
mae_t75, mae_ml = bt_wide.loc["Тренд с 1975", "среднее"], bt_wide.loc[best_ml, "среднее"]
print(f"Лучшая по средней MAE backtest: {best} ({bt_wide.loc[best, 'среднее']:.3f} °C)")
print(f"Тренд с 1975: {mae_t75:.3f} °C; лучшая сложная модель ({best_ml}): {mae_ml:.3f} °C")
if mae_ml >= mae_t75:
    print("Вывод: на 45–85 годовых точках сложные модели не превосходят линейный тренд с 1975 г.; "
          "ML полезен для описания колебаний, а не долгосрочного роста.")
else:
    print(f"Вывод: {best_ml} точнее тренда с 1975 г. на {mae_t75 - mae_ml:.3f} °C по средней MAE трёх окон.")
""")
code("""
# σ(h) по ошибкам backtest: MSE(h) ≈ a + b·h², a, b ≥ 0
mse_h = errs.assign(e2=errs.err ** 2).groupby(["model", "h"]).e2.mean()
def sigma_h(model, hs):
    m = mse_h.loc[model]
    (a, b), _ = nnls(np.c_[np.ones(len(m)), m.index.values.astype(float) ** 2], m.values)
    return np.sqrt(a + b * np.asarray(hs, dtype=float) ** 2)

years_f = list(range(2026, H_END + 1))
pred_f = fit_predict(nat, years_f)
if best.startswith("Тренд с "):
    # МНК не учитывает автокорреляцию: берём более широкий из интервала МНК и интервала по ошибкам backtest
    fr = trend_from(nat, int(best[-4:])).get_prediction(design(years_f)).summary_frame(alpha=.05)
    sd = 1.96 * sigma_h(best, np.array(years_f) - 2025)
    lo = np.minimum(fr.obs_ci_lower.values, pred_f[best].values - sd)
    hi = np.maximum(fr.obs_ci_upper.values, pred_f[best].values + sd)
    band_src = "шире из двух: интервал МНК и ошибки backtest"
else:
    sd = sigma_h(best, np.array(years_f) - 2025)
    lo, hi = pred_f[best].values - 1.96 * sd, pred_f[best].values + 1.96 * sd
    band_src = "ошибки backtest, σ²(h) = a + b·h²"
band = pd.DataFrame({"lo": lo, "hi": hi}, index=years_f)
print(f"{best}: 2035 → {pred_f[best].loc[2035]:+.2f} [{band.lo[2035]:+.2f}; {band.hi[2035]:+.2f}], "
      f"2050 → {pred_f[best].loc[2050]:+.2f} [{band.lo[2050]:+.2f}; {band.hi[2050]:+.2f}] ({band_src})")
print("Для сравнения, ±1,96·σ(h) по backtest для тренда с 1975 на 2035 и 2050:",
      np.round(1.96 * sigma_h("Тренд с 1975", [10, 25]), 2))
# чувствительность к рекордному 2025 году: та же модель без него
p_no25 = fit_predict(nat.loc[:2024], list(range(2025, 2036)))[best].loc[2035]
sens_2025 = float(pred_f[best].loc[2035] - p_no25)
print(f"Без 2025 г. прогноз на 2035: {p_no25:+.2f} °C, разница {sens_2025:+.2f} °C"
      + (" — больше 0,2 °C, прогноз чувствителен к рекорду" if abs(sens_2025) > .2 else " — в пределах 0,2 °C"))

fig, ax = plt.subplots(figsize=(11, 4.5))
ax.bar(nat.index, nat, color=np.where(nat > 0, "#c0392b", "#2c7fb8"), alpha=.55, width=.9, label="факт (аномалия)")
for m, p in pred_f.items():
    ax.plot(p.index, p, lw=2.5 if m == best else 1, label=m)
ax.fill_between(years_f, band.lo, band.hi, alpha=.15, color="C0", label="95% интервал (лучшая)")
ax.axvline(2025.5, c="k", lw=.8, ls="--")
ax.set(title="Аномалия средней годовой t по 7 областным центрам к норме 1951–1980 и прогноз", ylabel="°C"); ax.legend(ncol=3, fontsize=7)
plt.tight_layout(); plt.savefig(FIG / "05_forecast.png"); plt.show()
print({m: round(float(p.loc[2035]), 2) for m, p in pred_f.items()})
""")
code("""
# прогноз по ячейкам: продление линейного тренда каждой ячейки (1981–2025), аномалия к норме 1981–2010
lin = {c: stats.linregress(g.year, g.t_anom) for c, g in ga.groupby("cell")}
for y in (2035, 2050):
    cells[f"fc{y}"] = [lin[c].intercept + lin[c].slope * y for c in cells.index]
# прогноз по городам: линейный тренд с 1975 года, аномалия к норме 1951–1980, 95% интервал прогноза
cfc = []
for city, g in ca.groupby("city"):
    nrm = g[g.year.between(*NORM_C)].tmean.mean(); h = g[g.year >= 1975]
    m = sm.OLS(h.tmean.values - nrm, sm.add_constant(h.year.values)).fit()
    pr = m.get_prediction(np.array([[1, 2035], [1, 2050]])).summary_frame(alpha=.05)
    cfc.append(dict(city=city, fc2035=pr["mean"][0], fc2035_lo=pr.obs_ci_lower[0], fc2035_hi=pr.obs_ci_upper[0],
                    fc2050=pr["mean"][1], fc2050_lo=pr.obs_ci_lower[1], fc2050_hi=pr.obs_ci_upper[1]))
cfc = pd.DataFrame(cfc).set_index("city"); display(cfc.round(2))
print(f"Ячейки: аномалия к 2035 в среднем {cells.fc2035.mean():.2f} °C, к 2050 — {cells.fc2050.mean():.2f} °C (к норме 1981–2010)")
""")

md("## 9. Горы и снег: изотерма 0 °C и климатические дни")
code("""
# Высота нулевой изотермы: для каждого года регрессия t ячейки ~ высота по 80 ячейкам, h0 = −a / b
iso = []
for y, g in ga.groupby("year"):
    r_ = stats.linregress(g.elev, g.tmean)
    iso.append(dict(year=y, h0=-r_.intercept / r_.slope, lapse=r_.slope * 1000, r2=r_.rvalue ** 2))
iso = pd.DataFrame(iso)
iso_tr = stats.linregress(iso.year, iso.h0)
print(f"Градиент t по высоте: {iso.lapse.mean():.2f} °C/км (R² ≈ {iso.r2.mean():.2f})")
print(f"Изотерма 0 °C: {iso[iso.year <= 1990].h0.mean():.0f} м (1981–1990) → {iso[iso.year >= 2016].h0.mean():.0f} м (2016–2025); "
      f"тренд {iso_tr.slope * 10:+.0f} м/10 лет, p = {iso_tr.pvalue:.1e}")
fig, ax = plt.subplots(figsize=(10, 3.5))
ax.plot(iso.year, iso.h0, "o-", c="C0"); ax.plot(iso.year, iso_tr.intercept + iso_tr.slope * iso.year, "--", c="C3")
ax.set(title="Высота среднегодовой изотермы 0 °C", ylabel="м"); plt.tight_layout(); plt.savefig(FIG / "06_isotherm.png"); plt.show()
""")
code("""
# Климатические дни по суточным рядам ERA5
cd = pd.read_parquet(DATA / "city_daily.parquet")
cd["year"] = cd.time.dt.year
def days(g):
    t = g.set_index("time").tmean
    roll = t.rolling(7, center=True).mean()
    spring = roll[(roll >= 5) & (roll.index.month <= 7)]
    return pd.Series(dict(frost=(t < 0).sum(), warm=(t >= 20).sum(), season=(t > 5).sum(),
                          spring=spring.index[0].dayofyear if len(spring) else np.nan))
cdays = cd.groupby(["city", "year"]).apply(days).reset_index()
cmp_ = cdays.assign(p=np.select([cdays.year.between(1951, 1980), cdays.year.between(2016, 2025)], ["1951–1980", "2016–2025"], "")) \\
            .query("p != ''").groupby(["city", "p"])[["frost", "warm", "season", "spring"]].mean().unstack("p")
display(cmp_.round(0))
dd = {k: float((cmp_[k]["2016–2025"] - cmp_[k]["1951–1980"]).mean()) for k in ["frost", "warm", "season", "spring"]}
print({k: round(v, 1) for k, v in dd.items()})
""")

md("## 11. Два реанализа и метеостанция")
md("""
Для 7 городов сравниваем ERA5 (точка города) и ячейку MERRA-2, в которую попадает город (`cities.csv:cell`), за 1981–2025.
Ячейки в среднем стоят выше городов, поэтому сравниваем **аномалии к своей норме 1981–2010**, а не абсолютную температуру.
Дополнительно — открытый ряд станции Бишкек (WMO 38353, Meteostat, только полные годы).
""")
code("""
both = (ca[ca.year >= 1981].merge(cities[["city", "cell"]], on="city").rename(columns={"tmean": "t_era5"})
        .merge(ga[["cell", "year", "tmean"]].rename(columns={"tmean": "t_merra"}), on=["cell", "year"]))
anom = lambda s: s - s.loc[NORM_G[0]:NORM_G[1]].mean()
rows = []
for city, g in both.groupby("city"):
    g = g.set_index("year")
    a, b = anom(g.t_era5), anom(g.t_merra)
    te, tm = stats.linregress(a.index, a).slope * 10, stats.linregress(b.index, b).slope * 10
    rows.append(dict(city=city, elev_city=int(g.elev.iloc[0]), elev_cell=int(cells.loc[g.cell.iloc[0], "elev"]),
                     trend_era5=te, trend_merra=tm, diff=te - tm, r=stats.pearsonr(a, b)[0]))
src = pd.DataFrame(rows).set_index("city")
display(src.round(2))
print(f"Ячейки выше городов в среднем на {(src.elev_cell - src.elev_city).mean():.0f} м; "
      f"r годовых аномалий {src.r.min():.2f}–{src.r.max():.2f} (среднее {src.r.mean():.2f}); "
      f"тренд ERA5 {src.trend_era5.mean():.2f}, MERRA-2 {src.trend_merra.mean():.2f} °C/10 лет")
""")
code("""
ms = pd.read_csv(DATA / "raw/ext/meteostat_38353_monthly.csv.gz", header=None,
                 names=["year", "month", "tavg", "tmin", "tmax", "prcp", "wspd", "pres", "tsun"])
mc = ms.dropna(subset=["tavg"]).groupby("year").tavg.agg(["mean", "count"])
station = mc[mc["count"] == 12]["mean"]
bk = ca[ca.city == "Бишкек"].set_index("year").tmean
yrs = station.index.intersection(bk.index)
st_a, er_a = anom(station.loc[yrs]), anom(bk.loc[yrs])
r_st = stats.pearsonr(st_a, er_a)[0]
y75 = yrs[yrs >= 1975]
tr_st, tr_er = (stats.linregress(y75, s.loc[y75]).slope * 10 for s in (station, bk))
print(f"Станция Бишкек: {len(yrs)} полных лет ({yrs.min()}–{yrs.max()}, пропуски: "
      f"{sorted(set(range(yrs.min(), yrs.max() + 1)) - set(yrs))})")
print(f"r годовых аномалий станция ↔ ERA5 = {r_st:.2f}; тренд {y75.min()}–{y75.max()}: станция {tr_st:+.2f}, ERA5 {tr_er:+.2f} °C/10 лет; "
      f"средняя разница ERA5 − станция {(bk.loc[yrs] - station.loc[yrs]).mean():+.1f} °C")
""")

md("## 12. Сравнение с сушей планеты")
md("""
Годовые аномалии температуры суши: NOAA NCEI Climate at a Glance (NOAAGlobalTemp, суша, 1850–2025) и Berkeley Earth
(Global Land, до 2024). Тренд считаем сами МНК за те же годы, что и у наших рядов. Сравнение — только с сушей:
над океаном потепление медленнее, и сравнение суши Кыргызстана со «средним по миру» завышало бы разницу.
""")
code("""
noaa = pd.read_csv(DATA / "raw/ext/noaa_land.csv", comment="#")
na = noaa.assign(year=noaa.Date // 100).groupby("year")["Departure from Average"].agg(["mean", "count"])
na = na[na["count"] == 12]["mean"]
be = pd.read_csv(DATA / "raw/ext/be_land_summary.txt", comment="%", sep=r"\\s+", header=None).set_index(0)[1]
slope = lambda s, a, b: stats.linregress(s.loc[a:b].index, s.loc[a:b].values).slope * 10
land = dict(noaa_1975=slope(na, 1975, 2025), noaa_1981=slope(na, 1981, 2025),
            be_1975=slope(be, 1975, 2024), be_1981=slope(be, 1981, 2024))
print({k: round(v, 2) for k, v in land.items()})
print(f"Города (ERA5, 1975–2025): {city_reg[city_reg.period == '1975–2025'].trend.mean():.2f}; "
      f"страна (MERRA-2, 1981–2025): {cells.tr_tmean.mean():.2f}; суша планеты 1975–2025: {land['noaa_1975']:.2f} (NOAA), "
      f"1975–2024: {land['be_1975']:.2f} (Berkeley Earth) °C/10 лет")
""")

md("## 13. Ограничения и поправки")
md("""
- **Автокорреляция годовых рядов.** Соседние годы похожи, поэтому обычные p-значения t-теста и МНК оптимистичны.
  Для трендов рядов страны и городов ниже — тест Манна–Кендалла с поправкой Хамеда–Рао (дисперсия S умножается на n/n*,
  считается по значимым автокорреляциям рангов ряда без тренда Сена; n/n* < 1 не используем — поправка только
  увеличивает p).
- **Множественные сравнения.** Доля значимых ячеек посчитана без поправки; ниже — с поправкой Бенджамини–Хохберга (FDR 5%).
  Соседние ячейки к тому же коррелированы между собой, так что 80 тестов не независимы.
- **MERRA-2** — ячейка ~50 км, горный рельеф сглажен; осадки и снег в горах неточны.
- **Ранний ERA5** (1940-е) усваивал мало наблюдений и менее надёжен.
- **Прогноз** — статистическое продление ряда, а не климатическая модель: сценарии выбросов не учитываются.
  Интервал МНК не учитывает автокорреляцию остатков, поэтому для тренда берётся более широкий из интервала МНК
  и интервала по ошибкам скользящей проверки.
""")
code("""
from statsmodels.stats.multitest import multipletests
def mk_hamed_rao(x):
    x = np.asarray(x, dtype=float); n = len(x)
    i, j = np.triu_indices(n, 1)
    s = np.sign(x[j] - x[i]).sum()
    sen = np.median((x[j] - x[i]) / (j - i))
    r = stats.rankdata(x - sen * np.arange(n)); r = r - r.mean()
    k = np.arange(1, n)
    acf = np.array([np.sum(r[:-kk] * r[kk:]) for kk in k]) / np.sum(r * r)
    sig = np.abs(acf) > stats.norm.ppf(.975) / np.sqrt(n)
    ratio = 1 + 2 / (n * (n - 1) * (n - 2)) * np.sum(((n - k) * (n - k - 1) * (n - k - 2) * acf)[sig])
    var = n * (n - 1) * (2 * n + 5) / 18
    z0 = (s - np.sign(s)) / np.sqrt(var)
    z = (s - np.sign(s)) / np.sqrt(var * max(ratio, 1))  # консервативно: поправка только увеличивает p
    return dict(n=n, sen=sen * 10, p_mk=2 * stats.norm.sf(abs(z0)), p_hr=2 * stats.norm.sf(abs(z)), n_ratio=ratio,
                lag1=acf[0])

grid_anom = ga.groupby("year").t_anom.mean()
mk = pd.DataFrame({"города ERA5 1975–2025": mk_hamed_rao(nat.loc[1975:]),
                   "города ERA5 1940–2025": mk_hamed_rao(nat),
                   "сетка MERRA-2 1981–2025": mk_hamed_rao(grid_anom)}).T
mk["p_ols"] = [stats.linregress(s.index, s.values).pvalue for s in (nat.loc[1975:], nat, grid_anom)]
print(mk.to_string(float_format=lambda v: f"{v:.3g}"))
fdr = multipletests(cells.p_tmean, alpha=.05, method="fdr_bh")[0]
print(f"Значимых ячеек: без поправки {(cells.p_tmean < .05).mean():.0%}, с поправкой Бенджамини–Хохберга {fdr.mean():.0%}")
""")
code("""
# тренды: показатель × источник × период — чтобы не смешивать периоды и источники
trends_table = [
    dict(показатель="средняя t", источник="ERA5, 7 областных центров", период="1940–2025", тренд=city_reg[city_reg.period == "1940–2025"].trend.mean()),
    dict(показатель="средняя t", источник="ERA5, 7 областных центров", период="1975–2025", тренд=city_reg[city_reg.period == "1975–2025"].trend.mean()),
    dict(показатель="средняя t (аномалия)", источник="ERA5, 7 областных центров", период="1981–2025", тренд=src.trend_era5.mean()),
    dict(показатель="средняя t (аномалия)", источник="MERRA-2, ячейки 7 городов", период="1981–2025", тренд=src.trend_merra.mean()),
    dict(показатель="средняя t", источник="MERRA-2, 80 ячеек (вся страна)", период="1981–2025", тренд=cells.tr_tmean.mean()),
    dict(показатель="минимум месяца", источник="MERRA-2, 80 ячеек", период="1981–2025", тренд=cells.tr_tmin.mean()),
    dict(показатель="максимум месяца", источник="MERRA-2, 80 ячеек", период="1981–2025", тренд=cells.tr_tmax.mean()),
    dict(показатель="средняя t", источник="станция Бишкек (Meteostat)", период=f"{y75.min()}–{y75.max()}, полные годы", тренд=tr_st),
    dict(показатель="средняя t", источник="ERA5, Бишкек", период=f"{y75.min()}–{y75.max()}, те же годы", тренд=tr_er),
    dict(показатель="суша планеты", источник="NOAA NCEI", период="1975–2025", тренд=land["noaa_1975"]),
    dict(показатель="суша планеты", источник="Berkeley Earth", период="1975–2024", тренд=land["be_1975"]),
]
display(pd.DataFrame(trends_table).round(2))
""")

md("## 10. Экспорт лёгких данных для приложения")
code("""
names = {}
for c, r in prof.iterrows():
    names[c] = ("Долины и предгорья" if r.высота < 1800 else "Среднегорья" if r.высота < 2700
                else "Высокогорья" if r.высота < 3300 else "Высокогорные плато и ледники")
dup = pd.Series(names).duplicated(keep=False)
for c in names:
    if dup[c]:
        names[c] += " — быстрое потепление" if prof.loc[c, "тренд_t"] >= prof.тренд_t.median() else " — медленное потепление"
clusters_info = [dict(cluster=int(c), name=names[c], cells=int(r.ячеек), elev=round(r.высота), norm_t=round(r.t_норма, 1),
                      trend=round(r.тренд_t, 3), trend_tmin=round(r.тренд_tmin, 3), precip=round(r.осадки), snow_share=round(r.доля_снега, 1))
                 for c, r in prof.iterrows()]
json.dump(clusters_info, open(APP / "clusters.json", "w"), ensure_ascii=False, indent=1)

cells.reset_index().round(4).to_parquet(APP / "cell_stats.parquet", index=False)
ga[["cell", "year", "tmean", "precip", "snow", "snow_share", "t_anom", "p_anom", "s_anom", "ss_anom"]].round(2).to_parquet(APP / "cell_year.parquet", index=False)
creg = city_reg.pivot(index="city", columns="period", values="trend")
creg.columns = ["trend_1940", "trend_1975"]
cst = tests.join(cfc).join(creg).reset_index()
# p-значения не округляем: round(4) превращал p ~ 1e-8 в 0, и приложение показывало ложное «< 10⁻¹⁵»
cst.round({c: 4 for c in cst.columns if not c.startswith("p_")}).to_parquet(APP / "city_stats.parquet", index=False)
fc = pd.DataFrame({"year": list(nat.index) + years_f})
fc["fact"] = fc.year.map(nat)
for m in pred_f:  # 2011–2025 — прогноз из окна backtest со стартом 2010, дальше — модель на всём ряду
    fc[m] = fc.year.map(pd.concat([bt_pred[2010][m], pred_f[m]]))
fc["lo"], fc["hi"] = fc.year.map(band.lo), fc.year.map(band.hi)
fc.round(3).to_parquet(APP / "forecast_country.parquet", index=False)
bt_wide.reset_index().round(3).to_parquet(APP / "backtest.parquet", index=False)
(src.reset_index().round(3)).to_parquet(APP / "sources_compare.parquet", index=False)

c51 = ca[ca.year.between(*NORM_C)].groupby("city")[["tmean", "snow", "snow_share"]].mean()
c_now = ca[ca.year.between(2016, 2025)].groupby("city")[["tmean", "snow", "snow_share"]].mean()
summary = dict(
    warming_cities=round(float((c_now.tmean - c51.tmean).mean()), 2),
    snow_change_pct=round(float(100 * (c_now.snow.sum() / c51.snow.sum() - 1)), 1),
    snow_share_then=round(float(c51.snow_share.mean()), 1), snow_share_now=round(float(c_now.snow_share.mean()), 1),
    trend_1975=round(float(creg.trend_1975.mean()), 2), trend_1940=round(float(creg.trend_1940.mean()), 2),
    trend_grid=round(float(cells.tr_tmean.mean()), 2),
    grid_sig_share=round(float((cells.p_tmean < .05).mean() * 100)),
    grid_warming=round(float(d.mean()), 2),
    fc2035=round(float(pred_f[best].loc[2035]), 2), fc2050=round(float(pred_f[best].loc[2050]), 2),
    fc2035_lo=round(float(band.lo[2035]), 2), fc2035_hi=round(float(band.hi[2035]), 2),
    fc2050_lo=round(float(band.lo[2050]), 2), fc2050_hi=round(float(band.hi[2050]), 2),
    fc_band=band_src, fc2035_no2025=round(float(p_no25), 2), sens_2025=round(sens_2025, 2),
    best_model=best, best_mae=round(float(bt_wide.loc[best, "среднее"]), 3),
    best_ml=best_ml, best_ml_mae=round(float(mae_ml), 3), trend75_mae=round(float(mae_t75), 3),
    hottest_year=int(nat.idxmax()), hottest_anom=round(float(nat.max()), 2),
    tmin_trend=round(float(cells.tr_tmin.mean()), 2), tmax_trend=round(float(cells.tr_tmax.mean()), 2),
    season_trends={k: round(float(v), 2) for k, v in season_tr.items()},
    elev_r=round(float(r_elev), 2), elev_p=round(float(p_elev), 3), K=int(K),
)
summary.update(
    iso_then=round(float(iso[iso.year <= 1990].h0.mean())), iso_now=round(float(iso[iso.year >= 2016].h0.mean())),
    iso_trend=round(float(iso_tr.slope * 10)), lapse=round(float(iso.lapse.mean()), 2),
    frost_change=round(dd["frost"], 1), warm_change=round(dd["warm"], 1), season_change=round(dd["season"], 1),
    spring_change=round(dd["spring"], 1),
    global_land_trend=round(land["noaa_1975"], 2), global_land_trend_be=round(land["be_1975"], 2),
    global_land_src="NOAA NCEI Climate at a Glance, суша, 1975–2025; Berkeley Earth Global Land, 1975–2024",
    src_r=round(float(src.r.mean()), 2), src_r_min=round(float(src.r.min()), 2),
    src_trend_era5=round(float(src.trend_era5.mean()), 2), src_trend_merra=round(float(src.trend_merra.mean()), 2),
    src_elev_gap=round(float((src.elev_cell - src.elev_city).mean())),
    station_r=round(float(r_st), 2), station_years=int(len(yrs)), station_trend=round(float(tr_st), 2),
    station_era5_trend=round(float(tr_er), 2), station_period=f"{y75.min()}–{y75.max()}",
    grid_sig_share_fdr=round(float(fdr.mean() * 100)),
    mk_p_hr_1975=float(mk.loc["города ERA5 1975–2025", "p_hr"]), mk_p_hr_grid=float(mk.loc["сетка MERRA-2 1981–2025", "p_hr"]),
)
json.dump(summary, open(APP / "summary.json", "w"), ensure_ascii=False, indent=1)
iso.round(3).to_parquet(APP / "isotherm.parquet", index=False)
cdays.to_parquet(APP / "city_days.parquet", index=False)
pear.round(3).to_parquet(APP / "corr.parquet")
methods = dict(
    ols={k: dict(coef=round(float(ols.params[k]), 4), se=round(float(ols.bse[k]), 4), p=float(ols.pvalues[k])) for k in ols.params.index},
    ols_r2=round(float(ols.rsquared), 3), ols_f_p=float(ols.f_pvalue),
    silhouette={int(k): round(float(v), 3) for k, v in sil.items()},
    paired=dict(mean=round(float(d.mean()), 3), t=round(float(pt.statistic), 2), p=float(pt.pvalue), warmer=round(float((d > 0).mean()), 3)),
    corr_snow=dict(r=round(float(r2), 2), p=float(p2)),
    stl_amp_then=round(float(amp.loc[1941:1970].mean()), 2), stl_amp_now=round(float(amp.loc[1996:2025].mean()), 2),
    iso_p=float(iso_tr.pvalue),
    mk={k: {c: float(v) for c, v in r.items()} for k, r in mk.iterrows()},
    trends_table=[{k: (round(float(v), 3) if k == "тренд" else v) for k, v in r.items()} for r in trends_table],
)
json.dump(methods, open(APP / "methods.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(summary, ensure_ascii=False, indent=1))
print(sorted((f.name, f.stat().st_size // 1024) for f in APP.iterdir()))
""")

md("""
## Выводы
Итоговые цифры — в выводе последней ячейки (`data/app/summary.json`); интерпретация — на главной странице приложения.
""")

nb = nbf.v4.new_notebook(cells=C, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}})
nbf.write(nb, ROOT / "analysis.ipynb")
print("ok", len(C), "ячеек")
