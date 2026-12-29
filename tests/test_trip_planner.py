import os
import sys
import unittest
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src', 'trip_planner'))
import planner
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
            self.assertEqual(stations, [{'lat': 1, 'lon': 2, 'name': 'Unnamed charging station'}])
            self.assertEqual(numbers[:3], ['3000', '0', '0'])
            self.assertEqual(numbers[-2:], [str(length - 1), str(1 - length)])
            self.assertLessEqual(len(numbers), 1 + 2 * (planner.MAX_SEARCH_POINTS + 1))


    def test_scooter_and_phone_stations_are_left_out(self):
        for tags in ({'name': 'Gogoro 電池交換站'}, {'brand': 'ionex'}, {'scooter': 'yes'}, {'motorcar': 'no'}, {'name': '手機充電站'}):
            self.assertFalse(planner.fits_cars(tags), tags)
        for tags in ({}, {'brand': 'Tesla Supercharger'}, {'motorcar': 'yes', 'scooter': 'yes'}, {'bicycle': 'no'}):
            self.assertTrue(planner.fits_cars(tags), tags)


class ChargingStopsTest(unittest.TestCase):
    def stops(self, positions, distance, first_leg, next_leg):
        result = planner.plan_stops([{'km': km} for km in positions], distance, first_leg, next_leg)
        return result and [station['km'] for station in result]

    def test_stops(self):
        self.assertEqual(self.stops([50], 100, 100, 70), [])
        self.assertEqual(self.stops([20, 80, 95, 160, 190], 250, 90, 100), [80, 160])
        self.assertIsNone(self.stops([20, 80], 250, 90, 100))
        self.assertIsNone(self.stops([], 100, 0, 70))
        self.assertIsNone(self.stops([0], 100, 0, 70))

    def test_itinerary_tracks_the_charge(self):
        trip = planner.Trip(250, 3, 200, 1.25, -0.35, [], [{'name': 'A', 'km': 140}], '')
        stop, end = trip.itinerary()
        self.assertAlmostEqual(stop['arrive'], 0.2)
        self.assertAlmostEqual(stop['leave'], 0.8)
        self.assertAlmostEqual(end['arrive'], 0.25)

    def test_positions_follow_the_route(self):
        route = [(25, 121), (25, 122), (24, 122)]
        stations = [{'lat': 24.01, 'lon': 122.01}, {'lat': 25.01, 'lon': 121.01}]
        self.assertEqual([round(s['km']) for s in planner.add_positions(stations, route, 200)], [0, 200])

    def test_station_names_cannot_add_code_to_the_map(self):
        station = {'lat': 1, 'lon': 1, 'km': 1, 'name': '<script>x</script>`${alert(1)}'}
        page = planner.build_map([(0, 0), (2, 2)], [station], [])
        self.assertNotIn('<script>x', page)
        self.assertNotIn('${alert', page)


class TemperatureTest(unittest.TestCase):
    def test_cold_uses_more_energy_and_mild_does_not(self):
        trips = pd.DataFrame({'distance_km': [10, 20, 10], 'energy_kwh': [1, 2, 1.5], 'ambient_c': [20, 30, 0]})
        self.assertAlmostEqual(temperature_factor(trips, 0), 1.5)
        self.assertAlmostEqual(temperature_factor(trips, 10), 1.25)
        self.assertAlmostEqual(temperature_factor(trips, 35), 1)


if __name__ == '__main__':
    unittest.main()
