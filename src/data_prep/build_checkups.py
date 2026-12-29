"""Export the lab capacity check-ups (SiCWell dataset) to a small CSV."""
import sqlite3
from contextlib import closing

import pandas as pd

SOURCE_DB = './data/dataset_clean3.db'
TARGET_CSV = './data/samples/lab_checkups.csv'

QUERY = '''
    SELECT Cell_ID AS cell, CheckUp_Date AS date, Capacity AS capacity_ah
    FROM Overview
    ORDER BY Cell_ID, CheckUp_ID
'''


def test_group(cell):
    """Cells in one group were aged under the same conditions (see data/README.md)."""
    kind, number = cell[:2], int(cell[2:])
    size = 2 if kind == 'Ka' else 3
    return f'{kind}-{(number - 1) // size + 1}'


if __name__ == '__main__':
    with closing(sqlite3.connect(SOURCE_DB)) as source:
        checkups = pd.read_sql_query(QUERY, source)
    checkups.insert(1, 'test_group', checkups['cell'].map(test_group))
    checkups.to_csv(TARGET_CSV, index=False)
