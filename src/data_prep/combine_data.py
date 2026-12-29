import sqlite3
from contextlib import closing

import pandas as pd

SOURCE_DB = './data/dataset_clean3.db'
TARGET_DB = './data/dataset_simple_3.db'

# The source tables hold every measurement twice; these are the first rows of the second copy
QOCV_COPY_START = 63667
CAPACITY_COPY_START = 2097098

# qOCV rows left out: AC19, AC20 and AC21 from check-up 4 onward
QOCV_EXCLUDED = [(33822, 35318), (35525, 36807), (37014, 38286)]

SOC_QUERY = '''
    SELECT qOCV.Sort,
           Overview.Cell_ID,
           Overview.CheckUp_ID,
           Overview.CheckUp_Date,
           Overview.Capacity AS "Max_Capacity(Ah)",
           qOCV.Current_Direction,
           qOCV.SOC AS "SOC(%)",
           qOCV.Removed_Charge AS "Removed_Amp(Ah)"
    FROM Overview
    INNER JOIN qOCV ON Overview.Filename_qOCV_Data = qOCV.file_name
    WHERE Overview.Cell_ID LIKE ?
'''

VOLT_QUERY = '''
    SELECT capacity_raw.Sort,
           Overview.Cell_ID,
           Overview.CheckUp_ID,
           Overview.CheckUp_Date,
           Overview.Capacity AS "Max_Capacity(Ah)",
           capacity_raw.Time AS "Time(s)",
           capacity_raw.Current AS "Current(Amp)",
           capacity_raw.Cell_Voltage AS "Cell Voltage",
           capacity_raw.Cell_Temperature AS "Cell Temperature(C)"
    FROM Overview
    INNER JOIN capacity_raw ON Overview.Filename_Raw_Data_Capacity_Measurement = capacity_raw.file_name
    WHERE Overview.Cell_ID LIKE ?
'''


def load_soc(source, cell_type):
    df = pd.read_sql_query(SOC_QUERY, source, params=(cell_type + '%',))
    df = df[df['Sort'] < QOCV_COPY_START]
    for first, last in QOCV_EXCLUDED:
        df = df[~df['Sort'].between(first, last)]
    # At 100 % SOC this divides by zero, so take the value from the row before
    capacity = df['Removed_Amp(Ah)'] / (100 - df['SOC(%)']) * -100
    df = df.assign(**{'Real_Capacity(Ah)': capacity.ffill()})
    return df.set_index('Sort').sort_index()


def load_volt(source, cell_type):
    df = pd.read_sql_query(VOLT_QUERY, source, params=(cell_type + '%',))
    return df[df['Sort'] < CAPACITY_COPY_START].set_index('Sort').sort_index()


def main(source_db=SOURCE_DB, target_db=TARGET_DB):
    with closing(sqlite3.connect(source_db)) as source, closing(sqlite3.connect(target_db)) as target:
        for cell_type in ('AC', 'DC'):
            load_soc(source, cell_type).to_sql(f'{cell_type}_SOC', target, if_exists='replace')
            load_volt(source, cell_type).to_sql(f'{cell_type}_VOLT', target, if_exists='replace')


if __name__ == '__main__':
    main()
