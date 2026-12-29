import pandas as pd
import plotly.graph_objs as go
import streamlit as st

from pipeline import REQUIRED_COLUMNS, future_forecast, load_model, to_graph_data

MODEL_PATH = './models/GNN_model.pth'
HORIZONS = {30: 'blue', 60: 'red', 120: 'green'}  # days: line color


def plot_forecast(forecast):
    fig = go.Figure()
    for days, color in HORIZONS.items():
        fig.add_trace(go.Scatter(x=list(range(days)), y=forecast[:days], mode='lines', name=f'{days}-Day Forecast', line=dict(color=color)))
    fig.update_layout(
        title="Forecasted SOH Values for Future Days",
        xaxis_title="Days",
        yaxis_title="Forecasted SOH Value",
        height=500,
        width=900,
        showlegend=True
    )
    return fig


def main():
    st.title('SOH Prediction Dashboard')
    st.write('This dashboard allows you to predict the State of Health (SOH) of a battery using machine learning algorithms based on historical data.')
    file = st.file_uploader('Upload Data', type=['csv'])
    st.write('Data Template download link: [Data Template](https://drive.google.com/file/d/1acrx0URN91hMCJeQDR1_3e4Lxf0Kcyy2/view?usp=sharing)')
    if file is None:
        return

    df = pd.read_csv(file)
    st.write("Data Summary:", df.describe())

    missing_columns = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_columns:
        st.error(f"Missing columns: {', '.join(missing_columns)}")
        return

    graph_data = to_graph_data(df)
    model = load_model(MODEL_PATH, in_channels=graph_data.x.shape[1])
    st.plotly_chart(plot_forecast(future_forecast(model, graph_data, max(HORIZONS))))


if __name__ == '__main__':
    main()
