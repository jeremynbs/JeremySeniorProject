"""Charts shared by the dashboard and the website. Blue is measured and orange is the forecast of our model.

Other models and the cell types have their own colors. In the charts by cell type, blue is the AC cells.
"""
import textwrap

import pandas as pd
import plotly.graph_objs as go

from evaluate import MODEL
from lab import HORIZONS
from pipeline import to_history

BLUE, ORANGE, GRAY = '#257de0', '#f47230', '#878787'
MODEL_COLORS = {MODEL: ORANGE, 'LSTM': '#00937a', 'Transformer': '#a855c7'}
CELL_TYPES = {
    'AC': ('AC cells, cycled', BLUE, 'solid', 'circle'),
    'DC': ('DC cells, cycled', '#c0448f', 'dash', 'square'),
    'Ka': ('Ka cells, stored', '#7a8a1f', 'dot', 'triangle-up'),
}


def plot_forecast(history, soh, margins, later=None):
    last = history.iloc[-1]
    dates = [last['date'] + pd.Timedelta(days=h) for h in HORIZONS]
    fig = go.Figure()
    fig.add_scatter(x=history['date'], y=history['soh'] * 100, mode='lines+markers', name='Measured', line_color=BLUE)
    dates = [last['date'], *dates]
    band = dict(x=dates, mode='lines', line_width=0, hoverinfo='skip')
    fig.add_scatter(**band, y=[last['soh'] * 100, *(soh + margins) * 100], showlegend=False)
    fig.add_scatter(**band, y=[last['soh'] * 100, *(soh - margins) * 100], name='Usual error', fill='tonexty', fillcolor='rgba(244, 114, 48, 0.2)')
    fig.add_scatter(x=dates, y=[last['soh'] * 100, *soh * 100], mode='lines+markers', name='Forecast', line=dict(color=ORANGE, dash='dash'))
    if later is not None:
        fig.add_scatter(x=later['date'], y=later['soh'] * 100, mode='markers', name='Measured later (hidden from the model)',
                        marker=dict(color=BLUE, symbol='circle-open', size=10, line_width=2))
    return fig.update_layout(yaxis_title='Battery health (%)', legend=dict(orientation='h', y=1.15))


def plot_errors(table):
    days = ['1-45', '46-75', '76-120', '121-180']
    fig = go.Figure()
    for method, color in {'No change': '#c4c4c4', 'Average rate continues': GRAY, 'LSTM': MODEL_COLORS['LSTM'], MODEL: ORANGE}.items():
        fig.add_bar(x=[f'{d} days' for d in days], y=table.loc[method, days], name=method, marker_color=color,
                    texttemplate='%{y:.1f}', textposition='outside', cliponaxis=False)
    return fig.update_layout(yaxis_title='Error (points)', legend=dict(orientation='h', y=1.15))


def wrap_label(text):
    """Break a long label so that it leaves room for the chart on a phone."""
    return '<br>'.join(textwrap.wrap(text, 16))


def plot_comparison(ranges):
    """Average error of the methods, best at the top, with its 95% range. "No change" is so far off that it would squeeze the rest."""
    ranges = ranges.drop('No change')[::-1]
    colors = [MODEL_COLORS.get(method, GRAY) for method in ranges.index]
    fig = go.Figure(go.Scatter(
        x=ranges['error'], y=[wrap_label(method) for method in ranges.index], mode='markers+text', marker=dict(color=colors, size=12),
        text=ranges['error'].map('{:.2f}'.format), textposition='top center', hovertemplate='%{y}: %{x:.2f} points<extra></extra>',
        error_x=dict(type='data', symmetric=False, array=ranges['high'] - ranges['error'], arrayminus=ranges['error'] - ranges['low'], color=GRAY, thickness=2)))
    # Extra room above and below the outer rows so that their numbers are not cut.
    return fig.update_layout(xaxis_title='Error (points)', xaxis_rangemode='tozero', yaxis_automargin=True, yaxis_range=[-0.6, len(ranges) - 0.4])


def plot_groups(errors):
    """Average error on each hidden test group, for the main model, the LSTM and the Transformer."""
    errors = errors[[MODEL, 'LSTM', 'Transformer']].sort_values(MODEL)
    fig = go.Figure()
    for group, row in errors.iterrows():
        fig.add_scatter(x=row, y=[group] * len(row), mode='lines', line=dict(color=GRAY, width=2), showlegend=False, hoverinfo='skip')
    for method, symbol in ((MODEL, 'circle'), ('LSTM', 'diamond'), ('Transformer', 'square')):
        fig.add_scatter(x=errors[method], y=errors.index, mode='markers', name=method, marker=dict(color=MODEL_COLORS[method], symbol=symbol, size=11),
                        hovertemplate='%{y}: %{x:.1f} points')
    return fig.update_layout(xaxis_title='Average error (points)', yaxis_title='Hidden test group')


def plot_learning(curve):
    """Error by number of test groups used for training. The band holds the middle 80% of the random choices."""
    errors = curve.groupby('groups')['error']
    fig = go.Figure()
    band = dict(x=[*errors.groups], mode='lines', line_width=0, hoverinfo='skip')
    fig.add_scatter(**band, y=errors.quantile(0.9), showlegend=False)
    fig.add_scatter(**band, y=errors.quantile(0.1), name='Middle 80% of random choices', fill='tonexty', fillcolor='rgba(244, 114, 48, 0.2)')
    fig.add_scatter(x=[*errors.groups], y=errors.mean(), mode='lines+markers', name='Average', line_color=ORANGE, marker_size=9,
                    hovertemplate='%{x} groups: %{y:.2f} points<extra></extra>')
    return fig.update_layout(xaxis_title='Test groups used for training', yaxis_title='Average error (points)', yaxis_rangemode='tozero')


INPUTS = {'horizon': 'Days ahead', 'soh': 'Health now', 'recent_rate': 'Recent rate of loss', 'average_rate': 'Average rate of loss', 'age': 'Age of the cell'}


def plot_importance(importance):
    """How much the error grows when one input is shuffled."""
    importance = importance.sort_values('added_error')
    fig = go.Figure(go.Bar(x=importance['added_error'], y=importance['input'].map(wrap_label), orientation='h', marker_color=ORANGE,
                           texttemplate='%{x:.1f}', textposition='outside', cliponaxis=False, hovertemplate='%{y}: +%{x:.2f} points<extra></extra>'))
    return fig.update_layout(xaxis_title='Added error (points)', yaxis_automargin=True)


def plot_predictions(pairs, predicted_loss):
    fig = go.Figure()
    kinds = pairs['test_group'].str[:2]
    for kind, (label, color, _, symbol) in CELL_TYPES.items():
        rows = kinds == kind
        soh = pairs.loc[rows, 'soh']
        fig.add_scatter(x=(soh - pairs.loc[rows, 'loss']) * 100, y=(soh - predicted_loss[rows]) * 100, mode='markers', name=label,
                        marker=dict(color=color, symbol=symbol, opacity=0.6, size=7))
    fig.add_scatter(x=[55, 100], y=[55, 100], mode='lines', name='Perfect forecast', line=dict(color=GRAY, dash='dash'))
    return fig.update_layout(xaxis_title='Measured health (%)', yaxis_title='Forecast health (%)', height=550, legend=dict(orientation='h', y=1.1))


def plot_aging(checkups):
    fig = go.Figure()
    legend = set()
    for name, cell in checkups.groupby('cell'):
        if len(cell) < 3:
            continue
        history = to_history(cell)
        label, color, dash, _ = CELL_TYPES[name[:2]]
        fig.add_scatter(x=history['age'], y=history['soh'] * 100, mode='lines', name=label, legendgroup=label, showlegend=label not in legend,
                        line=dict(color=color, dash=dash, width=1.5), hovertemplate=f'{name}: %{{y:.1f}}% after %{{x}} days<extra></extra>')
        legend.add(label)
    return fig.update_layout(xaxis_title='Days since first check-up', yaxis_title='Battery health (%)', height=500, legend=dict(orientation='h', y=1.1))
