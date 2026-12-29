import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.graph_objs as go
import torch
import torch.nn.functional as F
from plotly.subplots import make_subplots

from pipeline import TemporalGNN, to_graph_data

DATA_PATH = './data/samples/synth-2.csv'
MODEL_PATH = './models/model.pth'
METRIC_COLORS = {'MSE': 'blue', 'PSME': 'orange', 'MAE': 'green', 'MAPE': 'red', 'SMAPE': 'purple'}


def train(graph_data, epochs=300):
    model = TemporalGNN(in_channels=graph_data.x.shape[1])
    optimizer = torch.optim.Adam(model.parameters(), lr=0.01)
    y = graph_data.y

    for epoch in range(epochs):
        optimizer.zero_grad()
        predictions = model(graph_data.x, graph_data.edge_index)
        loss = F.mse_loss(predictions, y)
        loss.backward()
        optimizer.step()

        with torch.no_grad():
            cosine_similarity = F.cosine_similarity(predictions.squeeze(), y.squeeze(), dim=0).item()
            # KL divergence needs both series as probability distributions
            predicted_probs = predictions.abs() / predictions.abs().sum()
            actual_probs = y.abs() / y.abs().sum()
            kld = F.kl_div(predicted_probs.log(), actual_probs, reduction='batchmean').item()
        print(f"Epoch {epoch}, Loss: {loss.item():.6f}, CS: {cosine_similarity:.4f}, KLD: {kld:.4f}")

    model.eval()
    return model


def calculate_metrics(predicted, actual):
    """Return each error metric per time step."""
    error = predicted - actual
    return {
        'MSE': error ** 2,
        'PSME': (error / actual) ** 2 * 100,
        'MAE': np.abs(error),
        'MAPE': np.abs(error / actual) * 100,
        'SMAPE': 2 * np.abs(error) / (np.abs(predicted) + np.abs(actual)) * 100,
    }


def plot_metrics(metrics):
    fig = make_subplots(
        rows=2, cols=1,
        subplot_titles=("Error Metrics Over Time", "Average Error Metrics"),
        vertical_spacing=0.3,
        row_heights=[0.7, 0.3]
    )
    for name, values in metrics.items():
        fig.add_trace(go.Scatter(x=np.arange(len(values)), y=values, mode='lines', name=name, line=dict(color=METRIC_COLORS[name])), row=1, col=1)
    fig.add_trace(go.Bar(x=list(metrics), y=[np.mean(v) for v in metrics.values()], marker=dict(color=list(METRIC_COLORS.values()))), row=2, col=1)
    fig.update_layout(
        height=600, width=1000,
        title_text="Error Metrics Visualization",
        xaxis_title="Time Step",
        yaxis_title="Error Value",
        xaxis2_title="Metric",
        yaxis2_title="Average Error"
    )
    fig.show()


def smooth(data, window_size=50):
    return np.convolve(data, np.ones(window_size) / window_size, mode='valid')


def plot_predictions(predicted, actual):
    plt.figure(figsize=(12, 6))
    plt.plot(smooth(actual), label='Smoothed Actual SOH', color='blue', alpha=0.7)
    plt.plot(smooth(predicted), label='Smoothed Predicted SOH', color='red', linestyle='--', alpha=0.7)
    plt.xlabel('Time Step')
    plt.ylabel('SOH Value')
    plt.title('Smoothed Model Predictions vs Actual SOH Values')
    plt.legend()
    plt.show()


def main():
    graph_data = to_graph_data(pd.read_csv(DATA_PATH))
    model = train(graph_data)
    torch.save(model.state_dict(), MODEL_PATH)

    with torch.no_grad():
        predicted = model(graph_data.x, graph_data.edge_index).numpy().flatten()
    actual = graph_data.y.numpy().flatten()

    plot_metrics(calculate_metrics(predicted, actual))
    plot_predictions(predicted, actual)


if __name__ == '__main__':
    main()
