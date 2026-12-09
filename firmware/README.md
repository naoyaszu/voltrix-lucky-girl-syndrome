
# VOLTRIX — Smart Energy Classifier

## Firmware ESP32

**Samsung Innovation Campus Batch 8 — Stage 3**  
**Team: Lucky Girl Syndrome**

---

## 1. Project Overview

VOLTRIX is an AI and IoT-based smart energy classification system designed to identify energy usage conditions based on environmental sensor data, occupancy indications, and electrical load conditions.

The system integrates ESP32, multiple sensors, MQTT communication, Machine Learning, and a Streamlit dashboard.

The firmware is responsible for:

- Real-time sensor acquisition.
- Dual-sensor occupancy detection.
- Idle time calculation.
- Sensor data collection.
- JSON data formatting.
- MQTT communication.
- Receiving Machine Learning predictions.
- Controlling physical output indicators.
- Displaying system information through OLED.

---

## 2. System Architecture

    DHT11 + PIR + Flying Fish + LDR Room + LDR Load
                         |
                         v
                       ESP32
                         |
                         v
                    MQTT Broker
                         |
                         v
                Machine Learning Model
                         |
                         v
                    MQTT Broker
                    /         \
                   v           v
          ESP32 Actuators    Streamlit Dashboard
                              + AI Assistant

The ESP32 collects sensor data and transmits it to the Machine Learning system through MQTT.

The classification result is transmitted back to the ESP32 to control physical output indicators.

---

## 3. Hardware Components

| Component | Quantity | Function |
|---|---:|---|
| ESP32 Dev Module | 1 | Main microcontroller |
| DHT11 | 1 | Temperature and humidity measurement |
| PIR Sensor | 1 | Human motion detection |
| MH Flying Fish IR Sensor | 1 | Nearby object detection |
| LDR Room | 1 | Room light intensity detection |
| LDR Load | 1 | Load light intensity detection |
| Relay Module | 1 | Electrical load control |
| OLED Display | 1 | System information display |
| Red LED | 1 | Boros indicator |
| Yellow LED | 1 | Normal indicator |
| Green LED | 1 | Hemat indicator |
| Buzzer | 1 | Energy waste warning |
| Resistor 220 Ohm | As required | LED current limitation |
| Breadboard | 1 | Hardware prototyping |
| Jumper Wires | As required | Component connection |

---

## 4. GPIO Configuration

| Component | ESP32 GPIO |
|---|---:|
| DHT11 | GPIO 4 |
| PIR Sensor | GPIO 27 |
| Flying Fish Sensor | GPIO 14 |
| LDR Room | GPIO 33 |
| LDR Load | GPIO 34 |
| Relay | GPIO 26 |
| Red LED | GPIO 19 |
| Yellow LED | GPIO 32 |
| Green LED | GPIO 5 |
| Buzzer | GPIO 13 |
| OLED SDA | GPIO 21 |
| OLED SCL | GPIO 22 |

The LDR sensors use ADC1 pins to support analog sensor acquisition while Wi-Fi is active.

The relay module uses an active-LOW control configuration.

For prototype testing, use a safe low-voltage DC load. Do not connect household AC electricity directly to the prototype.

---

## 5. Dual Sensor Occupancy Detection

VOLTRIX implements dual-sensor detection using a PIR sensor and an MH Flying Fish infrared sensor.

### PIR Sensor

The PIR sensor detects human movement within its detection area.

- motion = 1: Movement detected.
- motion = 0: No movement detected.

### Flying Fish Sensor

The Flying Fish infrared sensor detects nearby objects within its detection range.

- obstacle = 1: Object detected.
- obstacle = 0: No object detected.

The Flying Fish sensor complements the PIR sensor by providing an additional indication of nearby presence, including stationary objects or occupants.

### Detection Logic

Both sensors are combined using OR logic for occupancy indication.

| PIR | Flying Fish | Presence Indication |
|---|---|---|
| 0 | 0 | Not detected |
| 1 | 0 | Detected |
| 0 | 1 | Detected |
| 1 | 1 | Detected |

The idle_sec timer resets whenever either sensor detects movement or a nearby object.

When both sensors do not detect anything, the idle_sec value increases.

Example implementation:

    bool presenceDetected = (motion == HIGH || obstacle == 1);

    if (presenceDetected) {
        lastMotionTime = millis();
    }

    unsigned long idleSeconds =
        (millis() - lastMotionTime) / 1000;

The motion and obstacle features are transmitted separately to preserve their individual sensor information.

This logic is used for sensor preprocessing only. The final energy classification is determined by the Machine Learning model.

---

## 6. Sensor Features

The firmware collects seven input features.

| Feature | Description | Unit / Value |
|---|---|---|
| temp | Room temperature | Celsius |
| hum | Relative humidity | Percentage |
| obstacle | Flying Fish detection | 0 or 1 |
| light_room | Room light intensity | ADC 0-4095 |
| light_load | Load light intensity | ADC 0-4095 |
| motion | PIR motion detection | 0 or 1 |
| idle_sec | Time since the last detection from either sensor | Seconds |

Sensor data is collected every 2500 milliseconds.

The LDR values represent raw ADC readings rather than calibrated lux measurements.

The light_load feature provides an indication of the prototype load's lighting condition rather than directly measuring electrical power.

---

## 7. JSON Data Format

Sensor data is formatted as JSON before being transmitted through Serial and MQTT.

Example payload:

    {
        "temp": 28.5,
        "hum": 58,
        "obstacle": 1,
        "light_room": 4064,
        "light_load": 3221,
        "motion": 0,
        "idle_sec": 0
    }

In this example, the PIR sensor does not detect movement, but the Flying Fish sensor detects a nearby object. Therefore, idle_sec remains zero.

The existing JSON structure is maintained to preserve compatibility with the Machine Learning and dashboard components.

---

## 8. Energy Classification

VOLTRIX uses three energy classification labels.

| Label | Description |
|---|---|
| Hemat | Energy-efficient usage condition |
| Normal | Reasonable energy usage condition |
| Boros | Potentially wasteful energy usage condition |

### Expected Classification Scenarios

| PIR | Flying Fish | Load Condition | Expected Label |
|---|---|---|---|
| Detected | Not detected | OFF | Hemat |
| Not detected | Detected | OFF | Hemat |
| Detected | Detected | ON | Normal |
| Detected | Not detected | ON | Normal |
| Not detected | Detected | ON | Normal |
| Not detected | Not detected | OFF | Hemat |
| Not detected | Not detected | ON for an extended idle period | Boros |

These scenarios represent the intended system behavior.

Actual classification results depend on the trained Machine Learning model and the complete sensor input.

---

## 9. Operating Modes

The firmware provides two operating modes.

### COLLECT Mode

COLLECT mode is used for:

- Sensor testing.
- Real-time sensor monitoring.
- Dataset collection.
- Manual relay control.
- Serial JSON output.

Machine Learning predictions received in COLLECT mode are ignored.

### RUN Mode

RUN mode is used for:

- Real-time sensor acquisition.
- MQTT communication.
- Receiving Machine Learning predictions.
- Controlling LED indicators.
- Activating the buzzer.
- Displaying prediction results on the OLED.

The ESP32 starts in COLLECT mode by default.

---

## 10. Serial Commands

Serial communication uses a baud rate of 115200.

| Command | Shortcut | Description |
|---|---|---|
| COLLECT | C | Activate dataset collection mode |
| RUN | R | Activate Machine Learning mode |
| ON | O | Turn the relay on in COLLECT mode |
| OFF | F | Turn the relay off in COLLECT mode |

Example:

    COLLECT
    ON
    OFF
    RUN

The commands can be entered through the PlatformIO Serial Monitor.

---

## 11. MQTT Communication

VOLTRIX uses MQTT as the communication protocol between the ESP32, Machine Learning system, and dashboard.

| Parameter | Configuration |
|---|---|
| Protocol | MQTT |
| Default Port | 1883 |
| Client ID | VOLTRIX_ESP32 |
| Publish Interval | 2500 ms |

### Sensor Topic

    voltrix/LUCKYGIRLSYNDROME/sensor

The ESP32 publishes sensor data to this topic.

### Prediction Topic

    voltrix/LUCKYGIRLSYNDROME/prediction

The ESP32 subscribes to this topic to receive Machine Learning predictions.

Example prediction payload:

    {
        "label": "Normal"
    }

Wi-Fi credentials, MQTT broker configuration, and MQTT credentials are stored in the local secrets.h file.

All system components must use compatible broker settings and MQTT topics.

---

## 12. Actuator Output

Physical output indicators are controlled according to the received Machine Learning prediction.

| Prediction | Green LED | Yellow LED | Red LED | Buzzer |
|---|---|---|---|---|
| Hemat | ON | OFF | OFF | OFF |
| Normal | OFF | ON | OFF | OFF |
| Boros | OFF | OFF | ON | ON |

### Relay

The relay is used to control the prototype electrical load.

Manual relay control is available in COLLECT mode.

Automatic relay shutdown based on Machine Learning predictions is reserved for further development and validation.

---

## 13. OLED Display

The OLED display provides real-time system information.

Displayed information includes:

- Project name.
- Operating mode.
- Room temperature.
- Relative humidity.
- PIR motion status.
- Machine Learning prediction.

Example:

    VOLTRIX ENERGY
    --------------------
    MODE: RUN
    Temp: 28.5 C
    Hum: 58 %
    Motion: NO
    ML STATUS: Normal

---

## 14. Dataset

The existing VOLTRIX dataset contains 300 samples.

| Classification | Samples |
|---|---:|
| Hemat | 100 |
| Normal | 100 |
| Boros | 100 |
| Total | 300 |

Each sample contains seven sensor features and one classification label.

Dataset columns:

    temp,hum,obstacle,light_room,light_load,motion,idle_sec,label

The dataset was collected using the ESP32 and saved in CSV format using a Python serial data collection script.

The existing dataset is retained after the dual-sensor firmware update.

However, the dataset was collected before the updated idle_sec calculation was implemented. The contribution of the Flying Fish sensor to the existing Machine Learning model requires further validation.

---

## 15. Project Structure

    voltrix-lucky-girl-syndrome/
    |
    |-- data/
    |-- models/
    |-- python/
    |
    |-- firmware/
    |   |-- include/
    |   |   |-- secrets.example.h
    |   |   |-- secrets.h (local only)
    |   |
    |   |-- lib/
    |   |-- src/
    |   |   |-- main.cpp
    |   |
    |   |-- test/
    |   |-- .gitignore
    |   |-- platformio.ini
    |   |-- collect_dataset.py
    |   |-- voltrix_dataset.csv
    |   |-- README.md
    |
    |-- README.md

---

## 16. Software Requirements

- Visual Studio Code
- PlatformIO IDE
- Arduino Framework
- Python
- PySerial
- MQTT Broker
- Git

### PlatformIO Libraries

- DHT Sensor Library
- Adafruit Unified Sensor
- ArduinoJson
- PubSubClient
- U8g2

The required Arduino libraries are configured in platformio.ini.

---

## 17. Installation and Configuration

### Step 1: Clone the Repository

    git clone https://github.com/naoyaszu/voltrix-lucky-girl-syndrome.git

### Step 2: Open the Firmware Directory

    cd voltrix-lucky-girl-syndrome/firmware

    code .

### Step 3: Configure Credentials

For Windows PowerShell:

    Copy-Item include/secrets.example.h include/secrets.h

Edit secrets.h according to your network configuration.

Example:

    #ifndef SECRETS_H
    #define SECRETS_H

    #define WIFI_SSID "YOUR_WIFI_SSID"
    #define WIFI_PASSWORD "YOUR_WIFI_PASSWORD"

    #define MQTT_SERVER "YOUR_BROKER_IP"
    #define MQTT_PORT 1883

    #define MQTT_USERNAME "YOUR_MQTT_USERNAME"
    #define MQTT_PASSWORD "YOUR_MQTT_PASSWORD"

    #endif

Never upload the actual secrets.h file to GitHub.

### Step 4: Build Firmware

    pio run

### Step 5: Connect ESP32

Connect the ESP32 to the computer using a USB data cable.

Check the available serial ports:

    pio device list

### Step 6: Upload Firmware

    pio run --target upload

### Step 7: Open Serial Monitor

    pio device monitor -b 115200

---

## 18. Dataset Collection

Install PySerial:

    pip install pyserial

Configure the ESP32 COM port inside collect_dataset.py.

Example:

    PORT = "COM10"
    BAUD_RATE = 115200

Activate COLLECT mode and prepare the appropriate sensor and load conditions.

Close the PlatformIO Serial Monitor before running the collector.

Run:

    python collect_dataset.py

Select the classification label:

- 1: Hemat
- 2: Normal
- 3: Boros

Enter the desired number of samples.

The collected samples are saved to:

    voltrix_dataset.csv

The collector appends new samples to the existing CSV file.

---

## 19. Machine Learning Integration

The Machine Learning component is located in the python directory of the main repository.

The firmware integration workflow is:

1. ESP32 reads all sensor inputs.
2. Sensor data is formatted as JSON.
3. Sensor data is published through MQTT.
4. The Machine Learning system receives sensor data.
5. The trained model generates an energy classification.
6. The prediction is published through MQTT.
7. The ESP32 receives the prediction.
8. Physical output indicators respond to the prediction.
9. The dashboard displays sensor data and classification results.

To activate live prediction mode, enter:

    RUN

The firmware does not independently determine energy classification using manual sensor thresholds.

---

## 20. Testing and Validation

| Test | Expected Result |
|---|---|
| DHT11 test | Temperature and humidity are displayed |
| PIR test | Motion changes when movement is detected |
| Flying Fish test | Obstacle changes when an object is detected |
| LDR Room test | ADC value changes with room lighting |
| LDR Load test | ADC value changes with load lighting |
| Dual sensor test | Idle timer resets when either sensor detects |
| Relay test | Relay responds to ON and OFF commands |
| MQTT publish test | Sensor data reaches the broker |
| MQTT subscribe test | ESP32 receives prediction data |
| Hemat prediction | Green LED turns on |
| Normal prediction | Yellow LED turns on |
| Boros prediction | Red LED and buzzer turn on |
| OLED test | System information is displayed |
| Dashboard integration | Sensor data and predictions are updated |

The table describes expected test results. End-to-end validation must be performed using the physical ESP32, MQTT broker, trained model, and dashboard.

---

## 21. Troubleshooting

### ESP32 Not Detected

- Check the USB cable.
- Install the appropriate USB-to-Serial driver.
- Run pio device list.
- Check the selected COM port.

### Serial Port Access Denied

- Close other serial monitoring applications.
- Close the dataset collection script.
- Ensure only one application accesses the ESP32 serial port.

### Wi-Fi Connection Failed

- Check the Wi-Fi SSID and password.
- Use a compatible 2.4 GHz Wi-Fi network.
- Check the network availability.

### MQTT Connection Failed

- Verify the MQTT broker IP address.
- Verify the MQTT port.
- Check the MQTT username and password.
- Ensure the broker is running and accessible.
- Check firewall settings.

### Flying Fish Always Returns Zero

- Check the sensor wiring.
- Check the sensor output polarity.
- Adjust the sensor sensitivity if supported.
- Place an object within the sensor detection range.

### Linker Error: Cannot Find -lstdc++

If the following error occurs:

    ld.exe: cannot find -lstdc++

Check the installed PlatformIO ESP32 toolchain.

The development computer currently uses a custom linker path in platformio.ini as a workaround.

Other computers may require a different linker path or a corrected toolchain installation.

After adjusting the configuration, run:

    pio run -t clean

    pio run

---

## 22. Security

The following files should not be committed to GitHub:

- include/secrets.h
- .env
- .pio/
- Local build files
- Private API keys
- Private Wi-Fi credentials
- Private MQTT credentials

Use secrets.example.h as the public configuration template.

---

## 23. System Limitations

- PIR detects movement rather than continuous human presence.
- Flying Fish has a limited detection range.
- Flying Fish cannot distinguish humans from other objects.
- Dual-sensor detection provides an occupancy indication, not guaranteed human presence detection.
- LDR measurements are raw ADC readings.
- The system does not directly measure electrical power or actual electricity consumption.
- The existing Machine Learning dataset was collected before the dual-sensor update.
- The Machine Learning model has not been retrained using the updated dual-sensor idle time calculation.
- The contribution of the Flying Fish feature to classification performance requires further evaluation.
- Real-time MQTT communication depends on network availability.
- Automatic relay shutdown requires further development.
- End-to-end integration requires final validation.

---

## 24. Development Status

- [x] ESP32 firmware implementation
- [x] DHT11 sensor integration
- [x] PIR sensor integration
- [x] Flying Fish sensor integration
- [x] LDR sensor integration
- [x] Dual sensor detection logic
- [x] Idle time calculation
- [x] Serial JSON communication
- [x] Dataset collection script
- [x] Dataset containing 300 samples
- [x] Wi-Fi communication implementation
- [x] MQTT publish and subscribe implementation
- [x] LED indicator implementation
- [x] Buzzer implementation
- [x] OLED display implementation
- [x] Manual relay control
- [x] Firmware compilation on development PC
- [x] GitHub firmware integration
- [ ] Final MQTT integration testing
- [ ] Final Machine Learning integration testing
- [ ] Final dashboard integration testing
- [ ] Automatic relay shutdown
- [ ] Complete end-to-end system validation

---

## 25. Future Development

- Improve occupancy detection accuracy.
- Collect more diverse dual-sensor data.
- Retrain the Machine Learning model.
- Evaluate Flying Fish feature importance.
- Implement automatic relay shutdown.
- Improve Wi-Fi and MQTT reconnection handling.
- Implement offline Edge AI inference.
- Add electrical power measurement sensors.
- Improve system portability and scalability.

---

## 26. Team Contribution

The project is developed collaboratively by Team Lucky Girl Syndrome.

The firmware development focuses on:

- ESP32 programming.
- Hardware and sensor integration.
- Dual-sensor detection.
- Data acquisition.
- MQTT communication.
- Actuator control.
- Firmware testing.
- GitHub documentation.

---

## 27. Project Information

**Project:** VOLTRIX Smart Energy Classifier  
**Team:** Lucky Girl Syndrome  
**Program:** Samsung Innovation Campus Batch 8  
**Stage:** Stage 3 — Artificial Intelligence and IoT

Developed as an AI and IoT-based prototype for smart energy usage classification.
