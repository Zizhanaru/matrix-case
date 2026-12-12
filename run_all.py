"""Запуск всего решения одной командой:  python run_all.py

Выполняет ноутбуки по порядку и сохраняет их с результатами:
  01_data_prep.ipynb       очистка отгрузок, признаки, подготовка
  02_models.ipynb          модели, кросс-валидация, forecast.csv
  03_categories_plan.ipynb категории, план для ТП, данные для приложения
Итог: папка submission/ (categories.csv, forecast.csv, plan.csv) и app/data/.
Путь к данным задаётся в config.py. Время работы — около 3–5 минут.
"""
import sys
import time
from pathlib import Path

import nbformat
from nbclient import NotebookClient

HERE = Path(__file__).resolve().parent
NOTEBOOKS = ["01_data_prep.ipynb", "02_models.ipynb", "03_categories_plan.ipynb"]

for name in NOTEBOOKS:
    t = time.time()
    nb = nbformat.read(HERE / name, as_version=4)
    try:
        NotebookClient(nb, timeout=1800, kernel_name="python3", resources={"metadata": {"path": str(HERE)}}).execute()
    finally:
        nbformat.write(nb, HERE / name)
    print(f"{name:<26} готово за {time.time() - t:5.0f} с", flush=True)

print("\nФайлы для сдачи:", ", ".join(sorted(p.name for p in (HERE / "submission").glob("*.csv"))))
sys.exit(0)
