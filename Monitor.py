import time
import json
import sys
from awsiot import mqtt_connection_builder
from awscrt import io, mqtt

ENDPOINT = "PASTE_ENDPOINT_HERE" # Paste your AWS IoT Core Endpoint (found in Settings)
CLIENT_ID = "PASTE_THING_NAME_HERE" # Paste the exact AWS Thing Name for this device

PATH_TO_CERT = r"C:\aws_certs\YOUR_CERT_FILE.pem.crt" # Replace with the actual filename of your Device Certificate
PATH_TO_KEY = r"C:\aws_certs\YOUR_PRIVATE_KEY.key" # Replace with the actual filename of your Private Key
PATH_TO_ROOT = r"C:\aws_certs\AmazonRootCA1.pem" # Replace with the Root CA filename

DATA_TOPIC = "home/livingroom/temp"
CONTROL_TOPIC = "device/control"

STOP_FLAG = False

def on_message_received(topic, payload, **kwargs):
    global STOP_FLAG
    data = json.loads(payload.decode('utf-8'))

    if topic == CONTROL_TOPIC:
        command = data.get("command")
        
        if command == "MITIGATE_BLOCK":
            print("\n" + "!"*50)
            print(" [SYSTEM ALERT] REMOTE KILL SWITCH ACTIVATED")
            print(" STATUS: Laptop-Sensor has been shut down.")
            print(" ACTION: Monitor Station terminating session...")
            print("!"*50 + "\n")
            STOP_FLAG = True
            
        elif command == "STOP_SESSION":
            print("\n[INFO] Sensor has requested to end the session.")
            print("[INFO] Shutting down Monitor...")
            STOP_FLAG = True
            
        elif command == "UPDATE_FIRMWARE":
            print(f"\n[SYSTEM INFO] Firmware update initiated for sensors...")
        return

    if 'temp' in data:
        print(f"[NORMAL] {data['device']}: {data['temp']}°C")
        
    elif 'data' in data and data['data'] == "MALICIOUS_FLOOD_DATA":
        print(f"!!! WARNING: FLOOD PACKET DETECTED from {data.get('device', 'Unknown')} !!!")
        
    else:
        print(f"Received raw data: {data}")

def on_connection_interrupted(connection, error, **kwargs):
    print(f"Disconnected from AWS IoT: {error}")

def on_connection_resumed(connection, return_code, session_present, **kwargs):
    print(f"Reconnected to AWS IoT! Resuming...")

event_loop_group = io.EventLoopGroup(1)
host_resolver = io.DefaultHostResolver(event_loop_group)
client_bootstrap = io.ClientBootstrap(event_loop_group, host_resolver)

mqtt_connection = mqtt_connection_builder.mtls_from_path(
    endpoint=ENDPOINT,
    cert_filepath=PATH_TO_CERT,
    pri_key_filepath=PATH_TO_KEY,
    client_bootstrap=client_bootstrap,
    ca_filepath=PATH_TO_ROOT,
    client_id=CLIENT_ID,
    clean_session=False,
    keep_alive_secs=6,
    on_connection_interrupted=on_connection_interrupted,
    on_connection_resumed=on_connection_resumed
)

print(f"Connecting to AWS IoT as {CLIENT_ID}...")

try:
    connect_future = mqtt_connection.connect()
    connect_future.result()
    
    print("Connected!")
    print(f"Listening on Data Channel:    '{DATA_TOPIC}'")
    print(f"Listening on Command Channel: '{CONTROL_TOPIC}'")

    subscribe_future_1, packet_id_1 = mqtt_connection.subscribe(
        topic=DATA_TOPIC,
        qos=mqtt.QoS.AT_LEAST_ONCE,
        callback=on_message_received
    )
    subscribe_future_1.result()

    subscribe_future_2, packet_id_2 = mqtt_connection.subscribe(
        topic=CONTROL_TOPIC,
        qos=mqtt.QoS.AT_LEAST_ONCE,
        callback=on_message_received
    )
    subscribe_future_2.result()

    while not STOP_FLAG:
        time.sleep(1)

    print("Closing connection...")
    mqtt_connection.disconnect()
    print("Monitor Session Terminated.")
    sys.exit(0)

except Exception as e:
    print(f"Failed to connect: {e}")
    sys.exit(1)