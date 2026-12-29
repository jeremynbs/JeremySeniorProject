"""Summarize the BMW i3 driving data to one row per trip."""
from pathlib import Path

import numpy as np
import pandas as pd

SOURCE_DIR = Path('../Dataset/BMW i3/Measurement Data')
TARGET_CSV = './data/samples/bmw_i3_trips.csv'

EXCLUDED = {
    'TripB02': 'current does not match the charge used',
    'TripB04': 'includes fast charging',
    'TripB07': 'current does not match the charge used',
    'TripB09': 'includes fast charging',
}


def summarize(path):
    data = pd.read_csv(path, sep=';', encoding='cp1252', low_memory=False)
    speed = data.filter(regex='^Velocity').iloc[:, 0]  # one file misspells the unit
    seconds = data['Time [s]'].diff().fillna(0)
    power = data['Battery Voltage [V]'] * data['Battery Current [A]']  # negative while driving
    return {
        'trip': path.stem,
        'distance_km': round((speed * seconds).sum() / 3600, 2),
        'energy_kwh': round(-(power * seconds).sum() / 3.6e6, 3),
        'ambient_c': round(np.nanmean(data['Ambient Temperature [°C]']), 1),
    }


if __name__ == '__main__':
    paths = sorted(SOURCE_DIR.glob('Trip[AB][0-9][0-9].csv'))
    pd.DataFrame([summarize(path) for path in paths if path.stem not in EXCLUDED]).to_csv(TARGET_CSV, index=False)
