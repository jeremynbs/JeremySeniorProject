"""Tune and compare the models, and save the results shown on the website.

python src/soh/compare.py                                 every model
python src/soh/compare.py "Large LSTM" "Transformer"      only these; the other saved results stay

Each test group is hidden in turn. Settings are chosen by cross-validation on the other groups only,
so no saved prediction comes from a model that was trained or tuned on its test group.
"""
import os
import sys
from itertools import product

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR

import networks
from evaluate import IMPORTANCE_CSV, KEYS, LEARNING_CSV, MODEL, PREDICTIONS_CSV
from pipeline import CHECKUPS_CSV, FEATURES, new_model, training_pairs

JOBS = 9  # trainings at once on the processor
SEEDS = 5  # networks averaged per forecast, since a single one depends on its random start


def grid(**options):
    return [dict(zip(options, values)) for values in product(*options.values())]


TREES = grid(min_samples_leaf=[2, 5, 10, 20, 40], max_features=[0.3, 0.6, 1.0])
MODELS = {
    'Ridge regression': (lambda **s: make_pipeline(StandardScaler(), Ridge(**s)), grid(alpha=[0.1, 1, 10, 100, 1000])),
    'Support vector regression': (lambda **s: make_pipeline(StandardScaler(), SVR(epsilon=0.002, **s)),
                                  grid(C=[0.003, 0.01, 0.03, 0.1, 0.3, 1], gamma=[0.01, 0.03, 0.1])),
    'Random forest': (lambda **s: RandomForestRegressor(300, random_state=0, **s), TREES),
    'Extra trees': (lambda **s: ExtraTreesRegressor(300, random_state=0, **s), TREES),
    MODEL: (lambda **s: new_model().set_params(**s),
            grid(max_iter=[75, 150, 300], min_samples_leaf=[20, 50, 100], max_leaf_nodes=[7, 31])),
}
NETWORKS = {
    'LSTM': (dict(kind='LSTM'), grid(hidden=[8, 16, 32], steps=[100, 200, 400], decay=[1e-3, 1e-1])),
    'Large LSTM': (dict(kind='LSTM', layers=2, dropout=0.2, rate=3e-3), grid(hidden=[64, 128], steps=[150, 400], decay=[1e-3, 1e-1])),
    'Transformer': (dict(kind='Transformer', layers=2, dropout=0.1, rate=1e-3), grid(hidden=[64, 128], steps=[150, 400], decay=[1e-3, 1e-1])),
}


def fit_predict(name, settings, train, test):
    """Train on some rows and predict the SOH loss of others."""
    return MODELS[name][0](**settings).fit(X.iloc[train], LOSS[train]).predict(X.iloc[test])


def train_networks(name, settings, row_sets, seeds):
    return networks.train(SEQUENCES, LOSS, row_sets, seeds, **NETWORKS[name][0], **settings)


def folds(hidden):
    """Split the rows into training and test parts, without the hidden group."""
    known = np.flatnonzero(GROUPS != hidden)
    return [(known[train], known[test]) for train, test in GroupKFold(4).split(known, groups=GROUPS[known])]


def tuning_error(name, settings, hidden):
    """Return the cross-validated error of some settings without the hidden group."""
    return np.concatenate([np.abs(fit_predict(name, settings, train, test) - LOSS[test]) for train, test in folds(hidden)]).mean()


def network_errors(name, settings, hidden_groups):
    """Do the same for all hidden groups at once."""
    splits = [split for g in hidden_groups for split in folds(g)]
    predicted = train_networks(name, settings, [train for train, _ in splits], [0] * len(splits))
    errors = [np.abs(values[test] - LOSS[test]) for values, (_, test) in zip(predicted, splits)]
    return [np.concatenate(errors[i:i + 4]).mean() for i in range(0, len(errors), 4)]


def tune(name, hidden_groups):
    """Return the best settings for each hidden group."""
    options = (MODELS | NETWORKS)[name][1]
    if name in NETWORKS:
        errors = np.transpose([network_errors(name, s, hidden_groups) for s in options])
    else:
        errors = np.reshape(Parallel(JOBS)(delayed(tuning_error)(name, s, g) for g in hidden_groups for s in options), (-1, len(options)))
    return {g: options[i] for g, i in zip(hidden_groups, errors.argmin(axis=1))}


def rows(group):
    return np.flatnonzero(GROUPS != group), np.flatnonzero(GROUPS == group)


def predict_hidden(name, best):
    predicted = np.empty(len(LOSS))
    if name in NETWORKS:
        for settings in NETWORKS[name][1]:
            chosen = [g for g in best if best[g] == settings]
            if chosen:
                values = train_networks(name, settings, [rows(g)[0] for g in chosen for _ in range(SEEDS)], [*range(SEEDS)] * len(chosen))
                for group, per_seed in zip(chosen, np.split(values, len(chosen))):
                    predicted[GROUPS == group] = per_seed.mean(axis=0)[GROUPS == group]
        return predicted
    for group, values in zip(best, Parallel(JOBS)(delayed(fit_predict)(name, best[g], *rows(g)) for g in best)):
        predicted[GROUPS == group] = values
    return predicted


def learning_curve(best, repeats=20):
    """Return the main model's error on each hidden group after training on only some of the others."""
    def one(group, size, repeat):
        others = [g for g in best if g != group]
        chosen = np.random.default_rng(repeat).permutation(others)[:size]  # larger sets contain the smaller ones
        test = np.flatnonzero(GROUPS == group)
        predicted = fit_predict(MODEL, best[group], np.flatnonzero(np.isin(GROUPS, chosen)), test)
        return size, repeat, group, np.abs(predicted - LOSS[test]).mean() * 100
    return Parallel(JOBS)(delayed(one)(g, n, r) for g in best for n in (2, 4, 6, 8, 10, 13) for r in range(repeats))


def importance(best, repeats=10):
    """Return how much the main model's error on hidden groups grows when one input is shuffled."""
    models = {g: MODELS[MODEL][0](**best[g]).fit(X.iloc[rows(g)[0]], LOSS[rows(g)[0]]) for g in best}

    def error(data):
        data = data.assign(recent_loss=data['recent_rate'] * data['horizon'], average_loss=data['average_rate'] * data['horizon'])
        return np.concatenate([np.abs(models[g].predict(data.iloc[rows(g)[1]]) - LOSS[rows(g)[1]]) for g in best]).mean() * 100

    normal, rng = error(X), np.random.default_rng(0)
    return [(column, np.mean([error(X.assign(**{column: rng.permutation(X[column])})) for _ in range(repeats)]) - normal)
            for column in ('horizon', 'soh', 'recent_rate', 'average_rate', 'age')]


CHECKUPS = pd.read_csv(CHECKUPS_CSV)
PAIRS = training_pairs(CHECKUPS)
X, LOSS, GROUPS = PAIRS[FEATURES], PAIRS['loss'].to_numpy(), PAIRS['test_group'].to_numpy()
SEQUENCES = networks.pair_inputs(PAIRS, CHECKUPS)


def update_csv(path, new, keys):
    """Save results, keeping the saved ones of models that did not run now."""
    if os.path.exists(path):
        old = pd.read_csv(path)
        new = new.merge(old[keys + [c for c in old if c not in new]], on=keys, how='left', validate='1:1')
    new.to_csv(path, index=False)


def main():
    for name in sys.argv[1:] or [*MODELS, *NETWORKS]:
        best = tune(name, np.unique(GROUPS))
        predicted = predict_hidden(name, best).round(6)
        update_csv(PREDICTIONS_CSV, PAIRS[[*KEYS, 'loss']].assign(**{name: predicted}), KEYS)
        print(f'{name}: {np.abs(predicted - LOSS).mean() * 100:.2f} points. Settings chosen:', *best.values(), sep='\n  ', flush=True)
        if name == MODEL:
            print('Settings to use in pipeline.py:', tune(name, [None])[None])
            curve = pd.DataFrame(learning_curve(best), columns=['groups', 'repeat', 'test_group', 'error'])
            curve.groupby(['groups', 'repeat'], as_index=False)['error'].mean().round(4).to_csv(LEARNING_CSV, index=False)
            pd.DataFrame(importance(best), columns=['input', 'added_error']).round(4).to_csv(IMPORTANCE_CSV, index=False)


if __name__ == '__main__':
    main()
