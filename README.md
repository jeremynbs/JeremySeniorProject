# EV Battery Health Research

Research prototype: predict electric vehicle battery state of health (SOH), and plan trips with charging stops.
There are no user accounts or logins.

## Layout

| Path | Contents |
|---|---|
| `src/soh/` | Battery health: `pipeline.py` (model and forecast), `evaluate.py` (accuracy), `lab.py` and `charts.py` (shared by the website and dashboard), `dashboard.py` (Streamlit) |
| `src/website/` | The website (Flask): battery forecast, trip planner, metrics, method and project pages |
| `src/trip_planner/` | Trip planning for the website: `planner.py` (OpenStreetMap, no API key needed), `energy.py` (effect of cold on range) |
| `src/api/` | REST API for cars, journeys and records (Flask, SQLite) |
| `src/data_prep/` | `build_checkups.py` and `build_trips.py` build `data/samples/`. `combine_data.py` builds `dataset_simple_3.db` from `dataset_clean3.db` |
| `data/` | Datasets, not in Git except `samples/`. See [data/README.md](data/README.md) |
| `docs/` | [API reference](docs/API.md) |
| `tests/` | Tests |

## Setup

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Run

Run everything from the project root.

```
python src/website/app.py
python src/soh/evaluate.py
streamlit run src/soh/dashboard.py
python src/api/routes.py
python -m unittest discover tests
```

The website opens at http://localhost:5000. The trip planner sends the place names you enter to free OpenStreetMap services.

The battery dashboard has three tabs: a forecast (for a lab cell or your own CSV file), the model accuracy, and the lab data.
For a lab cell, the forecast comes from a model that never saw that cell's test group, and is shown next to what was measured later.

The website and the dashboard train the model when they start, so there is no model file to keep.

`python src/data_prep/combine_data.py` replaces the tables in `data/dataset_simple_3.db`.

## Battery health results

Average error in SOH percentage points, on lab cells whose whole test group was left out of training:

| Method | 1-45 days | 46-75 | 76-120 | 121-180 | All |
|---|---|---|---|---|---|
| No change | 2.99 | 5.69 | 8.18 | 12.08 | 7.15 |
| Average rate continues | 1.43 | 2.70 | 3.85 | 6.15 | 3.49 |
| Random forest (earlier model) | 1.07 | 1.85 | 2.68 | 3.75 | 2.31 |
| **Gradient boosting** | 0.94 | 1.62 | 2.40 | 3.42 | 2.08 |

The final settings were chosen after comparing results on these same groups, so 2.08 is slightly optimistic.
When the settings were tuned without seeing the test group, the error was 2.15.
Extra trees (2.24), support vector regression (2.50) and ridge regression (2.97) did worse, also tuned that way.

## Known limits

- Trip plans ignore detours, hills, traffic, driving speed and plug types. OpenStreetMap may miss stations or list ones that do not fit cars.
- The health model learned from lab cells aged faster than normal. It is not validated for batteries in cars.
- It needs at least two capacity check-ups and forecasts up to 180 days ahead.
- The cold weather effect comes from one BMW i3. Winter and summer routes also differed, and the coldest trip averaged about -3 °C.
- The API has no access control. Run it on your own machine only.
