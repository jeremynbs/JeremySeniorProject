import os
import sys
import unittest
from unittest.mock import Mock, patch

sys.modules.setdefault('streamlit_folium', Mock())
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src', 'trip_planner'))
import pandas as pd

import streamlit_app as planner
from energy import temperature_factor


class StationSearchTest(unittest.TestCase):
    def search(self, route):
        with patch.object(planner.requests, 'post') as post:
            post.return_value.json.return_value = {'elements': [{'lat': 1, 'lon': 2}]}
            stations = planner.find_charging_stations(route, 3)
        query = post.call_args.kwargs['data']['data']
        numbers = query.split('around:')[1].split(')')[0].split(',')
        return stations, numbers

    def test_search_covers_the_route_ends_and_stays_small(self):
        for length in (2, 100, 101, 12345):
            route = [(i, -i) for i in range(length)]
            stations, numbers = self.search(route)
            self.assertEqual(stations, [(1, 2)])
            self.assertEqual(numbers[:3], ['3000', '0', '0'])
            self.assertEqual(numbers[-2:], [str(length - 1), str(1 - length)])
            self.assertLessEqual(len(numbers), 1 + 2 * (planner.MAX_SEARCH_POINTS + 1))


class TemperatureTest(unittest.TestCase):
    def test_cold_uses_more_energy_and_mild_does_not(self):
        trips = pd.DataFrame({'distance_km': [10, 20, 10], 'energy_kwh': [1, 2, 1.5], 'ambient_c': [20, 30, 0]})
        self.assertAlmostEqual(temperature_factor(trips, 0), 1.5)
        self.assertAlmostEqual(temperature_factor(trips, 10), 1.25)
        self.assertAlmostEqual(temperature_factor(trips, 35), 1)


if __name__ == '__main__':
    unittest.main()
