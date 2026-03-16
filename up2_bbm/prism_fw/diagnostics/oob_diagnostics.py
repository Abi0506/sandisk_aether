"""Secure out-of-band diagnostics (BLE/UART) transport module."""
from __future__ import annotations

import base64
import json
import time

from prism_fw.security.integrity_verifier import IntegrityVerifier
from prism_fw.security.key_sharing_manager import KeySharingManager
from prism_fw.security.telemetry_encryptor import TelemetryEncryptor


class OOBDiagnostics:
    """Encrypts diagnostics snapshots and transmits via UART/BLE fallback paths."""

    def __init__(self, transmitter=None, n_shares: int = 5, threshold: int = 3):
        self._transmitter = transmitter
        self._integrity = IntegrityVerifier()
        self._encryptor = TelemetryEncryptor()
        self._keys = KeySharingManager()
        self._shares = self._keys.split_key(self._encryptor.key, n_shares=n_shares, threshold=threshold)
        self._threshold = threshold
        self._history: list[dict] = []

    def retrieve_diagnostic_snapshot(
        self,
        smart_metrics: dict,
        ecc_stats: dict,
        bbt_stats: dict,
        predictive_health: dict,
    ) -> dict:
        payload = {
            "timestamp": time.time(),
            "smart_metrics": dict(smart_metrics or {}),
            "ecc_statistics": dict(ecc_stats or {}),
            "bad_block_table": dict(bbt_stats or {}),
            "predictive_health_score": dict(predictive_health or {}),
        }
        payload["sha256"] = self._integrity.digest(payload)
        return payload

    def send_health_report(self, snapshot: dict, prefer_channel: str = "BLE") -> dict:
        digest = snapshot.get("sha256") or self._integrity.digest(snapshot)
        secure_payload = {"digest": digest, "body": snapshot}
        blob = json.dumps(secure_payload, separators=(",", ":")).encode("utf-8")
        encrypted = self._encryptor.encrypt(blob, aad=b"AETHER_DIAG")

        packet = {
            "timestamp": time.time(),
            "channel": prefer_channel,
            "transport": "OOB",
            "cipher": "AES-256-GCM",
            "integrity": digest,
            "payload_b64": base64.b64encode(encrypted).decode("ascii"),
            "shares_required": self._threshold,
            "shares_available": len(self._shares),
        }

        self._transmit(packet, prefer_channel)
        self._history.append(packet)
        if len(self._history) > 300:
            self._history = self._history[-300:]
        return packet

    def get_security_status(self) -> dict:
        return {
            "events": len(self._history),
            "latest": self._history[-1] if self._history else None,
            "shares_required": self._threshold,
            "shares_available": len(self._shares),
            "encryption": "AES-256-GCM",
        }

    def decrypt_report(self, payload_b64: str) -> dict:
        raw = base64.b64decode(payload_b64)
        clear = self._encryptor.decrypt(raw, aad=b"AETHER_DIAG")
        packet = json.loads(clear.decode("utf-8"))
        body = packet.get("body", {})
        digest = packet.get("digest", "")
        if not self._integrity.verify(body, digest):
            raise ValueError("diagnostic integrity verification failed")
        return body

    def _transmit(self, packet: dict, prefer_channel: str) -> None:
        if self._transmitter is None:
            return

        encoded = json.dumps(packet, separators=(",", ":")).encode("utf-8")
        # BLE path uses generic OOB send.
        if prefer_channel.upper() == "BLE":
            try:
                self._transmitter.send(encoded, ampe_state="NORMAL", pattern_name="SECURE_DIAG")
                return
            except Exception:
                pass

        # UART fallback path.
        try:
            self._transmitter.send_uart_frame({"R": 0.0, "block_id": 0})
            self._transmitter.send(encoded, ampe_state="NORMAL", pattern_name="SECURE_DIAG")
        except Exception:
            pass
