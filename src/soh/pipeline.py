"""Forecast battery state of health (SOH) from past capacity check-ups."""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import LeaveOneGroupOut, cross_val_predict

CHECKUPS_CSV = './data/samples/lab_checkups.csv'
MAX_HORIZON = 180  # days ahead covered by the training pairs
FEATURES = ['horizon', 'soh', 'recent_rate', 'average_rate', 'age', 'recent_loss', 'average_loss']
RISES_WITH_LOSS = ['horizon', 'recent_loss', 'average_loss']


def to_history(df):
    """Check a table with date and capacity_ah columns. Return age in days and SOH per check-up."""
    missing = [col for col in ('date', 'capacity_ah') if col not in df.columns]
    if missing:
        raise ValueError(f"Missing columns: {', '.join(missing)}")
    history = pd.DataFrame({
        'date': pd.to_datetime(df['date'], errors='coerce'),
        'capacity_ah': pd.to_numeric(df['capacity_ah'], errors='coerce'),
    })
    if history.isna().any(axis=None) or (history['capacity_ah'] <= 0).any() or np.isinf(history['capacity_ah']).any():
        raise ValueError("Every row needs a valid date and a capacity above 0.")
    history = history.sort_values('date')
    if len(history) < 2 or history['date'].duplicated().any():
        raise ValueError("At least two check-ups on different dates are needed, one per date.")
    history['age'] = (history['date'] - history['date'].iloc[0]).dt.days
    history['soh'] = history['capacity_ah'] / history['capacity_ah'].iloc[0]
    return history.reset_index(drop=True)


def features(history, i, horizon):
    """Describe check-up i, using only what was known by then."""
    age, soh = history['age'], history['soh']
    recent_rate = (soh[i - 1] - soh[i]) / (age[i] - age[i - 1])
    average_rate = (1 - soh[i]) / age[i]
    return {
        'horizon': horizon,
        'soh': soh[i],
        'recent_rate': recent_rate,
        'average_rate': average_rate,
        'age': age[i],
        'recent_loss': recent_rate * horizon,  # loss if this rate continues
        'average_loss': average_rate * horizon,
    }


def training_pairs(checkups):
    """Pair each check-up with every later one of the same cell, up to MAX_HORIZON days ahead."""
    rows = []
    for _, cell in checkups.groupby('cell'):
        if len(cell) < 3:
            continue
        history = to_history(cell)
        for i in range(1, len(history)):
            for j in range(i + 1, len(history)):
                horizon = history['age'][j] - history['age'][i]
                if horizon <= MAX_HORIZON:
                    rows.append({**features(history, i, horizon),
                                 'loss': history['soh'][i] - history['soh'][j],
                                 'test_group': cell['test_group'].iloc[0]})
    return pd.DataFrame(rows)


def new_model():
    return HistGradientBoostingRegressor(
        loss='absolute_error', learning_rate=0.05, max_iter=150, min_samples_leaf=50, random_state=0,
        monotonic_cst=[int(name in RISES_WITH_LOSS) for name in FEATURES],
    )


def cross_validate(pairs):
    """Predict each pair with a model that never saw its test group."""
    return cross_val_predict(new_model(), pairs[FEATURES], pairs['loss'], groups=pairs['test_group'], cv=LeaveOneGroupOut())


def forecast(model, history, horizons):
    """Predict SOH at each horizon (days after the last check-up)."""
    rows = pd.DataFrame([features(history, len(history) - 1, h) for h in horizons])[FEATURES]
    loss = np.maximum.accumulate(np.maximum(model.predict(rows), 0))  # health does not recover
    return history['soh'].iloc[-1] - loss
