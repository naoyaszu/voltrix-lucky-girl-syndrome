
import serial
import json
import csv
import os
import time

# =====================================
# KONFIGURASI
# =====================================

PORT = "COM10"
BAUD_RATE = 115200
OUTPUT_FILE = "voltrix_dataset.csv"

COLUMNS = [
    "temp",
    "hum",
    "obstacle",
    "light_room",
    "light_load",
    "motion",
    "idle_sec",
    "label"
]

VALID_LABELS = ["Hemat", "Normal", "Boros"]


# =====================================
# PROGRAM UTAMA
# =====================================

def main():

    print("================================")
    print(" VOLTRIX DATASET COLLECTOR")
    print("================================")

    print("\nPilih label dataset:")
    print("1. Hemat")
    print("2. Normal")
    print("3. Boros")

    pilihan = input("\nMasukkan pilihan (1/2/3): ").strip()

    label_mapping = {
        "1": "Hemat",
        "2": "Normal",
        "3": "Boros"
    }

    if pilihan not in label_mapping:
        print("Pilihan tidak valid!")
        return

    label = label_mapping[pilihan]

    jumlah = input("\nJumlah data (default 60): ").strip()
    jumlah = int(jumlah) if jumlah else 60

    print("\n================================")
    print(f"Label       : {label}")
    print(f"Jumlah data : {jumlah}")
    print(f"Output      : {OUTPUT_FILE}")
    print("================================")

    input(
        "\nTutup Serial Monitor PlatformIO. "
        "Tekan ENTER untuk mulai merekam..."
    )

    ser = None

    try:

        ser = serial.Serial(PORT, BAUD_RATE, timeout=3)

        time.sleep(2)
        ser.reset_input_buffer()

        file_exists = (
            os.path.exists(OUTPUT_FILE)
            and os.path.getsize(OUTPUT_FILE) > 0
        )

        with open(
            OUTPUT_FILE,
            "a",
            newline="",
            encoding="utf-8"
        ) as file:

            writer = csv.DictWriter(
                file,
                fieldnames=COLUMNS
            )

            if not file_exists:
                writer.writeheader()

            collected = 0

            print("\nMulai merekam data...\n")

            while collected < jumlah:

                line = ser.readline().decode(
                    "utf-8",
                    errors="ignore"
                ).strip()

                if not line.startswith("{"):
                    continue

                try:

                    data = json.loads(line)

                    required = [
                        "temp",
                        "hum",
                        "obstacle",
                        "light_room",
                        "light_load",
                        "motion",
                        "idle_sec"
                    ]

                    if any(
                        key not in data or data[key] is None
                        for key in required
                    ):
                        continue

                    row = {
                        key: data[key]
                        for key in required
                    }

                    row["label"] = label

                    writer.writerow(row)
                    file.flush()

                    collected += 1

                    print(
                        f"[{collected}/{jumlah}] "
                        f"Temp={row['temp']} | "
                        f"Hum={row['hum']} | "
                        f"Obstacle={row['obstacle']} | "
                        f"Motion={row['motion']} | "
                        f"Idle={row['idle_sec']} | "
                        f"Room={row['light_room']} | "
                        f"Load={row['light_load']} | "
                        f"Label={label}"
                    )

                except (json.JSONDecodeError, TypeError):
                    continue

        print("\n================================")
        print("PEREKAMAN SELESAI!")
        print(f"File: {OUTPUT_FILE}")
        print(f"Data terkumpul: {collected}")
        print("================================")

    except serial.SerialException as error:

        print(f"\nGagal membuka serial port: {error}")
        print("Periksa COM ESP32 dan tutup Serial Monitor.")

    except KeyboardInterrupt:

        print("\nPerekaman dihentikan oleh pengguna.")

    finally:

        if ser is not None and ser.is_open:
            ser.close()


if __name__ == "__main__":
    main()
