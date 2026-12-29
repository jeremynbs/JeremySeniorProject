"""Charts shared by the dashboard and the website. Blue is measured, orange is forecast."""
import pandas as pd
import plotly.graph_objs as go

from evaluate import MODEL
from lab import HORIZONS
from pipeline import to_history

BLUE, ORANGE, GREEN, GRAY = '#257de0', '#f47230', '#00b894', '#878787'
CELL_TYPES = {
    'AC': ('AC cells, cycled', BLUE, 'solid', 'circle'),
    'DC': ('DC cells, cycled', ORANGE, 'dash', 'square'),
    'Ka': ('Ka cells, stored', GREEN, 'dot', 'triangle-up'),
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
    for method, color in {'No change': '#c4c4c4', 'Average rate continues': GRAY, MODEL: BLUE}.items():
        fig.add_bar(x=[f'{d} days' for d in days], y=table.loc[method, days], name=method, marker_color=color,
                    texttemplate='%{y:.1f}', textposition='outside', cliponaxis=False)
    return fig.update_layout(yaxis_title='Error (points)', legend=dict(orientation='h', y=1.15))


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
                        line=dict(color=color, dash=dash, width=1.5), hovertemplate=f'{name}: %{{y:.1f}} % after %{{x}} days<extra></extra>')
        legend.add(label)
    return fig.update_layout(xaxis_title='Days since first check-up', yaxis_title='Battery health (%)', height=500, legend=dict(orientation='h', y=1.1))
