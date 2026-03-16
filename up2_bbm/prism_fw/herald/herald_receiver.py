"""HERALD Receiver — demo receiver for BLE simulation alerts.

Listens on UDP 127.0.0.1:5555, decodes 12-byte BLE simulation packets,
prints colored console alerts, and writes to herald_alerts.json.
"""
from __future__ import annotations
import socket
import struct
import json
import time
import os


ALERT_TYPE_NAMES = {
    0x01: 'ELEVATED',
    0x02: 'MIGRATION',
    0x03: 'AGGRESSIVE',
    0x04: 'URGENT_RETIRE',
}

ALERT_COLORS = {
    0x01: '\033[93m',  # Yellow
    0x02: '\033[96m',  # Cyan
    0x03: '\033[91m',  # Red
    0x04: '\033[95m',  # Magenta
}

RESET = '\033[0m'


def decode_alert(data: bytes) -> dict | None:
    """Decode a 12-byte HERALD BLE payload.

    Returns:
        Decoded alert dict, or None if invalid
    """
    if len(data) < 12:
        return None

    device_id, risk_byte, alert_type, block_zone, pe_cycles, temp, flags = \
        struct.unpack('<IBBHHBB', data[:12])

    return {
        'device_id': device_id,
        'risk_score': round(risk_byte / 255.0, 3),
        'risk_byte': risk_byte,
        'alert_type': alert_type,
        'alert_name': ALERT_TYPE_NAMES.get(alert_type, f'UNKNOWN_0x{alert_type:02X}'),
        'block_zone': block_zone,
        'pe_cycles': pe_cycles,
        'temperature': temp,
        'flags': flags,
        'timestamp': time.time(),
    }


def run_receiver(
    host: str = '127.0.0.1',
    port: int = 5555,
    alerts_file: str = 'herald_alerts.json',
    max_alerts: int = 200,
) -> None:
    """Run the HERALD receiver loop.

    Listens for UDP packets, decodes, prints, and logs to JSON file.
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((host, port))
    sock.settimeout(1.0)

    print(f"HERALD Receiver listening on {host}:{port}")
    print("Waiting for BLE simulation alerts...\n")

    alerts: list[dict] = []
    # Load existing alerts if file exists
    if os.path.exists(alerts_file):
        try:
            with open(alerts_file, 'r') as f:
                alerts = json.load(f)
        except (json.JSONDecodeError, OSError):
            alerts = []

    try:
        while True:
            try:
                data, addr = sock.recvfrom(64)
                alert = decode_alert(data)
                if alert is None:
                    continue

                # Print colored console alert
                color = ALERT_COLORS.get(alert['alert_type'], '')
                print(f"{color}[HERALD] {alert['alert_name']} | "
                      f"Risk: {alert['risk_score']:.2f} | "
                      f"Zone: {alert['block_zone']} | "
                      f"PE: {alert['pe_cycles']} | "
                      f"Temp: {alert['temperature']}°C{RESET}")

                # Append to alerts list
                alerts.append(alert)
                if len(alerts) > max_alerts:
                    alerts = alerts[-max_alerts:]

                # Write to JSON file
                try:
                    with open(alerts_file, 'w') as f:
                        json.dump(alerts, f, indent=1)
                except OSError:
                    pass

            except socket.timeout:
                continue

    except KeyboardInterrupt:
        print("\nHERALD Receiver stopped.")
    finally:
        sock.close()


if __name__ == '__main__':
    run_receiver()
