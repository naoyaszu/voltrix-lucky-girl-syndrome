import csv
import json
import serial
import time
import numpy as np
from pathlib import Path


# Lokasi root repository
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Lokasi penyimpanan dataset
DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)

CSV_FILE = DATA_DIR / "voltrix_dataset.csv"

# Kolom data sensor
FIELDS = [
    "temp",
    "hum",
    "obstacle",
    "light_room",
    "light_load",
    "motion",
    "idle_sec",
    "label"
]


def main():
    port = input("Masukkan port ESP32 (contoh COM8): ")
    baud = 115200

    label = input(
        "Label skenario (Hemat/Normal/Boros): "
    ).strip().capitalize()

    if label not in ["Hemat", "Normal", "Boros"]:
        print("Label tidak valid.")
        return

    try:
        ser = serial.Serial(port, baud, timeout=2)
        time.sleep(2)
        ser.reset_input_buffer()
        print("ESP32 terhubung.")
        print("Mulai pengumpulan data...")

    except Exception as e:
        print(f"Gagal membuka serial: {e}")
        return

    file_exists = CSV_FILE.exists()

    try:
        with open(
            CSV_FILE, "a", newline="", encoding="utf-8"
        ) as f:

            writer = csv.DictWriter(
                f, fieldnames=FIELDS
            )

            if not file_exists:
                writer.writeheader()

            while True:
                line = ser.readline().decode(
                    "utf-8", errors="ignore"
                ).strip()

                if not line:
                    continue

                try:
                    sensor = json.loads(line)

                    required_fields = FIELDS[:-1]

                    if any(
                        sensor.get(key) is None
                        for key in required_fields
                    ):
                        print(
                            "Data belum lengkap, dilewati:",
                            sensor
                        )
                        continue

                    if any(
                        isinstance(sensor[key], bool)
                        or not isinstance(sensor[key], (int, float))
                        or not np.isfinite(sensor[key])
                        for key in required_fields
                    ):
                        print(
                            "Data bukan numerik atau tidak valid, dilewati:",
                            sensor
                        )
                        continue

                    if sensor["motion"] not in (0, 1):
                        print(
                            "Nilai motion tidak valid, dilewati:",
                            sensor
                        )
                        continue

                    if sensor["obstacle"] not in (0,1):
                        print(
                            "Nilai obstacle tidak valid, dilewati:",
                            sensor
                        )
                        continue

                    if sensor["idle_sec"] < 0:
                        print(
                            "Nilai idle_sec negatif, dilewati:",
                            sensor
                        )
                        continue

                    row = {
                        key: sensor[key]
                        for key in required_fields
                    }

                    row["label"] = label

                    writer.writerow(row)
                    f.flush()

                    print("Data tersimpan:", row)

                except (json.JSONDecodeError, KeyError):
                    print("Data dilewati:", line)

    except KeyboardInterrupt:
        print("\nPengumpulan data dihentikan.")

    finally:
        if ser.is_open:
            ser.close()
            print("Koneksi serial ditutup.")


if __name__ == "__main__":
    main()