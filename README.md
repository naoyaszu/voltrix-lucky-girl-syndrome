# VOLTRIX — Smart Energy Classifier

**Team Lucky Girl Syndrome | Samsung Innovation Campus Batch 8 | Stage 3 — AI & IoT**

VOLTRIX is a smart energy monitoring prototype that combines ESP32 sensor acquisition, Machine Learning classification, MQTT communication, and an interactive Streamlit dashboard. It identifies potentially inefficient energy usage in a monitored room and provides physical indicators and contextual AI assistance.

> VOLTRIX estimates energy usage from sensor observations and assumed load power. It is not a certified electricity meter or a safety-critical control system.

## 1. Background and Objectives

Electrical devices may remain active when they are no longer needed. Monitoring occupancy indications, environmental conditions, and load activity can help users identify potential energy waste.

VOLTRIX aims to:

- Collect real sensor data using an ESP32.
- Classify energy usage into **Hemat**, **Normal**, and **Boros** using a trained ML model.
- Combine PIR and infrared proximity detection to improve the occupancy indication.
- Deliver live sensor data and predictions through MQTT.
- Provide physical feedback through LEDs, a buzzer, and an OLED display.
- Present historical data, energy estimates, and alerts through Streamlit.
- Provide optional contextual explanations and recommendations using a Gemini-based AI Assistant.

## 2. System Architecture

```mermaid
flowchart TD
    A[DHT11, PIR, Flying Fish, LDR Room, LDR Load] --> B[ESP32 Firmware]
    B -->|Serial JSON| C[CSV Dataset]
    C --> D[Preprocessing and ML Training]
    D --> E[Saved ML Model]
    B -->|MQTT sensor topic| F[MQTT Broker]
    F --> G[Python Live Inference]
    E --> G
    G -->|MQTT prediction topic| F
    F -->|Prediction| B
    B --> H[LEDs, Buzzer, OLED]
    F --> I[Streamlit Dashboard]
    F --> J[Optional Gemini AI Service]
    J -->|Insights and Chat Responses| F
    I -->|Chat Request| F
```

The classification model currently runs in Python on a computer. The ESP32 handles sensor acquisition and physical feedback. On-device Edge AI inference is a possible future development, not a verified feature of the current implementation.

## 3. Hardware Components and GPIO Mapping

| Component | GPIO | Function |
|---|---|---|
| ESP32 Dev Module | — | Main microcontroller |
| DHT11 | 4 | Temperature and humidity |
| PIR sensor | 27 | Human motion detection |
| MH Flying Fish IR sensor | 14 | Nearby object detection |
| LDR Room | 33 | Ambient light ADC reading |
| LDR Load | 34 | Prototype load light ADC reading |
| Relay module | 26 | Manual prototype load control |
| Red LED | 19 | Boros indicator |
| Yellow LED | 32 | Normal indicator |
| Green LED | 5 | Hemat indicator |
| Buzzer | 13 | Boros warning |
| OLED SDA | 21 | I2C data |
| OLED SCL | 22 | I2C clock |
| Breadboard, jumper wires, 220-ohm LED resistors | — | Prototyping and wiring |

The LDR inputs use ADC1 pins to support analog readings while Wi-Fi is active. The relay control is active LOW. Use only a safe low-voltage DC prototype load; do not connect household mains electricity to the breadboard prototype.

## 4. Dual-Sensor Occupancy Detection

The firmware combines two complementary sensor readings:

- **PIR (`motion`):** detects movement in its coverage area.
- **Flying Fish (`obstacle`):** detects nearby objects, including stationary objects within its range.

| PIR | Flying Fish | Combined indication |
|---:|---:|---|
| 0 | 0 | No detection |
| 1 | 0 | Detection |
| 0 | 1 | Detection |
| 1 | 1 | Detection |

In the updated firmware, either sensor detecting activity or an object resets the `idle_sec` timer. Both raw binary features remain separate in the MQTT payload.

```cpp
bool presenceDetected = (motion == HIGH || obstacle == 1);
if (presenceDetected) {
    lastMotionTime = millis();
}
unsigned long idleSeconds = (millis() - lastMotionTime) / 1000;
```

This OR operation is sensor preprocessing, not a replacement for the ML classifier. Neither sensor guarantees human occupancy; the IR module cannot distinguish people from other objects, and the PIR may miss stationary occupants.

## 5. Sensor Features and Classification

| Feature | Description | Unit / Range |
|---|---|---|
| `temp` | Temperature | °C |
| `hum` | Relative humidity | % |
| `obstacle` | Flying Fish detection | 0 or 1 |
| `light_room` | Room light reading | Raw ADC, 0–4095 |
| `light_load` | Load light reading | Raw ADC, 0–4095 |
| `motion` | PIR motion | 0 or 1 |
| `idle_sec` | Seconds since most recent detection | Seconds |

The nominal firmware sampling interval is 2.5 seconds. LDR readings are not calibrated lux measurements.

| Label | Intended energy usage condition | Physical indication |
|---|---|---|
| **Hemat** | Efficient use, e.g. unnecessary load is off | Green LED |
| **Normal** | Load is active and reasonably needed | Yellow LED |
| **Boros** | Potential waste, e.g. load remains active during a prolonged idle period | Red LED and buzzer |

These are intended scenarios, not hard-coded classification rules. Actual predictions depend on the trained model and its inputs.

## 6. Dataset and Machine Learning

The training dataset is located at `data/voltrix_dataset.csv`. A firmware-side collection copy is located at `firmware/voltrix_dataset.csv`.

| Class | Training-source samples |
|---|---:|
| Hemat | 100 |
| Normal | 100 |
| Boros | 100 |
| **Total** | **300** |

CSV schema:

```csv
temp,hum,obstacle,light_room,light_load,motion,idle_sec,label
```

### Training Pipeline

1. Collect sensor readings through serial communication and assign scenario labels.
2. Validate required columns, missing values, numeric features, binary values, nonnegative idle times, and valid labels.
3. Split features and labels into stratified training (80%) and test (20%) sets with `random_state=42`.
4. Train and compare Decision Tree, K-Nearest Neighbors (with StandardScaler), and Random Forest.
5. Evaluate accuracy, weighted precision, weighted recall, weighted F1-score, classification report, and confusion matrix.
6. Select the model with the highest weighted F1-score and save it with Joblib to `models/voltrix_model.pkl`.
7. Load the saved model for live inference through `python/predict.py`.

### Reproduced Baseline Evaluation

The following results were independently reproduced from the uploaded team dataset using the training script's model settings and scikit-learn 1.8.0. This run used 240 training rows and 60 test rows (20 per class). It did not replace or inspect the serialized team model.

| Model | Accuracy | Precision (weighted) | Recall (weighted) | F1-score (weighted) |
|---|---:|---:|---:|---:|
| Decision Tree | 100% | 100% | 100% | 100% |
| KNN (k=5) | 100% | 100% | 100% | 100% |
| Random Forest (100 trees) | 100% | 100% | 100% | 100% |

All three reproduced confusion matrices are identical (rows: actual, columns: predicted):

| Actual / Predicted | Hemat | Normal | Boros |
|---|---:|---:|---:|
| Hemat | 20 | 0 | 0 |
| Normal | 0 | 20 | 0 |
| Boros | 0 | 0 | 20 |

The results reflect this particular controlled dataset and random split, not guaranteed real-world accuracy. All original Boros rows have `motion=0`, whereas all Hemat and Normal rows have `motion=1`. Only 9 of the 300 training-source rows have `obstacle=1`. The strong association between scenario labels and individual features, and possible dependence between consecutive samples, can make the test easier than a new independent session. Model selection and scoring also use the same test split in the current training script. Independent session-based validation and a separate final test set are recommended.

The original dataset and trained model are retained after the dual-sensor firmware update. Since the semantics of `idle_sec` have changed, the new firmware is schema-compatible but predictive behavior must be revalidated. The baseline scores above do not establish the benefit of the dual-sensor update. The contribution of Flying Fish to model performance has not been independently established.

## 7. Firmware Operating Modes

| Mode | Purpose |
|---|---|
| `COLLECT` | Sensor monitoring, serial data acquisition and manual relay control. Incoming ML predictions are ignored for physical output. |
| `RUN` | Apply received ML predictions to physical indicators. |

The original firmware starts in COLLECT mode and publishes sensor readings whenever connected to MQTT, including in COLLECT mode. The original startup and reconnection routines depend on network availability.

| Serial command | Shortcut | Function |
|---|---|---|
| `COLLECT` | `C` | Switch to collection mode |
| `RUN` | `R` | Switch to live prediction mode |
| `ON` | `O` | Turn on relay in COLLECT mode |
| `OFF` | `F` | Turn off relay in COLLECT mode |

Entering RUN switches the relay off in the original implementation. Automatic relay shutdown driven by Boros predictions and manual relay control in RUN are not established features of the current team code. A safe method of presenting an active test load in RUN must be arranged for live Boros testing.

See [Firmware Documentation](firmware/README.md) for detailed setup, GPIO mapping, and troubleshooting.

## 8. MQTT Communication

All live components must use the same accessible broker, port, authentication, and compatible topics. The existing local configuration uses port `1883`.

| Topic (under `voltrix/LUCKYGIRLSYNDROME/`) | Publisher | Subscriber / Purpose |
|---|---|---|
| `sensor` | ESP32 | Python live inference |
| `prediction` | Python inference | ESP32, dashboard, AI service |
| `insight` | AI service | Dashboard contextual insight |
| `chat/request` | Dashboard | AI service |
| `chat/response` | AI service | Dashboard |

Example sensor payload (illustrative):

```json
{
  "temp": 28.5,
  "hum": 58,
  "obstacle": 1,
  "light_room": 4064,
  "light_load": 3221,
  "motion": 0,
  "idle_sec": 0
}
```

Example prediction payload (illustrative, not a measured prediction):

```json
{
  "label": "Normal",
  "confidence": 0.91,
  "temp": 28.5,
  "hum": 58,
  "obstacle": 1,
  "light_room": 4064,
  "light_load": 3221,
  "motion": 0,
  "idle_sec": 0
}
```

`predict.py` publishes the predicted label and confidence together with the original sensor features. The confidence is the maximum predicted probability when supported by the model; it is not a guarantee of correctness.

## 9. Dashboard

The Streamlit dashboard provides:

- Live sensor values, energy classification, and confidence.
- Historical charts and a Boros alert history.
- Estimated load status, power, energy usage, wasted energy, and cost.
- CSV export of logs and alerts.
- Simulation mode for demonstration without the ESP32 or MQTT broker.
- Optional AI insight and natural-language chat.

The dashboard normally subscribes to the full prediction topic. It can also perform local inference when receiving sensor-only data and a compatible local model is loaded.

### Energy Estimation

The dashboard estimates load activity from a configurable `light_load` ADC threshold, uses the configured assumed device wattage while the load is considered ON, and accumulates energy over elapsed time.

```text
Energy (kWh) = Power (W) × Duration (seconds) / 3,600,000
Estimated cost (Rp) = Energy (kWh) × Tariff (Rp/kWh)
```

Set the time scale to 1× for real-time monitoring. Accelerated simulation is for demonstration only. No current or voltage sensor directly measures electricity consumption in this prototype.

## 10. Optional AI Assistant

The AI service uses the Google Gemini API to produce contextual explanations of ML predictions and respond to chat requests. It receives sensor readings and prediction context through MQTT and publishes insights and chat responses back to the dashboard.

The assistant does not train or replace the classifier, change its label, or directly control actuators. Its explanations and recommendations are supplementary and must not be treated as safety-critical decisions. API availability and the configured model name must be checked before a live demo.

## 11. Repository Structure

```text
voltrix-lucky-girl-syndrome/
├── data/
│   └── voltrix_dataset.csv
├── firmware/
│   ├── include/
│   │   ├── secrets.example.h
│   │   └── secrets.h                 # local only; never commit
│   ├── lib/
│   ├── src/
│   │   └── main.cpp
│   ├── test/
│   ├── .gitignore
│   ├── platformio.ini
│   ├── collect_dataset.py
│   ├── voltrix_dataset.csv
│   └── README.md
├── models/
│   └── voltrix_model.pkl
├── python/
│   ├── images/
│   ├── ai_insight.py
│   ├── ai_service.py
│   ├── app.py
│   ├── collect_data.py
│   ├── predict.py
│   ├── preprocess.py
│   ├── publish_test.py
│   ├── requirements.txt
│   └── train_model.py
├── .gitignore
└── README.md
```

| File | Responsibility |
|---|---|
| `firmware/src/main.cpp` | ESP32 sensors, serial, MQTT, and outputs |
| `firmware/collect_dataset.py` | Firmware-side serial CSV collection |
| `python/collect_data.py` | Collect samples into the training-source CSV |
| `python/preprocess.py` | Validate dataset and select features |
| `python/train_model.py` | Train, evaluate and save the best-scoring model |
| `python/predict.py` | MQTT-based live inference |
| `python/app.py` | Streamlit monitoring dashboard |
| `python/ai_service.py` | Optional Gemini MQTT insight and chat service |
| `python/ai_insight.py` | Standalone AI insight example |
| `python/publish_test.py` | MQTT test publisher (check topic and payload before use) |

## 12. Installation and Setup

### Prerequisites

- Git, Python, Visual Studio Code, PlatformIO, and ESP32 USB drivers.
- A working MQTT broker accessible to the ESP32 and computer on the network.
- A compatible Python/scikit-learn environment for the saved model.
- Optional Gemini API key for the AI service.

### Step 1 — Clone the Repository

```powershell
git clone https://github.com/naoyaszu/voltrix-lucky-girl-syndrome.git
cd voltrix-lucky-girl-syndrome
```

### Step 2 — Install Python Dependencies

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r python/requirements.txt
```

For the optional AI service, install its additional imports:

```powershell
python -m pip install google-genai python-dotenv
```

### Step 3 — Configure Firmware

```powershell
cd firmware
Copy-Item include/secrets.example.h include/secrets.h
```

If `secrets.h` already exists, keep the existing local file rather than overwriting it. Set the local Wi-Fi and MQTT configuration inside `secrets.h`.

```cpp
#define WIFI_SSID "YOUR_WIFI_SSID"
#define WIFI_PASSWORD "YOUR_WIFI_PASSWORD"
#define MQTT_SERVER "YOUR_BROKER_IP"
#define MQTT_PORT 1883
#define MQTT_USERNAME "YOUR_MQTT_USERNAME"
#define MQTT_PASSWORD "YOUR_MQTT_PASSWORD"
```

The template should be available after merging the firmware improvement branch. Never commit actual credentials.

The existing `platformio.ini` includes a computer-specific linker path workaround for `cannot find -lstdc++`. Other computers must adjust the path to their actual installed toolchain or repair their toolchain; the current workaround is not portable.

### Step 4 — Build and Upload ESP32

Run these commands from `firmware/` in the PlatformIO terminal:

```powershell
pio run
pio device list
pio run --target upload
pio device monitor -b 115200
```

Keep the serial monitor open for hardware testing. Start the MQTT broker and make sure the network configuration is valid, as the original firmware may attempt network connections at startup.

### Step 5 — Start Live ML Inference

Open another terminal at the repository root. Activate the Python environment if needed. Configure `python/predict.py` with the correct local MQTT broker and credentials before running it. Do not commit private configuration changes.

```powershell
python python/predict.py
```

The repository already includes `models/voltrix_model.pkl`. Use a model file only from a trusted source; loading Joblib/Pickle files from untrusted sources can execute code.

To inspect the dataset or reproduce training (optional; training overwrites the saved model), run:

```powershell
python python/preprocess.py
python python/train_model.py
```

Training is not required for the initial demo with the existing model. Reproducing training on the old dataset does not validate the new dual-sensor feature semantics.

### Step 6 — Launch Dashboard

Open a new terminal at the repository root:

```powershell
streamlit run python/app.py
```

In the sidebar:

- Select **MQTT** for live monitoring or **Simulasi** to run without hardware.
- Enter the correct MQTT broker, port, and credentials; configure TLS to match the broker.
- Use topic `voltrix/LUCKYGIRLSYNDROME/prediction` in live inference mode.
- Set the model path to `models/voltrix_model.pkl` if using the local model.
- Set the time scale to 1× for live energy estimates.

The application may be opened at the local URL printed by Streamlit, typically `http://localhost:8501`.

### Step 7 — Optional AI Service

In a separate PowerShell terminal at the repository root, configure the broker settings in `python/ai_service.py` and provide secrets locally (replace placeholders):

```powershell
$env:GEMINI_API_KEY = "YOUR_GEMINI_API_KEY"
$env:MQTT_PASSWORD = "YOUR_MQTT_PASSWORD"
python python/ai_service.py
```

Use the same broker and compatible topics. Verify the configured Gemini model is available with your API credentials. The core ML inference and dashboard monitoring do not require the AI service.

### Step 8 — Activate Live Output

In the ESP32 serial monitor, enter `RUN` and press Enter (ensure the monitor sends the command's line ending). Observe the sensor payload, ML prediction, dashboard update, and physical indicators. Keep the load setup safe and account for the original relay behavior described in Section 7.

## 13. Dataset Collection (Optional)

The existing dataset is retained. To collect new data in the future, close any open serial monitor first to free the COM port, select the appropriate collection mode and prepare the physical scenario.

From the repository root:

```powershell
python python/collect_data.py
```

Or use the firmware-side collector from `firmware/`:

```powershell
python collect_dataset.py
```

Configure the correct serial port as requested by the selected script. Keep new dual-sensor sessions separate from the original training dataset until the changed `idle_sec` definition is accounted for. Back up the original CSV before collecting; collectors may append to existing files. Do not use synthetic dashboard simulation data as evidence of real sensor acquisition.

## 14. Testing and Validation

| Test | Expected behavior |
|---|---|
| DHT11 | Valid temperature and humidity readings |
| PIR | `motion` changes when movement is detected |
| Flying Fish | `obstacle` changes for a nearby object |
| Dual sensor | Idle timer resets when either sensor detects; increases when neither detects |
| LDR Room / Load | ADC readings change with lighting |
| Relay | Responds to manual ON/OFF in COLLECT |
| MQTT | Sensor data and full prediction payload reach subscribers |
| Hemat / Normal / Boros | Green / yellow / red LED respectively; buzzer on for Boros |
| OLED | Displays sensor information, mode and classification |
| Dashboard | Live values, predictions and historical graphs update |
| Simulation | Dashboard works without hardware or broker |
| AI Assistant (optional) | Produces context-based insights and chat responses |

This table is a test plan, not a record of completed tests. Firmware compilation and dual-sensor testing have been reported successful by the firmware developer. Full live integration and the behavior of the existing trained model with the updated firmware remain to be documented.

## 15. Security and Troubleshooting

- Do not commit `secrets.h`, `.env`, API keys, private MQTT/Wi-Fi credentials, `.venv/`, or PlatformIO build files (`.pio/`).
- Some Python scripts in the uploaded snapshot contain hard-coded MQTT settings. Move private credentials to local environment variables or ignored configuration before public distribution; rotate any real credentials previously exposed in Git history.
- Port 1883 normally uses unencrypted MQTT. Prefer a trusted private network for the prototype; use authentication and TLS for production deployments.
- If MQTT fails, check network reachability, broker settings, authentication, firewall, and topic spelling.
- If a serial port is busy, close the other serial monitor or collector.
- If the test publisher fails, ensure it uses the team's broker and full sensor schema, including `obstacle`.
- If inference fails to load the model, check model path and scikit-learn version compatibility.
- If DHT11 returns null readings, check wiring and sensor operation; invalid samples should not be interpreted as valid measurements.

## 16. Development Status and Limitations

- [x] ESP32 sensor acquisition and serial dataset collection implemented.
- [x] Existing 300-row labeled dataset and ML training pipeline available.
- [x] Saved model and MQTT live-inference code available.
- [x] LED, buzzer, OLED, and manual relay-control code available.
- [x] Streamlit live and simulation modes implemented in code.
- [x] Optional Gemini insight/chat service implemented in code.
- [x] Dual-sensor preprocessing implemented (reported by firmware developer).
- [ ] Validate existing model on independent dual-sensor scenarios.
- [ ] Document end-to-end live MQTT, actuator, dashboard, and AI testing.
- [ ] Implement and validate automatic ML-triggered relay shutdown if required.
- [ ] Resolve computer-specific toolchain workaround for portability.
- [ ] Deploy and validate on-device Edge AI inference if required.

Main limitations: limited occupancy coverage, inability to distinguish people from objects using Flying Fish, no direct electrical power measurement, controlled and potentially correlated training data, changed idle-time semantics, and network dependence for live communication. Implementation of a feature in code does not guarantee successful hardware or service operation.

## 17. Future Development

- Collect more diverse labeled sessions and evaluate the incremental contribution of Flying Fish.
- Improve occupancy sensing, robustness, and independent validation.
- Improve network reconnection and offline operation.
- Add safe ML-triggered relay control and manual override.
- Explore local Edge AI inference and calibrated electrical power sensing.
- Improve credential management and cross-platform build reproducibility.

## 18. Team Contributions

| Workstream | Responsibility |
|---|---|
| Hardware | Wiring, sensor placement, physical prototype and component testing |
| Firmware | ESP32 programming, dual-sensor preprocessing, serial data collection, MQTT and physical outputs |
| Machine Learning | Dataset validation, training, model evaluation and live inference |
| Dashboard / AI | Streamlit monitoring, visualization, energy estimation, Gemini integration and chat |
| All members | Integration testing, documentation and demo preparation |

Developed by **Team Lucky Girl Syndrome** for **Samsung Innovation Campus Batch 8 — Stage 3**.
