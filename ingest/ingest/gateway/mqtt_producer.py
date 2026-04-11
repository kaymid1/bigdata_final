import time
import json
import random
import os
import paho.mqtt.client as mqtt

# Config từ environment
MQTT_BROKER = os.getenv("MQTT_BROKER", "test.mosquitto.org")
MQTT_PORT = int(os.getenv("MQTT_PORT", 1883))
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "forest/sensor")
SENSOR_ID = os.getenv("SENSOR_ID", "sensor-01")

client = mqtt.Client(SENSOR_ID)
client.connect(MQTT_BROKER, MQTT_PORT)

while True:
    data = {
        "sensor_id": SENSOR_ID,
        "temperature": round(random.uniform(20, 35), 2),
        "humidity": round(random.uniform(40, 80), 2),
        "timestamp": time.time()
    }
    payload = json.dumps(data)
    client.publish(MQTT_TOPIC, payload)
    print(f"Published: {payload}")
    time.sleep(2)