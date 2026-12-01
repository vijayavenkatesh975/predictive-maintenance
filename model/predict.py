import joblib
import numpy as np
import pandas as pd

# Load model and scaler
model = joblib.load("model.pkl")
scaler = joblib.load("scaler.pkl")

# Feature names used during training
feature_names = ['0', '0.1', '0.2', '2.419', '1.225', '0.667', '0.3', '0.4']

# Example user input (must match feature count and order)
input_data = [0.0, 0.0, 0.0, 2.638, 1.401, 0.632, 0.0, 0.0]

# Convert input to DataFrame with correct column names
input_df = pd.DataFrame([input_data], columns=feature_names)

# Preprocess
scaled_input = scaler.transform(input_df)

# Predict
prediction = model.predict(scaled_input)
print(f"🔮 Predicted Output: {prediction[0]:.4f}")
