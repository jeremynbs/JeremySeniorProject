import os
import sys
import unittest

import pandas as pd

ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, os.path.join(ROOT, 'src', 'soh'))
from pipeline import FEATURES, features, forecast, new_model, to_history, training_pairs

CHECKUPS = pd.read_csv(os.path.join(ROOT, 'data', 'samples', 'lab_checkups.csv'))


def table(dates, capacities):
    return pd.DataFrame({'date': dates, 'capacity_ah': capacities})


class SohTest(unittest.TestCase):
    def test_features_use_only_past_checkups(self):
        dates = ['2024-01-01', '2024-01-11', '2024-01-31', '2024-03-01']
        first = to_history(table(dates, [50, 49, 45, 40]))
        changed_future = to_history(table(dates, [50, 49, 45, 10]))
        self.assertEqual(features(first, 2, 30), features(changed_future, 2, 30))
        self.assertAlmostEqual(features(first, 2, 30)['recent_rate'], 0.004)
        self.assertAlmostEqual(features(first, 2, 30)['average_rate'], 0.1 / 30)

    def test_forecast_never_rises(self):
        pairs = training_pairs(CHECKUPS)
        model = new_model().fit(pairs[FEATURES], pairs['loss'])
        for name in ('AC01', 'DC01', 'Ka05'):
            history = to_history(CHECKUPS[CHECKUPS['cell'] == name].head(5))
            soh = [history['soh'].iloc[-1], *forecast(model, history, [30, 60, 120])]
            self.assertEqual(soh, sorted(soh, reverse=True), name)
            self.assertGreater(soh[-1], 0.3, name)

    def test_bad_files_are_rejected(self):
        two_days = ['2024-01-01', '2024-02-01']
        bad = [
            table(two_days, [50, 49]).rename(columns={'capacity_ah': 'x'}),
            table(two_days, [50, 'abc']),
            table(two_days, [50, None]),
            table(two_days, [0, 49]),
            table(['2024-01-01', 'nope'], [50, 49]),
            table(['2024-01-01'] * 2, [50, 49]),
            table(two_days[:1], [50]),
        ]
        for df in bad:
            with self.assertRaises(ValueError):
                to_history(df)


if __name__ == '__main__':
    unittest.main()
