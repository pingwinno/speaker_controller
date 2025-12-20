import logging
import os
import paho.mqtt.client as mqtt
import speaker_comm

# Initialize Client (Remove v5/CallbackVersioning arguments)
# We use standard MQTTv3.1.1 which is most stable on embedded
mqttc = mqtt.Client(client_id="speaker")

log = logging.getLogger()

mqtt_url = os.environ.get('MQTT_URL', '127.0.0.1')
mqtt_port = int(os.environ.get('MQTT_PORT', 1883))

functions = {
    "/state": speaker_comm.change_state,
    "/volume": speaker_comm.set_volume,
    "/sw": speaker_comm.set_sw,
    "/bass": speaker_comm.set_bass,
    "/treble": speaker_comm.set_treble,
    "/balance": speaker_comm.set_balance,
    "/input": speaker_comm.set_input,
    "/get": speaker_comm.placeholder
}


# --- REWRITTEN CALLBACKS FOR PAHO V1.6 ---

def on_subscribe(client, userdata, mid, granted_qos):
    # v1.6 passes 'granted_qos' (list of ints), not 'reason_code_list' objects
    log.info(f"Subscribed with QoS: {granted_qos}")


def on_unsubscribe(client, userdata, mid):
    # v1.6 only passes 'mid'
    log.info(f"Unsubscribe completed (mid: {mid})")


def on_message(client, userdata, message):
    try:
        payload_str = message.payload.decode()
        log.debug(f"Incoming value {payload_str} for setting {message.topic}")

        if message.topic in functions:
            functions[message.topic](int(payload_str))

            # Send updated settings back
            # Note: v1.6 publish() returns a tuple or object, but logic is same
            mqttc.publish("/settings", payload=speaker_comm.get_settings().to_json(), qos=2)
        else:
            log.warning(f"Unknown topic: {message.topic}")

    except Exception as e:
        mqttc.publish("/error", payload="Request failed")
        log.exception(f"Request failed: {e}")


def on_connect(client, userdata, flags, rc):
    # v1.6 signature: (client, userdata, flags, rc)
    # rc is an integer: 0 = Success, others = Error
    if rc == 0:
        log.info("Connected to MQTT Broker!")
        for topic in functions:
            client.subscribe(topic)
            log.info(f"Subscribing to: {topic}")

        # Publish initial settings
        mqttc.publish("/settings", payload=speaker_comm.get_settings().to_json())
    else:
        log.error(f"Failed to connect, return code {rc}")


def on_publish(client, userdata, mid):
    # Removed 'reason_code', 'properties'
    log.debug(f"Message published (mid={mid})")


# -----------------------------------------

def placeholder(value):
    log.debug(value)


def get_client():
    return mqttc


def main():
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)s.%(msecs)03d - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # Attach callbacks
    mqttc.on_connect = on_connect
    mqttc.on_message = on_message
    mqttc.on_subscribe = on_subscribe
    mqttc.on_unsubscribe = on_unsubscribe
    mqttc.on_publish = on_publish

    # mqttc.user_data_set([]) # Not strictly needed in v1 if empty

    log.info(f"Connecting to MQTT broker at {mqtt_url}:{mqtt_port}...")

    try:
        mqttc.connect(mqtt_url, mqtt_port, 60)  # 60 = keepalive
        mqttc.loop_forever()
    except Exception as e:
        log.error(f"Fatal Error: {e}")


if __name__ == '__main__':
    main()