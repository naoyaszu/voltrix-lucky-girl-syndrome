
# VOLTRIX Smart Energy Classifier - Firmware

Samsung Innovation Campus Batch 8 - Stage 3

## Overview

The ESP32 firmware is responsible for sensor acquisition,
data collection, MQTT communication, and actuator control
based on Machine Learning predictions.

## Hardware Components

| Component | GPIO |
|---|---|
| ESP32 Dev Module | Main Controller |
| DHT11 | 4 |
| PIR Motion Sensor | 27 |
| Flying Fish Sensor | 14 |
| LDR Room | 33 |
| LDR Load | 34 |
| Relay | 26 |
| Red LED | 19 |
| Yellow LED | 32 |
| Green LED | 5 |
| Buzzer | 13 |
| OLED SDA | 21 |
| OLED SCL | 22 |

## Project Structure

- src/main.cpp: Main firmware program
- include/secrets.example.h: Configuration template
- platformio.ini: PlatformIO configuration
- collect_dataset.py: Dataset collection script
- voltrix_dataset.csv: Collected sensor dataset

## Sensor Features

The firmware collects seven input features:

- temp
- hum
- obstacle
- light_room
- light_load
- motion
- idle_sec

The collected dataset contains 300 samples across
three classification labels: Hemat, Normal, and Boros.

## Operating Modes

### COLLECT Mode

Used for sensor data acquisition and dataset collection.
The relay can be controlled manually.

### RUN Mode

Used for live Machine Learning integration.
The ESP32 receives prediction labels through MQTT
and controls the output indicators.

## Serial Commands

| Command | Function |
|---|---|
| COLLECT | Activate data collection mode |
| RUN | Activate ML prediction mode |
| ON | Turn relay on in COLLECT mode |
| OFF | Turn relay off in COLLECT mode |

## MQTT Communication

Port: 1883

Sensor topic:
voltrix/LUCKYGIRLSYNDROME/sensor

Prediction topic:
voltrix/LUCKYGIRLSYNDROME/prediction

## Prediction Output

| Prediction | LED | Buzzer |
|---|---|---|
| Hemat | Green | OFF |
| Normal | Yellow | OFF |
| Boros | Red | ON |

## Setup Instructions

1. Install Visual Studio Code and PlatformIO.
2. Open the firmware directory.
3. Copy include/secrets.example.h to include/secrets.h.
4. Configure WiFi and MQTT credentials.
5. Adjust the linker path in platformio.ini if required.
6. Connect the ESP32 using USB.

## Build

    pio run

## Upload

    pio run --target upload

## Serial Monitor

    pio device monitor -b 115200

## Dataset Collection

Install the Python serial library:

    pip install pyserial

Close the Serial Monitor and configure the COM port
inside collect_dataset.py.

Run:

    python collect_dataset.py

## Security

The secrets.h file contains private credentials
and must not be committed to GitHub.

## Development Status

- Sensor acquisition: Implemented
- Dataset collection: Implemented
- MQTT communication: Implemented
- ML prediction indicators: Implemented
- Firmware compilation: Successful on development PC
- Automatic relay control: Further development required
- End-to-end integration testing: Pending

## Team

Lucky Girl Syndrome
