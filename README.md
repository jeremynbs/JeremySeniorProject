# EV Battery Health Research

Research prototype: predict electric vehicle battery state of health (SOH), and plan trips with charging stops.
There are no user accounts or logins.

## Layout

| Path | Contents |
|---|---|
| `src/soh/` | Battery health: `pipeline.py` (model and forecast), `evaluate.py` (accuracy), `compare.py` (tunes and compares all models), `networks.py` (LSTM and Transformer), `lab.py` and `charts.py` (shared by the website and dashboard), `dashboard.py` (Streamlit) |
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
python src/soh/compare.py
streamlit run src/soh/dashboard.py
python src/api/routes.py
python -m unittest discover tests
```

The website opens at http://localhost:5000. The trip planner sends the place names you enter to free OpenStreetMap services.

The battery dashboard has three tabs: a forecast (for a lab cell or your own CSV file), the model accuracy, and the lab data.
For a lab cell, the forecast comes from a model that never saw that cell's test group, and is shown next to what was measured later.

The website and the dashboard train the model when they start, so there is no model file to keep.

`python src/soh/compare.py` tunes all models again and rewrites the saved results in `data/samples/`. It takes a long time, so you can name single models, for example `python src/soh/compare.py "LSTM"`.
It also needs PyTorch, which the website does not: `pip install torch==2.8.0`. The larger networks need an NVIDIA graphics card and the [CUDA version of PyTorch](https://pytorch.org/get-started/locally/) to finish in reasonable time.

`python src/data_prep/combine_data.py` replaces the tables in `data/dataset_simple_3.db`.

## Battery health results

Average error in SOH percentage points, on lab cells whose whole test group was left out of training:

| Method | 1-45 days | 46-75 | 76-120 | 121-180 | All |
|---|---|---|---|---|---|
| No change | 2.99 | 5.69 | 8.18 | 12.08 | 7.15 |
| Average rate continues | 1.43 | 2.70 | 3.85 | 6.15 | 3.49 |
| Support vector regression | 1.12 | 1.81 | 2.73 | 3.76 | 2.34 |
| Random forest | 1.02 | 1.81 | 2.52 | 3.69 | 2.24 |
| Extra trees | 1.00 | 1.75 | 2.57 | 3.65 | 2.22 |
| Ridge regression | 1.47 | 2.46 | 3.23 | 4.87 | 2.97 |
| Large LSTM | 1.22 | 1.92 | 2.94 | 4.05 | 2.51 |
| LSTM | 1.10 | 1.76 | 2.75 | 4.16 | 2.42 |
| Transformer | 1.13 | 1.77 | 2.35 | 3.56 | 2.18 |
| **Gradient boosting (used)** | 1.06 | 1.76 | 2.63 | 3.69 | 2.26 |

The settings of every model were tuned without seeing the test group. They build on earlier experiments with the same data, so the errors may still be slightly optimistic.
With only 14 test groups, the Transformer, tree models and LSTM are too close to call. The Metrics page shows the 95 % ranges.
The networks do very well on stored cells and poorly on two groups of charged and discharged cells.

## Known limits

- Trip plans ignore detours, hills, traffic, driving speed and plug types. OpenStreetMap may miss stations or list ones that do not fit cars.
- The health model learned from lab cells aged faster than normal. It is not validated for batteries in cars.
- It needs at least two capacity check-ups and forecasts up to 180 days ahead.
- The cold weather effect comes from one BMW i3. Winter and summer routes also differed, and the coldest trip averaged about -3 °C.
- The API has no access control. Run it on your own machine only.
