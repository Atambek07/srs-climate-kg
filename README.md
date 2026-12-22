# Потепление климата в Кыргызстане

[![CI](https://github.com/Atambek07/srs-climate-kg/actions/workflows/ci.yml/badge.svg)](https://github.com/Atambek07/srs-climate-kg/actions/workflows/ci.yml)

**Приложение:** https://kg-climate.streamlit.app

<img src="report/qr.png" alt="QR-код приложения" width="200">


СРС по дисциплине «Научные вычисления с использованием ПО».
Тема: **анализ и прогнозирование потепления климата в Кыргызстане по открытым данным с применением методов машинного обучения.**

Интерактивное приложение Streamlit из 12 страниц: главная, 3D-обзор рельефа, карта аномалий по годам с анимацией,
мой город, было и стало (шторка), горы и снег, полосы потепления, прогноз со скользящей проверкой моделей,
климатические зоны (KMeans), почему это важно, методы и надёжность, о проекте. Работает на телефоне и ноутбуке,
без интернета (plotly.js и подложка карт — в `static/`; без сети не грузится только подложка 3D-карты).

## Данные
- **NASA POWER (MERRA-2)** — сетка 0,5° × 0,625°, 80 ячеек внутри границы, помесячно 1981–2025.
- **ERA5 через Open-Meteo** — 7 областных центров, посуточно 1940–2025.
- **geoBoundaries** — граница страны и областей.

Подробности, ссылки для отчёта и оговорки — [data/SOURCES.md](data/SOURCES.md).

## Структура
```
streamlit_app.py              приложение (12 страниц)
analysis.ipynb                анализ: статистика, гипотезы, корреляции, STL, регрессия, KMeans, прогноз и backtest,
                              два реанализа и станция, сравнение с сушей планеты, ограничения
scripts/download_*.py         загрузка сетки NASA POWER и ERA5 по городам (кеш, докачка, лимиты API)
scripts/build_dataset.py      сборка parquet/geojson из сырых ответов, в конце — validate_data.py
scripts/make_notebook.py      генератор analysis.ipynb
scripts/make_report.py        отчёт report/Otchet_SRS.docx по ГОСТ 7.32
scripts/make_slides.py        запасные слайды report/slides.pptx (3D-кадры — scripts/render_3d.py)
scripts/make_web_deck.py      данные сайта-презентации presentation/ (index.html — двойной клик, офлайн)
scripts/make_qr.py            QR-код на приложение (report/qr.png)
scripts/screenshots.py        скриншоты всех страниц (screenshots/laptop, screenshots/mobile)
data/                         данные; data/app/ — лёгкие результаты анализа для приложения
static/                       plotly.js и подложка карт для работы без интернета
tests/                        тесты: данные, логика, каждая страница приложения, QR, отчёт и слайды
```

## Команды
```bash
make test         # ruff + проверка данных + pytest
make analysis     # пересчитать ноутбук → data/app/, figures/
make app          # запустить приложение
make screenshots  # при запущенном приложении на порту 8517
make deck        # данные сайта-презентации и слайды
make qr URL=https://<имя>.streamlit.app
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
   git remote add origin https://github.com/Atambek07/srs-climate-kg.git
   git push -u origin main
   ```
   Сырые ответы API (`data/raw/*.json`) в репозиторий не попадают (`.gitignore`); всё нужное приложению уже в `data/`.

## Выкладка на Streamlit Community Cloud
1. Зайти на https://share.streamlit.io через GitHub-аккаунт.
2. **Create app → Deploy a public app from GitHub**.
3. Repository: `Atambek07/srs-climate-kg`, Branch: `main`, Main file path: `streamlit_app.py`.
4. В **Advanced settings** выбрать Python 3.12. **Deploy** — через 2–3 минуты приложение доступно по ссылке вида `https://<имя>.streamlit.app`.

Приложению нужен только `requirements.txt` (5 пакетов), папки `data/` (~2,4 МБ, из них результаты анализа `data/app/` ~0,25 МБ) и `static/`; тяжёлые библиотеки анализа в облако не ставятся.
