# KPI Dashboard

- `app.py` renders the Streamlit dashboard. `date_range.py` and `date_range_ui/` implement its sidebar date filter.
- `data.py` cleans Install Log rows, `google_sheet.py` reads and writes the Install Log, and `metrics.py` calculates KPIs.
- Install dependencies with `python -m pip install -r requirements.txt`. Run the dashboard with `python -m streamlit run app.py`.
- Run the dashboard test with `python -m unittest discover -s tests -p test_app.py` or all tests with `python -m unittest discover -s tests`.
- Set `INSTALL_LOG_CSV_PATH` to `tests/fixtures/install_log.csv` for a local dashboard run using fixture data.
