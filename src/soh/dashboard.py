import pandas as pd
import streamlit as st

from charts import plot_aging, plot_errors, plot_forecast, plot_predictions
from evaluate import MODEL, error_table
from lab import (HORIZONS, LOW_SOH, cell_sizes, example_csv, load_checkups, load_model, load_results, split_cell,
                 typical_errors)
from pipeline import MAX_HORIZON, forecast, to_history


def show_forecast(history, model, later=None):
    soh, margins = forecast(model, history, HORIZONS), typical_errors()
    now = history['soh'].iloc[-1]
    columns = st.columns(len(HORIZONS) + 1)
    columns[0].metric('Health now', f'{now * 100:.1f} %')
    for column, days, value, margin in zip(columns[1:], HORIZONS, soh, margins):
        column.metric(f'In {days} days', f'{value * 100:.1f} %', f'{(value - now) * 100:.1f} points')
        column.caption(f'± {margin * 100:.1f} points')
    st.plotly_chart(plot_forecast(history, soh, margins, later), use_container_width=True)
    if soh[-1] < LOW_SOH:
        st.warning('Worn batteries can lose health suddenly. The model often misses this, so real health may be much lower.')
    st.caption('The first check-up counts as 100 % health. In tests on unseen lab cells, about 80 % of errors were within the ± range. '
               'The lab cells aged faster than normal, so the model is not validated for batteries in cars.')


def lab_cell_forecast():
    sizes = cell_sizes()
    left, right = st.columns(2)
    name = left.selectbox('Lab cell', sizes.index)
    most = int(sizes[name]) - 1
    known = right.slider('Check-ups shown to the model', 2, most, min(6, most), key=f'known_{name}')
    history, later, group = split_cell(name, known)
    show_forecast(history, load_model(group), later)


def upload_forecast():
    st.download_button('Download example file', example_csv(), 'example_checkups.csv', 'text/csv')
    file = st.file_uploader('Battery check-ups (CSV with columns date and capacity_ah)', type=['csv'])
    if file is None:
        return
    try:
        history = to_history(pd.read_csv(file))
    except ValueError as error:
        st.error(str(error))
        return
    show_forecast(history, load_model())


def show_accuracy():
    pairs, predictions = load_results()
    table = error_table(pairs, predictions)
    errors = (predictions[MODEL] - pairs['loss']).abs() * 100
    columns = st.columns(3)
    columns[0].metric('Average error', f"{table.loc[MODEL, 'all']:.1f} points")
    columns[1].metric('Forecasts within 3 points', f'{(errors <= 3).mean() * 100:.0f} %')
    columns[2].metric('Average error of the best simple method', f"{table.drop(MODEL)['all'].min():.1f} points")
    st.subheader('Average error by days ahead')
    st.plotly_chart(plot_errors(table), use_container_width=True)
    st.subheader('Forecast and measured health')
    st.plotly_chart(plot_predictions(pairs, predictions[MODEL]), use_container_width=True)
    st.caption(f"{len(pairs)} forecasts up to {MAX_HORIZON} days ahead, on {pairs['test_group'].nunique()} test groups left out of training. "
               'The model settings were chosen on these same groups, so the results are slightly optimistic. '
               'Points above the line were forecast too high.')


def show_lab_data():
    checkups = load_checkups()
    st.plotly_chart(plot_aging(checkups), use_container_width=True)
    st.caption(f"{len(cell_sizes())} of {checkups['cell'].nunique()} lab cells from the SiCWell dataset. Cells with fewer than three check-ups are not shown.")


def main():
    st.set_page_config(page_title='Battery Health', layout='wide')
    st.title('Battery Health Dashboard')
    with st.spinner('Testing the model on unseen lab cells...'):
        load_results()
    forecast_tab, accuracy_tab, data_tab = st.tabs(['Forecast', 'Model accuracy', 'Lab data'])
    with forecast_tab:
        if st.radio('Battery', ['Lab cell', 'My own file'], horizontal=True) == 'Lab cell':
            lab_cell_forecast()
        else:
            upload_forecast()
    with accuracy_tab:
        show_accuracy()
    with data_tab:
        show_lab_data()


if __name__ == '__main__':
    main()
