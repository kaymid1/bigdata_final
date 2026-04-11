import json
import time
import os
from kafka import KafkaProducer, KafkaError
import paho.mqtt.client as mqtt

KAFKA_BROKER = os.getenv("KAFKA_BROKER", "kafka:9092")
KAFKA_TOPIC = os.getenv("KAFKA_TOPIC", "forest_sensors")
MQTT_BROKER = os.getenv("MQTT_BROKER", "test.mosquitto.org")
MQTT_PORT = int(os.getenv("MQTT_PORT", 1883))
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "forest/sensor")

# Kafka producer
while True:
    try:
        producer = KafkaProducer(
            bootstrap_servers=KAFKA_BROKER,
            value_serializer=lambda v: json.dumps(v).encode("utf-8")
        )
        print(f"[Bridge] Connected to Kafka broker at {KAFKA_BROKER}")
        break
    except KafkaError as e:
        print(f"[Bridge] Kafka connect failed: {e}. Retrying in 5s...")
        time.sleep(5)

# MQTT callbacks
def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print(f"[Bridge] Connected to MQTT broker {MQTT_BROKER}")
        client.subscribe(MQTT_TOPIC)
    else:
        print(f"[Bridge] MQTT connection failed with code {rc}")

def on_message(client, userdata, msg):
    try:
        data = json.loads(msg.payload.decode())
        producer.send(KAFKA_TOPIC, data)
        print(f"[Bridge] Forwarded to Kafka: {data}")
    except Exception as e:
        print(f"[Bridge] Failed to process message: {e}")

mqtt_client = mqtt.Client()
mqtt_client.on_connect = on_connect
mqtt_client.on_message = on_message

# Retry MQTT connect
while True:
    try:
        mqtt_client.connect(MQTT_BROKER, MQTT_PORT)
        print(f"[Bridge] Attempting MQTT connection to {MQTT_BROKER}:{MQTT_PORT}")
        break
    except Exception as e:
        print(f"[Bridge] MQTT connect failed: {e}. Retrying in 5s...")
        time.sleep(5)

# Start loop in background thread
mqtt_client.loop_start()
print("[Bridge] MQTT loop started")

# Keep container alive
try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    mqtt_client.loop_stop()
    print("[Bridge] Stopped")