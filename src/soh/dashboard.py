import numpy as np
import pandas as pd
import plotly.graph_objs as go
import streamlit as st

from pipeline import CHECKUPS_CSV, FEATURES, cross_validate, forecast, new_model, to_history, training_pairs

HORIZONS = [30, 60, 120]
EXAMPLE_CELL = 'AC01'


@st.cache_resource
def load_model():
    """Train on all cells. Also return the 80th percentile error at each horizon, from unseen test groups."""
    pairs = training_pairs(pd.read_csv(CHECKUPS_CSV))
    errors = np.abs(cross_validate(pairs) - pairs['loss'])
    margins = [errors[pairs['horizon'].between(h - 15, h + 15)].quantile(0.8) for h in HORIZONS]
    return new_model().fit(pairs[FEATURES], pairs['loss']), margins


@st.cache_data
def example_csv():
    checkups = pd.read_csv(CHECKUPS_CSV)
    example = checkups[checkups['cell'] == EXAMPLE_CELL].head(6)
    return example[['date', 'capacity_ah']].to_csv(index=False)


def plot_forecast(history, soh, margins):
    last = history.iloc[-1]
    dates = [last['date'] + pd.Timedelta(days=h) for h in HORIZONS]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=history['date'], y=history['soh'] * 100, mode='lines+markers', name='Measured'))
    fig.add_trace(go.Scatter(x=[last['date'], *dates], y=[last['soh'] * 100, *soh * 100], mode='lines+markers', name='Forecast',
                             line=dict(dash='dash'), error_y=dict(array=[0, *np.array(margins) * 100])))
    fig.update_layout(xaxis_title="Date", yaxis_title="State of health (%)")
    return fig


def main():
    st.title('SOH Prediction Dashboard')
    st.write('Forecast battery state of health (SOH) from past capacity check-ups. The first check-up counts as 100 %.')
    st.download_button('Download example file', example_csv(), 'example_checkups.csv', 'text/csv')
    file = st.file_uploader('Upload check-ups (CSV with columns date and capacity_ah)', type=['csv'])
    if file is None:
        return

    try:
        history = to_history(pd.read_csv(file))
    except ValueError as error:
        st.error(str(error))
        return

    model, margins = load_model()
    soh = forecast(model, history, HORIZONS)
    st.plotly_chart(plot_forecast(history, soh, margins))
    st.table(pd.DataFrame({
        'Days ahead': HORIZONS,
        'Forecast SOH (%)': [f'{value * 100:.1f}' for value in soh],
        'Typical error (points)': [f'± {margin * 100:.1f}' for margin in margins],
    }).set_index('Days ahead'))
    st.caption('In tests on unseen lab cells, about 80 % of errors were within the typical error. '
               'The model learned from lab cells aged faster than normal, so it is not validated for batteries in cars.')


if __name__ == '__main__':
    main()
