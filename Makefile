PY ?= .venv/bin/python

.PHONY: data analysis app test lint screenshots qr deck

data:  ## скачать и собрать данные (долго: лимиты Open-Meteo)
	$(PY) scripts/download_grid.py
	$(PY) scripts/download_cities.py
	cd scripts && ../$(PY) build_dataset.py

analysis:  ## пересобрать и выполнить ноутбук → data/app/, figures/
	$(PY) scripts/make_notebook.py
	$(PY) -m jupyter nbconvert --to notebook --execute --inplace analysis.ipynb

app:
	$(PY) -m streamlit run streamlit_app.py

lint:
	$(PY) -m ruff check .

test: lint
	$(PY) scripts/validate_data.py
	$(PY) -m pytest -q

screenshots:  ## приложение должно быть запущено на порту 8517
	SIZE=laptop $(PY) scripts/screenshots.py
	SIZE=mobile $(PY) scripts/screenshots.py

deck:  ## данные сайта-презентации presentation/ (+ 3D-кадры и слайды PowerPoint)
	$(PY) scripts/make_web_deck.py
	$(PY) scripts/make_slides.py

qr:  ## make qr URL=https://...
	$(PY) scripts/make_qr.py $(URL)
