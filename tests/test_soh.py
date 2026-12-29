import os
import sys
import unittest

import pandas as pd

ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, os.path.join(ROOT, 'src', 'soh'))
from pipeline import future_forecast, load_model, to_graph_data


class SohTest(unittest.TestCase):
    def test_saved_model_forecast(self):
        graph_data = to_graph_data(pd.read_csv(os.path.join(ROOT, 'data', 'samples', 'daily.csv')))
        self.assertEqual(tuple(graph_data.x.shape), (32, 5))
        self.assertEqual(tuple(graph_data.edge_index.shape), (2, 31))

        model = load_model(os.path.join(ROOT, 'models', 'GNN_model.pth'), in_channels=5)
        forecast = future_forecast(model, graph_data, 3)
        for actual, expected in zip(forecast, (1.05102, 1.00630, 1.00066)):
            self.assertAlmostEqual(actual, expected, places=4)


if __name__ == '__main__':
    unittest.main()
