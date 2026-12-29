import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import joblib
import streamlit as st

import torch
import torch.nn.functional as F
import pandas as pd
import numpy as np
import plotly.graph_objs as go
from plotly.subplots import make_subplots
from torch_geometric.data import Data
from torch_geometric.nn import GCNConv

fig = go.Figure()

# Define a model class for prediction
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

# Analysis Class for Initial Data Checks
class Analysis:
    def __init__(self, df):
        self.df = df
    
    def check_columns(self, required_columns):
        missing_columns = [col for col in required_columns if col not in self.df.columns]
        if missing_columns:
            print(f"Missing columns: {missing_columns}")
            return False
        return True
    
    def display_columns(self):
        print("Columns in dataset:", self.df.columns)

# Data Conversion and Normalization
class DataConverter:
    def __init__(self, df):
        self.df = df

    def normalize(self, arr):
        arr_min = np.min(arr)
        arr_max = np.max(arr)
        if arr_max == arr_min:
            return np.zeros_like(arr)
        return 2 * (arr - arr_min) / (arr_max - arr_min) - 1
    
    def to_graph_data(self):
        # Perform normalization and transformation
        self.df = self.df.drop(columns=['temp_min', 'temp_max'])
        normalized_features = np.array([self.normalize(self.df[col].values) for col in self.df.drop(columns=['soh']).columns]).T
        # Convert normalized features and labels to tensors
        x = torch.tensor(normalized_features, dtype=torch.float)
        y = torch.tensor(self.df['soh'].to_numpy(), dtype=torch.float).view(-1, 1)
        # Create sequential edges
        edge_index = torch.tensor([[i, i + 1] for i in range(len(self.df) - 1)]).t().contiguous()
        return Data(x=x, edge_index=edge_index, y=y)

# Model Prediction and Metric Calculation
class ModelPrediction:
    def __init__(self, model_path, in_channels=5, hidden_channels=64, out_channels=1):
        # Initialize the model architecture with dynamic in_channels
        self.model = TemporalGNN(in_channels=in_channels, hidden_channels=hidden_channels, out_channels=out_channels)
        
        # Load model weights securely
        self.model.load_state_dict(torch.load(model_path, map_location='cpu', weights_only=True))
        self.model.eval()
        
    def predict(self, graph_data):
        with torch.no_grad():
            return self.model(graph_data.x, graph_data.edge_index)
    
    def plot_forecast(self, forecast_30, forecast_60, forecast_120):
        # Plot forecasts for different time horizons
        fig.add_trace(go.Scatter(x=np.arange(len(forecast_30)), y=forecast_30, mode='lines', name='30-Day Forecast', line=dict(color='blue')))
        fig.add_trace(go.Scatter(x=np.arange(len(forecast_60)), y=forecast_60, mode='lines', name='60-Day Forecast', line=dict(color='red')))
        fig.add_trace(go.Scatter(x=np.arange(len(forecast_120)), y=forecast_120, mode='lines', name='120-Day Forecast', line=dict(color='green')))

        # Update layout
        fig.update_layout(
            title="Forecasted SOH Values for Future Days",
            xaxis_title="Days",
            yaxis_title="Forecasted SOH Value",
            height=500,
            width=900,
            showlegend=True
        )
        # fig.save('./forecast.png', dpi=300)

        # fig.show()

def future_forecast(model, graph_data, days):
    model.eval()
    predictions = []

    # Start with the last known node feature with the correct shape (1, num_features)
    current_x = graph_data.x[-1].unsqueeze(0)  # Shape: (1, num_features)
    
    # Define a single self-loop edge (node connected to itself) for each future prediction
    edge_index = torch.tensor([[0], [0]], dtype=torch.long)

    # with torch.no_grad():
    for _ in range(days):
        # Predict next step
        prediction = model(current_x, edge_index)
        predictions.append(prediction.item())

        # Update `current_x` for the next iteration using the latest prediction
        # Create a new feature tensor for the next step; for simplicity, we can
        # repeat the last prediction as all input features (adjust this as needed)
        current_x = torch.cat([torch.tensor([[prediction.item()]] * current_x.shape[1])], dim=0).reshape(1, -1)

    return predictions

def app():

    st.title('SOH Prediction Dashboard')
    st.write('This dashboard allows you to predict the State of Health (SOH) of a battery using machine learning algorithms based on historical data.')
    file = st.file_uploader('Upload Data', type=['csv'])
    st.write('Data Template download link: [Data Template](https://drive.google.com/file/d/1acrx0URN91hMCJeQDR1_3e4Lxf0Kcyy2/view?usp=sharing)')
    if file is not None:
        df = pd.read_csv(file)
        data_summary = df.describe()
        
        # if data.columns.size != 4:
        #     st.write("Invalid Data: Wrong Data. Please use the provided data template. Your data columns are:", list(data.columns))
        #     return

        # # check if data is usable
        # if list(data.columns) != ["Voltage", "Current", "Temperature", "SoC"]:
        #     st.write("Invalid Data: Wrong Data. Please use the provided data template. Your data columns are:", list(data.columns))
        #     return
        
        st.write("Data Summary:", data_summary)

        analysis = Analysis(df)
        required_columns = ['soh', 'temp_min', 'temp_max']  # Adjust as needed
        if not analysis.check_columns(required_columns):
            print("Dataset does not meet the requirements.")
            return
        analysis.display_columns()
        
        # 2. Convert to graph data
        converter = DataConverter(df)
        graph_data = converter.to_graph_data()

        # 3. Load model and make predictions
        model_path = "./models/GNN_model.pth"  # Path to the saved model
        in_channels = graph_data.x.shape[1]
        model_predictor = ModelPrediction(model_path, in_channels=in_channels)
    
        # 4. Forecast SOH for future days
        forecast_30 = future_forecast(model_predictor.model, graph_data, days=30)
        forecast_60 = future_forecast(model_predictor.model, graph_data, days=60)
        forecast_120 = future_forecast(model_predictor.model, graph_data, days=120)

        print("Forecast for 30 days:", forecast_30)
        print("Forecast for 60 days:", forecast_60)
        print("Forecast for 120 days:", forecast_120)
        
        # 5. Plot forecasts
        model_predictor.plot_forecast(forecast_30, forecast_60, forecast_120)
        
        st.plotly_chart(fig)

def main():
    # lstm = joblib.load('lstm_model.pkl')
    # rnn = joblib.load('rnn_model.pkl')
    # gnn = joblib.load('gnn_model.pkl')
    app()

if __name__ == '__main__':
    main()


