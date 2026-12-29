import pandas as pd
import torch
import torch.nn.functional as F
from torch_geometric.data import Data
from torch_geometric.nn import GCNConv
from torch_geometric.utils import to_networkx
import numpy as np
import matplotlib.pyplot as plt
import networkx as nx
import plotly.graph_objs as go
from plotly.subplots import make_subplots

# Custom normalize function
def normalize(arr):
    """
    Normalizes a numpy array to the range [-1, 1].
    If all values in the array are the same, returns an array of zeros.
    """
    arr_min = np.min(arr)
    arr_max = np.max(arr)
    
    # If all values in the array are the same, return zeros
    if arr_max == arr_min:
        return np.zeros_like(arr)
    
    normalized = 2 * (arr - arr_min) / (arr_max - arr_min) - 1
    return normalized

# Load the dataset
file_path = './data/samples/synth-2.csv'  # Replace with the actual file path
data = pd.read_csv(file_path)

# Remove the specified columns 'temp_min' and 'temp_max' from the data
data = data.drop(columns=['temp_min', 'temp_max'])

# Apply normalization to each column in the features
normalized_features = np.array([normalize(data[col].values) for col in data.drop(columns=['soh']).columns]).T

# Convert normalized features and labels to tensors
x = torch.tensor(normalized_features, dtype=torch.float)
y = torch.tensor(data['soh'].to_numpy(), dtype=torch.float).view(-1, 1)

# Create sequential edges
edge_index = torch.tensor([[i, i + 1] for i in range(len(data) - 1)]).t().contiguous()

# Create the PyTorch Geometric Data object
graph_data = Data(x=x, edge_index=edge_index, y=y)

# # Convert PyTorch Geometric Data object to NetworkX graph
# G = to_networkx(graph_data, node_attrs=['x'], edge_attrs=None)

# # Set up the plot dimensions and layout
# plt.figure(figsize=(10, 6))

# # Draw the graph
# nx.draw(G, with_labels=True, node_size=50, font_size=6, node_color="skyblue", edge_color="gray")
# plt.title("Graph Visualization of Time-Series Data")
# plt.show()


# Define the TemporalGNN model
class TemporalGNN(torch.nn.Module):
    def __init__(self, in_channels, hidden_channels, out_channels):
        super(TemporalGNN, self).__init__()
        self.conv1 = GCNConv(in_channels, hidden_channels)
        self.conv2 = GCNConv(hidden_channels, out_channels)

    def forward(self, x, edge_index):
        x = self.conv1(x, edge_index)
        x = F.relu(x)
        x = self.conv2(x, edge_index)
        return x

# Initialize the model, define loss and optimizer
model = TemporalGNN(in_channels=x.shape[1], hidden_channels=64, out_channels=1)
optimizer = torch.optim.Adam(model.parameters(), lr=0.01)
criterion = torch.nn.MSELoss()

# Training loop
epochs = 300
for epoch in range(epochs):
    model.train()
    optimizer.zero_grad()
    
    # Forward pass
    predictions = model(graph_data.x, graph_data.edge_index)
    
    # Calculate main loss (MSE)
    loss = criterion(predictions, graph_data.y)
    
    # Backpropagation
    loss.backward()
    optimizer.step()
    
    # Calculate additional metrics
    with torch.no_grad():
        # Cosine Similarity (CS)
        cosine_similarity = F.cosine_similarity(predictions.squeeze(), graph_data.y.squeeze(), dim=0).item()

        # Kullback-Leibler Divergence (KLD)
        # Normalize predictions and actuals to form probability distributions
        predicted_probs = torch.abs(predictions) / torch.sum(torch.abs(predictions))
        actual_probs = torch.abs(graph_data.y) / torch.sum(torch.abs(graph_data.y))
        
        # Calculate KLD
        kld = F.kl_div(predicted_probs.log(), actual_probs, reduction='batchmean').item()

    # Print metrics
    print(f"Epoch {epoch}, Loss: {loss.item():.6f}, CS: {cosine_similarity:.4f}, KLD: {kld:.4f}")

# Test the model's predictions for evaluation or visualization
model.eval()
torch.save(model.state_dict(), "./models/model.pth")
with torch.no_grad():
    predictions = model(graph_data.x, graph_data.edge_index)

# Convert predictions and actual values to numpy arrays for plotting
predicted_soh = predictions.numpy().flatten()
actual_soh = graph_data.y.numpy().flatten()

# Function to calculate metrics
def calculate_metrics(predicted, actual):
    mse = (predicted - actual) ** 2
    psme = ((predicted - actual) / actual) ** 2 * 100
    mae = np.abs(predicted - actual)
    mape = np.abs((predicted - actual) / actual) * 100
    smape = 2 * np.abs(predicted - actual) / (np.abs(predicted) + np.abs(actual)) * 100
    
    return mse, psme, mae, mape, smape

# Calculate metrics over each time step
mse, psme, mae, mape, smape = calculate_metrics(predicted_soh, actual_soh)

# Calculate average metrics for bar plot
average_metrics = [np.mean(mse), np.mean(psme), np.mean(mae), np.mean(mape), np.mean(smape)]
metric_names = ['MSE', 'PSME', 'MAE', 'MAPE', 'SMAPE']

# Create subplots
fig = make_subplots(
    rows=2, cols=1,
    subplot_titles=("Error Metrics Over Time", "Average Error Metrics"),
    vertical_spacing=0.3,
    row_heights=[0.7, 0.3]
)

# Line plot of metrics over time
fig.add_trace(go.Scatter(x=np.arange(len(mse)), y=mse, mode='lines', name='MSE', line=dict(color='blue')), row=1, col=1)
fig.add_trace(go.Scatter(x=np.arange(len(psme)), y=psme, mode='lines', name='PSME', line=dict(color='orange')), row=1, col=1)
fig.add_trace(go.Scatter(x=np.arange(len(mae)), y=mae, mode='lines', name='MAE', line=dict(color='green')), row=1, col=1)
fig.add_trace(go.Scatter(x=np.arange(len(mape)), y=mape, mode='lines', name='MAPE', line=dict(color='red')), row=1, col=1)
fig.add_trace(go.Scatter(x=np.arange(len(smape)), y=smape, mode='lines', name='SMAPE', line=dict(color='purple')), row=1, col=1)

# Bar plot of average metrics
fig.add_trace(go.Bar(x=metric_names, y=average_metrics, marker=dict(color=['blue', 'orange', 'green', 'red', 'purple'])), row=2, col=1)

# Update layout
fig.update_layout(
    height=600, width=1000,
    title_text="Error Metrics Visualization",
    xaxis_title="Time Step",
    yaxis_title="Error Value",
    xaxis2_title="Metric",
    yaxis2_title="Average Error"
)

# Show plot
fig.show()

# Smoothing function
def smooth(data, window_size):
    return np.convolve(data, np.ones(window_size) / window_size, mode='valid')

# Apply smoothing
window_size = 50  # Adjust window size as needed
smoothed_actual_soh = smooth(actual_soh, window_size)
smoothed_predicted_soh = smooth(predicted_soh, window_size)

# Plotting the smoothed actual vs smoothed predicted values
plt.figure(figsize=(12, 6))
plt.plot(smoothed_actual_soh, label='Smoothed Actual SOH', color='blue', alpha=0.7)
plt.plot(smoothed_predicted_soh, label='Smoothed Predicted SOH', color='red', linestyle='--', alpha=0.7)
plt.xlabel('Time Step')
plt.ylabel('SOH Value')
plt.title('Smoothed Model Predictions vs Actual SOH Values')
plt.legend()
plt.show()
