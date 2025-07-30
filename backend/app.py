from flask import Flask, request, jsonify
import joblib
import numpy as np
from flask_cors import CORS

app = Flask(__name__)
CORS(app)  # Enable CORS if connecting from frontend

# Load model and scaler
model = joblib.load("../model/model.pkl")
scaler = joblib.load("../model/scaler.pkl")

@app.route("/")
def home():
    return "✅ Predictive Maintenance API is running!"

@app.route("/predict", methods=["POST"])
def predict():
    data = request.get_json()

    # Ensure 'input' key exists and has 8 values
    input_data = data.get("input", [])
    if not isinstance(input_data, list) or len(input_data) != 8:
        return jsonify({"error": "❌ Input must be a list of 8 sensor values"}), 400

    try:
        input_array = np.array([input_data])
        scaled_input = scaler.transform(input_array)
        prediction = model.predict(scaled_input)[0]
        return jsonify({"prediction": round(float(prediction), 4)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(debug=True)
