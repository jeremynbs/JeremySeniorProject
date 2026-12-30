import gzip
import io
import os
import re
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
            for change in ({'origin': ' '}, {'health': 0}, {'health': 'nan'}, {'rated_range': ''}, {'temperature': 'x'}, {'search_radius': 1e9}, {'destination': 'x' * 201}):
                self.assertEqual(self.client.get('/range-planner', query_string={**TRIP, **change}).status_code, 400, change)
            plan.assert_not_called()

    def test_trip_results(self):
        stop = {'name': 'Stop <1>', 'km': 50}
        for stops, text in (([], b'without charging'), ([stop], b'Stop &lt;1&gt;'), (None, b'No workable')):
            trip = website.sys.modules['planner'].Trip(100, 1.5, 300, 0.33, 0.47, [stop], stops, '<p>map</p>')
            with patch.object(website, 'plan_trip', return_value=trip) as plan:
                self.assertIn(text, self.client.get('/range-planner', query_string=TRIP).data)
            self.assertEqual(plan.call_args.kwargs['health'], 0.9)

    def test_map_service_failure_shows_a_message(self):
        with patch.object(website, 'plan_trip', side_effect=website.requests.ConnectionError), self.assertLogs(website.app.logger):
            self.assertEqual(self.client.get('/range-planner', query_string=TRIP).status_code, 502)

    def tag(self, page, name):
        return re.search(f'<input[^>]*name="{name}"[^>]*>', page).group()

    def test_trip_error_marks_the_field(self):
        planner = website.sys.modules['planner']
        with patch.object(planner, 'geocode', side_effect=lambda name: None if name == '<b>' else name):
            response = self.client.get('/range-planner', query_string={**TRIP, 'destination': '<b>'})
        self.assertEqual(response.status_code, 400)
        page = response.get_data(as_text=True)
        for attribute in ('aria-invalid="true"', 'aria-describedby="error"', 'id="outcome"'):
            self.assertIn(attribute, self.tag(page, 'destination'))
            self.assertNotIn(attribute, self.tag(page, 'origin'))
        self.assertEqual(page.count('id="outcome"'), 1)
        self.assertEqual(page.count('id="error"'), 1)
        self.assertNotIn('<b>', page)
        self.assertIn('<title>Error: Trip', page)

    def test_each_trip_error_has_one_place_to_focus(self):
        for change, field in (({'origin': ''}, 'origin'), ({'destination': ''}, 'destination'), ({'rated_range': 1}, 'rated_range'), ({'health': 1}, None)):
            page = self.client.get('/range-planner', query_string={**TRIP, **change}).get_data(as_text=True)
            self.assertEqual(page.count('id="outcome"'), 1, change)
            self.assertEqual(page.count('id="error"'), 1, change)
            if field:
                self.assertIn('id="outcome"', self.tag(page, field))
            else:
                self.assertIn('<div id="outcome" tabindex="-1">', page)

    def test_trip_form_has_a_link_to_share(self):
        page = self.client.get('/range-planner').get_data(as_text=True)
        self.assertIn('method="get"', page)
        self.assertIn('<title>Trip', page)
        self.assertNotIn('id="error"', page)
        self.assertEqual(self.client.post('/range-planner', data=TRIP).status_code, 405)
        trip = website.sys.modules['planner'].Trip(100, 1.5, 300, 0.33, 0.47, [], [], '<p>map</p>')
        with patch.object(website, 'plan_trip', return_value=trip):
            page = self.client.get('/range-planner', query_string=TRIP).get_data(as_text=True)
        self.assertIn('<title>A to B', page)
        self.assertRegex(page, '<section[^>]*id="outcome" tabindex="-1"')

    def test_plotly_is_compressed(self):
        plain = self.client.get('/plotly.js')
        packed = self.client.get('/plotly.js', headers={'Accept-Encoding': 'gzip'})
        self.assertNotIn('Content-Encoding', plain.headers)
        self.assertEqual(packed.headers['Content-Encoding'], 'gzip')
        for response in (plain, packed):
            self.assertEqual(response.headers['Vary'], 'Accept-Encoding')
        self.assertEqual(gzip.decompress(packed.data), plain.data)

    def test_charts_wait_for_plotly(self):
        page = self.client.get('/metrics').get_data(as_text=True)
        self.assertNotIn('<script type="text/javascript"', page)
        self.assertEqual(page.count('<script type="module"'), page.count('class="plotly-graph-div"'))
        self.assertGreater(page.count('class="plotly-graph-div"'), 0)


if __name__ == '__main__':
    unittest.main()
