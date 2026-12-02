import joblib
import pandas as pd
import numpy as np
import serial
import json
import time
import paho.mqtt.client as mqtt

from pathlib import Path

# Lokasi root repository
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Lokasi model ML
MODEL_DIR = PROJECT_ROOT / "models"
MODEL_FILE = MODEL_DIR / "voltrix_model.pkl"

# Konfigurasi koneksi ESP32
SERIAL_PORT = "COM8"
BAUD_RATE = 115200

# Konfigurasi MQTT
MQTT_BROKER = "localhost"
MQTT_PORT = 1883
MQTT_USERNAME = "voltrix_user"
MQTT_PASSWORD = "GANTI_DENGAN_PASSWORD_MQTT"
MQTT_TOPIC = "voltrix/prediction"

def connect_mqtt():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

    client.username_pw_set(
        MQTT_USERNAME,
        MQTT_PASSWORD
    )

    try:
        client.connect(
            MQTT_BROKER,
            MQTT_PORT,
            keepalive=60
        )

        client.loop_start()

        print("Berhasil terhubung ke MQTT Broker!")

        return client

    except Exception as error:
        print("Gagal terhubung ke MQTT:", error)
        return None

def load_model():
    if not MODEL_FILE.exists():
        print("Model belum ditemukan.")
        print("Silakan jalankan train_model.py terlebih dahulu.")
        return None

    model = joblib.load(MODEL_FILE)

    print("Model VOLTRIX berhasil dimuat.")

    return model

def read_sensor_data(ser):
    try:
        raw_data = ser.readline().decode("utf-8").strip()

        if not raw_data:
            return None

        sensor_data = json.loads(raw_data)

        return sensor_data

    except json.JSONDecodeError:
        print("Format JSON dari ESP32 tidak valid.")
        return None

    except UnicodeDecodeError:
        print("Data Serial tidak dapat dibaca.")
        return None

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

    mqtt_client = connect_mqtt()

    if mqtt_client is None:
        return

    try:
        print(f"\nMenghubungkan ke ESP32 melalui {SERIAL_PORT}...")

        with serial.Serial(
            SERIAL_PORT,
            BAUD_RATE,
            timeout=2
        ) as ser:

            print("ESP32 berhasil terhubung!")
            print("Menunggu data sensor...\n")

            time.sleep(2)
            ser.reset_input_buffer()

            while True:
                sensor_data = read_sensor_data(ser)

                if sensor_data is None:
                    continue

                try:
                    prediction, confidence = predict(
                        sensor_data, model
                    )

                    payload = {
                        "label": str(prediction),
                        "confidence": (
                            float(confidence)
                            if confidence is not None
                            else None
                        ),
                        **{
                            feature: sensor_data[feature]
                            for feature in FEATURES
                        }
                    }

                    mqtt_client.publish(
                        MQTT_TOPIC,
                        json.dumps(payload),
                        qos=1
                    )

                    print("Data prediksi berhasil dikirim ke MQTT!")
                    print("Topic:", MQTT_TOPIC)

                    print("Hasil Prediksi VOLTRIX")
                    print("Kategori:", prediction)

                    if confidence is not None:
                        print(
                            "Confidence:",
                            round(confidence * 100, 2),
                            "%"
                        )

                    print("-" * 35)

                except ValueError as error:
                    print("Data sensor tidak valid:", error)

    except serial.SerialException as error:
        print("Gagal menghubungkan ke ESP32:", error)

    except KeyboardInterrupt:
        print("\nPembacaan sensor dihentikan.")


if __name__ == "__main__":
    main()
