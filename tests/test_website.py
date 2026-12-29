import io
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src', 'website'))
import app as website

TRIP = {'origin': 'A', 'destination': 'B', 'rated_range': 350, 'health': 90, 'start_charge': 80, 'temperature': 10, 'search_radius': 3}


class WebsiteTest(unittest.TestCase):
    def setUp(self):
        self.client = website.app.test_client()

    def test_every_page_opens(self):
        for rule in website.app.url_map.iter_rules():
            if rule.endpoint != 'static':
                self.assertEqual(self.client.get(rule.rule).status_code, 200, rule.rule)
        self.assertEqual(self.client.get('/nothing').status_code, 404)

    def test_strange_cell_choices_still_open(self):
        for query in ('cell=nope', 'known=-5', 'known=999', 'known=abc', 'cell=Ka05&known=2'):
            self.assertEqual(self.client.get('/battery-health?' + query).status_code, 200, query)

    def upload(self, content):
        return self.client.post('/battery-health', data={'file': (io.BytesIO(content), '<b>x.csv')})

    def test_uploads(self):
        good = self.upload(self.client.get('/example-checkups.csv').data)
        self.assertEqual(good.status_code, 200)
        self.assertNotIn(b'<b>x', good.data)
        for bad in (b'', b'a,b\n1,2\n', b'date,capacity_ah\n2024-01-01,50\n', bytes(range(128, 256))):
            self.assertEqual(self.upload(bad).status_code, 400, bad)
        self.assertEqual(self.client.post('/battery-health').status_code, 400)
        self.assertEqual(self.upload(b'x' * 2_000_000).status_code, 413)

    def test_bad_trips_never_reach_the_map_services(self):
        with patch.object(website, 'plan_trip') as plan:
            for change in ({'origin': ' '}, {'health': 0}, {'health': 'nan'}, {'rated_range': ''}, {'temperature': 'x'}, {'search_radius': 1e9}):
                self.assertEqual(self.client.post('/range-planner', data={**TRIP, **change}).status_code, 400, change)
            plan.assert_not_called()

    def test_trip_results(self):
        stop = {'name': 'Stop <1>', 'km': 50}
        for stops, text in (([], b'without charging'), ([stop], b'Stop &lt;1&gt;'), (None, b'No workable')):
            trip = website.sys.modules['planner'].Trip(100, 1.5, 300, 0.33, 0.47, [stop], stops, '<p>map</p>')
            with patch.object(website, 'plan_trip', return_value=trip) as plan:
                self.assertIn(text, self.client.post('/range-planner', data=TRIP).data)
            self.assertEqual(plan.call_args.kwargs['health'], 0.9)

    def test_map_service_failure_shows_a_message(self):
        with patch.object(website, 'plan_trip', side_effect=website.requests.ConnectionError), self.assertLogs(website.app.logger):
            self.assertEqual(self.client.post('/range-planner', data=TRIP).status_code, 502)


if __name__ == '__main__':
    unittest.main()
