import numpy as np
import torch
import torch.nn.functional as F
from torch_geometric.data import Data
from torch_geometric.nn import GCNConv

REQUIRED_COLUMNS = ['soh', 'temp_min', 'temp_max']


class TemporalGNN(torch.nn.Module):
    def __init__(self, in_channels, hidden_channels=64, out_channels=1):
        super().__init__()
        self.conv1 = GCNConv(in_channels, hidden_channels)
        self.conv2 = GCNConv(hidden_channels, out_channels)

    def forward(self, x, edge_index):
        x = F.relu(self.conv1(x, edge_index))
        return self.conv2(x, edge_index)


def normalize(arr):
    """Scale an array to [-1, 1]. A constant array becomes zeros."""
    arr_min, arr_max = np.min(arr), np.max(arr)
    if arr_max == arr_min:
        return np.zeros_like(arr)
    return 2 * (arr - arr_min) / (arr_max - arr_min) - 1


def to_graph_data(df):
    """Turn each row into a graph node, linked to the row after it."""
    features = df.drop(columns=REQUIRED_COLUMNS)
    x = np.array([normalize(features[col].values) for col in features.columns]).T
    return Data(
        x=torch.tensor(x, dtype=torch.float),
        edge_index=torch.tensor([[i, i + 1] for i in range(len(df) - 1)]).t().contiguous(),
        y=torch.tensor(df['soh'].to_numpy(), dtype=torch.float).view(-1, 1),
    )


def load_model(model_path, in_channels):
    model = TemporalGNN(in_channels)
    model.load_state_dict(torch.load(model_path, map_location='cpu', weights_only=True))
    model.eval()
    return model


def future_forecast(model, graph_data, days):
    """Predict SOH day by day, starting from the last row."""
    current_x = graph_data.x[-1:]
    edge_index = torch.tensor([[0], [0]])  # single node linked to itself
    predictions = []
    with torch.no_grad():
        for _ in range(days):
            prediction = model(current_x, edge_index).item()
            predictions.append(prediction)
            # shortcut: the prediction replaces every input feature, so the forecast is not realistic; upgrade when the model is rebuilt
            current_x = torch.full_like(current_x, prediction)
    return predictions
