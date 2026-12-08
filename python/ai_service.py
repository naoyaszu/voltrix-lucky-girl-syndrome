import json
import os
import time

import paho.mqtt.client as mqtt
from dotenv import load_dotenv
from google import genai

# ==========================================
# CONFIGURATION
# ==========================================

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY tidak ditemukan di .env")

client_ai = genai.Client(api_key=GEMINI_API_KEY)

MQTT_BROKER = "192.168.137.204"
MQTT_PORT = 1883
MQTT_USERNAME = "voltrix_user"

# Isi password MQTT melalui environment variable.
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD")

MQTT_PREDICTION_TOPIC = "voltrix/LUCKYGIRLSYNDROME/prediction"
MQTT_INSIGHT_TOPIC = "voltrix/LUCKYGIRLSYNDROME/insight"

MQTT_CHAT_REQUEST_TOPIC = "voltrix/LUCKYGIRLSYNDROME/chat/request"
MQTT_CHAT_RESPONSE_TOPIC = "voltrix/LUCKYGIRLSYNDROME/chat/response"

# Minimal jeda antar-request Gemini
MIN_INTERVAL = 60

last_label = None
last_request_time = 0
latest_sensor_data = {}


# ==========================================
# GEMINI AI INSIGHT
# ==========================================

def generate_insight(data):
    prompt = f"""
    Kamu adalah asisten analisis energi VOLTRIX.

    Hasil klasifikasi Machine Learning:
    Label: {data.get('label')}
    Confidence: {data.get('confidence')}

    Data sensor:
    Suhu: {data.get('temp')} °C
    Kelembapan: {data.get('hum')} %
    Motion: {data.get('motion')}
    Idle: {data.get('idle_sec')} detik
    Obstacle: {data.get('obstacle')}
    Cahaya ruangan: {data.get('light_room')}
    Cahaya beban: {data.get('light_load')}

    Buat analisis dalam bahasa Indonesia:
    1. Penjelasan kondisi energi.
    2. Faktor sensor yang relevan.
    3. Dua rekomendasi penghematan energi.

    Jangan mengubah label ML.
    Jangan mengarang data yang tidak tersedia.
    Hindari menyimpulkan konsumsi listrik aktual
    hanya dari sensor cahaya.
    """

    response = client_ai.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt
    )

    return response.text


# ==========================================
# VOLTRIX AI CHATBOT
# ==========================================

def generate_chat_response(messages, sensor_data):
    prompt = f"""
    Kamu adalah VOLTRIX AI Assistant, asisten pintar
    untuk membantu pengguna memahami penggunaan energi.

    DATA SENSOR DAN PREDIKSI TERBARU:
    {json.dumps(sensor_data, ensure_ascii=False)}

    RIWAYAT PERCAKAPAN:
    {json.dumps(messages, ensure_ascii=False)}

    Aturan:
    - Jawab dalam bahasa Indonesia yang natural.
    - Gunakan data sensor dan prediksi sebagai konteks.
    - Jangan mengarang nilai sensor.
    - Jangan mengubah hasil klasifikasi Machine Learning.
    - Berikan saran penghematan energi yang relevan.
    - Jika data tidak tersedia, katakan dengan jujur.
    """

    response = client_ai.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt
    )

    return response.text

# ==========================================
# MQTT CALLBACK
# ==========================================

def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        print("AI Service terhubung ke MQTT!")
        client.subscribe(MQTT_PREDICTION_TOPIC, qos=1)
        print("Subscribe:", MQTT_PREDICTION_TOPIC)

        client.subscribe(MQTT_CHAT_REQUEST_TOPIC, qos=1)
        print("Subscribe:", MQTT_CHAT_REQUEST_TOPIC)

        print("Menunggu hasil prediksi ML dan pertanyaan chat...\n")
    else:
        print("MQTT gagal. Kode:", reason_code)


def on_message(client, userdata, msg):
    global last_label, last_request_time, latest_sensor_data

    try:
        data = json.loads(msg.payload.decode("utf-8"))

        # Proses pertanyaan dari chatbox
        if msg.topic == MQTT_CHAT_REQUEST_TOPIC:
            messages = data.get("messages", [])

            answer = generate_chat_response(
                messages,
                latest_sensor_data
            )

            response_payload = {
                "response": answer
            }

            client.publish(
                MQTT_CHAT_RESPONSE_TOPIC,
                json.dumps(response_payload, ensure_ascii=False),
                qos=1
            )

            print("Pertanyaan chat dijawab Gemini.")
            return

        # Simpan data prediksi terbaru untuk konteks chatbot
        latest_sensor_data = data

        label = data.get("label")

        if not label:
            print("Label tidak ditemukan.")
            return

        print("Prediksi ML:", label)

        now = time.time()

        # Hanya proses ketika label berubah
        if label == last_label:
            return

        # Batasi request agar kuota tidak cepat habis
        if now - last_request_time < MIN_INTERVAL:
            print("AI Insight dilewati: cooldown aktif.")
            return

        last_label = label
        last_request_time = now

        print("\nMenghasilkan AI Insight...")

        insight = generate_insight(data)

        print("\n========== VOLTRIX AI INSIGHT ==========")
        print(insight)
        print("========================================\n")

	# Kirim AI Insight ke dashboard melalui MQTT
        insight_payload = {
            "label": label,
            "insight": insight,
            "generated_at": int(time.time())
        }

        result = client.publish(
            MQTT_INSIGHT_TOPIC,
            json.dumps(insight_payload, ensure_ascii=False),
            qos=1,
            retain=True
        )

        if result.rc == mqtt.MQTT_ERR_SUCCESS:
            print("AI Insight berhasil dikirim ke dashboard!")
            print("Topic:", MQTT_INSIGHT_TOPIC)
        else:
            print("Gagal mengirim AI Insight ke MQTT.")




    except Exception as error:
        print("AI Insight gagal:", error)


# ==========================================
# MAIN
# ==========================================

def main():
    mqtt_client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2
    )

    mqtt_client.username_pw_set(
        MQTT_USERNAME,
        MQTT_PASSWORD
    )

    mqtt_client.on_connect = on_connect
    mqtt_client.on_message = on_message

    try:
        print("Menjalankan VOLTRIX AI Service...")

        mqtt_client.connect(
            MQTT_BROKER,
            MQTT_PORT,
            keepalive=60
        )

        mqtt_client.loop_forever()

    except KeyboardInterrupt:
        print("\nAI Service dihentikan.")

    except Exception as error:
        print("Koneksi gagal:", error)

    finally:
        mqtt_client.disconnect()


if __name__ == "__main__":
    main()

