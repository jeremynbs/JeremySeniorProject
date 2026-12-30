"""The project website. Run it from the project root: python src/website/app.py"""
import gzip
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from flask import Flask, Response, render_template, request
from geopy.exc import GeopyError
from plotly.offline import get_plotlyjs

SRC = Path(__file__).resolve().parents[1]
sys.path += [str(SRC / 'soh'), str(SRC / 'trip_planner')]
from charts import (INPUTS, plot_aging, plot_comparison, plot_errors, plot_forecast, plot_groups, plot_importance, plot_learning,
                    plot_predictions)
from evaluate import IMPORTANCE_CSV, LEARNING_CSV, MODEL, SIMPLE_METHODS, error_ranges, error_table, group_errors
from lab import (HORIZONS, LOW_SOH, cell_sizes, example_csv, load_checkups, load_model, load_results, split_cell,
                 typical_errors)
from pipeline import forecast, to_history
from planner import CHARGE_TO, RESERVE, TripError, new_map, plan_trip

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 1024 * 1024  # largest upload, in bytes

# Storage tests of the lab data, see data/README.md: cells, temperature (°C), state of charge (%)
STORAGE_TESTS = [
    (('Ka01', 'Ka02'), 35, 80), (('Ka03', 'Ka04'), 35, 45), (('Ka05', 'Ka06'), 45, 80),
    (('Ka11', 'Ka12'), 45, 60), (('Ka09', 'Ka10'), 45, 45), (('Ka07', 'Ka08'), 45, 20),
]
STORAGE_DAYS = 400

# The two lab cells compared on the home page
STORED_CELL, CYCLED_CELL = 'Ka07', 'DC01'

# Trip form fields: label, unit with its space, lowest, highest, default
TRIP_NUMBERS = {
    'rated_range': ('Range when new', ' km', 50, 1000, 350),
    'health': ('Battery health', '%', 40, 100, 100),
    'start_charge': ('Charge at the start', '%', 10, 100, 90),
    'temperature': ('Outside temperature', ' °C', -10, 45, 20),
    'search_radius': ('Search for chargers within', ' km', 1, 10, 3),
}


def chart(fig, height=430, top=50):
    """Return a chart as HTML in the style of the website. site.js sets the colors for light and dark mode."""
    fig.update_layout(template='plotly_white', height=height, margin=dict(l=55, r=15, t=top, b=50),
                      font=dict(family='-apple-system, BlinkMacSystemFont, Segoe UI, sans-serif', size=13),
                      legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='left', x=0, traceorder='normal'),
                      paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)')
    html = fig.to_html(full_html=False, include_plotlyjs=False, config={'displayModeBar': False, 'responsive': True})
    # A module runs after the deferred Plotly file, so the text of the page shows first
    return html.replace('<script type="text/javascript">', '<script type="module">')


@lru_cache
def compressed_plotly():
    return gzip.compress(get_plotlyjs().encode())


@app.get('/plotly.js')
def plotly_js():
    headers = {'Cache-Control': 'max-age=86400', 'Vary': 'Accept-Encoding'}
    if not request.accept_encodings['gzip']:
        return Response(get_plotlyjs(), mimetype='text/javascript', headers=headers)
    return Response(compressed_plotly(), mimetype='text/javascript', headers={**headers, 'Content-Encoding': 'gzip'})


def compare_cells():
    """Return the health of a stored and a cycled cell every 10 days, in between check-ups by straight line."""
    histories = [to_history(load_checkups().query('cell == @name')) for name in (STORED_CELL, CYCLED_CELL)]
    days = np.arange(0, min(history['age'].iloc[-1] for history in histories) + 1, 10)
    return [(np.interp(days, history['age'], history['soh']) * 100).round(1).tolist() for history in histories]


@app.get('/')
def home():
    pairs, predictions = load_results()
    table = error_table(pairs, predictions)
    stored, cycled = compare_cells()
    return render_template('home.html', chart=chart(plot_aging(load_checkups()), 460), cells=len(cell_sizes()),
                           all_cells=load_checkups()['cell'].nunique(), stored=stored, cycled=cycled,
                           error=table.loc[MODEL, 'all'], baseline=table.loc[SIMPLE_METHODS, 'all'].min())


def read_battery():
    """Return the check-ups, model, later check-ups and page fields for the battery in the request."""
    if request.method == 'POST':
        file = request.files.get('file')
        if not file:
            raise ValueError('Choose a CSV file first.')
        return to_history(pd.read_csv(file)), load_model(), None, {'file_name': file.filename}
    sizes = cell_sizes()
    name = request.args.get('cell', 'AC01')
    name = name if name in sizes else 'AC01'
    known = min(max(request.args.get('known', 6, type=int), 2), int(sizes[name]) - 1)
    history, later, group = split_cell(name, known)
    return history, load_model(group), later, {'cell': name, 'known': known}


@app.route('/battery-health', methods=['GET', 'POST'])
def battery_health():
    page = {'cells': cell_sizes(), 'cell': 'AC01', 'known': 6}
    try:
        history, model, later, fields = read_battery()
    except ValueError as error:
        return render_template('battery_health.html', **page, error=str(error)), 400
    soh, margins = forecast(model, history, HORIZONS), typical_errors()
    gauges = [('Now', history['soh'].iloc[-1] * 100, None)]
    gauges += [(f'In {days} days', value * 100, margin * 100) for days, value, margin in zip(HORIZONS, soh, margins)]
    return render_template('battery_health.html', **{**page, **fields}, gauges=gauges, worn=soh[-1] < LOW_SOH,
                           chart=chart(plot_forecast(history, soh, margins, later)), later=later is not None)


@app.get('/example-checkups.csv')
def example_file():
    return Response(example_csv(), mimetype='text/csv', headers={'Content-Disposition': 'attachment; filename=example_checkups.csv'})


def read_trip_form():
    """Return the two places and the numbers of the trip form, checked."""
    places = []
    for field, label in (('origin', 'start'), ('destination', 'destination')):
        place = request.args.get(field, '').strip()
        if not place:
            raise TripError(f'Enter a {label}.', field)
        if len(place) > 200:  # the form's limit, an address typed by hand can be longer
            raise TripError(f'The {label} must be at most 200 characters.', field)
        places.append(place)
    numbers = {}
    for name, (label, unit, low, high, _) in TRIP_NUMBERS.items():
        value = request.args.get(name, type=float)
        if value is None or not low <= value <= high:
            raise TripError(f'{label} must be between {low} and {high}{unit}.', name)
        numbers[name] = value
    return places, numbers


@app.get('/range-planner')
def range_planner():
    page = {'map_html': new_map().get_root().render(), 'numbers': TRIP_NUMBERS, 'form': request.args, 'reserve': RESERVE * 100, 'charge_to': CHARGE_TO * 100}
    if not request.args:
        return render_template('range_planner.html', **page)
    try:
        places, numbers = read_trip_form()
        numbers['health'] /= 100
        numbers['start_charge'] /= 100
        return render_template('range_planner.html', **page, trip=plan_trip(*places, **numbers))
    except TripError as error:
        return render_template('range_planner.html', **page, error=str(error), field=error.field), 400
    except (requests.RequestException, GeopyError):
        app.logger.exception('A map service failed')
        return render_template('range_planner.html', **page, error='The free map services did not answer. Wait a minute and try again.'), 502


@app.get('/ev-batteries')
def ev_batteries():
    storage = []
    for cells, temperature, charge in STORAGE_TESTS:
        histories = [to_history(load_checkups().query('cell == @name')) for name in cells]
        health = np.mean([np.interp(STORAGE_DAYS, history['age'], history['soh']) for history in histories])
        storage.append((temperature, charge, health * 100))
    return render_template('ev_batteries.html', storage=storage, days=STORAGE_DAYS)


@app.get('/method')
def method():
    pairs, predictions = load_results()
    return render_template('method.html', model=MODEL, errors=error_table(pairs, predictions)['all'], pairs=len(pairs), groups=pairs['test_group'].nunique())


@app.get('/metrics')
def metrics():
    pairs, predictions = load_results()
    measured = (pairs['soh'] - pairs['loss']) * 100
    errors = (predictions[MODEL] - pairs['loss']).abs() * 100
    bands = pd.cut(measured, [0, 70, 80, 90, 101], labels=['Below 70%', '70 to 80%', '80 to 90%', 'Above 90%'])
    ranges = error_ranges(pairs, predictions)
    table = error_table(pairs, predictions).loc[ranges.index]
    by_group = group_errors(pairs, predictions)
    stored = pairs['test_group'].str.startswith('Ka')
    kinds = {name: error_table(pairs[rows], predictions[rows])['all'] for name, rows in (('stored', stored), ('cycled', ~stored))}
    learning, importance = pd.read_csv(LEARNING_CSV), pd.read_csv(IMPORTANCE_CSV)
    importance['input'] = importance['input'].map(INPUTS)
    return render_template('metrics.html', table=table, model=MODEL, pairs=len(pairs), groups=pairs['test_group'].nunique(),
                           within=(errors <= 3).mean() * 100, bands=errors.groupby(bands, observed=True).agg(['mean', 'size']),
                           ranges=ranges, kinds=kinds, wins=by_group.lt(by_group[MODEL], axis=0).sum(),
                           learning=learning.groupby('groups')['error'].mean(), importance=importance,
                           comparison_chart=chart(plot_comparison(ranges), 460, top=10), errors_chart=chart(plot_errors(table)),
                           groups_chart=chart(plot_groups(by_group), 520), learning_chart=chart(plot_learning(learning)),
                           importance_chart=chart(plot_importance(importance), 300, top=10),
                           predictions_chart=chart(plot_predictions(pairs, predictions[MODEL]), 560))


@app.get('/about')
def about():
    return render_template('about.html')


@app.errorhandler(404)
def not_found(_):
    return render_template('message.html', title='Page not found', text='This address does not exist. Use the menu to find what you need.'), 404


@app.errorhandler(413)
def too_large(_):
    return render_template('message.html', title='File too large', text='The file must be smaller than 1 MB. A list of check-ups is usually only a few lines.'), 413


if __name__ == '__main__':
    load_results()  # stop here if the saved results do not match the data
    app.run()
