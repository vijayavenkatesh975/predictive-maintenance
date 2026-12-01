import pandas as pd
import numpy as np
import os
import joblib
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_squared_error, r2_score

# Dataset path
dataset_path = os.path.join("..", "dataset", "qsar_aquatic_toxicity.csv")

# Load dataset with proper delimiter
try:
    data = pd.read_csv(dataset_path, delimiter=';')
    print(f"✅ Dataset loaded successfully from: {dataset_path}")
except Exception as e:
    print(f"❌ Error loading dataset: {e}")
    exit()

print("📋 Dataset Columns:", data.columns)
print("📊 First Row:\n", data.head(1))

# Separate features and target
X = data.iloc[:, :-1]
y = data.iloc[:, -1]

print("🧮 Features shape:", X.shape)
print("🎯 Target values distribution:\n", y.value_counts())

# Split into training/testing
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

# Scaling
scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled = scaler.transform(X_test)

# Model
model = RandomForestRegressor()
model.fit(X_train_scaled, y_train)

# Save model and scaler
joblib.dump(model, "model.pkl")
joblib.dump(scaler, "scaler.pkl")
print("✅ Model and scaler saved as 'model.pkl' and 'scaler.pkl'")

# Evaluation
y_pred = model.predict(X_test_scaled)
mse = mean_squared_error(y_test, y_pred)
r2 = r2_score(y_test, y_pred)

print(f"📉 MSE: {mse:.4f}")
print(f"📈 R² Score: {r2:.4f}")
