import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src', 'api'))
from routes import app


class ApiTest(unittest.TestCase):
    def test_insert_update_and_read_back(self):
        with tempfile.TemporaryDirectory() as folder:
            app.config['DATABASE'] = os.path.join(folder, 'api.db')
            client = app.test_client()
            record = {'carID': 1, 'time': 't', 'location': 'x', 'stateOfCharge': 80, 'range': 200, 'power': 100, 'temperature': 25}
            journey = {'carID': 1, 'startLocation': 'a', 'endLocation': 'b', 'startTime': 's', 'endTime': 'e', 'distance': 3, 'startRecordID': 1, 'endRecordID': 1}
            client.post('/insert_car', json={'carModel': 'm', 'carName': 'c', 'batteryCap': 75, 'nominalVolt': 400})
            client.post('/insert_record', json=record)
            client.post('/insert_journey', json=journey)
            client.put('/update_car_name', json={'car_id': 1, 'new_car_name': 'renamed'})

            self.assertEqual(client.get('/get_cars').json, [[1, 'm', 'renamed', 75, 400]])
            for route in ('/get_journeys_by_car', '/get_journeys_by_record', '/get_records_by_car', '/get_records_by_journey'):
                self.assertEqual(len(client.get(route).json), 1, route)


if __name__ == '__main__':
    unittest.main()
