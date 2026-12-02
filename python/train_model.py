import pandas as pd
import joblib

from pathlib import Path

from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier
from sklearn.neighbors import KNeighborsClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    classification_report,
    confusion_matrix
)

from preprocess import preprocess_data

# Lokasi root repository
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Lokasi dataset
DATA_DIR = PROJECT_ROOT / "data"
CSV_FILE = DATA_DIR / "voltrix_dataset.csv"

# Lokasi penyimpanan model
MODEL_DIR = PROJECT_ROOT / "models"
MODEL_DIR.mkdir(exist_ok=True)

def load_data():
    print("Memulai preprocessing dataset...")

    result = preprocess_data()

    if result is None:
        print("Dataset belum siap untuk training.")
        return None, None

    X, y = result

    print("\nDataset siap digunakan untuk training.")
    return X, y

def split_data(X, y):
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.2,
        random_state=42,
        stratify=y
    )

    print("\nPembagian dataset berhasil.")
    print("Jumlah data training:", len(X_train))
    print("Jumlah data testing:", len(X_test))

    return X_train, X_test, y_train, y_test

def create_models():
    models = {
        "Decision Tree": DecisionTreeClassifier(
            random_state=42
        ),

        "KNN": Pipeline([
            ("scaler", StandardScaler()),
            ("knn", KNeighborsClassifier(n_neighbors=5))
        ]),

        "Random Forest": RandomForestClassifier(
            n_estimators=100,
            random_state=42
        )
    }

    return models

def train_and_evaluate(models, X_train, X_test, y_train, y_test):
    results = {}

    for name, model in models.items():
        print(f"\nMelatih model: {name}")

        # Training model
        model.fit(X_train, y_train)

        # Prediksi data testing
        y_pred = model.predict(X_test)

        # Evaluasi model
        accuracy = accuracy_score(y_test, y_pred)

        precision = precision_score(
            y_test, y_pred, average="weighted", zero_division=0
        )

        recall = recall_score(
            y_test, y_pred, average="weighted", zero_division=0
        )

        f1 = f1_score(
            y_test, y_pred, average="weighted", zero_division=0
        )

        results[name] = {
            "model": model,
            "accuracy": accuracy,
            "precision": precision,
            "recall": recall,
            "f1_score": f1
        }

        print("Accuracy :", accuracy)
        print("Precision:", precision)
        print("Recall   :", recall)
        print("F1-Score :", f1)

        print("\nClassification Report:")
        print(classification_report(
            y_test, y_pred, zero_division=0
        ))

        print("Confusion Matrix:")
        print(confusion_matrix(y_test, y_pred))

    return results

def save_best_model(results):
    # Memilih model dengan F1-Score tertinggi
    best_name = max(
        results,
        key=lambda name: results[name]["f1_score"]
    )

    best_model = results[best_name]["model"]

    # Menyimpan model terbaik
    model_path = MODEL_DIR / "voltrix_model.pkl"

    joblib.dump(best_model, model_path)

    print("\nModel terbaik:", best_name)
    print("F1-Score:", results[best_name]["f1_score"])
    print("Model berhasil disimpan di:", model_path)

def main():
    # Membaca dataset
    X, y = load_data()

    if X is None:
        return

    # Memeriksa jumlah data setiap kelas
    print("\nJumlah data per kelas:")
    print(y.value_counts())

    # Memastikan setiap kelas memiliki minimal 5 data
    class_counts = y.value_counts()

    if class_counts.min() < 5:
        print("\nData setiap kelas minimal harus memiliki 5 data.")
        return

    # Memastikan jumlah data pengujian cukup untuk semua kelas
    number_of_classes = y.nunique()
    test_data_count = int(len(y) * 0.2)

    if test_data_count < number_of_classes:
        print("\nJumlah data pengujian belum cukup untuk semua kelas.")
        return

    # Membagi dataset
    X_train, X_test, y_train, y_test = split_data(X, y)

    # Membuat model
    models = create_models()

    # Training dan evaluasi
    results = train_and_evaluate(
        models,
        X_train,
        X_test,
        y_train,
        y_test
    )

    # Menyimpan model terbaik
    save_best_model(results)


if __name__ == "__main__":
    main()