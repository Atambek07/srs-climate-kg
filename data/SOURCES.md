# Источники данных

| Данные | Источник | Что взято |
|---|---|---|
| Сетка 0,5° × 0,625°, 1981–2025, помесячно | NASA POWER (MERRA-2), API `temporal/monthly/regional` — https://power.larc.nasa.gov/docs/services/api/temporal/monthly/ | `T2M` средняя t, `T2M_MAX`/`T2M_MIN` абсолютные max/min месяца, `PRECTOTCORR` осадки (с поправкой), `PRECSNOLAND` снегопад; мм/сут → мм/мес |
| Ряды областных центров, 1940–2025, по суткам | Open-Meteo Historical Weather API (реанализ ERA5, ECMWF/Copernicus) — https://open-meteo.com/en/docs/historical-weather-api | `temperature_2m_mean`, `precipitation_sum`, `snowfall_sum` (см × 10/7 → мм водного эквивалента, не больше осадков) |
| Граница страны и областей | geoBoundaries gbOpen, KGZ ADM0/ADM1 (CC BY 4.0) — https://www.geoboundaries.org/ | упрощённые полигоны |
| Годовая температура суши планеты, 1850–2025 | NOAA NCEI Climate at a Glance, Global Time Series, Land (NOAAGlobalTemp), общественное достояние — https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/global/time-series | помесячные аномалии → средние за полные годы; тренд МНК 1975–2025 считаем сами (`data/raw/ext/noaa_land.csv`) |
| Годовая температура суши планеты, 1750–2024 | Berkeley Earth, Global Land TAVG summary (CC BY-NC 4.0) — https://berkeleyearth.org/data/ | годовые аномалии, тренд МНК 1975–2024 (`data/raw/ext/be_land_summary.txt`) |
| Станция Бишкек (WMO 38353), помесячно 1936–2025 | Meteostat bulk data (CC BY-NC 4.0) — https://bulk.meteostat.net/v2/monthly/38353.csv.gz | `tavg`, только полные годы; сверка с ERA5 (`data/raw/ext/meteostat_38353_monthly.csv.gz`) |
| Доля ГЭС в выработке электроэнергии, Кыргызстан, 2000–2025 | Our World in Data на основе Ember (CC BY 4.0) — https://ourworldindata.org/grapher/share-electricity-hydro | `data/raw/ext/owid_hydro_share_kgz.csv`; 2025 г. — 84,7% |
| Координаты областных центров | открытые справочные данные (Википедия), округлены до 0,01° | `cities.csv` |

## Ссылки для списка литературы
1. Hersbach H. et al. The ERA5 global reanalysis // Q. J. R. Meteorol. Soc. 2020. Vol. 146. P. 1999–2049. DOI: 10.1002/qj.3803.
2. Zippenfenig P. Open-Meteo.com Weather API. Zenodo, 2023. DOI: 10.5281/zenodo.7970649.
3. Gelaro R. et al. The Modern-Era Retrospective Analysis for Research and Applications, Version 2 (MERRA-2) // J. Climate. 2017. Vol. 30. P. 5419–5454.
4. NASA Langley Research Center POWER Project. https://power.larc.nasa.gov/ (дата обращения: 18.12.2026).
5. Runfola D. et al. geoBoundaries: A global database of political administrative boundaries // PLoS ONE. 2020. 15(4): e0231866.
6. NOAA National Centers for Environmental Information. Climate at a Glance: Global Time Series. https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/ (дата обращения: 22.12.2026).
7. Rohde R. A., Hausfather Z. The Berkeley Earth Land/Ocean Temperature Record // Earth Syst. Sci. Data. 2020. Vol. 12. P. 3469–3479. DOI: 10.5194/essd-12-3469-2020.
8. Meteostat. Bulk data, station 38353 (Bishkek). https://meteostat.net/ (дата обращения: 22.12.2026).
9. Hamed K. H., Rao A. R. A modified Mann-Kendall trend test for autocorrelated data // J. Hydrol. 1998. Vol. 204. P. 182–196.
10. Benjamini Y., Hochberg Y. Controlling the false discovery rate // J. R. Stat. Soc. B. 1995. Vol. 57. P. 289–300.

## Факты для «Почему это важно» (проверены 22.12.2026)
- Ледники Тянь-Шаня существенно потеряли массу за 50 лет до публикации (заголовок статьи): Farinotti D. et al. Substantial glacier mass loss in the Tien Shan over the past 50 years // Nature Geoscience. 2015. Vol. 8, № 9. P. 716–722. DOI: 10.1038/ngeo2513 (реквизиты — OpenAlex; цифры статьи не проверены и не используются).
- Доля ГЭС — 84,7% выработки в 2025 г.: Our World in Data / Ember (файл выше).
- Занятость в сельском хозяйстве — 15,4% занятых, 2025 г. (модельная оценка МОТ): World Bank, WDI, индикатор SL.AGR.EMPL.ZS, Kyrgyz Republic — https://api.worldbank.org/v2/country/KGZ/indicator/SL.AGR.EMPL.ZS?format=json&mrnev=1
- Тепловой стресс — одна из главных погодных причин смерти; ~489 тыс. смертей от жары в год в 2000–2019 гг., 45% из них в Азии: ВОЗ, Climate change, heat and health — https://www.who.int/news-room/fact-sheets/detail/climate-change-heat-and-health

## Почему сетка не из Open-Meteo
Open-Meteo считает тяжёлый запрос за несколько «вызовов»: 86 лет × 5 показателей для одной точки = 1122 вызова (заголовок `X-RateLimit-Cost`) при бесплатном лимите 10 000 в сутки. Сетка 0,25° (~350 точек) качалась бы больше месяца, 0,5° на 50 лет — около недели. Поэтому сетка взята из NASA POWER (одна регион-выгрузка на показатель, 1981–2025), а длинные ряды ERA5 с 1940 года — только для 7 областных центров.

## Оговорки
- MERRA-2 и ERA5 — реанализы, а не станции; в горах (средняя высота ячеек ~2600 м) осадки и снег в реанализах неточны, тренды осадок стоит трактовать осторожно.
- `T2M_MAX`/`T2M_MIN` в POWER — экстремумы месяца, а не средние суточные max/min.
- Норма для сетки — 1981–2010 (данные POWER начинаются с 1981). Норма 1951–1980 считается по рядам ERA5 городов.
- ERA5 и MERRA-2 расходятся в скорости потепления: в точках 7 городов за 1981–2025 ERA5 даёт в среднем больше, чем ячейки MERRA-2 (цифры — `summary.json`: `src_trend_era5`, `src_trend_merra`); годовые аномалии при этом согласованы (`src_r`).
- Станция Бишкек — городская, с пропуском 1991–1999 гг.; её тренд может включать эффект городского острова тепла.
