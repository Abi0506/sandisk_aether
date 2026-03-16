"""PRISM-to-Arduino Bridge — WebSocket predictions to serial for hardware demo.

Connects to the PRISM-FW WebSocket live-stream and forwards high-risk
block alerts to an Arduino Nano over serial (JSON newline-delimited).
"""
from __future__ import annotations
import asyncio
import json

try:
    import serial
    _HAS_SERIAL = True
except ImportError:
    _HAS_SERIAL = False

try:
    import websockets
    _HAS_WS = True
except ImportError:
    _HAS_WS = False

ARDUINO_PORT = 'COM3'  # Windows default; Linux: '/dev/ttyUSB0'
WS_URL = 'ws://localhost:8000/prism/ws/live-stream'
RISK_THRESHOLD = 0.50


async def bridge() -> None:
    """Main bridge loop: WS → Serial."""
    ser = None
    hw_mode = False

    if _HAS_SERIAL:
        try:
            ser = serial.Serial(ARDUINO_PORT, 115200, timeout=0.1)
            hw_mode = True
            print(f'[BRIDGE] Hardware mode active on {ARDUINO_PORT}')
        except Exception as e:
            print(f'[BRIDGE] Serial unavailable ({e}), simulation-only mode')
            ser = None
    else:
        print('[BRIDGE] pyserial not installed, simulation-only mode')

    if not _HAS_WS:
        print('[BRIDGE] websockets not installed, cannot connect')
        return

    print(f'[BRIDGE] Connecting to {WS_URL}...')
    async for ws in websockets.connect(WS_URL):
        try:
            print('[BRIDGE] Connected to PRISM-FW stream')
            async for msg in ws:
                try:
                    snap = json.loads(msg)
                except json.JSONDecodeError:
                    continue

                blocks = snap.get('blocks', [])
                for block in blocks:
                    r_val = block.get('R', 0)
                    if r_val < RISK_THRESHOLD:
                        continue

                    payload = {
                        't': 2,
                        'bid': block.get('block_id', 0) & 0xFFFF,
                        'r': int(r_val * 255),
                        'tier': block.get('ampe_tier', 0),
                        'ph': block.get('beta_phase', 1),
                        'pe': min(block.get('pe_cycles', 0), 65535),
                        'ts': block.get('top_signal_id', 0),
                        'ctf': min(int(block.get('cycles_to_failure', 65535)), 65535),
                        'lr': block.get('ldpc_rate_code', 0),
                        'tmp': int(block.get('temperature', 40)),
                    }
                    line = json.dumps(payload) + '\n'

                    if hw_mode and ser:
                        try:
                            ser.write(line.encode('utf-8'))
                        except Exception:
                            hw_mode = False
                            print('[BRIDGE] Serial write failed, disabling hw mode')

        except websockets.ConnectionClosed:
            print('[BRIDGE] WebSocket closed, reconnecting...')
            continue


if __name__ == '__main__':
    asyncio.run(bridge())
