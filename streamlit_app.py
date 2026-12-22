"""Потепление климата в Кыргызстане — интерактивное приложение СРС.
Запуск: streamlit run streamlit_app.py. Данные готовит analysis.ipynb (data/app/)."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import pydeck as pdk
import streamlit as st
import streamlit.components.v1 as components
from plotly.colors import sample_colorscale
from plotly.offline import get_plotlyjs_version

st.set_page_config(page_title="Потепление в Кыргызстане", page_icon="🌡️", layout="wide")
D = Path(__file__).parent / "data"
APP = D / "app"
WARM, COLD, MUTED = "#ff6b4a", "#4aa3ff", "#8a93ab"
DIVERGING = "RdBu_r"
WET = [[0, "#8c510a"], [.5, "#f5f5f5"], [1, "#01665e"]]  # сухо → норма → влажно
# подложка карт и plotly.js — из static/, чтобы приложение работало без интернета (план Б на защите)
PCFG = {"topojsonURL": "app/static/topojson/", "displaylogo": False}
# ширину экрана сервер не знает: телефон определяем по User-Agent и уменьшаем высоту карт
MOBILE = "Mobi" in (st.context.headers.get("User-Agent") or "")

st.markdown("""
<style>
.block-container {padding-top: 2rem; max-width: 1400px;}
.kpi {background: linear-gradient(160deg, #1a2240 0%, #121933 100%); border: 1px solid #263055;
      border-radius: 16px; padding: 18px 20px; height: 100%;}
.kpi .v {font-size: clamp(2rem, 3.4vw, 3.2rem); font-weight: 750; line-height: 1.05; letter-spacing: -.02em;}
.kpi .l {color: #c3cade; font-size: .98rem; margin-top: 6px;}
.kpi .s {color: #8a93ab; font-size: .82rem; margin-top: 8px;}
.hero {position: relative; border-radius: 18px; overflow: hidden; padding: 2.4rem 2rem 2rem; margin-bottom: 1rem;}
.hero .bg {position: absolute; inset: 0; opacity: .85;}
.hero .shade {position: absolute; inset: 0; background: linear-gradient(180deg, rgba(11,16,32,.55) 0%, rgba(11,16,32,.92) 100%);}
.hero .in {position: relative;}
.hero h1 {font-size: clamp(1.8rem, 3.6vw, 3.1rem); font-weight: 780; letter-spacing: -.02em; margin-bottom: .2rem; color: #fff;}
.hero p {color: #d5dbea; font-size: 1.1rem; max-width: 60rem;}
.hero .yrs {display: flex; justify-content: space-between; color: #c3cade; font-size: .8rem; margin-top: 1.2rem;}
.fact {background: #121933; border: 1px solid #263055; border-radius: 14px; padding: 14px 16px; height: 100%;}
.fact b {font-size: 1.5rem; display: block; margin-bottom: 4px;}
@keyframes rise {from {opacity: 0; transform: translateY(10px);} to {opacity: 1; transform: none;}}
.kpi, .fact {animation: rise .6s ease-out both;}
@media (prefers-reduced-motion: reduce) {.kpi, .fact {animation: none;}}
.lead {font-size: 1.12rem; line-height: 1.6; background: #121933; border-left: 4px solid #ff6b4a;
       padding: 14px 18px; border-radius: 0 12px 12px 0;}
.zone {border-radius: 14px; padding: 14px 16px; background: #121933; border: 1px solid #263055; margin-bottom: 10px;}
.src {color: #8a93ab; font-size: .85rem;}
.foot {color: #6f7894; font-size: .78rem; line-height: 1.5; border-top: 1px solid #263055; margin-top: 3rem; padding-top: 1rem;}
@media (max-width: 640px) {
  .block-container {padding: 1rem .8rem 2rem;}
  [data-testid="stHorizontalBlock"]:has(.kpi) {flex-wrap: wrap; gap: .6rem;}
  [data-testid="stHorizontalBlock"]:has(.kpi) > [data-testid="stColumn"] {flex: 1 1 calc(50% - .6rem); min-width: calc(50% - .6rem);}
  .kpi {padding: 12px 12px;}
  .kpi .v {font-size: 1.7rem;}
  .kpi .l {font-size: .86rem;}
  .kpi .s {font-size: .74rem;}
  .lead {font-size: 1rem; padding: 12px 14px;}
  h1 {font-size: 1.7rem !important;}
}
</style>""", unsafe_allow_html=True)


# ---------- данные ----------
@st.cache_data
def load():
    j = lambda f: json.loads((D / f).read_text(encoding="utf-8"))
    return dict(
        cells_geo=j("cells.geojson"), border=j("kg_border.geojson"), regions=j("kg_regions.geojson"),
        cities=pd.read_csv(D / "cities.csv"),
        city_annual=pd.read_parquet(D / "city_annual.parquet"),
        city_monthly=pd.read_parquet(D / "city_monthly.parquet"),
        cs=pd.read_parquet(APP / "cell_stats.parquet"),
        cy=pd.read_parquet(APP / "cell_year.parquet"),
        city_stats=pd.read_parquet(APP / "city_stats.parquet").set_index("city"),
        fc=pd.read_parquet(APP / "forecast_country.parquet"),
        backtest=pd.read_parquet(APP / "backtest.parquet").set_index("model"),
        clusters=json.loads((APP / "clusters.json").read_text(encoding="utf-8")),
        summary=json.loads((APP / "summary.json").read_text(encoding="utf-8")),
        methods=json.loads((APP / "methods.json").read_text(encoding="utf-8")),
        iso=pd.read_parquet(APP / "isotherm.parquet"),
        city_days=pd.read_parquet(APP / "city_days.parquet"),
        sources=pd.read_parquet(APP / "sources_compare.parquet"),
        corr=pd.read_parquet(APP / "corr.parquet"),
        hydro=pd.read_csv(D / "raw" / "ext" / "owid_hydro_share_kgz.csv"),
    )


X = load()
S = X["summary"]
HYDRO = X["hydro"].iloc[-1].pipe(lambda r: {"share": r.Hydropower, "year": int(r.Year)})
CITY_ORDER = ["Бишкек", "Ош", "Джалал-Абад", "Талас", "Нарын", "Каракол", "Баткен"]
MONTHS = ["янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]


def num(x, nd=1, sign=False):
    """Число в русской записи: десятичная запятая, настоящий минус."""
    s = f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}"
    return s.replace(".", ",").replace("-", "−")


def pval(p):
    """p-значение в виде 3·10⁻⁸; машинный ноль — как «< 10⁻¹⁵»."""
    sup = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")
    if p < 1e-15:
        return "< 10⁻¹⁵"
    if p >= .001:
        return num(p, 3)
    m, e = f"{p:.0e}".split("e")
    return f"{m}·10{str(int(e)).translate(sup)}"


def kpi(col, value, label, sub="", color=WARM):
    col.markdown(f'<div class="kpi"><div class="v" style="color:{color}">{value}</div>'
                 f'<div class="l">{label}</div><div class="s">{sub}</div></div>', unsafe_allow_html=True)


def style(fig, h=420, legend=True):
    fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      height=h, margin=dict(l=10, r=10, t=40, b=10), font=dict(size=14),
                      showlegend=legend, legend=dict(orientation="h", y=-0.15))
    return fig


@st.cache_data
def outline(name):
    """Контуры GeoJSON → массивы lon/lat с разрывами None для одной линии scattergeo."""
    lon, lat = [], []
    for f in X[name]["features"]:
        g = f["geometry"]
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        for poly in polys:
            for ring in poly:
                lon += [p[0] for p in ring] + [None]
                lat += [p[1] for p in ring] + [None]
    return lon, lat


def grid_map(df, col, scale, rng, label, h=560, anim=False, hover=None, cats=None):
    """Хороплет по ячейкам сетки + границы страны и областей, областные центры.
    Проекция geo с fitbounds — карта сама вписывается в любую ширину (ноутбук, проектор)."""
    h = min(h, 360) if MOBILE else h
    kw = dict(color_discrete_map=cats) if cats else dict(color_continuous_scale=scale, range_color=rng)
    fig = px.choropleth(df, geojson=X["cells_geo"], locations="cell", color=col,
                        animation_frame="year" if anim else None, hover_data=hover or {}, labels={col: label}, **kw)
    fig.update_traces(marker_line_width=0, selector=dict(type="choropleth"))
    for name, color, width in (("regions", "rgba(255,255,255,.35)", .8), ("border", "#ffffff", 2)):
        lon, lat = outline(name)
        fig.add_scattergeo(lon=lon, lat=lat, mode="lines", line=dict(color=color, width=width),
                           hoverinfo="skip", showlegend=False)
    c = X["cities"]
    fig.add_scattergeo(lat=c.lat, lon=c.lon, text=c.city, mode="markers+text", textposition="top right",
                       marker=dict(size=8, color="#ffffff", line=dict(color="#0b1020", width=1)),
                       textfont=dict(color="#ffffff", size=14), hoverinfo="text", showlegend=False)
    fig.update_geos(fitbounds="locations", projection_type="mercator", visible=False, bgcolor="rgba(0,0,0,0)",
                    showland=True, landcolor="#141b30", showlakes=True, lakecolor="#1d3a5c",
                    showcountries=True, countrycolor="#2c3555", resolution=50)
    fig.update_layout(height=h, margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor="rgba(0,0,0,0)",
                      # шкала под картой: карта занимает всю ширину, что важно на телефоне
                      coloraxis_colorbar=dict(title=dict(text=label, side="top"), orientation="h", x=.5, xanchor="center",
                                              y=0, yanchor="top", thickness=12, len=.7),
                      font=dict(size=13, color="#e8ecf4"),
                      legend=dict(bgcolor="rgba(11,16,32,.8)", y=.02, x=.01, yanchor="bottom"))
    if anim:
        play = fig.layout.updatemenus[0].buttons[0].args[1]
        play["frame"]["duration"], play["transition"]["duration"] = 450, 150
        fig.layout.sliders[0].currentvalue = dict(prefix="", font=dict(size=30, color=WARM), xanchor="right")
    return fig


def stripes(series, title, h=230):
    lim = max(abs(np.nanpercentile(series, 3)), abs(np.nanpercentile(series, 97)))
    fig = go.Figure(go.Heatmap(z=series.values[None, :], x=series.index, colorscale=DIVERGING, zmid=0, zmin=-lim, zmax=lim,
                               showscale=False, hovertemplate="%{x}: %{z:+.2f} °C<extra></extra>"))
    fig.update_layout(height=h, margin=dict(l=0, r=0, t=36 if title else 0, b=24), title=title,
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(size=13, color="#aab3cc"),
                      yaxis=dict(visible=False), xaxis=dict(showgrid=False, tickfont=dict(color="#8a93ab"), dtick=10))
    return fig


def city_anom(city=None):
    """Аномалия средней годовой t к норме 1951–1980: по городу или среднее по 7 центрам."""
    ca = X["city_annual"]
    g = ca.groupby("year").tmean.mean() if city is None else ca[ca.city == city].set_index("year").tmean
    return g - g.loc[1951:1980].mean()


# ---------- страницы ----------
def home():
    a = city_anom()
    lim = max(abs(np.nanpercentile(a, 3)), abs(np.nanpercentile(a, 97)))
    cols = sample_colorscale(DIVERGING, ((a.clip(-lim, lim) + lim) / (2 * lim)).tolist())
    w = 100 / len(cols)  # фон — полосы потепления: каждый год — своя полоса
    grad = ", ".join(f"{c} {i * w:.2f}% {(i + 1) * w:.2f}%" for i, c in enumerate(cols))
    st.markdown(f'<div class="hero"><div class="bg" style="background:linear-gradient(90deg,{grad})"></div>'
                '<div class="shade"></div><div class="in"><h1>Кыргызстан теплеет. Где и насколько?</h1>'
                '<p>Реанализы ERA5 (1940–2025) и MERRA-2 (1981–2025), 80 ячеек сетки, 7 областных центров, '
                'статистика и машинное обучение.</p>'
                f'<div class="yrs"><span>{a.index.min()}</span><span>каждая полоса — год</span>'
                f'<span>{a.index.max()}</span></div></div></div>', unsafe_allow_html=True)
    c = st.columns(4)
    kpi(c[0], f"{num(S['warming_cities'], 1, True)} °C", "потепление 2016–2025 к норме 1951–1980",
        "среднее по 7 областным центрам, ERA5")
    kpi(c[1], f"{num(S['snow_share_now'] - S['snow_share_then'], 1, True)} п.п.", "доля снега в осадках",
        f"{num(S['snow_share_then'])}% → {num(S['snow_share_now'])}%; снегопад {num(S['snow_change_pct'], 0, True)}%",
        color=COLD)
    kpi(c[2], f"{num(S['fc2035'], 1, True)} °C", "аномалия в 2035 году (7 центров)",
        f"модель «{S['best_model']}» — лучшая по скользящей проверке; "
        f"95% интервал {num(S['fc2035_lo'], 1, True)} … {num(S['fc2035_hi'], 1, True)} °C")
    kpi(c[3], num(S['trend_1975'], 2, True), "°C за 10 лет: города с 1975 года (ERA5)",
        f"вся страна по MERRA-2 (1981–2025): {num(S['trend_grid'], 2, True)}")
    st.write("")
    fastest = max(S["season_trends"], key=S["season_trends"].get)
    st.markdown(
        f'<div class="lead">Последнее десятилетие в областных центрах в среднем на <b>{num(S["warming_cities"])} °C</b> '
        f'теплее нормы 1951–1980 годов; с 1975 года они теплеют на <b>{num(S["trend_1975"], 2)} °C за 10 лет</b> '
        f'(суша планеты за те же годы — на {num(S["global_land_trend_be"], 2)}–{num(S["global_land_trend"], 2)} °C '
        f'по Berkeley Earth и NOAA), '
        f'по сетке быстрее всего теплеет {fastest}. Снега в осадках становится меньше: его доля упала с {num(S["snow_share_then"])}% '
        f'до {num(S["snow_share_now"])}%. Если тренд 1975–2025 сохранится, к 2035 году аномалия достигнет около '
        f'<b>{num(S["fc2035"], 1, True)} °C</b>, к 2050 — <b>{num(S["fc2050"], 1, True)} °C</b>. '
        f'Сетка MERRA-2 по всей стране даёт более медленное потепление ({num(S["trend_grid"], 2)} °C за 10 лет): '
        f'в тех же точках городов MERRA-2 показывает {num(S["src_trend_merra"], 2)}, а ERA5 — {num(S["src_trend_era5"], 2)}, '
        f'так что разница во многом зависит от реанализа.</div>',
        unsafe_allow_html=True)
    st.write("")
    f = st.columns(3)
    facts = [(f"+{S['iso_now'] - S['iso_then']} м", "поднялась среднегодовая изотерма 0 °C (1980-е → 2016–2025)"),
             (f"на {num(-S['spring_change'], 0)} дней", "раньше наступает весна в областных центрах"),
             (f"{num(S['trend_1975'], 2)} и {num(S['global_land_trend_be'], 2)}–{num(S['global_land_trend'], 2)}",
              "°C за 10 лет: города с 1975 г. теплеют примерно как суша планеты")]
    for col, (v, t) in zip(f, facts, strict=True):
        col.markdown(f'<div class="fact"><b>{v}</b><span class="src">{t}</span></div>', unsafe_allow_html=True)
    st.write("")
    l, r = st.columns([1.35, 1])
    with l:
        st.subheader("Скорость потепления, 1981–2025")
        cs = X["cs"].assign(tr=lambda d: d.tr_tmean.round(2))
        fig = grid_map(cs, "tr", "Reds", [0, max(.4, cs.tr.max())], "°C/10 лет", h=430, hover={"elev": True})
        fig.update_traces(marker_opacity=np.where(cs.p_tmean < .05, 1, .35), selector=dict(type="choropleth"))
        st.plotly_chart(fig, width="stretch", config=PCFG)
        st.caption(f"Бледные ячейки — тренд статистически не значим (p ≥ 0,05); значим в {S['grid_sig_share']}% ячеек.")
    with r:
        st.subheader("Каждая полоса — год")
        st.plotly_chart(stripes(city_anom(), "", h=250), width="stretch", config=PCFG)
        st.caption("Аномалия средней годовой температуры по 7 областным центрам к норме 1951–1980 (ERA5). "
                   f"Самый тёплый год — {S['hottest_year']} ({num(S['hottest_anom'], 1, True)} °C).")
        seas = pd.Series(S["season_trends"]).reindex(["зима", "весна", "лето", "осень"])
        fig = go.Figure(go.Bar(x=seas.index, y=seas.values, marker_color=[COLD, "#7ccf8a", WARM, "#e3a948"],
                               text=[num(v, 2, True) for v in seas.values], textposition="outside", cliponaxis=False))
        st.plotly_chart(style(fig, 240, False).update_layout(title="Тренд по сезонам, °C/10 лет (сетка 1981–2025)",
                                                              yaxis=dict(visible=False)), width="stretch", config=PCFG)


def map_page():
    st.title("Карта аномалий по годам")
    st.caption("Сетка NASA POWER (MERRA-2) 0,5° × 0,625°, 80 ячеек внутри границы. Аномалия — отклонение от нормы 1981–2010 "
               "в каждой ячейке. Сетка начинается с 1981 г.: более ранних бесплатных сеточных данных нужной детальности нет.")
    opts = {"Температура": ("t_anom", DIVERGING, [-2.5, 2.5], "Δt, °C"),
            "Осадки": ("p_anom", WET, [-60, 60], "осадки, % к норме"),
            "Снег": ("s_anom", "RdBu", [-80, 80], "снегопад, % к норме")}
    a, b = st.columns([2, 1])
    var = a.segmented_control("Показатель", list(opts), default="Температура") or "Температура"
    anim = b.toggle("Анимация 1981 → 2025", help="Нажмите ▶ под картой — страна «краснеет» по годам")
    col, scale, rng, label = opts[var]
    cy = X["cy"]
    if anim:
        st.plotly_chart(grid_map(cy.sort_values("year"), col, scale, rng, label, h=620, anim=True), width="stretch", config=PCFG)
        return
    year = st.slider("Год", 1981, 2025, 2025)
    df = cy[cy.year == year]
    l, r = st.columns([3, 1])
    with l:
        st.plotly_chart(grid_map(df, col, scale, rng, label, h=560,
                                 hover={"tmean": ":.1f", "precip": ":.0f", "snow": ":.0f"}), width="stretch", config=PCFG)
    with r:
        by_year = cy.groupby("year")[col].mean()
        unit = "°C" if col == "t_anom" else "%"
        st.metric(f"Средняя аномалия {year}", f"{num(by_year.loc[year], 1 if unit == '°C' else 0, True)} {unit}")
        st.metric("Место среди 45 лет", f"{int(by_year.rank(ascending=False).loc[year])}-е",
                  help="1 — самое высокое значение за 1981–2025")
        st.metric("Ячеек выше нормы", f"{(df[col] > 0).mean():.0%}")
        fig = go.Figure(go.Bar(x=by_year.index, y=by_year.values,
                               marker_color=[WARM if y == year else ("#8d3b2e" if v > 0 else "#2e5a86") for y, v in by_year.items()]))
        st.plotly_chart(style(fig, 260, False).update_layout(title=f"По стране, {label}"), width="stretch", config=PCFG)


def city_page():
    st.title("Мой город")
    city = st.selectbox("Областной центр", CITY_ORDER)
    ca = X["city_annual"][lambda d: d.city == city].set_index("year")
    cs = X["city_stats"].loc[city]
    norm, now = ca.tmean.loc[1951:1980].mean(), ca.tmean.loc[2016:2025].mean()
    c = st.columns(5)
    c[0].metric("Норма 1951–1980", f"{num(norm)} °C")
    c[1].metric("2016–2025", f"{num(now)} °C", f"{num(now - norm, 1, True)} °C", delta_color="inverse")
    c[2].metric("Тренд с 1975 г., °C/10 лет", num(cs.trend_1975, 2, True))
    c[3].metric("Прогноз 2035", f"{num(cs.fc2035, 1, True)} °C",
                help=f"Аномалия к норме 1951–1980; 95% интервал: {num(cs.fc2035_lo, 1, True)} … {num(cs.fc2035_hi, 1, True)} °C")
    c[4].metric("p-значение t-теста", pval(cs.p_t),
                help="Односторонний t-тест Уэлча, 1951–1980 против 1991–2020: p < 0,05 — потепление статистически значимо")
    dd = days_cmp().loc[city]
    st.markdown("**Климатические дни: 1951–1980 → 2016–2025**")
    c = st.columns(4)
    c[0].metric("Морозных дней", f"{dd.frost.now:.0f}", f"{num(dd.frost.now - dd.frost.then, 0, True)}",
                delta_color="off", help=f"было {dd.frost.then:.0f}; средняя суточная t < 0 °C")
    c[1].metric("Тёплых дней", f"{dd.warm.now:.0f}", f"{num(dd.warm.now - dd.warm.then, 0, True)}",
                delta_color="off", help=f"было {dd.warm.then:.0f}; средняя суточная t ≥ 20 °C")
    c[2].metric("Сезон > +5 °C", f"{dd.season.now:.0f} дн.", f"{num(dd.season.now - dd.season.then, 0, True)}",
                delta_color="off", help=f"было {dd.season.then:.0f} дней")
    c[3].metric("Весна", doy(dd.spring.now), f"{num(dd.spring.now - dd.spring.then, 0, True)} дн.",
                delta_color="off", help=f"было {doy(dd.spring.then)}; переход скользящей 7-дневной t через +5 °C")
    roll = ca.tmean.rolling(10, center=True, min_periods=5).mean()
    rec = ca.loc[1975:]
    k, b0 = np.polyfit(rec.index, rec.tmean, 1)
    yrs = np.arange(1975, 2036)
    warm = np.where(ca.tmean > norm, WARM, COLD)
    fig = go.Figure()
    fig.add_hline(y=norm, line=dict(color=MUTED, dash="dot"), annotation_text="норма 1951–1980",
                  annotation_position="top left", annotation_font_color=MUTED)
    fig.add_scatter(x=ca.index, y=ca.tmean, mode="markers", marker=dict(color=warm, size=7), name="год",
                    hovertemplate="%{x}: %{y:.1f} °C<extra></extra>")
    fig.add_scatter(x=roll.index, y=roll, line=dict(color="#ffffff", width=3), name="скользящее среднее 10 лет")
    fig.add_scatter(x=yrs, y=k * yrs + b0, line=dict(color=WARM, width=2, dash="dash"), name="тренд с 1975 → 2035")
    fig.update_yaxes(title="°C")
    st.plotly_chart(style(fig, 420).update_layout(title=f"{city}: средняя годовая температура, ERA5 1940–2025"), width="stretch", config=PCFG)
    st.plotly_chart(stripes(city_anom(city), f"Полосы потепления: {city}", h=170), width="stretch", config=PCFG)
    l, r = st.columns(2)
    m = X["city_monthly"][lambda d: d.city == city]
    mn = m[m.year.between(1951, 1980)].groupby("month").tmean.mean()
    hm = m.assign(a=m.tmean - m.month.map(mn)).pivot(index="month", columns="year", values="a")
    fig = go.Figure(go.Heatmap(z=hm.values, x=hm.columns, y=MONTHS, colorscale=DIVERGING, zmid=0, zmin=-5, zmax=5,
                               colorbar=dict(title="Δt, °C", thickness=12), hovertemplate="%{y} %{x}: %{z:+.1f} °C<extra></extra>"))
    l.plotly_chart(style(fig, 380).update_layout(title="Аномалия каждого месяца к норме 1951–1980",
                                                 yaxis=dict(autorange="reversed")), width="stretch", config=PCFG)
    ss = (100 * ca.snow / ca.precip).rolling(10, center=True, min_periods=5).mean()
    fig = go.Figure(go.Scatter(x=ss.index, y=ss, fill="tozeroy", line=dict(color=COLD, width=3), fillcolor="rgba(74,163,255,.18)",
                               hovertemplate="%{x}: %{y:.1f}%<extra></extra>"))
    r.plotly_chart(style(fig, 380, False).update_layout(title="Доля снега в осадках, % (скользящее среднее 10 лет)"), width="stretch", config=PCFG)


def curtain(fig_a, fig_b, label_a, label_b, h=560):
    """Две карты друг над другом; верхняя обрезается по положению «шторки» (тянуть мышью или пальцем)."""
    cfg = {"staticPlot": True, "responsive": True, "topojsonURL": PCFG["topojsonURL"]}
    a = fig_a.to_html(include_plotlyjs=False, full_html=False, config=cfg, default_height=h, default_width="100%")
    b = fig_b.to_html(include_plotlyjs=False, full_html=False, config=cfg, default_height=h, default_width="100%")
    html = f"""
<script src="app/static/plotly.min.js"></script>
<script>if (!window.Plotly) document.write('<script src="https://cdn.plot.ly/plotly-{get_plotlyjs_version()}.min.js"><\\/script>')</script>
<style>
 body{{margin:0;background:transparent;font-family:sans-serif}}
 #w{{position:relative;height:{h}px;overflow:hidden;border-radius:14px;cursor:ew-resize;touch-action:none;user-select:none}}
 .l{{position:absolute;inset:0}} #top{{clip-path:inset(0 50% 0 0)}}
 #bar{{position:absolute;top:0;bottom:0;left:50%;width:3px;background:#fff;box-shadow:0 0 8px #000}}
 #knob{{position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);width:38px;height:38px;border-radius:50%;
        background:#fff;color:#0b1020;display:flex;align-items:center;justify-content:center;font-weight:700}}
 .tag{{position:absolute;top:12px;padding:6px 12px;border-radius:20px;background:rgba(11,16,32,.85);color:#fff;font-size:15px}}
</style>
<div id="w"><div class="l">{b}</div><div class="l" id="top">{a}</div>
 <div id="bar"></div><div id="knob">⇔</div>
 <span class="tag" style="left:12px">◀ {label_a}</span><span class="tag" style="right:12px">{label_b} ▶</span></div>
<script>
 const w=document.getElementById('w');let down=false;
 function set(x){{const r=w.getBoundingClientRect();const p=Math.min(98,Math.max(2,(x-r.left)/r.width*100));
  document.getElementById('top').style.clipPath=`inset(0 ${{100-p}}% 0 0)`;
  document.getElementById('bar').style.left=p+'%';document.getElementById('knob').style.left=p+'%';}}
 w.addEventListener('pointerdown',e=>{{down=true;set(e.clientX)}});
 window.addEventListener('pointerup',()=>down=false);
 w.addEventListener('pointermove',e=>{{if(down)set(e.clientX)}});
</script>"""
    components.html(html, height=h + 10)


def before_after():
    st.title("Было и стало")
    st.caption("Тяните шторку: слева 1981–1990, справа 2016–2025. Цвет — аномалия средней годовой температуры к норме 1981–2010.")
    cy = X["cy"]
    dec = lambda a, b: cy[cy.year.between(a, b)].groupby("cell", as_index=False).t_anom.mean()
    d1, d2 = dec(1981, 1990), dec(2016, 2025)
    lim = [-1, 1]
    curtain(grid_map(d1, "t_anom", DIVERGING, lim, "Δt, °C"), grid_map(d2, "t_anom", DIVERGING, lim, "Δt, °C"),
            "1981–1990", "2016–2025", h=360 if MOBILE else 560)
    diff = d2.t_anom - d1.t_anom
    c = st.columns(3)
    c[0].metric("Средний прирост", f"{num(diff.mean(), 2, True)} °C")
    c[1].metric("Максимум по ячейке", f"{num(diff.max(), 2, True)} °C")
    c[2].metric("Потеплело ячеек", f"{(diff > 0).mean():.0%}")
    st.subheader("Областные центры: 1950-е против 2010-х (ERA5)")
    ca = X["city_annual"]
    t = pd.DataFrame({"1951–1960": ca[ca.year.between(1951, 1960)].groupby("city").tmean.mean(),
                      "2011–2020": ca[ca.year.between(2011, 2020)].groupby("city").tmean.mean()}).reindex(CITY_ORDER)
    fig = go.Figure([go.Bar(name="1951–1960", x=t.index, y=t["1951–1960"], marker_color=COLD),
                     go.Bar(name="2011–2020", x=t.index, y=t["2011–2020"], marker_color=WARM, cliponaxis=False,
                            text=[f"{num(v, 1, True)} °C" for v in t["2011–2020"] - t["1951–1960"]], textposition="outside")])
    st.plotly_chart(style(fig, 400).update_layout(barmode="group", yaxis_title="средняя годовая t, °C"), width="stretch", config=PCFG)
    with st.expander("Две карты рядом"):
        l, r = st.columns(2)
        l.plotly_chart(grid_map(d1, "t_anom", DIVERGING, lim, "Δt, °C", h=380), width="stretch", config=PCFG, key="m1")
        r.plotly_chart(grid_map(d2, "t_anom", DIVERGING, lim, "Δt, °C", h=380), width="stretch", config=PCFG, key="m2")


def stripes_page():
    st.title("Полосы потепления")
    st.caption("Warming stripes (идея Эда Хокинса): каждая полоса — один год, цвет — отклонение средней годовой температуры "
               "от нормы 1951–1980. Синие — холоднее нормы, красные — теплее. Реанализ ERA5, 1940–2025.")
    st.plotly_chart(stripes(city_anom(), "Кыргызстан (среднее по 7 областным центрам)", h=320), width="stretch", config=PCFG)
    city = st.selectbox("Город", CITY_ORDER)
    st.plotly_chart(stripes(city_anom(city), city, h=220), width="stretch", config=PCFG)
    with st.expander("Все города"):
        for c in CITY_ORDER:
            st.plotly_chart(stripes(city_anom(c), c, h=120), width="stretch", config=PCFG, key=f"s_{c}")


def forecast_page():
    st.title("Прогноз до 2050 года")
    fc, bt = X["fc"], X["backtest"]
    models = list(bt.index)
    best = S["best_model"]
    c = st.columns(3)
    kpi(c[0], f"{num(S['fc2035'], 1, True)} °C", "аномалия в 2035 году",
        f"модель: {best}; 95% интервал {num(S['fc2035_lo'], 1, True)} … {num(S['fc2035_hi'], 1, True)} °C")
    kpi(c[1], f"{num(S['fc2050'], 1, True)} °C", "аномалия в 2050 году",
        f"95% интервал {num(S['fc2050_lo'], 1, True)} … {num(S['fc2050_hi'], 1, True)} °C; к норме 1951–1980")
    kpi(c[2], f"{num(S['best_mae'], 2)} °C", "средняя ошибка (MAE) скользящей проверки",
        "три окна: 1991–2000, 2001–2010, 2011–2025 — годы, которых модель не видела", color=COLD)
    st.write("")
    ml_lost = S["best_ml_mae"] >= S["trend75_mae"]
    st.markdown(
        '<div class="lead">' + (
            f'Ни ARIMA, ни модели машинного обучения <b>не превзошли линейный тренд с 1975 года</b>: лучшая из них ({S["best_ml"]}) ошибается '
            f'в среднем на {num(S["best_ml_mae"], 2)} °C против {num(S["trend75_mae"], 2)} °C у тренда. На 45–85 годовых '
            'точках этого недостаточно для сложных моделей; ML полезен для описания колебаний, а не долгосрочного роста.'
            if ml_lost else
            f'Лучшая сложная модель ({S["best_ml"]}) точнее тренда с 1975 года: {num(S["best_ml_mae"], 2)} °C '
            f'против {num(S["trend75_mae"], 2)} °C.') +
        f' Без рекордного 2025 года прогноз на 2035 год был бы {num(S["fc2035_no2025"], 1, True)} °C '
        f'(разница {num(S["sens_2025"], 2, True)} °C).</div>', unsafe_allow_html=True)
    st.write("")
    show = st.multiselect("Модели", models, default=list(dict.fromkeys([best, S["best_ml"], "Персистенция"])))
    f = fc[fc.fact.notna()]
    fig = go.Figure(go.Bar(x=f.year, y=f.fact, marker_color=np.where(f.fact > 0, "#8d3b2e", "#2e5a86"), name="факт"))
    palette = dict(zip(models, [WARM, "#ffd166", "#7ccf8a", "#c77dff", "#4aa3ff", "#e3a948", "#8a93ab", "#ff9fb2"], strict=True))
    fut = fc[fc.year > 2025]
    fig.add_scatter(x=list(fut.year) + list(fut.year[::-1]), y=list(fut.hi) + list(fut.lo[::-1]),
                    fill="toself", fillcolor="rgba(255,107,74,.15)", line=dict(width=0),
                    name=f"95% интервал ({best})", hoverinfo="skip")
    for m in show:
        p = fc[fc[m].notna()]
        fig.add_scatter(x=p.year, y=p[m], name=m, line=dict(color=palette[m], width=4 if m == best else 2))
    fig.add_vrect(x0=2010.5, x1=2025.5, fillcolor="#ffffff", opacity=.05, line_width=0,
                  annotation_text="проверка 2011–2025", annotation_position="top left")
    st.plotly_chart(style(fig, 470).update_layout(yaxis_title="Δt к норме 1951–1980, °C"), width="stretch", config=PCFG)
    st.caption("Аномалия средней годовой температуры 7 областных центров (ERA5). На 2011–2025 показан прогноз моделей, "
               "обученных только до 2010 года; после 2025 — модели, обученные на всём ряду. Интервал расширяется с горизонтом "
               f"({S['fc_band']}).")
    l, r = st.columns([1, 1.25])
    with l:
        st.subheader("Скользящая проверка, MAE °C")
        t = bt[["среднее"] + [c for c in bt.columns if c != "среднее"]].rename_axis("модель")
        st.dataframe(t.style.format("{:.2f}").highlight_min(color="#2a5a3a"), width="stretch")
        st.caption("Модель учится на годах до старта и прогнозирует следующее окно. Строки отсортированы по средней MAE. "
                   "Персистенция, климатология и тренды — базовые модели: сложная модель имеет смысл, только если она их "
                   "обгоняет. Деревья (Random Forest, бустинг) не экстраполируют за пределы значений из обучения.")
        st.subheader("Областные центры")
        cs = X["city_stats"].reindex(CITY_ORDER)
        cell = lambda y: [f"{num(a, 1, True)} ({num(lo, 1, True)}…{num(hi, 1, True)})"
                          for a, lo, hi in zip(cs[f"fc{y}"], cs[f"fc{y}_lo"], cs[f"fc{y}_hi"], strict=True)]
        st.dataframe(pd.DataFrame({"2035, °C": cell(2035), "2050, °C": cell(2050)}, index=cs.index.rename("город")),
                     width="stretch")
        st.caption("Линейный тренд 1975–2025, аномалия к норме 1951–1980, в скобках 95% интервал прогноза.")
    with r:
        yr = st.segmented_control("Карта прогноза", [2035, 2050], default=2035) or 2035
        cs = X["cs"].assign(fc=lambda d: d[f"fc{yr}"].round(2))
        st.plotly_chart(grid_map(cs, "fc", DIVERGING, [-2.5, 2.5], "Δt, °C", h=470, hover={"elev": True}), width="stretch", config=PCFG)
        st.caption("Продление линейного тренда каждой ячейки MERRA-2 (1981–2025), аномалия к норме 1981–2010. "
                   "Это продление местных трендов без скользящей проверки — показывает различия между районами.")


def clusters_page():
    st.title("Климатические зоны")
    st.caption(f"KMeans по 6 признакам ячейки (тренд средней и минимальной t, высота, норма t, осадков и доли снега); "
               f"число кластеров K = {S['K']} выбрано по коэффициенту силуэта.")
    info = {z["cluster"]: z for z in X["clusters"]}
    pal = ["#ffd166", "#ff6b4a", "#c77dff", "#4aa3ff", "#7ccf8a", "#e3e3e3"]
    label = {c: f"{c}. {z['name']}" for c, z in info.items()}
    cs = X["cs"].assign(zone=lambda d: d.cluster.map(label))
    colors = {label[c]: pal[i] for i, c in enumerate(sorted(info))}
    l, r = st.columns([1.6, 1])
    with l:
        st.plotly_chart(grid_map(cs, "zone", None, None, "Зона", h=560, cats=colors,
                                 hover={"elev": True, "tr_tmean": ":.2f"}), width="stretch", config=PCFG)
    with r:
        for i, c in enumerate(sorted(info)):
            z = info[c]
            st.markdown(
                f'<div class="zone" style="border-left:6px solid {pal[i]}"><b>{label[c]}</b><br>'
                f'<span class="src">{z["cells"]} ячеек · высота ~{z["elev"]} м · норма {num(z["norm_t"])} °C · '
                f'осадки {z["precip"]} мм/год · снег {num(z["snow_share"])}% осадков</span><br>'
                f'Теплеет на <b style="color:{WARM}">{num(z["trend"], 2, True)} °C/10 лет</b>, '
                f'минимумы месяца — на {num(z["trend_tmin"], 2, True)}</div>', unsafe_allow_html=True)
    prof = pd.DataFrame(X["clusters"]).set_index("cluster").sort_index()
    fig = go.Figure(go.Bar(x=[label[c] for c in prof.index], y=prof.trend, marker_color=pal[:len(prof)], cliponaxis=False,
                           text=[num(v, 2, True) for v in prof.trend], textposition="outside"))
    st.plotly_chart(style(fig, 320, False).update_layout(title="Скорость потепления зон, °C/10 лет"), width="stretch", config=PCFG)


def about():
    st.title("О проекте")
    st.markdown("""
**Тема:** анализ и прогнозирование потепления климата в Кыргызстане по открытым данным с применением методов машинного обучения.
СРС по дисциплине «Научные вычисления с использованием ПО», преподаватель — ст. преп. Мукашова Жаркынай.

#### Данные
| Набор | Период | Разрешение | Показатели |
|---|---|---|---|
| NASA POWER (реанализ MERRA-2) | 1981–2025, помесячно | 0,5° × 0,625°, 80 ячеек | t средняя, max, min, осадки, снегопад |
| Open-Meteo, реанализ ERA5 (ECMWF) | 1940–2025, посуточно | 7 областных центров | t средняя, осадки, снегопад |
| geoBoundaries (CC BY 4.0) | — | границы страны и областей | — |
| Meteostat, станция Бишкек (CC BY-NC 4.0) | 1936–2025, помесячно | 1 станция | t средняя — сверка с ERA5 |
| NOAA NCEI, Berkeley Earth (CC BY-NC 4.0) | 1850–2025 | суша планеты | годовые аномалии t — сравнение |
| Our World in Data / Ember (CC BY 4.0) | 2000–2025 | Кыргызстан | доля ГЭС в выработке электроэнергии |

Сетку ERA5 с 1940 года через бесплатный Open-Meteo не скачать: одна точка за 86 лет стоит ~1100 запросов при лимите 10 000 в сутки.
Поэтому сетка взята из MERRA-2 (с 1981 года), а длинные ряды с 1940 года — из ERA5 по областным центрам.

#### Методы
1. Описательная статистика, климатология по месяцам.
2. Проверка гипотез: t-тест Уэлча (1951–1980 против 1991–2020), Манна–Уитни, парный t-тест по ячейкам, τ Кендалла.
3. Корреляционный анализ (Пирсон, Спирмен): тренд, высота, координаты, норма.
4. Временные ряды: линейный тренд, сезонные тренды, STL-разложение.
5. Регрессия МНК: тренд ячейки ~ высота + широта + долгота.
6. Кластеризация KMeans с выбором K по силуэту.
7. Прогноз: базовые модели (персистенция, климатология, линейный тренд с 1940 и с 1975 г.) против ARIMA, Random Forest, градиентного бустинга и гибрида; скользящая проверка со стартом в 1990, 2000 и 2010 гг., выбор модели по средней MAE.

Код анализа — `analysis.ipynb`, загрузка данных — `scripts/`. Инструменты: Python, pandas, SciPy, statsmodels, scikit-learn, Plotly, Streamlit.

#### Ограничения
Реанализы — модельные данные, а не наблюдения станций; в горах осадки и снег в них неточны, а ячейка MERRA-2 (~50 км)
сглаживает рельеф. Два реанализа расходятся в скорости потепления (в точках городов ERA5 — в среднем выше), при этом
годовые аномалии согласованы. Годовые ряды автокоррелированы, поэтому обычные p-значения оптимистичны; тренды проверены
и тестом Манна–Кендалла с поправкой на автокорреляцию. Ранний ERA5 (1940-е) менее надёжен. Прогноз — продление
статистического тренда, а не климатическая модель: сценарии выбросов он не учитывает.

#### Автор
Абдисаламов Атамбек Тагайбеков Байтур, группа ПИ(б)-4-25. СРС, декабрь 2026 г.
""")
    qr = Path(__file__).parent / "report" / "qr.png"
    if qr.exists():  # появляется после деплоя: make qr URL=...
        st.markdown("#### Откройте на телефоне")
        st.image(str(qr), width=260)


# ---------- этап 4: 3D, горы и снег, почему это важно, методы ----------
def rgb(c):
    """'rgb(r, g, b)' из plotly → [r, g, b] для pydeck."""
    return [int(float(v)) for v in c[c.index("(") + 1:-1].split(",")]


# shortcut: подписи 3D-карты латиницей — сборка deck.gl в Streamlit портит characterSet, и кириллица не рисуется;
# вернуть кириллицу, если Streamlit начнёт передавать characterSet как есть
LATIN = {"Бишкек": "Bishkek", "Ош": "Osh", "Нарын": "Naryn", "Каракол": "Karakol", "Джалал-Абад": "Jalal-Abad",
         "Талас": "Talas", "Баткен": "Batken"}


def page_3d():
    st.title("3D-обзор: рельеф и потепление")
    st.caption("Высота столбика — средняя высота ячейки сетки MERRA-2 над морем, цвет — скорость потепления или аномалия "
               "выбранного года. Тяните — вращать (правой кнопкой или двумя пальцами — наклон), колесо — масштаб.")
    mode = st.segmented_control("Цвет", ["Скорость потепления 1981–2025", "Аномалия года"],
                                default="Скорость потепления 1981–2025") or "Скорость потепления 1981–2025"
    cs = X["cs"].set_index("cell")
    if mode == "Аномалия года":
        yr = st.slider("Год", 1981, 2025, 2025, key="y3d")
        v, rng, unit = X["cy"][X["cy"].year == yr].set_index("cell").t_anom, (-2.5, 2.5), "Δt к норме 1981–2010, °C"
    else:
        v, rng, unit = cs.tr_tmean, (-.5, .5), "°C за 10 лет"
    cols = dict(zip(v.index, sample_colorscale(DIVERGING, ((v.clip(*rng) - rng[0]) / (rng[1] - rng[0])).tolist()),
                    strict=True))
    feats = [dict(f, properties=dict(color=rgb(cols[f["id"]]), elev=float(cs.loc[f["id"], "elev"]),
                                     tip=f"{num(v[f['id']], 2, True)} · высота {cs.loc[f['id'], 'elev']:.0f} м"))
             for f in X["cells_geo"]["features"]]
    lon, lat = outline("border")
    path, paths = [], []
    for x, y in zip(lon, lat, strict=True):
        if x is None:
            if path:
                paths.append({"path": path})
            path = []
        else:
            path.append([x, y])
    c = X["cities"]
    deck = pdk.Deck(
        layers=[
            pdk.Layer("GeoJsonLayer", {"type": "FeatureCollection", "features": feats}, extruded=True, pickable=True,
                      get_fill_color="properties.color", get_elevation="properties.elev", elevation_scale=15,
                      get_line_color=[11, 16, 32], line_width_min_pixels=1, opacity=.95),
            pdk.Layer("PathLayer", paths, get_path="path", get_color=[255, 255, 255], width_min_pixels=2),
            pdk.Layer("TextLayer", c.assign(z=70000, name=c.city.map(LATIN)), get_position="[lon, lat, z]",
                      get_text="name", get_size=15, get_color=[255, 255, 255]),
        ],
        initial_view_state=pdk.ViewState(latitude=41.3, longitude=74.8, zoom=4.4 if MOBILE else 5.6, pitch=50, bearing=-15),
        map_style=pdk.map_styles.CARTO_DARK,
        tooltip={"html": "{tip}", "style": {"backgroundColor": "#121933", "color": "#e8ecf4"}},
    )
    st.pydeck_chart(deck, height=420 if MOBILE else 620)
    grad = ", ".join(sample_colorscale(DIVERGING, [i / 10 for i in range(11)]))
    st.markdown(f'<div style="max-width:420px;margin:.4rem auto 0"><div style="height:12px;border-radius:6px;'
                f'background:linear-gradient(90deg,{grad})"></div><div class="src" style="display:flex;'
                f'justify-content:space-between"><span>{num(rng[0], 1, True)}</span><span>{unit}</span>'
                f'<span>{num(rng[1], 1, True)}</span></div></div>', unsafe_allow_html=True)
    st.caption(f"Высота и тренд внутри сетки слабо связаны (r = {num(S['elev_r'], 2)}, p = {pval(S['elev_p'])}). "
               "Подложка карты грузится из интернета; без сети столбики и границы видны на тёмном фоне.")


def days_cmp():
    """Климатические дни по городам: 1951–1980 против 2016–2025 (ERA5, суточные ряды)."""
    d = X["city_days"]
    per = np.select([d.year.between(1951, 1980), d.year.between(2016, 2025)], ["then", "now"], "")
    return d[per != ""].assign(p=per[per != ""]).groupby(["city", "p"])[["frost", "warm", "season", "spring"]] \
        .mean().unstack("p").reindex(CITY_ORDER)


def doy(n):
    """День года → «5 апр»."""
    t = pd.Timestamp(2001, 1, 1) + pd.Timedelta(days=round(n) - 1)
    return f"{t.day} {MONTHS[t.month - 1]}"


def dumbbell(df, key, title, fmt=lambda v: f"{v:.0f}"):
    t = df[key]
    fig = go.Figure()
    for city in t.index:
        fig.add_scatter(x=[t.loc[city, "then"], t.loc[city, "now"]], y=[city, city], mode="lines",
                        line=dict(color="#3a4566", width=4), showlegend=False, hoverinfo="skip")
    fig.add_scatter(x=t.then, y=t.index, mode="markers", marker=dict(size=13, color=COLD), name="1951–1980",
                    text=[fmt(v) for v in t.then], hovertemplate="%{y}: %{text}<extra>1951–1980</extra>")
    fig.add_scatter(x=t.now, y=t.index, mode="markers", marker=dict(size=13, color=WARM), name="2016–2025",
                    text=[fmt(v) for v in t.now], hovertemplate="%{y}: %{text}<extra>2016–2025</extra>")
    return style(fig, 330).update_layout(title=title, yaxis=dict(autorange="reversed"))


def mountains_page():
    st.title("Горы и снег")
    iso = X["iso"]
    c = st.columns(3)
    kpi(c[0], f"+{S['iso_now'] - S['iso_then']} м", "подъём среднегодовой изотермы 0 °C",
        f"{S['iso_then']} м (1981–1990) → {S['iso_now']} м (2016–2025), сетка MERRA-2", color=WARM)
    kpi(c[1], f"{num(S['frost_change'], 0, True)} дней", "морозных дней в году (средняя суточная t < 0 °C)",
        "среднее по 7 центрам: 2016–2025 против 1951–1980, ERA5", color=COLD)
    kpi(c[2], f"на {num(-S['spring_change'], 0)} дней", "раньше наступает весна",
        "устойчивый переход средней суточной t через +5 °C", color="#7ccf8a")
    st.write("")
    st.markdown(
        f'<div class="lead">Изотерма 0 °C — высота, на которой средняя за год температура равна нулю. Её подъём на '
        f'~{S["iso_now"] - S["iso_then"]} м — это то же потепление ({num(S["grid_warming"], 2)} °C), переведённое в метры '
        f'через градиент {num(-S["lapse"], 1)} °C на километр высоты. Для ледников важнее летняя температура, поэтому '
        'прямых выводов о ледниках по этой линии мы не делаем.</div>', unsafe_allow_html=True)
    fig = go.Figure(go.Scatter(x=iso.year, y=iso.h0, mode="lines+markers", line=dict(color=WARM, width=2),
                               marker=dict(size=6), name="изотерма 0 °C",
                               hovertemplate="%{x}: %{y:.0f} м<extra></extra>"))
    k, b0 = np.polyfit(iso.year, iso.h0, 1)
    fig.add_scatter(x=iso.year, y=k * iso.year + b0, line=dict(color="#ffffff", dash="dash", width=2),
                    name=f"тренд {num(S['iso_trend'], 0, True)} м за 10 лет")
    st.plotly_chart(style(fig, 360).update_layout(title="Высота среднегодовой изотермы 0 °C, м (сетка MERRA-2)"),
                    width="stretch", config=PCFG)
    d = days_cmp()
    l, r = st.columns(2)
    l.plotly_chart(dumbbell(d, "frost", "Морозных дней в году"), width="stretch", config=PCFG)
    r.plotly_chart(dumbbell(d, "spring", "Дата наступления весны (+5 °C)", doy).update_xaxes(
        tickvals=[60, 74, 91, 105], ticktext=["1 мар", "15 мар", "1 апр", "15 апр"]), width="stretch", config=PCFG)
    ca = X["city_annual"]
    share = lambda a, b: ca[ca.year.between(a, b)].groupby("city")[["snow", "precip"]].sum() \
        .pipe(lambda t: 100 * t.snow / t.precip).reindex(CITY_ORDER)
    s1, s2 = share(1951, 1980), share(2016, 2025)
    fig = go.Figure([go.Bar(x=s1.index, y=s1, name="1951–1980", marker_color=COLD),
                     go.Bar(x=s2.index, y=s2, name="2016–2025", marker_color=WARM)])
    st.plotly_chart(style(fig, 340).update_layout(barmode="group", title="Доля снега в осадках по городам, %"),
                    width="stretch", config=PCFG)
    st.caption("Климатические дни и доля снега — суточные ряды ERA5 по 7 областным центрам. Водный эквивалент снега "
               "ограничен количеством осадков.")


def why_page():
    st.title("Почему это важно")
    st.caption("Слева — наша цифра, справа — что из неё следует. Факты не из наших данных — со ссылкой на источник.")
    cards = [
        ("Вода", COLD, f"Снегопад в областных центрах уменьшился на {num(-S['snow_change_pct'], 0)}% "
                       f"(2016–2025 против 1951–1980), изотерма 0 °C поднялась на ~{S['iso_now'] - S['iso_then']} м.",
         "Ледники Тянь-Шаня существенно потеряли массу за полвека до 2015 г.",
         "Farinotti D. et al. Substantial glacier mass loss in the Tien Shan over the past 50 years // "
         "Nature Geoscience. 2015. Vol. 8. P. 716–722", "https://doi.org/10.1038/ngeo2513"),
        ("Энергетика", "#ffd166", f"Снега меньше, весна приходит раньше на {num(-S['spring_change'], 0)} дней.",
         f"ГЭС дают около {HYDRO['share']:.0f}% электроэнергии страны ({HYDRO['year']} г.), поэтому выработка зависит "
         "от стока рек. Как именно изменится сток, по нашим данным не оценить — нужны гидрологические модели.",
         "Our World in Data / Ember: доля ГЭС в выработке электроэнергии, Кыргызстан",
         "https://ourworldindata.org/grapher/share-electricity-hydro"),
        ("Сельское хозяйство", "#7ccf8a", f"Сезон со средней суточной t выше +5 °C стал длиннее на "
                                          f"{num(S['season_change'], 0)} дней.",
         "В сельском хозяйстве занято около 15% работающих (2025 г.) — изменение сезонов касается многих семей.",
         "World Bank. World Development Indicators: Employment in agriculture (% of total employment), Kyrgyz Republic",
         "https://data.worldbank.org/indicator/SL.AGR.EMPL.ZS?locations=KG"),
        ("Здоровье", WARM, f"Дней со средней суточной t ≥ 20 °C стало больше на {num(S['warm_change'], 0)} в году.",
         "Тепловой стресс — одна из главных погодных причин смерти; около 45% смертей от жары в мире "
         "в 2000–2019 гг. пришлось на Азию.",
         "ВОЗ. Climate change, heat and health (информационный бюллетень)",
         "https://www.who.int/news-room/fact-sheets/detail/climate-change-heat-and-health"),
    ]
    for i in range(0, 4, 2):
        cols = st.columns(2)
        for col, (title, color, ours, impact, ref, url) in zip(cols, cards[i:i + 2], strict=True):
            col.markdown(f'<div class="zone" style="border-left:6px solid {color}"><b style="font-size:1.15rem">{title}</b>'
                         f'<p style="margin:.5rem 0 .3rem"><span class="src">Наши данные:</span> {ours}</p>'
                         f'<p style="margin:.3rem 0"><span class="src">Что это значит:</span> {impact}</p>'
                         f'<span class="src">Источник: <a href="{url}" target="_blank">{ref}</a></span></div>',
                         unsafe_allow_html=True)
    st.subheader("Что помогает адаптироваться")
    st.markdown(
        "- **Готовиться к жаре:** вред здоровью от жары во многом предсказуем и предотвратим мерами здравоохранения "
        "([ВОЗ](https://www.who.int/news-room/fact-sheets/detail/climate-change-heat-and-health)).\n"
        "- **Следить за снегом и ледниками:** снегопад в областных центрах уже уменьшился на "
        f"{num(-S['snow_change_pct'], 0)}% — запасы воды на весну и лето нужно измерять, а не предполагать.\n"
        "- **Планировать по данным:** открытые ряды и это приложение позволяют смотреть на свой город, "
        "а не на средние по миру цифры.")


def methods_page():
    st.title("Методы и надёжность")
    m, cst = X["methods"], X["city_stats"].reindex(CITY_ORDER)
    st.markdown("Семь тем курса и как они применены. Все цифры пересчитываются ноутбуком `analysis.ipynb`.")
    with st.expander("1–2. Описательная статистика и проверка гипотез", expanded=True):
        st.latex(r"t = \frac{\bar x_2 - \bar x_1}{\sqrt{s_1^2/n_1 + s_2^2/n_2}}")
        st.markdown("t-тест Уэлча (односторонний): 1951–1980 против 1991–2020 по каждому городу, плюс тест Манна–Уитни "
                    f"и τ Кендалла. Парный t-тест по 80 ячейкам (1981–2000 против 2006–2025): прирост "
                    f"{num(m['paired']['mean'], 2, True)} °C, t = {num(m['paired']['t'], 1)}, p = {pval(m['paired']['p'])}.")
        t = cst[["norm_51_80", "mean_91_20", "delta", "t", "p_t", "p_mw"]].copy()
        t.columns = ["норма 1951–1980, °C", "1991–2020, °C", "разница, °C", "t", "p (Уэлч)", "p (Манн–Уитни)"]
        st.dataframe(t.rename_axis("город").style.format({c: "{:.2f}" for c in t.columns[:4]} |
                                                         {c: pval for c in t.columns[4:]}), width="stretch")
    with st.expander("3. Корреляционный анализ"):
        st.latex(r"r = \frac{\sum (x_i-\bar x)(y_i-\bar y)}{\sqrt{\sum (x_i-\bar x)^2 \sum (y_i-\bar y)^2}}")
        st.markdown(f"Высота ↔ тренд по 80 ячейкам: r = {num(S['elev_r'], 2)} (p = {pval(S['elev_p'])}). "
                    f"Годовая t страны ↔ доля снега: r = {num(m['corr_snow']['r'], 2)} (p = {pval(m['corr_snow']['p'])}, "
                    "незначимо при α = 0,05). В множественной регрессии (ниже) значима долгота, а высота — нет.")
        st.plotly_chart(px.imshow(X["corr"], color_continuous_scale=DIVERGING, zmin=-1, zmax=1, text_auto=".2f")
                        .update_layout(height=480, margin=dict(l=0, r=0, t=10, b=0), paper_bgcolor="rgba(0,0,0,0)",
                                       font=dict(size=11, color="#e8ecf4")), width="stretch", config=PCFG)
    with st.expander("4–5. Временные ряды и регрессия"):
        st.latex(r"T_t = \beta_0 + \beta_1 t + \varepsilon_t,\qquad "
                 r"\text{тренд ячейки} = a + b_1\,h + b_2\,\varphi + b_3\,\lambda + \varepsilon")
        st.markdown(f"Тренды МНК (°C за 10 лет), STL-разложение Бишкека: амплитуда сезонного хода "
                    f"{num(m['stl_amp_then'], 1)} → {num(m['stl_amp_now'], 1)} °C. Регрессия тренда ячейки на высоту и "
                    f"координаты: R² = {num(m['ols_r2'], 2)}.")
        ols = pd.DataFrame(m["ols"]).T.rename(index={"const": "константа", "elev": "высота, км", "lat": "широта",
                                                      "lon": "долгота"})
        st.dataframe(ols.style.format({"coef": "{:.4f}", "se": "{:.4f}", "p": pval}), width="stretch")
    with st.expander("6. Кластеризация"):
        st.markdown(f"KMeans по 6 стандартизированным признакам ячейки; K = {S['K']} выбрано по силуэту.")
        st.dataframe(pd.Series(m["silhouette"], name="силуэт").rename_axis("K").to_frame().T.style.format("{:.3f}"),
                     width="stretch")
    with st.expander("7. Прогноз и скользящая проверка", expanded=True):
        st.latex(r"\mathrm{MAE} = \frac{1}{n}\sum_{i=1}^{n} |\hat y_i - y_i|,\qquad "
                 r"\sigma^2(h) = a + b\,h^2")
        st.markdown(f"Лучшая модель — **{S['best_model']}** (средняя MAE {num(S['best_mae'], 2)} °C по трём окнам). "
                    "Интервал прогноза — более широкий из интервала МНК и интервала по ошибкам проверки.")
        st.dataframe(X["backtest"].rename_axis("модель").style.format("{:.2f}"), width="stretch")
    st.subheader("Два реанализа и метеостанция")
    st.markdown(
        f'<div class="lead">Годовые аномалии ERA5 и ячеек MERRA-2 в точках 7 городов согласованы: r = {num(S["src_r"], 2)} '
        f'(от {num(S["src_r_min"], 2)}). Но скорость потепления разная: {num(S["src_trend_era5"], 2)} у ERA5 против '
        f'{num(S["src_trend_merra"], 2)} у MERRA-2 °C за 10 лет (1981–2025). Станция Бишкек (Meteostat, '
        f'{S["station_years"]} полных лет) совпадает с ERA5 с r = {num(S["station_r"], 2)}; тренд станции '
        f'{num(S["station_trend"], 2)} против {num(S["station_era5_trend"], 2)} у ERA5 ({S["station_period"]}).</div>',
        unsafe_allow_html=True)
    src = X["sources"].set_index("city").reindex(CITY_ORDER)
    src.columns = ["высота города, м", "высота ячейки, м", "тренд ERA5", "тренд MERRA-2", "разница", "r аномалий"]
    st.dataframe(src.rename_axis("город").style.format("{:.2f}", subset=src.columns[2:]), width="stretch")
    st.subheader("Тренды: показатель × источник × период")
    tt = pd.DataFrame(m["trends_table"]).rename(columns={"тренд": "тренд, °C/10 лет"})
    st.dataframe(tt.style.format({"тренд, °C/10 лет": "{:+.2f}"}), width="stretch", hide_index=True)
    st.subheader("Ограничения")
    mk = pd.DataFrame(m["mk"]).T
    st.markdown(
        "- **Автокорреляция.** Соседние годы похожи, поэтому обычные p-значения оптимистичны. Тест Манна–Кендалла "
        "с поправкой Хамеда–Рао (поправка только увеличивает p) подтверждает тренды: "
        + "; ".join(f"{k} — p = {pval(r.p_hr)}" for k, r in mk.iterrows()) + ".\n"
        f"- **Множественные сравнения.** Тренд значим в {S['grid_sig_share']}% ячеек без поправки и в "
        f"{S['grid_sig_share_fdr']}% с поправкой Бенджамини–Хохберга; соседние ячейки к тому же не независимы.\n"
        "- **MERRA-2** — ячейка ~50 км, рельеф гор сглажен; осадки и снег в горах неточны.\n"
        "- **Ранний ERA5** (1940-е) усваивал мало наблюдений и менее надёжен.\n"
        "- **Прогноз** — статистическое продление ряда, а не климатическая модель: сценарии выбросов не учитываются.")


pg = st.navigation([
    st.Page(home, title="Главная", icon=":material/home:", default=True),
    st.Page(page_3d, title="3D-обзор", icon=":material/landscape:", url_path="3d"),
    st.Page(map_page, title="Карта", icon=":material/map:", url_path="map"),
    st.Page(city_page, title="Мой город", icon=":material/location_city:", url_path="city"),
    st.Page(before_after, title="Было и стало", icon=":material/compare:", url_path="compare"),
    st.Page(mountains_page, title="Горы и снег", icon=":material/ac_unit:", url_path="mountains"),
    st.Page(stripes_page, title="Полосы потепления", icon=":material/view_week:", url_path="stripes"),
    st.Page(forecast_page, title="Прогноз", icon=":material/trending_up:", url_path="forecast"),
    st.Page(clusters_page, title="Кластеры", icon=":material/hub:", url_path="clusters"),
    st.Page(why_page, title="Почему это важно", icon=":material/water_drop:", url_path="why"),
    st.Page(methods_page, title="Методы и надёжность", icon=":material/functions:", url_path="methods"),
    st.Page(about, title="О проекте", icon=":material/info:", url_path="about"),
])
pg.run()
st.markdown(
    '<div class="foot">Contains modified Copernicus Climate Change Service information (ERA5), 1940–2025. '
    'Weather data by Open-Meteo.com (CC BY 4.0). NASA POWER (MERRA-2), 1981–2025. Boundaries: geoBoundaries (CC BY 4.0). '
    'Станция Бишкек: Meteostat (CC BY-NC 4.0). Суша планеты: NOAA NCEI, Berkeley Earth (CC BY-NC 4.0). '
    'Доля ГЭС: Our World in Data / Ember (CC BY 4.0). '
    'Данные по декабрь 2025 г.</div>', unsafe_allow_html=True)
