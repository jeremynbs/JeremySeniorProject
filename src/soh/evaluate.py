"""Show how accurate each model is on test groups it has not seen, from the results saved by compare.py."""
import numpy as np
import pandas as pd

from pipeline import CHECKUPS_CSV, training_pairs

MODEL = 'Gradient boosting'
SIMPLE_METHODS = ['No change', 'Recent rate continues', 'Average rate continues']
COMBINED = 'Boosting and LSTM average'
KEYS = ['test_group', 'cell', 'checkup', 'horizon']
PREDICTIONS_CSV = './data/samples/model_predictions.csv'
LEARNING_CSV = './data/samples/learning_curve.csv'
IMPORTANCE_CSV = './data/samples/input_importance.csv'


def predict_losses(pairs):
    """Return the SOH loss each method predicted for each pair."""
    saved = pd.read_csv(PREDICTIONS_CSV).set_index(KEYS)
    wanted = pd.MultiIndex.from_frame(pairs[KEYS])
    same = len(saved) == len(wanted) and set(saved.index) == set(wanted) and not saved.isna().any(axis=None)
    if not same or not np.allclose(saved.loc[wanted, 'loss'], pairs['loss']):
        raise ValueError(f'{PREDICTIONS_CSV} does not match the current check-ups. Run python src/soh/compare.py again.')
    simple = [0 * pairs['loss'], pairs['recent_rate'] * pairs['horizon'], pairs['average_rate'] * pairs['horizon']]
    models = saved.loc[wanted].drop(columns='loss').set_axis(pairs.index)
    models[COMBINED] = (models[MODEL] + models['LSTM']) / 2
    return pd.concat([pd.DataFrame(dict(zip(SIMPLE_METHODS, simple))), models], axis=1)


def error_table(pairs, predictions):
    """Return each method's average error in SOH percentage points, by days ahead."""
    errors = predictions.sub(pairs['loss'], axis=0).abs() * 100
    days = pd.cut(pairs['horizon'], [0, 45, 75, 120, 180], labels=['1-45', '46-75', '76-120', '121-180'])
    table = errors.groupby(days, observed=True).mean().T
    table.insert(0, 'all', errors.mean())
    table['RMSE'] = (errors ** 2).mean() ** 0.5
    table['R2'] = 1 - (errors ** 2).sum() / 1e4 / ((pairs['loss'] - pairs['loss'].mean()) ** 2).sum()
    return table


def group_errors(pairs, predictions):
    """Return each method's average error on each hidden test group."""
    return predictions.sub(pairs['loss'], axis=0).abs().mul(100).groupby(pairs['test_group']).mean()


def error_ranges(pairs, predictions, draws=4000):
    """Return each method's average error with a 95 % range, and the range of its difference from the main model.

    Whole test groups are redrawn, because forecasts within a group are not independent.
    """
    groups = predictions.sub(pairs['loss'], axis=0).abs().mul(100).groupby(pairs['test_group'])
    sums, sizes = groups.sum().to_numpy(), groups.size().to_numpy()
    picks = np.random.default_rng(0).integers(0, len(sizes), (draws, len(sizes)))
    drawn = sums[picks].sum(axis=1) / sizes[picks].sum(axis=1)[:, None]
    extra = drawn - drawn[:, [predictions.columns.get_loc(MODEL)]]
    columns = ['low', 'high', 'extra_low', 'extra_high']
    ranges = pd.DataFrame(np.vstack([np.percentile(d, [2.5, 97.5], axis=0) for d in (drawn, extra)]).T, predictions.columns, columns)
    return ranges.assign(error=sums.sum(axis=0) / sizes.sum()).sort_values('error')


def main():
    pairs = training_pairs(pd.read_csv(CHECKUPS_CSV))
    print(f"{len(pairs)} pairs, {pairs['test_group'].nunique()} test groups")
    print("Average error in SOH percentage points, by days ahead:")
    predictions = predict_losses(pairs)
    print(error_table(pairs, predictions).round(2).to_string())
    print("With 95 % ranges, and how much worse than the main model:")
    print(error_ranges(pairs, predictions).round(2).to_string())


if __name__ == '__main__':
    main()
