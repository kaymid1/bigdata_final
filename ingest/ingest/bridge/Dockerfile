FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir \
    --retries 10 --timeout 120 \
    --trusted-host pypi.org \
    --trusted-host files.pythonhosted.org \
    -r requirements.txt

COPY mqtt_to_kafka.py .

ENV KAFKA_BROKER=kafka:9092
ENV KAFKA_TOPIC=forest_sensors
ENV MQTT_BROKER=mqtt
ENV MQTT_PORT=1883
ENV MQTT_TOPIC=forest/sensor

CMD ["python", "-u", "mqtt_to_kafka.py"]