"""Effect of cold weather on energy use, learned from the BMW i3 trips."""
import numpy as np
import pandas as pd

TRIPS_CSV = './data/samples/bmw_i3_trips.csv'
MILD_C = 20  # above this the trips show no clear temperature effect


def load_trips():
    return pd.read_csv(TRIPS_CSV)


def temperature_factor(trips, temperature_c):
    """Return energy use at this temperature divided by energy use in mild weather."""
    cold = np.maximum(MILD_C - trips['ambient_c'], 0)
    use = trips['energy_kwh'] / trips['distance_km']
    # Long trips count more; polyfit squares the weights
    slope, mild_use = np.polyfit(cold, use, 1, w=np.sqrt(trips['distance_km']))
    return 1 + slope / mild_use * max(MILD_C - temperature_c, 0)
