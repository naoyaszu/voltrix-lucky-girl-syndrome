#if defined(ARDUINO) || __has_include(<Arduino.h>)
#include <Arduino.h>
#endif
#include <DHT.h>
#include <ArduinoJson.h>
#include <Wire.h>
#include <U8g2lib.h>
#include <WiFi.h>
#include <PubSubClient.h>
#include "secrets.h"

// ==========================================
// PIN CONFIGURATION
// ==========================================

#define DHT_PIN          4
#define DHT_TYPE         DHT11

#define PIR_PIN          27
#define FLYING_FISH_PIN  14

#define LDR_ROOM_PIN     33
#define LDR_LOAD_PIN     34

#define RELAY_PIN        26

#define LED_RED_PIN      19
#define LED_YELLOW_PIN   32
#define LED_GREEN_PIN    5

#define BUZZER_PIN       13

#define OLED_SDA         21
#define OLED_SCL         22

// ==========================================
// SYSTEM CONFIGURATION
// ==========================================

const unsigned long READ_INTERVAL = 2500;

unsigned long previousRead = 0;
unsigned long lastMotionTime = 0;
unsigned long lastMqttReconnectAttempt = 0;

bool relayState = false;

// ==========================================
// SYSTEM MODE
// ==========================================

enum SystemMode {
    MODE_COLLECT,
    MODE_RUN
};

SystemMode currentMode = MODE_COLLECT;
String predictionLabel = "Menunggu";
void resetMLOutput() {
    digitalWrite(LED_RED_PIN, LOW);
    digitalWrite(LED_YELLOW_PIN, LOW);
    digitalWrite(LED_GREEN_PIN, LOW);
    digitalWrite(BUZZER_PIN, LOW);
}


// ==========================================
// SENSOR AND DISPLAY OBJECTS
// ==========================================

DHT dht(DHT_PIN, DHT_TYPE);

U8G2_SSD1306_128X64_NONAME_F_HW_I2C oled(
    U8G2_R0,
    U8X8_PIN_NONE
);

// ==========================================
// WIFI AND MQTT
// ==========================================

WiFiClient espClient;
PubSubClient mqtt(espClient);

const char* mqtt_server = MQTT_SERVER;
const int mqttPort = MQTT_PORT;

const char* sensorTopic =
    "voltrix/LUCKYGIRLSYNDROME/sensor";

const char* predictionTopic =
    "voltrix/LUCKYGIRLSYNDROME/prediction";

// ==========================================
// RELAY CONTROL
// ==========================================

void setRelay(bool state) {

    relayState = state;

    // Relay active LOW
    digitalWrite(RELAY_PIN, relayState ? LOW : HIGH);

    Serial.print("Relay: ");
    Serial.println(relayState ? "ON" : "OFF");
}

// ==========================================
// ML OUTPUT CONTROL
// ==========================================

void applyPrediction(const char* label) {

    if (currentMode != MODE_RUN) {
        Serial.println("Prediksi diabaikan: MODE COLLECT.");
        return;
    }

    resetMLOutput();

    if (strcmp(label, "Hemat") == 0) {

        predictionLabel = "Hemat";
        digitalWrite(LED_GREEN_PIN, HIGH);
        digitalWrite(BUZZER_PIN, LOW);

    }
    else if (strcmp(label, "Normal") == 0) {

        predictionLabel = "Normal";
        digitalWrite(LED_YELLOW_PIN, HIGH);
        digitalWrite(BUZZER_PIN, LOW);

    }
    else if (strcmp(label, "Boros") == 0) {

        predictionLabel = "Boros";
        digitalWrite(LED_RED_PIN, HIGH);
        digitalWrite(BUZZER_PIN, HIGH);

    }
    else {

        Serial.println("Label prediksi tidak dikenal!");
        return;
    }

    Serial.print("Output ML diterapkan: ");
    Serial.println(label);
}

// ==========================================
// MODE CONTROL
// ==========================================

void setMode(SystemMode newMode) {

    if (currentMode == newMode) {
        Serial.println("Mode sudah aktif.");
        return;
    }

    currentMode = newMode;
    predictionLabel = "Menunggu";

    resetMLOutput();

    if (currentMode == MODE_RUN) {

        setRelay(false);

        Serial.println();
        Serial.println("================================");
        Serial.println("MODE BERUBAH: RUN");
        Serial.println("Menunggu prediksi ML...");
        Serial.println("================================");

    }
    else {

        Serial.println();
        Serial.println("================================");
        Serial.println("MODE BERUBAH: COLLECT");
        Serial.println("Relay manual tersedia.");
        Serial.println("================================");
    }
}

// ==========================================
// WIFI CONNECTION
// ==========================================

void connectWiFi() {

    Serial.print("Connecting to WiFi");

    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

    while (WiFi.status() != WL_CONNECTED) {
        delay(500);
        Serial.print(".");
    }

    Serial.println();
    Serial.println("WiFi connected!");

    Serial.print("ESP32 IP: ");
    Serial.println(WiFi.localIP());
}

// ==========================================
// MQTT CALLBACK
// ==========================================

void mqttCallback(
    char* topic,
    byte* payload,
    unsigned int length
) {

    String message;

    for (unsigned int i = 0; i < length; i++) {
        message += (char)payload[i];
    }

    Serial.print("ML Prediction: ");
    Serial.println(message);

    JsonDocument doc;

    DeserializationError error =
        deserializeJson(doc, message);

    if (error) {
        Serial.println("Gagal membaca prediksi ML!");
        return;
    }

    if (strcmp(topic, predictionTopic) != 0) {
        return;
    }

    const char* label = doc["label"];

    if (label == nullptr) {
        Serial.println("Label prediksi kosong!");
        return;
    }

    Serial.print("Label: ");
    Serial.println(label);

    applyPrediction(label);
}

// ==========================================
// MQTT CONNECTION
// ==========================================

void connectMQTT() {

    if (mqtt.connected()) {
        return;
    }

    Serial.print("Connecting to MQTT...");

    if (
        mqtt.connect(
            "VOLTRIX_ESP32",
            MQTT_USERNAME,
            MQTT_PASSWORD
        )
    ) {

        Serial.println("connected!");

        mqtt.subscribe(predictionTopic);

        Serial.println("Subscribed to prediction topic.");
    }
    else {

        Serial.print("failed, state: ");
        Serial.println(mqtt.state());
    }
}

// ==========================================
// OLED DISPLAY
// ==========================================

void showOLED(float temp, float hum, int motion) {

    oled.clearBuffer();
    oled.setFont(u8g2_font_5x8_tf);

    oled.drawStr(0, 8, "VOLTRIX ENERGY");
    oled.drawHLine(0, 11, 128);

    oled.setCursor(0, 21);
    oled.print("MODE: ");
    oled.print(currentMode == MODE_COLLECT ? "COLLECT" : "RUN");

    oled.setCursor(0, 31);
    oled.print("Temp: ");
    if (isnan(temp)) {
        oled.print("--");
    } else {
        oled.print(temp, 1);
    }
    oled.print(" C");

    oled.setCursor(0, 41);
    oled.print("Hum: ");
    if (isnan(hum)) {
        oled.print("--");
    } else {
        oled.print(hum, 1);
    }
    oled.print(" %");

    oled.setCursor(0, 51);
    oled.print("Motion: ");
    oled.print(motion == HIGH ? "YES" : "NO");

    oled.setCursor(0, 62);
    oled.print("ML STATUS: ");
    oled.print(currentMode == MODE_RUN ? predictionLabel : "-");

    oled.sendBuffer();
}

// ==========================================
// SERIAL COMMAND
// ==========================================


void executeSerialCommand(String command) {
    command.trim();
    command.toUpperCase();

    if (command == "R" || command == "RUN") {
        Serial.println("Mode RUN aktif!");
        setMode(MODE_RUN);
    }
    else if (command == "C" || command == "COLLECT") {
        Serial.println("Mode COLLECT aktif!");
        setMode(MODE_COLLECT);
    }
    else if (command == "O" || command == "ON") {
        if (currentMode == MODE_COLLECT) {
            setRelay(true);
        } else {
            Serial.println("Relay hanya bisa dikontrol di COLLECT");
        }
    }
    else if (command == "F" || command == "OFF") {
        if (currentMode == MODE_COLLECT) {
            setRelay(false);
        } else {
            Serial.println("Relay hanya bisa dikontrol di COLLECT");
        }
    }
    else {
        Serial.print("Perintah tidak dikenal: ");
        Serial.println(command);
    }
}

void checkSerialCommand() {
    static String command = "";
    static unsigned long lastInputTime = 0;

    while (Serial.available() > 0) {
        char c = Serial.read();

        if (c == '\n' || c == '\r') {
            if (command.length() > 0) {
                executeSerialCommand(command);
                command = "";
            }
            continue;
        }

        if (isPrintable(c)) {
            command += c;
            lastInputTime = millis();
        }
    }

    // Eksekusi jika tidak ada karakter baru selama 500 ms
    if (command.length() > 0 &&
        millis() - lastInputTime >= 500) {

        executeSerialCommand(command);
        command = "";
    }
}


// ==========================================
// SENSOR READING AND MQTT PUBLISH
// ==========================================

void collectSensorData() {

    JsonDocument doc;

    // DHT11
    float temp = dht.readTemperature();
    float hum = dht.readHumidity();

    if (!isnan(temp) && !isnan(hum)) {

        doc["temp"] = temp;
        doc["hum"] = hum;

    }
    else {

        doc["temp"] = nullptr;
        doc["hum"] = nullptr;

        Serial.println("WARNING: DHT11 gagal dibaca.");
    }

    
// PIR MOTION SENSOR
int motion = digitalRead(PIR_PIN);

// FLYING FISH SENSOR
int flyingFishRaw = digitalRead(FLYING_FISH_PIN);
int obstacle = (flyingFishRaw == LOW) ? 1 : 0;

// DUAL SENSOR DETECTION
bool presenceDetected = (motion == HIGH || obstacle == 1);

// Reset idle time jika salah satu sensor mendeteksi
if (presenceDetected) {
    lastMotionTime = millis();
}

// Hitung durasi tanpa deteksi
unsigned long idleSeconds =
    (millis() - lastMotionTime) / 1000;

// Kirim data sensor secara terpisah
doc["motion"] = motion;
doc["obstacle"] = obstacle;
doc["idle_sec"] = idleSeconds;


    // LDR
    int lightRoom = analogRead(LDR_ROOM_PIN);
    int lightLoad = analogRead(LDR_LOAD_PIN);

    doc["light_room"] = lightRoom;
    doc["light_load"] = lightLoad;

    // OLED
    showOLED(temp, hum, motion);

    // SERIAL OUTPUT
    serializeJson(doc, Serial);
    Serial.println();

    // MQTT PUBLISH
    if (mqtt.connected()) {

        char payload[512];

        size_t payloadLength = serializeJson(doc, payload, sizeof(payload));

        if (payloadLength >= sizeof(payload)) {
            Serial.println("Data sensor terlalu besar untuk dikirim ke MQTT!");
        } else {

        bool success = mqtt.publish(
            sensorTopic,
            payload
        );

        if (success) {
            Serial.println("Data sensor berhasil dikirim ke MQTT!");
        }
        else {
            Serial.println("Gagal mengirim data sensor ke MQTT!");
        }
        }
    }
}

// ==========================================
// SETUP
// ==========================================

void setup() {

    Serial.begin(115200);
    Serial.setTimeout(20);

    analogReadResolution(12);

    // SENSOR
    dht.begin();

    pinMode(PIR_PIN, INPUT);
    pinMode(FLYING_FISH_PIN, INPUT);

    pinMode(LDR_ROOM_PIN, INPUT);
    pinMode(LDR_LOAD_PIN, INPUT);

    // RELAY
    pinMode(RELAY_PIN, OUTPUT);
    digitalWrite(RELAY_PIN, HIGH);

    // LED
    pinMode(LED_RED_PIN, OUTPUT);
    pinMode(LED_YELLOW_PIN, OUTPUT);
    pinMode(LED_GREEN_PIN, OUTPUT);

    // BUZZER
    pinMode(BUZZER_PIN, OUTPUT);

    resetMLOutput();

    // OLED
    Wire.begin(OLED_SDA, OLED_SCL);
    oled.begin();

    oled.clearBuffer();
    oled.setFont(u8g2_font_ncenB08_tr);
    oled.drawStr(0, 25, "VOLTRIX");
    oled.drawStr(0, 45, "Initializing...");
    oled.sendBuffer();

    lastMotionTime = millis();

    // WIFI AND MQTT
    mqtt.setServer(mqtt_server, mqttPort);
    mqtt.setCallback(mqttCallback);
    mqtt.setBufferSize(512);

    Serial.println("Connecting to WiFi...");
    connectWiFi();

    Serial.println("Connecting to MQTT...");
    connectMQTT();

    // INITIAL MODE
    setMode(MODE_COLLECT);



    Serial.println();
    Serial.println("================================");
    Serial.println(" VOLTRIX SMART ENERGY CLASSIFIER");
    Serial.println(" MODE: COLLECT");
    Serial.println("================================");

    Serial.println("Serial command: COLLECT / RUN / ON / OFF");
    Serial.println("Waiting for sensor readings...");
}

// ==========================================
// MAIN LOOP
// ==========================================

void loop() {

    // WIFI RECONNECT
    if (WiFi.status() != WL_CONNECTED) {
        connectWiFi();
    }

    // MQTT RECONNECT
    if (!mqtt.connected()) {

        if (
            millis() - lastMqttReconnectAttempt >= 5000
        ) {

            lastMqttReconnectAttempt = millis();

            connectMQTT();
        }
    }
    else {

        mqtt.loop();
    }

    // SERIAL INPUT
    checkSerialCommand();

    // SENSOR INTERVAL
    unsigned long currentMillis = millis();

    if (
        currentMillis - previousRead >= READ_INTERVAL
    ) {

        previousRead = currentMillis;

        collectSensorData();
    }
}
