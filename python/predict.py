import joblib
import pandas as pd
import numpy as np
import json
import paho.mqtt.client as mqtt

from pathlib import Path

# Lokasi root repository
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Lokasi model ML
MODEL_DIR = PROJECT_ROOT / "models"
MODEL_FILE = MODEL_DIR / "voltrix_model.pkl"

# Konfigurasi MQTT
MQTT_BROKER = "192.168.137.204"
MQTT_PORT = 1883
MQTT_USERNAME = "voltrix_user"
MQTT_PASSWORD = "voltrixluckygirlsyndrome"

MQTT_SENSOR_TOPIC = "voltrix/LUCKYGIRLSYNDROME/sensor"
MQTT_PREDICTION_TOPIC = "voltrix/LUCKYGIRLSYNDROME/prediction"

FEATURES = [
    "temp",
    "hum",
    "obstacle",
    "light_room",
    "light_load",
    "motion",
    "idle_sec"
]


def load_model():
    if not MODEL_FILE.exists():
        print("Model belum ditemukan.")
        print("Jalankan train_model.py terlebih dahulu.")
        return None

    model = joblib.load(MODEL_FILE)
    print("Model VOLTRIX berhasil dimuat.")

    return model


def predict(sensor_data, model):
    missing_features = [
        feature for feature in FEATURES
        if feature not in sensor_data
    ]

    if missing_features:
        raise ValueError(
            f"Fitur sensor belum lengkap: {missing_features}"
        )

    if any(sensor_data[feature] is None for feature in FEATURES):
        raise ValueError("Data sensor mengandung nilai kosong.")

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

    if sensor_data["obstacle"] not in (0, 1):
        raise ValueError("Nilai obstacle harus 0 atau 1.")

    if sensor_data["motion"] not in (0, 1):
        raise ValueError("Nilai motion harus 0 atau 1.")

    if sensor_data["idle_sec"] < 0:
        raise ValueError("Nilai idle_sec tidak boleh negatif.")

    input_data = pd.DataFrame(
        [{feature: sensor_data[feature] for feature in FEATURES}]
    )

    prediction = model.predict(input_data)[0]

    if hasattr(model, "predict_proba"):
        probabilities = model.predict_proba(input_data)[0]
        confidence = max(probabilities)
    else:
        confidence = None

    return prediction, confidence


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        print("Berhasil terhubung ke MQTT Broker!")
        client.subscribe(MQTT_SENSOR_TOPIC, qos=1)
        print("Subscribe topic:", MQTT_SENSOR_TOPIC)
        print("Menunggu data sensor...\n")
    else:
        print("Gagal terhubung ke MQTT. Kode:", reason_code)


def on_message(client, userdata, msg):
    model = userdata["model"]

    try:
        sensor_data = json.loads(msg.payload.decode("utf-8"))

        prediction, confidence = predict(sensor_data, model)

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

        client.publish(
            MQTT_PREDICTION_TOPIC,
            json.dumps(payload),
            qos=1
        )

        print("Hasil Prediksi VOLTRIX")
        print("Kategori:", prediction)

        if confidence is not None:
            print("Confidence:", round(confidence * 100, 2), "%")

        print("Data prediksi dikirim ke:", MQTT_PREDICTION_TOPIC)
        print("-" * 35)

    except (json.JSONDecodeError, UnicodeDecodeError):
        print("Data MQTT bukan JSON yang valid.")

    except ValueError as error:
        print("Data sensor tidak valid:", error)

    except KeyError as error:
        print("Field sensor tidak ditemukan:", error)


def main():
    model = load_model()

    if model is None:
        return

    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        userdata={"model": model}
    )

    client.username_pw_set(
        MQTT_USERNAME,
        MQTT_PASSWORD
    )

    client.on_connect = on_connect
    client.on_message = on_message

    try:
        print("Menghubungkan ke MQTT Broker...")
        client.connect(
            MQTT_BROKER,
            MQTT_PORT,
            keepalive=60
        )

        client.loop_forever()

    except KeyboardInterrupt:
        print("\nProgram prediksi dihentikan.")

    except Exception as error:
        print("Koneksi MQTT gagal:", error)

    finally:
        client.disconnect()


if __name__ == "__main__":
    main()