# Потепление климата в Кыргызстане

СРС по дисциплине «Научные вычисления с использованием ПО».
Тема: **анализ и прогнозирование потепления климата в Кыргызстане по открытым данным с применением методов машинного обучения.**

Интерактивное приложение Streamlit: карта аномалий по годам с анимацией, «мой город», «было и стало» со шторкой,
полосы потепления, прогноз до 2050 года со сравнением моделей, климатические зоны (KMeans).

## Данные
- **NASA POWER (MERRA-2)** — сетка 0,5° × 0,625°, 80 ячеек внутри границы, помесячно 1981–2025.
- **ERA5 через Open-Meteo** — 7 областных центров, посуточно 1940–2025.
- **geoBoundaries** — граница страны и областей.

Подробности, ссылки для отчёта и оговорки — [data/SOURCES.md](data/SOURCES.md).

## Структура
```
streamlit_app.py            приложение (8 страниц)
analysis.ipynb              анализ: статистика, гипотезы, корреляции, STL, регрессия, KMeans, прогноз
scripts/download_grid.py    загрузка сетки NASA POWER (с кешем и докачкой)
scripts/download_cities.py  загрузка ERA5 по городам (паузы под лимиты Open-Meteo, докачка)
scripts/build_dataset.py    сборка parquet/geojson из сырых ответов
scripts/make_notebook.py    генератор analysis.ipynb
data/                       grid_monthly, grid_annual, city_*, cells/kg_border/kg_regions.geojson
data/app/                   лёгкие результаты анализа для приложения (~0,3 МБ)
figures/                    рисунки из ноутбука для отчёта
screenshots/                скриншоты страниц приложения
```

## Запуск локально
```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run streamlit_app.py
```

## Полное воспроизведение (данные → анализ → приложение)
```bash
pip install -r requirements-analysis.txt
python scripts/download_grid.py        # ~1 мин
python scripts/download_cities.py      # ~40 мин из-за лимитов Open-Meteo; при обрыве просто запустить снова
python scripts/build_dataset.py
python scripts/make_notebook.py
jupyter nbconvert --to notebook --execute --inplace analysis.ipynb   # пишет data/app/ и figures/
```

## Выкладка на GitHub
1. Создать пустой репозиторий на https://github.com/new (например, `srs-climate-kg`), без README.
2. В папке проекта:
   ```bash
   git remote add origin https://github.com/<логин>/srs-climate-kg.git
   git push -u origin main
   ```
   Сырые ответы API (`data/raw/*.json`) в репозиторий не попадают (`.gitignore`); всё нужное приложению уже в `data/`.

## Выкладка на Streamlit Community Cloud
1. Зайти на https://share.streamlit.io через GitHub-аккаунт.
2. **Create app → Deploy a public app from GitHub**.
3. Repository: `<логин>/srs-climate-kg`, Branch: `main`, Main file path: `streamlit_app.py`.
4. В **Advanced settings** выбрать Python 3.12. **Deploy** — через 2–3 минуты приложение доступно по ссылке вида `https://<имя>.streamlit.app`.

Приложению нужен только `requirements.txt` (5 пакетов) и папка `data/` (~1 МБ); тяжёлые библиотеки анализа в облако не ставятся.
Страница «Было и стало» подгружает plotly.js с cdn.plot.ly — нужен интернет (в облаке он есть).
