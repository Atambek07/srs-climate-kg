# Источники данных

| Данные | Источник | Что взято |
|---|---|---|
| Сетка 0,5° × 0,625°, 1981–2025, помесячно | NASA POWER (MERRA-2), API `temporal/monthly/regional` — https://power.larc.nasa.gov/docs/services/api/temporal/monthly/ | `T2M` средняя t, `T2M_MAX`/`T2M_MIN` абсолютные max/min месяца, `PRECTOTCORR` осадки (с поправкой), `PRECSNOLAND` снегопад; мм/сут → мм/мес |
| Ряды областных центров, 1940–2025, по суткам | Open-Meteo Historical Weather API (реанализ ERA5, ECMWF/Copernicus) — https://open-meteo.com/en/docs/historical-weather-api | `temperature_2m_mean`, `precipitation_sum`, `snowfall_sum` (см → мм ×10) |
| Граница страны и областей | geoBoundaries gbOpen, KGZ ADM0/ADM1 (CC BY 4.0) — https://www.geoboundaries.org/ | упрощённые полигоны |
| Координаты областных центров | открытые справочные данные (Википедия), округлены до 0,01° | `cities.csv` |

## Ссылки для списка литературы
1. Hersbach H. et al. The ERA5 global reanalysis // Q. J. R. Meteorol. Soc. 2020. Vol. 146. P. 1999–2049. DOI: 10.1002/qj.3803.
2. Zippenfenig P. Open-Meteo.com Weather API. Zenodo, 2023. DOI: 10.5281/zenodo.7970649.
3. Gelaro R. et al. The Modern-Era Retrospective Analysis for Research and Applications, Version 2 (MERRA-2) // J. Climate. 2017. Vol. 30. P. 5419–5454.
4. NASA Langley Research Center POWER Project. https://power.larc.nasa.gov/ (дата обращения: 18.12.2026).
5. Runfola D. et al. geoBoundaries: A global database of political administrative boundaries // PLoS ONE. 2020. 15(4): e0231866.

## Почему сетка не из Open-Meteo
Open-Meteo считает тяжёлый запрос за несколько «вызовов»: 86 лет × 5 показателей для одной точки = 1122 вызова (заголовок `X-RateLimit-Cost`) при бесплатном лимите 10 000 в сутки. Сетка 0,25° (~350 точек) качалась бы больше месяца, 0,5° на 50 лет — около недели. Поэтому сетка взята из NASA POWER (одна регион-выгрузка на показатель, 1981–2025), а длинные ряды ERA5 с 1940 года — только для 7 областных центров.

## Оговорки
- MERRA-2 и ERA5 — реанализы, а не станции; в горах (средняя высота ячеек ~2600 м) осадки и снег в реанализах неточны, тренды осадок стоит трактовать осторожно.
- `T2M_MAX`/`T2M_MIN` в POWER — экстремумы месяца, а не средние суточные max/min.
- Норма для сетки — 1981–2010 (данные POWER начинаются с 1981). Норма 1951–1980 считается по рядам ERA5 городов.
