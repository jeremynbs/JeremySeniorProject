"""Compare the SOH model with simple baselines on test groups it has not seen."""
import pandas as pd

from pipeline import CHECKUPS_CSV, cross_validate, training_pairs

MODEL = 'Gradient boosting'


def predict_losses(pairs):
    """Predict the SOH loss of each pair with every method."""
    return pd.DataFrame({
        'No change': 0 * pairs['loss'],
        'Recent rate continues': pairs['recent_rate'] * pairs['horizon'],
        'Average rate continues': pairs['average_rate'] * pairs['horizon'],
        MODEL: cross_validate(pairs),
    })


def error_table(pairs, predictions):
    """Return each method's average error in SOH percentage points, by days ahead."""
    errors = predictions.sub(pairs['loss'], axis=0).abs() * 100
    days = pd.cut(pairs['horizon'], [0, 45, 75, 120, 180], labels=['1-45', '46-75', '76-120', '121-180'])
    table = errors.groupby(days, observed=True).mean().T
    table.insert(0, 'all', errors.mean())
    table['RMSE'] = (errors ** 2).mean() ** 0.5
    table['R2'] = 1 - (errors ** 2).sum() / 1e4 / ((pairs['loss'] - pairs['loss'].mean()) ** 2).sum()
    return table


def main():
    pairs = training_pairs(pd.read_csv(CHECKUPS_CSV))
    print(f"{len(pairs)} pairs, {pairs['test_group'].nunique()} test groups")
    print("Average error in SOH percentage points, by days ahead:")
    print(error_table(pairs, predict_losses(pairs)).round(2).to_string())


if __name__ == '__main__':
    main()
