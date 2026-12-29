import os
import sys
import unittest

from streamlit.testing.v1 import AppTest

SOH_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'soh')
sys.path.insert(0, SOH_DIR)  # streamlit run does this itself
DASHBOARD = os.path.join(SOH_DIR, 'dashboard.py')


class DashboardTest(unittest.TestCase):
    def test_every_view_opens(self):
        app = AppTest.from_file(DASHBOARD, default_timeout=60).run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.get('plotly_chart')), 4)
        for cell in ('DC01', 'Ka05'):
            app.selectbox[0].set_value(cell).run()
            self.assertFalse(app.exception, cell)
        app.radio[0].set_value('My own file').run()
        self.assertFalse(app.exception)


if __name__ == '__main__':
    unittest.main()
