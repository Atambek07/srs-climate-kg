"""Потепление климата в Кыргызстане — интерактивное приложение СРС.
Запуск: streamlit run streamlit_app.py. Данные готовит analysis.ipynb (data/app/)."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components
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
.hero h1 {font-size: clamp(1.8rem, 3.2vw, 2.8rem); font-weight: 780; letter-spacing: -.02em; margin-bottom: .2rem;}
.hero p {color: #aab3cc; font-size: 1.1rem; max-width: 60rem;}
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
    )


X = load()
S = X["summary"]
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
    st.markdown('<div class="hero"><h1>Кыргызстан теплеет. Где и насколько?</h1>'
                '<p>Реанализы ERA5 (1940–2025) и MERRA-2 (1981–2025), 80 ячеек сетки, 7 областных центров, '
                'статистика и машинное обучение.</p></div>', unsafe_allow_html=True)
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
    l, r = st.columns([1.35, 1])
    with l:
        st.subheader("Скорость потепления, 1981–2025")
        cs = X["cs"].assign(tr=lambda d: d.tr_tmean.round(2))
        st.plotly_chart(grid_map(cs, "tr", "Reds", [0, max(.4, cs.tr.max())], "°C/10 лет", h=430,
                                 hover={"elev": True}), width="stretch", config=PCFG)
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
СРС по дисциплине «Научные вычисления с использованием ПО», преподаватель — Мукашева.

#### Данные
| Набор | Период | Разрешение | Показатели |
|---|---|---|---|
| NASA POWER (реанализ MERRA-2) | 1981–2025, помесячно | 0,5° × 0,625°, 80 ячеек | t средняя, max, min, осадки, снегопад |
| Open-Meteo, реанализ ERA5 (ECMWF) | 1940–2025, посуточно | 7 областных центров | t средняя, осадки, снегопад |
| geoBoundaries (CC BY 4.0) | — | границы страны и областей | — |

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


pg = st.navigation([
    st.Page(home, title="Главная", icon=":material/home:", default=True),
    st.Page(map_page, title="Карта", icon=":material/map:", url_path="map"),
    st.Page(city_page, title="Мой город", icon=":material/location_city:", url_path="city"),
    st.Page(before_after, title="Было и стало", icon=":material/compare:", url_path="compare"),
    st.Page(stripes_page, title="Полосы потепления", icon=":material/view_week:", url_path="stripes"),
    st.Page(forecast_page, title="Прогноз", icon=":material/trending_up:", url_path="forecast"),
    st.Page(clusters_page, title="Кластеры", icon=":material/hub:", url_path="clusters"),
    st.Page(about, title="О проекте", icon=":material/info:", url_path="about"),
])
pg.run()
st.markdown(
    '<div class="foot">Contains modified Copernicus Climate Change Service information (ERA5), 1940–2025. '
    'Weather data by Open-Meteo.com (CC BY 4.0). NASA POWER (MERRA-2), 1981–2025. Boundaries: geoBoundaries (CC BY 4.0). '
    'Станция Бишкек: Meteostat (CC BY-NC 4.0). Суша планеты: NOAA NCEI, Berkeley Earth (CC BY-NC 4.0). '
    'Данные по декабрь 2025 г.</div>', unsafe_allow_html=True)
