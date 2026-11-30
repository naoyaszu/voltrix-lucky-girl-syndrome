"""Simulasi ESP32: publish data sensor ke MQTT untuk menguji dashboard tanpa hardware.
Pakai:  python publish_test.py  [host] [topic]
"""
import json, random, sys, time
import paho.mqtt.client as mqtt

host = sys.argv[1] if len(sys.argv) > 1 else "broker.hivemq.com"
topic = sys.argv[2] if len(sys.argv) > 2 else "voltrix/sensor"
try:
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
except AttributeError:
    c = mqtt.Client()
c.connect(host, 1883, 30); c.loop_start()
idle = 0
while True:
    motion = int(random.random() < 0.2)
    idle = 0 if motion else idle + 2
    load_on = idle < 200
    payload = {"temp": round(random.gauss(30, 1), 1), "hum": round(random.gauss(65, 4), 1),
               "light_room": int(random.gauss(2000, 200)), "light_load": int(random.gauss(3000 if load_on else 300, 100)),
               "motion": motion, "idle_sec": idle}
    c.publish(topic, json.dumps(payload)); print(payload); time.sleep(2)