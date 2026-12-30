import os
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, os.path.join(ROOT, 'src', 'soh'))
import charts
import evaluate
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

    def test_saved_predictions_match_their_pairs(self):
        pairs = training_pairs(CHECKUPS)
        expected = [i / 1000 for i in range(len(pairs))]
        rows = pairs[[*evaluate.KEYS, 'loss']].assign(LSTM=expected, **{evaluate.MODEL: 0}).sample(frac=1, random_state=0)
        with tempfile.TemporaryDirectory() as folder, patch('evaluate.PREDICTIONS_CSV', os.path.join(folder, 'saved.csv')) as path:
            rows.to_csv(path, index=False)
            self.assertEqual(evaluate.predict_losses(pairs)['LSTM'].tolist(), expected)
            for outdated in (rows.iloc[1:], rows.assign(loss=rows['loss'] + 0.01)):
                outdated.to_csv(path, index=False)
                with self.assertRaisesRegex(ValueError, 'compare.py'):
                    evaluate.predict_losses(pairs)

    def test_error_ranges_surround_the_error(self):
        pairs = training_pairs(CHECKUPS)
        predictions = pd.DataFrame({evaluate.MODEL: pairs['loss'] + 0.01, 'Worse': pairs['loss'] + 0.03})
        ranges = evaluate.error_ranges(pairs, predictions)
        self.assertAlmostEqual(ranges.loc['Worse', 'error'], 3)
        self.assertAlmostEqual(ranges.loc['Worse', 'extra_low'], 2)
        self.assertEqual(ranges.index[0], evaluate.MODEL)

    def test_chart_colors_keep_their_meaning(self):
        methods = ['No change', 'Average rate continues', evaluate.MODEL, 'LSTM', 'Transformer']
        ranges = pd.DataFrame({'error': [9, 4, 1, 2, 3], 'low': [8, 3, 0.5, 1.5, 2.5], 'high': [10, 5, 1.5, 2.5, 3.5]}, index=methods)
        days = ['1-45', '46-75', '76-120', '121-180']
        dots = charts.plot_comparison(ranges).data[0]
        colors = dict(zip(dots.y, dots.marker.color))
        self.assertEqual(colors[charts.wrap_label(evaluate.MODEL)], '#f47230')
        self.assertNotIn('#257de0', colors.values())
        for fig in (charts.plot_errors(pd.DataFrame(1.0, index=methods, columns=days)),
                    charts.plot_groups(pd.DataFrame(1.0, index=['AC1'], columns=methods))):
            colors = {trace.name: trace.marker.color for trace in fig.data if trace.name}
            self.assertEqual(colors[evaluate.MODEL], '#f47230')
            self.assertNotIn('#257de0', colors.values())

    def test_networks_ignore_padding_and_each_other(self):
        try:
            import networks
        except ImportError:
            self.skipTest('PyTorch is only needed to retrain the networks')
        pairs = training_pairs(CHECKUPS).head(60)
        histories, *rest = networks.pair_inputs(pairs, CHECKUPS)
        padded = networks.nn.functional.pad(histories, (0, 0, 0, 3), value=9)
        for kind in ('LSTM', 'Transformer'):
            first, second = [networks.train([x, *rest], pairs['loss'], [range(40), range(20, 60)], [0, 1], kind, hidden=8, steps=2, decay=0.1)
                             for x in (histories, padded)]
            np.testing.assert_allclose(first, second, rtol=1e-3)
            alone = networks.train([histories, *rest], pairs['loss'], [range(20, 60)], [1], kind, hidden=8, steps=2, decay=0.1)
            np.testing.assert_allclose(first[1], alone[0], rtol=1e-3)


if __name__ == '__main__':
    unittest.main()
