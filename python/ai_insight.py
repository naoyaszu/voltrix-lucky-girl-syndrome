import os
from dotenv import load_dotenv
from google import genai

# Membaca API key Gemini dari .env
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError("GEMINI_API_KEY tidak ditemukan di file .env")

client = genai.Client(api_key=api_key)


def generate_insight(data):
    prompt = f"""
    Kamu adalah asisten analisis energi VOLTRIX.

    Berikut hasil klasifikasi dari model Machine Learning:

    Label: {data.get('label')}
    Suhu: {data.get('temp')} °C
    Kelembapan: {data.get('hum')} %
    Motion: {data.get('motion')}
    Idle: {data.get('idle_sec')} detik
    Obstacle: {data.get('obstacle')}
    Cahaya ruangan: {data.get('light_room')}
    Cahaya beban: {data.get('light_load')}

    Berikan:
    1. Penjelasan kondisi energi.
    2. Faktor sensor yang mungkin berpengaruh.
    3. Dua rekomendasi penghematan energi.

    Gunakan bahasa Indonesia sederhana.
    Jangan mengubah hasil klasifikasi ML.
    Jangan mengarang data yang tidak tersedia.
    """

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt
    )

    return response.text


if __name__ == "__main__":
    sample_data = {
        "label": "Boros",
        "temp": 29,
        "hum": 60,
        "motion": 0,
        "idle_sec": 120,
        "obstacle": 0,
        "light_room": 850,
        "light_load": 720
    }

    print("VOLTRIX AI INSIGHT")
    print("==================")
    print(generate_insight(sample_data))