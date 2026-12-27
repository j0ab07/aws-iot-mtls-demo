import time
import json
import random
import sys
import threading
from awsiot import mqtt_connection_builder
from awscrt import io, mqtt

ENDPOINT = "PASTE_ENDPOINT_HERE" # Paste your AWS IoT Core Endpoint (found in Settings)
CLIENT_ID = "PASTE_THING_NAME_HERE" # Paste the exact AWS Thing Name for this device

PATH_TO_CERT = r"C:\aws_certs\YOUR_CERT_FILE.pem.crt" # Replace with the actual filename of your Device Certificate
PATH_TO_KEY = r"C:\aws_certs\YOUR_PRIVATE_KEY.key" # Replace with the actual filename of your Private Key
PATH_TO_ROOT = r"C:\aws_certs\AmazonRootCA1.pem" # Replace with the Root CA filename

DATA_TOPIC = "home/livingroom/temp"
CONTROL_TOPIC = "device/control"

MODE = "WAITING"
SHUTDOWN_FLAG = False

def on_message_received(topic, payload, **kwargs):
    global MODE, SHUTDOWN_FLAG
    message = json.loads(payload.decode('utf-8'))
    command = message.get("command")
    
    if command == "STOP_SESSION":
        return

    print(f"\n[INCOMING COMMAND] Received: {command}")
    
    if command == "MITIGATE_BLOCK":
        print("!!! SECURITY ALERT: Cloud has revoked access. Shutting down... !!!")
        SHUTDOWN_FLAG = True
    elif command == "UPDATE_FIRMWARE":
        print(">>> Downloading Security Patch...")
        MODE = "UPDATING"
        time.sleep(3)
        print(">>> Rebooting...")
        MODE = "NORMAL"

def on_connection_interrupted(connection, error, **kwargs):
    print(f"\n[ALERT] Connection Interrupted: {error}")

def on_connection_resumed(connection, return_code, session_present, **kwargs):
    print(f"\n[INFO] Connection Resumed.")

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
    mqtt_connection.subscribe(topic=CONTROL_TOPIC, qos=mqtt.QoS.AT_LEAST_ONCE, callback=on_message_received)
except Exception as e:
    print(f"Failed to connect: {e}")
    sys.exit(1)

def user_input_loop():
    global MODE, SHUTDOWN_FLAG
    print("\n--- SIMULATION MENU ---")
    print("'n' = Normal Mode")
    print("'a' = Attack Mode")
    print("'q' = Stop Simulation (Both Devices)")
    print("-----------------------")
    print(">> Waiting for command...")
    
    while not SHUTDOWN_FLAG:
        user_in = input()
        if user_in == 'n':
            MODE = "NORMAL"
            print(">> Switched to NORMAL mode.")
        elif user_in == 'a':
            MODE = "ATTACK"
            print(">> WARNING: ATTACK mode active.")
        elif user_in == 'q':
            print(">> Sending shutdown signal to Monitor...")
            msg = {"command": "STOP_SESSION"}
            mqtt_connection.publish(topic=CONTROL_TOPIC, payload=json.dumps(msg), qos=mqtt.QoS.AT_LEAST_ONCE)
            time.sleep(1)
            
            SHUTDOWN_FLAG = True 
            break

threading.Thread(target=user_input_loop, daemon=True).start()

try:
    while not SHUTDOWN_FLAG:
        if MODE == "NORMAL":
            t_val = round(random.uniform(20.0, 25.0), 1)
            msg = {"device": CLIENT_ID, "temp": t_val}
            print(f"[NORMAL] Publishing: {msg}")
            mqtt_connection.publish(topic=DATA_TOPIC, payload=json.dumps(msg), qos=mqtt.QoS.AT_LEAST_ONCE)
            time.sleep(3)
        elif MODE == "ATTACK":
            msg = {"device": CLIENT_ID, "data": "MALICIOUS_FLOOD_DATA"}
            print(f"[ATTACK] FLOODING NETWORK...")
            mqtt_connection.publish(topic=DATA_TOPIC, payload=json.dumps(msg), qos=mqtt.QoS.AT_LEAST_ONCE)
            time.sleep(0.1)
        elif MODE == "WAITING" or MODE == "UPDATING":
            time.sleep(1)

    print("Main loop terminated.")
    mqtt_connection.disconnect()
    sys.exit(0)

except KeyboardInterrupt:
    print("Disconnecting...")
    mqtt_connection.disconnect()