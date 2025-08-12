import pandas as pd
import numpy as np
from sklearn.ensemble import IsolationForest
import joblib
import os

def generate_synthetic_data():
    """
    Generates a synthetic dataset of daily infection counts.
    It simulates a "normal" period with low counts and a few "outbreak" spikes.
    """
    # 60 days of data
    days = 60
    # Normally, 0 or 1 infection per day
    normal_counts = np.random.randint(0, 2, size=days)
    
    # Create a pandas Series for easy manipulation
    data = pd.Series(normal_counts, index=pd.to_datetime(pd.date_range(start='2023-01-01', periods=days)))
    
    # Introduce three random outbreak spikes (3-5 infections on those days)
    outbreak_days = np.random.choice(data.index, 3, replace=False)
    for day in outbreak_days:
        data[day] = np.random.randint(3, 6)
        
    print("Generated Synthetic Data:")
    print(data.tail())
    print("\nOutbreak days were:")
    print(pd.to_datetime(outbreak_days).date)
    
    # Return as a DataFrame, which is what scikit-learn expects
    return pd.DataFrame(data, columns=['infection_count'])

def train_and_save_model(data: pd.DataFrame, model_path: str):
    """
    Trains an IsolationForest model and saves it to a file.
    """
    # The 'contamination' parameter is the expected proportion of anomalies in the data.
    # We set it to 0.1 (10%) which is higher than our actual 3/60 days,
    # making the model more sensitive to anomalies.
    model = IsolationForest(contamination=0.1, random_state=42)
    model.fit(data)
    
    print(f"\nModel trained successfully.")
    
    # Save the trained model to the specified path
    joblib.dump(model, model_path)
    print(f"Model saved to {model_path}")

if __name__ == "__main__":
    # Ensure the 'ai' directory exists
    if not os.path.exists('ai'):
        os.makedirs('ai')
        
    model_file_path = "ai/outbreak_model.joblib"
    
    synthetic_data = generate_synthetic_data()
    train_and_save_model(synthetic_data, model_file_path)
    
    # You can run this script directly from your terminal:
    # python ai/train_outbreak_model.py 