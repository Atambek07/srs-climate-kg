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
7. прогноз с машинным обучением (линейная регрессия, ARIMA, Random Forest, градиентный бустинг) с оценкой точности на отложенной выборке.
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

md("## 8. Прогноз: сравнение моделей")
md("""
Ряд — средняя годовая температура по 7 областным центрам (ERA5, 1940–2025) в виде аномалии к норме 1951–1980.
Обучение — 1940–2010, проверка — 2011–2025 (15 лет, модели этих лет не видят). Сравниваем:
линейный тренд, ARIMA(1,1,1) со сносом, Random Forest и градиентный бустинг на лагах ряда (рекурсивный прогноз),
и гибрид «линейный тренд + бустинг по остаткам».
""")
code("""
nat = ca.groupby("year").tmean.mean()
nat = (nat - nat.loc[NORM_C[0]:NORM_C[1]].mean()).rename("anom")
TRAIN_END, H_END, LAGS = 2010, 2050, 5
train, test = nat.loc[:TRAIN_END], nat.loc[TRAIN_END + 1:]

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

def fit_predict(s, years):
    out = {}
    X = s.index.values[:, None]
    lr = LinearRegression().fit(X, s.values)
    out["Линейный тренд"] = pd.Series(lr.predict(np.array(years)[:, None]), index=years)
    ar = ARIMA(s.values, order=(1, 1, 1), trend="t").fit()
    out["ARIMA(1,1,1)"] = pd.Series(ar.forecast(len(years)), index=years)
    L = lag_frame(s)
    rf = RandomForestRegressor(500, min_samples_leaf=3, random_state=0).fit(L, s.loc[L.index])
    out["Random Forest"] = recursive(rf, s, years)
    gb = GradientBoostingRegressor(n_estimators=300, max_depth=2, learning_rate=.05, random_state=0).fit(L, s.loc[L.index])
    out["Градиентный бустинг"] = recursive(gb, s, years)
    # гибрид: тренд объясняет рост (деревья не экстраполируют), бустинг — колебания остатков
    resid = s - lr.predict(X)
    Lr = lag_frame(resid)
    gbr = GradientBoostingRegressor(n_estimators=200, max_depth=2, learning_rate=.05, random_state=0).fit(Lr, resid.loc[Lr.index])
    out["Тренд + бустинг"] = out["Линейный тренд"] + recursive(gbr, resid, years)
    return out

pred_test = fit_predict(train, list(test.index))
metrics = pd.DataFrame({m: dict(MAE=mean_absolute_error(test, p), RMSE=mean_squared_error(test, p) ** .5,
                                R2=r2_score(test, p), bias=(p - test).mean()) for m, p in pred_test.items()}).T.sort_values("MAE")
display(metrics.round(3))
best = metrics.index[0]; print("Лучшая модель на 2011–2025:", best)
""")
code("""
# переобучаем на всём ряду и прогнозируем до 2050
years_f = list(range(2026, H_END + 1))
pred_f = fit_predict(nat, years_f)
resid_sd = (test - pred_test[best]).std()
fig, ax = plt.subplots(figsize=(11, 4.5))
ax.bar(nat.index, nat, color=np.where(nat > 0, "#c0392b", "#2c7fb8"), alpha=.55, width=.9, label="факт (аномалия)")
for m, p in pred_f.items():
    ax.plot(p.index, p, lw=2.5 if m == best else 1.2, label=m)
ax.fill_between(years_f, pred_f[best] - 1.96 * resid_sd, pred_f[best] + 1.96 * resid_sd, alpha=.15, color="C0")
ax.axvline(2025.5, c="k", lw=.8, ls="--")
ax.set(title="Аномалия средней годовой t по 7 областным центрам к норме 1951–1980 и прогноз", ylabel="°C"); ax.legend(ncol=3, fontsize=8)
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
tests.join(cfc).join(creg).reset_index().round(4).to_parquet(APP / "city_stats.parquet", index=False)
fc = pd.DataFrame({"year": list(nat.index) + years_f})
fc["fact"] = fc.year.map(nat)
for m in pred_f:
    fc[m] = fc.year.map(pd.concat([pred_test[m], pred_f[m]]))
fc.round(3).to_parquet(APP / "forecast_country.parquet", index=False)
metrics.reset_index(names="model").round(3).to_parquet(APP / "metrics.parquet", index=False)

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
    fc_sd=round(float(resid_sd), 2),
    best_model=best, best_mae=round(float(metrics.loc[best, "MAE"]), 3),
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
    global_trend=0.2,  # справочно: глобальная t, NASA GISTEMP v4, ≈0,2 °C/10 лет с конца 1970-х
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
