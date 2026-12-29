"""Lab data, trained models and test results, loaded once and shared by the dashboard and the website."""
from functools import lru_cache

import numpy as np
import pandas as pd

from evaluate import MODEL, predict_losses
from pipeline import CHECKUPS_CSV, FEATURES, MAX_HORIZON, new_model, to_history, training_pairs

HORIZONS = [30, 60, 120]
LOW_SOH = 0.8  # below this the model often misses sudden drops


@lru_cache
def load_checkups():
    return pd.read_csv(CHECKUPS_CSV)


@lru_cache
def load_results():
    """Return the training pairs, and each method's predictions on test groups it has not seen."""
    pairs = training_pairs(load_checkups())
    return pairs, predict_losses(pairs)


@lru_cache
def load_model(excluded_group=None):
    """Train on all lab cells, except one test group if given."""
    pairs, _ = load_results()
    pairs = pairs[pairs['test_group'] != excluded_group]
    return new_model().fit(pairs[FEATURES], pairs['loss'])


@lru_cache
def typical_errors():
    """Return the 80th percentile error at each horizon, from unseen test groups."""
    pairs, predictions = load_results()
    errors = (predictions[MODEL] - pairs['loss']).abs()
    return np.array([errors[pairs['horizon'].between(h - 15, h + 15)].quantile(0.8) for h in HORIZONS])


def cell_sizes():
    """Return the number of check-ups of each cell that has enough for a forecast and a later comparison."""
    sizes = load_checkups()['cell'].value_counts().sort_index()
    return sizes[sizes >= 3]


def split_cell(name, known):
    """Return a cell's first check-ups, the later ones within the forecast limit, and its test group."""
    cell = load_checkups().query('cell == @name')
    full = to_history(cell)
    history, later = full.head(known), full.iloc[known:]
    return history, later[later['age'] - history['age'].iloc[-1] <= MAX_HORIZON], cell['test_group'].iloc[0]


def example_csv():
    return load_checkups().query("cell == 'AC01'").head(6)[['date', 'capacity_ah']].to_csv(index=False)
