import pandas as pd
from pathlib import Path

# Lokasi root repository
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Lokasi dataset
DATA_DIR = PROJECT_ROOT / "data"

# File dataset VOLTRIX
CSV_FILE = DATA_DIR / "voltrix_dataset.csv"

def load_dataset():
    if not CSV_FILE.exists():
        print("Dataset belum ditemukan.")
        return None

    try:
        df = pd.read_csv(CSV_FILE)
    except pd.errors.EmptyDataError:
        print("File dataset kosong.")
        return None

    if df.empty:
        print("Dataset belum memiliki data.")
        return None

    print("Dataset berhasil dibaca.")
    print("Jumlah baris:", len(df))
    print("Jumlah kolom:", len(df.columns))

    return df

# Fitur yang digunakan untuk training model
FEATURES = [
    "temp",
    "hum",
    "obstacle",
    "light_room",
    "light_load",
    "motion",
    "idle_sec"
]

# Kolom target
TARGET = "label"

def validate_columns(df):
    required_columns = FEATURES + [TARGET]

    missing_columns = [
        column for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        print("Kolom dataset belum lengkap:")
        print(missing_columns)
        return False

    print("Semua kolom dataset sudah lengkap.")
    return True

def check_missing_values(df):
    missing_values = df[FEATURES + [TARGET]].isnull().sum()

    print("\nJumlah data kosong:")
    print(missing_values)

    total_missing = missing_values.sum()

    if total_missing > 0:
        print("\nDitemukan data kosong.")
        return False

    print("\nTidak ada data kosong.")
    return True

def check_invalid_values(df):
    invalid = False

    # Periksa tipe data fitur sensor
    for column in FEATURES:
        if not pd.api.types.is_numeric_dtype(df[column]):
            print(f"Kolom {column} harus berisi angka.")
            invalid = True

    # Hentikan pemeriksaan jika ada fitur non-numerik
    if invalid:
        return False

    # Periksa nilai motion
    if not df["motion"].isin([0, 1]).all():
        print("Ditemukan nilai motion yang tidak valid.")
        invalid = True

    # Periksa nilai obstacle
    if not df["obstacle"].isin([0, 1]).all():
        print("Ditemukan nilai obstacle yang tidak valid.")
        invalid = True

    # Periksa idle_sec
    if (df["idle_sec"] < 0).any():
        print("Ditemukan nilai idle_sec negatif.")
        invalid = True

    # Periksa nilai label
    valid_labels = ["Hemat", "Normal", "Boros"]

    if not df[TARGET].isin(valid_labels).all():
        print("Ditemukan label yang tidak valid.")
        invalid = True

    if invalid:
        return False

    print("Semua nilai dataset valid.")
    return True

def preprocess_data():
    # Membaca dataset
    df = load_dataset()

    if df is None:
        return None

    # Memeriksa kelengkapan kolom
    if not validate_columns(df):
        return None

    # Memeriksa data kosong
    if not check_missing_values(df):
        return None

    # Memeriksa nilai tidak valid
    if not check_invalid_values(df):
        return None

    print("\nPreprocessing berhasil.")

    # Memisahkan fitur dan label
    X = df[FEATURES]
    y = df[TARGET]

    return X, y

if __name__ == "__main__":
    result = preprocess_data()

    if result is not None:
        X, y = result

        print("\nData fitur (X):")
        print(X.head())

        print("\nData label (y):")
        print(y.head())

