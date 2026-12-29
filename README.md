# EV Battery Health Research

Research prototype: predict electric vehicle battery state of health (SOH), and plan trips with charging stops.
There are no user accounts or logins.

## Layout

| Path | Contents |
|---|---|
| `src/soh/` | SOH model: `train.py`, `pipeline.py` (shared model and forecast), `dashboard.py` (Streamlit) |
| `src/trip_planner/` | Trip planner: `flask_app.py` (Google Maps), `streamlit_app.py` (OpenStreetMap) |
| `src/api/` | REST API for cars, journeys and records (Flask, SQLite) |
| `src/data_prep/` | `combine_data.py`: builds `dataset_simple_3.db` from `dataset_clean3.db` |
| `data/` | Datasets, not in Git except `samples/`. See [data/README.md](data/README.md) |
| `models/` | Saved model weights |
| `reports/` | Figures from training |
| `docs/` | [API reference](docs/API.md) |
| `tests/` | Tests |

## Setup

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

For the Google Maps trip planner, copy `.env.example` to `.env` and fill in `GOOGLE_API_KEY`.

## Run

Run everything from the project root.

```
python src/soh/train.py
streamlit run src/soh/dashboard.py
streamlit run src/trip_planner/streamlit_app.py
python src/trip_planner/flask_app.py
python src/api/routes.py
python -m unittest discover tests
```

`train.py` writes `models/model.pth`. The dashboard loads `models/GNN_model.pth`.

`python src/data_prep/combine_data.py` replaces the tables in `data/dataset_simple_3.db`.

## Known limits

- The saved model does worse on `data/samples/synth-2.csv` than always predicting the mean SOH (R² -0.67).
- Training has no train/test split.
- The API has no access control. Run it on your own machine only.
