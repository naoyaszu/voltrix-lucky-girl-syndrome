import joblib
import pandas as pd
import numpy as np

from pathlib import Path

# Lokasi root repository
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Lokasi model ML
MODEL_DIR = PROJECT_ROOT / "models"
MODEL_FILE = MODEL_DIR / "voltrix_model.pkl"

def load_model():
    if not MODEL_FILE.exists():
        print("Model belum ditemukan.")
        print("Silakan jalankan train_model.py terlebih dahulu.")
        return None

    model = joblib.load(MODEL_FILE)

    print("Model VOLTRIX berhasil dimuat.")

    return model

FEATURES = [
    "temp",
    "hum",
    "obstacle",
    "light_room",
    "light_load",
    "motion",
    "idle_sec"
]

def predict(sensor_data, model):
    # Memastikan semua fitur tersedia
    missing_features = [
        feature for feature in FEATURES
        if feature not in sensor_data
    ]

    if missing_features:
        raise ValueError(
            f"Fitur sensor belum lengkap: {missing_features}"
        )

    # Memastikan tidak ada nilai kosong
    if any(sensor_data[feature] is None for feature in FEATURES):
        raise ValueError("Data sensor mengandung nilai kosong.")

    # Memastikan semua nilai sensor berupa angka
    for feature in FEATURES:
        value = sensor_data[feature]

        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(
                f"Nilai {feature} harus berupa angka."
            )

        if not np.isfinite(value):
            raise ValueError(
                f"Nilai {feature} tidak boleh NaN atau infinity."
            )

    # Memastikan sensor digital hanya bernilai 0 atau 1
    if sensor_data["obstacle"] not in (0, 1):
        raise ValueError("Nilai obstacle harus 0 atau 1.")

    if sensor_data["motion"] not in (0, 1):
        raise ValueError("Nilai motion harus 0 atau 1.")

    # Memastikan idle_sec tidak negatif
    if sensor_data["idle_sec"] < 0:
        raise ValueError("Nilai idle_sec tidak boleh negatif.")

    # Mengubah data sensor menjadi DataFrame
    input_data = pd.DataFrame(
        [{feature: sensor_data[feature] for feature in FEATURES}]
    )

    # Melakukan prediksi
    prediction = model.predict(input_data)[0]

    # Menghitung confidence jika model mendukung predict_proba
    if hasattr(model, "predict_proba"):
        probabilities = model.predict_proba(input_data)[0]
        confidence = max(probabilities)
    else:
        confidence = None

    return prediction, confidence

def main():
    model = load_model()

    if model is None:
        return

    # Contoh data sensor untuk pengujian struktur input
    sensor_data = {
        "temp": 27.6,
        "hum": 61,
        "obstacle": 1,
        "light_room": 500,
        "light_load": 300,
        "motion": 1,
        "idle_sec": 0
    }

    prediction, confidence = predict(sensor_data, model)

    print("\nHasil Prediksi VOLTRIX")
    print("Kategori:", prediction)

    if confidence is not None:
        print("Confidence:", round(confidence * 100, 2), "%")


if __name__ == "__main__":
    main()