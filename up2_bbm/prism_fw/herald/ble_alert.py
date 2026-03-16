"""HERALD V2 — 20-byte OOB packet system with dual-channel transmission.

Replaces the original 12-byte HERALD with:
  - 20-byte packed OOB format with CRC-16/CCITT
  - AES-128-GCM encryption for tamper-proof OOB
  - DualChannelTransmitter (UDP + simulated UART)
  - PredictiveAlertScheduler (rate-limited, priority-scheduled)
  - LastGaspEncoder (post-mortem capture)
"""
from __future__ import annotations
import struct
import socket
import os
import json
import time
from collections import deque
import heapq

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    _AES_AVAILABLE = True
except ImportError:
    _AES_AVAILABLE = False

# AES-128 device key — in real firmware: from hardware OTP fuse
DEVICE_KEY = bytes.fromhex('0123456789abcdef0123456789abcdef')

# 20-byte big-endian struct layout
OOB_FORMAT = '>BBHBBBHBBHBBBHH'

# Keep backward-compat alias expected by PRISMEngine __init__
HERALDTransmitter = None  # replaced below after class definition


class SMBusAlertSimulator:
    """Simulates SMBus/I2C BMC alerts for enterprise environments."""

    SEVERITY_MAP = {
        'NORMAL': 0,
        'ELEVATED': 1,
        'ACTIVE': 2,
        'AGGRESSIVE': 3,
        'RETIRE': 4,
    }

    def __init__(self):
        self._log = []

    def send_alert(self, block_id: int, ampe_state: str, pattern: str) -> dict:
        sev = self.SEVERITY_MAP.get(ampe_state, 0)
        entry = {
            'channel': 'SMBus/I2C',
            'bmc_addr': '0x48',
            'block_id': block_id,
            'severity_code': sev,
            'severity_label': ['INFO', 'WARNING', 'CRITICAL', 'CRITICAL', 'FATAL'][sev],
            'pattern': pattern,
            'timestamp': time.time(),
        }
        self._log.append(entry)
        return entry

    def get_log(self, n=20) -> list:
        return self._log[-n:]


def crc16_ccitt(data: bytes) -> int:
    """CRC-16/CCITT — init=0xFFFF, poly=0x1021, no reflection."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def pack_oob(
    pkt_type: int,
    seq: int,
    block_id: int,
    risk_float: float,
    tier: int,
    phase: int,
    pe: int,
    top_sig: int,
    sig_wt_float: float,
    ctf: int,
    ldpc_rate: int,
    temp: int,
    ber_float: float,
    ci_float: float,
) -> bytes:
    """Pack all fields into a 20-byte OOB packet with trailing CRC-16."""
    risk_u8 = max(0, min(255, int(risk_float * 255)))
    sig_wt_u8 = max(0, min(255, int(sig_wt_float * 255)))
    ber_u8 = max(0, min(255, int(ber_float * 1e7)))
    ci_u16 = max(0, min(65535, int(ci_float * 65535)))

    # Pack first 18 bytes (everything except CRC)
    payload = struct.pack(
        '>BBHBBBHBBHBBBH',
        pkt_type & 0xFF,
        seq & 0xFF,
        block_id & 0xFFFF,
        risk_u8,
        tier & 0xFF,
        phase & 0xFF,
        pe & 0xFFFF,
        top_sig & 0xFF,
        sig_wt_u8,
        ctf & 0xFFFF,
        ldpc_rate & 0xFF,
        temp & 0xFF,
        ber_u8,
        ci_u16,
    )
    crc = crc16_ccitt(payload)
    return payload + struct.pack('>H', crc)


def encrypt_oob(plaintext: bytes, seq: int) -> bytes:
    """Encrypt OOB packet with AES-128-GCM.

    Nonce: 4-byte seq (big-endian) padded to 12 bytes.
    Returns: 12-byte nonce + ciphertext + 16-byte GCM tag.
    Total overhead: +28 bytes per packet.
    """
    if not _AES_AVAILABLE:
        return plaintext
    nonce = seq.to_bytes(4, 'big') + b'\x00' * 8
    ct = AESGCM(DEVICE_KEY).encrypt(nonce, plaintext, None)
    return nonce + ct


def decrypt_oob(payload: bytes) -> bytes | None:
    """Decrypt AES-128-GCM packet. Returns None if tampered."""
    if not _AES_AVAILABLE or len(payload) < 28:
        return payload
    nonce, ct = payload[:12], payload[12:]
    try:
        return AESGCM(DEVICE_KEY).decrypt(nonce, ct, None)
    except Exception:
        print('[HERALD] Decryption failed — packet may be tampered!')
        return None


class DualChannelTransmitter:
    """Transmits OOB packets over UDP and simulated UART (pty).

    Hardware BLE channel uses AES-128-GCM encryption.
    Dashboard UDP channel uses raw packets for debugging.
    """

    def __init__(self, udp_port: int = 5555):
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._udp_addr = ('127.0.0.1', udp_port)
        self._uart_fd = None
        self.uart_port = None
        self._alert_count = 0
        self._seq_counter = 0
        self.smbus = SMBusAlertSimulator()

        try:
            import pty as _pty
            master_fd, slave_fd = _pty.openpty()
            self.uart_port = os.ttyname(slave_fd)
            self._uart_fd = master_fd
            print(f'[HERALD] UART sim active on {self.uart_port}')
        except Exception:
            self._uart_fd = None
            print('[HERALD] UART sim unavailable (pty not supported), UDP-only mode')

    def send(self, packet: bytes, block_id: int | None = None,
             ampe_state: str = 'NORMAL', pattern_name: str = 'NORMAL') -> None:
        """Send packet over both channels. UART gets AES-GCM encrypted."""
        # Dashboard channel: raw packet
        try:
            self._sock.sendto(packet, self._udp_addr)
        except OSError:
            pass
        # Hardware BLE channel: AES-128-GCM encrypted
        self._seq_counter += 1
        encrypted_pkt = encrypt_oob(packet, self._seq_counter)
        if self._uart_fd is not None:
            try:
                os.write(self._uart_fd, encrypted_pkt)
            except OSError:
                pass
        self._alert_count += 1

        if block_id is not None and ampe_state in ('AGGRESSIVE', 'RETIRE'):
            self.smbus.send_alert(block_id, ampe_state, pattern_name)

    # Backward compat properties
    @property
    def alert_count(self) -> int:
        return self._alert_count

    def send_alert(self, R=0.0, alert_type=0x01, block_zone=0,
                   pe_cycles=0, temperature=45, flags=0) -> bool:
        """Backward-compatible alert method for PolicyEngine."""
        pkt = pack_oob(
            pkt_type=alert_type, seq=0, block_id=block_zone,
            risk_float=R, tier=alert_type, phase=0, pe=pe_cycles,
            top_sig=0, sig_wt_float=0.0, ctf=65535,
            ldpc_rate=0, temp=temperature, ber_float=0.0, ci_float=0.0,
        )
        self.send(pkt)
        return True

    def send_uart_frame(self, telemetry_snapshot: dict) -> None:
        """Backward-compatible UART frame method."""
        R = telemetry_snapshot.get('R', 0.0)
        block_id = telemetry_snapshot.get('block_id', 0)
        pkt = pack_oob(
            pkt_type=0x01, seq=0, block_id=block_id,
            risk_float=R, tier=0, phase=0, pe=0,
            top_sig=0, sig_wt_float=0.0, ctf=65535,
            ldpc_rate=0, temp=40, ber_float=0.0, ci_float=0.0,
        )
        self.send(pkt)

    def close(self) -> None:
        if self._sock:
            self._sock.close()
            self._sock = None


class PredictiveAlertScheduler:
    """Priority-scheduled, rate-limited OOB alert evaluator."""

    def __init__(self, transmitter: DualChannelTransmitter):
        self.transmitter = transmitter
        self._queue: list = []  # heapq
        self._rate: dict[int, deque] = {}
        self._seq = 0
        self._prev_phase: dict[int, int] = {}
        self._prev_top_sig: dict[int, int] = {}

    def evaluate(
        self,
        block_id: int,
        R: float,
        R_lo: float,
        R_hi: float,
        ampe_tier: int,
        beta_phase: int,
        pe: int,
        top_sig: int,
        sig_wt: float,
        ctf: int,
        ldpc_rate: int,
        temp: int,
        ber: float,
        prev_tier: int,
        ldpc_sat: bool = False,
    ) -> None:
        ci_width = R_hi - R_lo
        triggers: list[tuple[int, int]] = []

        # Tier escalation
        if ampe_tier != prev_tier and ampe_tier >= 2:
            triggers.append((3, 0x02))
        # Wide CI
        if ci_width > 0.30:
            triggers.append((2, 0x02))
        # LDPC saturation
        if ldpc_sat:
            triggers.append((3, 0x02))
        # Beta phase transition to WEAR_OUT
        if beta_phase == 2 and self._prev_phase.get(block_id, beta_phase) < 2:
            triggers.append((3, 0x02))
        # Top signal change
        if top_sig != self._prev_top_sig.get(block_id, top_sig):
            triggers.append((1, 0x02))

        self._prev_phase[block_id] = beta_phase
        self._prev_top_sig[block_id] = top_sig

        for priority, pkt_type in triggers:
            if self._rate_ok(block_id):
                self._seq = (self._seq + 1) & 0xFF
                pkt = pack_oob(
                    pkt_type, self._seq, block_id, R, ampe_tier,
                    beta_phase, pe, top_sig, sig_wt, ctf,
                    ldpc_rate, temp, ber, ci_width,
                )
                heapq.heappush(self._queue, (-priority, time.time(), pkt))

        # Drain queue
        while self._queue:
            _, _, pkt = heapq.heappop(self._queue)
            self.transmitter.send(pkt)

    def _rate_ok(self, block_id: int) -> bool:
        """Sliding 1-second window rate limiter — max 10 events/sec per block."""
        now = time.time()
        if block_id not in self._rate:
            self._rate[block_id] = deque()
        q = self._rate[block_id]
        while q and q[0] < now - 1.0:
            q.popleft()
        if len(q) >= 10:
            return False
        q.append(now)
        return True


class LastGaspEncoder:
    """Encodes and logs post-mortem last-gasp OOB packets."""

    LOG_FILE = 'last_gasp_log.json'

    def encode(
        self,
        block_id: int,
        R: float,
        tier: int,
        phase: int,
        pe: int,
        top_sig: int,
        sig_wt: float,
        ldpc_rate: int,
        temp: int,
        ber: float,
        ci_width: float,
        beta_float: float,
        tfe_vector_10: list,
        cause_code: int,
        transmitter: DualChannelTransmitter,
    ) -> bytes:
        """Build and transmit a last-gasp packet, log to JSON."""
        packet = pack_oob(
            pkt_type=0x03, seq=0xFF, block_id=block_id,
            risk_float=R, tier=tier, phase=phase, pe=pe,
            top_sig=top_sig, sig_wt_float=sig_wt, ctf=0,
            ldpc_rate=ldpc_rate, temp=temp, ber_float=ber,
            ci_float=ci_width,
        )
        transmitter.send(packet)

        record = {
            'timestamp': time.time(),
            'block_id': block_id,
            'weibull_beta': beta_float,
            'cause_code': cause_code,
            'tfe_vector': [max(0, min(255, int(s * 255))) for s in (tfe_vector_10 or [])[:10]],
            'pe_cycles': pe,
            'R_at_death': R,
        }
        try:
            with open(self.LOG_FILE, 'a') as f:
                f.write(json.dumps(record) + '\n')
        except OSError:
            pass

        return packet


# Backward-compat: allow `from prism_fw.herald.ble_alert import HERALDTransmitter`
HERALDTransmitter = DualChannelTransmitter
