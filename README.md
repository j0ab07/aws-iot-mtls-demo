# AWS IoT Zero Trust Demo

A small two-device demo of Zero Trust ideas on **AWS IoT Core**, written in Python with the AWS IoT Device SDK v2.

* **`Sensor.py`** simulates an IoT device. It publishes temperature readings and can switch into a simulated flooding attack.
* **`Monitor.py`** is a separate station that watches the readings, flags flood packets and reacts to control commands.

```mermaid
flowchart LR
    S["Sensor.py<br/>own X.509 certificate"] -->|"home/livingroom/temp (mTLS)"| B["AWS IoT Core<br/>checks certificate, then policy"]
    B -->|"home/livingroom/temp (mTLS)"| M["Monitor.py<br/>own X.509 certificate"]
    O["Operator<br/>MQTT test client"] -->|"device/control"| B
    B -->|"device/control"| S
    B -->|"device/control"| M
```

## What it demonstrates

| Idea | How the demo shows it |
| :--- | :--- |
| Verify every device | Mutual TLS: each device has its own certificate and private key. There are no passwords. |
| Least privilege | One AWS IoT policy per device, limited to the client ID and topics it needs (`policies/`). |
| Encrypted transport | TLS between each device and AWS IoT Core. |
| Assume breach | Attack mode simulates a compromised sensor sending a packet about every 0.1 s. |
| Incident response | An operator publishes `MITIGATE_BLOCK` and both scripts shut down. |
| Device maintenance | `UPDATE_FIRMWARE` runs a simulated update: a message and a 3 second pause. No firmware is changed. |

## Setup

You need Python 3 and an AWS account.

```bash
pip install -r requirements.txt
```

1. In **AWS IoT Core > All devices > Things**, create two things: `Laptop-Sensor` and `Desktop-Monitor`.
2. Auto-generate a certificate for each one. Download the device certificate, the private key and `AmazonRootCA1.pem`, then activate the certificate.
3. Replace `REGION` and `ACCOUNT_ID` in copies of the two files in `policies/`. Create one AWS IoT policy from each and attach it to the matching certificate. Avoid an `iot:*` policy: it lets any device act as any other.
4. Put each device's files in a folder outside this repository, such as `C:\aws_certs\`.
5. At the top of each script, set `ENDPOINT` (AWS IoT Core > Settings), `CLIENT_ID` and the three certificate paths. `CLIENT_ID` must match the thing name exactly.

Do not commit your keys, certificates or edited endpoint.

## Run it

Start the monitor first, then the sensor. They can run on two machines or in two terminals.

```bash
python Monitor.py
```

```bash
python Sensor.py
```

Type a letter and press Enter in the sensor terminal:

| Key | Effect | Monitor shows |
| :--- | :--- | :--- |
| `n` | A reading every 3 seconds | `[NORMAL] Laptop-Sensor: 22.5°C` |
| `a` | A flood packet about every 0.1 seconds | `!!! WARNING: FLOOD PACKET DETECTED from Laptop-Sensor !!!` |
| `q` | Ends the session on both devices | `[INFO] Sensor has requested to end the session.` |

To send an operator command, open **AWS IoT Core > Test > MQTT test client** and publish to `device/control`:

```json
{ "command": "MITIGATE_BLOCK" }
```

```json
{ "command": "UPDATE_FIRMWARE" }
```

You can also run an **AWS IoT Device Defender** audit in the console to look for overly permissive policies. That is an AWS feature you turn on in your account; this repository contains no code for it.

## Local test results

The scripts were tested on Windows 11 with Python 3.13 and `awsiotsdk` 1.31.2, against a small local MQTT broker with throwaway certificates in place of AWS. The broker required client certificates and applied the actions and resources in `policies/`, but not the `Condition` blocks. It is not included here.

| Case | Result |
| :--- | :--- |
| Normal readings, flood, `q` | Messages reached the monitor and both scripts exited cleanly |
| `MITIGATE_BLOCK` during a flood | Both scripts shut down |
| `UPDATE_FIRMWARE` during a flood | The sensor paused, then returned to normal readings |
| No client certificate, or one from an untrusted CA | Connection refused |
| Broker certificate the device does not trust | The sensor refused to connect |
| Valid certificate with no policy | Connection refused |
| Sensor certificate using the monitor's client ID | Connection refused |
| Publishing to a topic the policy does not allow | Broker dropped the connection, and the message was not delivered |

These results cover the scripts, not AWS's own policy enforcement. The files in `policies/` have not yet been tested on AWS.

## Limitations

* **The kill switch relies on the device obeying it.** A compromised device could ignore `MITIGATE_BLOCK`. Real containment means deactivating the certificate or detaching its policy in AWS. The sensor's "Cloud has revoked access" message is part of the simulation.
* **An operator triggers the response.** Nothing in this repository detects the attack and responds automatically.
* **Flood detection is a label check.** The monitor looks for the text `MALICIOUS_FLOOD_DATA`. It does not measure message rate.
* **Encryption is not end to end.** AWS IoT Core decrypts and re-encrypts messages between the two devices.
* **The sensor can publish to `device/control`,** because `q` uses that topic. A compromised sensor could therefore send commands to the monitor. Separate command and status topics would fix this.
* **A blocked publish is not reported clearly.** The sensor shows a connection interruption and keeps printing "Publishing".

## Troubleshooting

| Error | Likely cause |
| :--- | :--- |
| `AWS_ERROR_MQTT_UNEXPECTED_HANGUP` | The certificate is inactive, the policy is missing, or `CLIENT_ID` does not match the thing name (it is case-sensitive). |
| `FileNotFoundError` | A certificate path is wrong. Windows may be hiding the real file extension. |

## Credits

Built with the [AWS IoT Device SDK v2 for Python](https://github.com/aws/aws-iot-device-sdk-python-v2). The two scripts are the original project code. Claude (Anthropic) was used to run the local tests, draft the files in `policies/` and revise this README.
