"""Weibull NAND degradation model — physics-based block simulation.

Includes Arrhenius BER, WLHM wordline decay, and thermal drift.
"""
from __future__ import annotations
import numpy as np
from math import exp
from .nand_block import NANDBlock


class NANDPhysicsModel:
    def __init__(
        self,
        total_blocks: int = 1024,
        pe_max_tlc: int = 3000,
        factory_bad_rate: float = 0.015,
        weibull_k: float = 2.5,
        cluster_factor: float = 0.3,
        seed: int = 42,
        total_wordlines: int = 64,
    ):
        self.rng = np.random.RandomState(seed)
        self.total_blocks = total_blocks
        self.pe_max = pe_max_tlc
        self.weibull_k = weibull_k
        self.total_wordlines = total_wordlines
        self.up2_bbm_ref = None  # set externally by FTLSimulator
        self._wl_rng = np.random.RandomState(999)
        self.cluster_factor = cluster_factor

        # Create blocks
        blocks_per_zone = max(1, total_blocks // 4)
        self.blocks: list[NANDBlock] = [
            NANDBlock(pba=i, pe_max=pe_max_tlc, zone_id=i // blocks_per_zone)
            for i in range(total_blocks)
        ]

        # Inject factory bad blocks
        n_factory_bad = int(total_blocks * factory_bad_rate)
        factory_bad_indices = self.rng.choice(total_blocks, size=n_factory_bad, replace=False)
        for idx in factory_bad_indices:
            self.blocks[idx].is_factory_bad = True

        # Apply spatial clustering
        for idx in factory_bad_indices:
            if self.rng.random() < cluster_factor:
                for offset in range(-3, 4):
                    neighbor = idx + offset
                    if 0 <= neighbor < total_blocks and neighbor != idx:
                        # Elevated failure probability tracked via lower pe_max
                        if not self.blocks[neighbor].is_factory_bad:
                            self.blocks[neighbor].pe_max = max(
                                500, int(pe_max_tlc * 0.7 + self.rng.normal(0, 200))
                            )

    def perform_erase(self, block: NANDBlock) -> dict:
        block.pe_count += 1
        # Erase latency degradation model
        base_latency = 100.0  # microseconds
        wear_ratio = block.pe_count / block.pe_max
        latency = base_latency * (1 + 3.5 * (wear_ratio ** 2.1))
        noise = self.rng.normal(0, 0.05 * latency)
        block.last_erase_latency_us = max(50.0, latency + noise)

        # Thermal drift per erase cycle (bounded 30-75°C)
        block.temperature_c += self.rng.normal(0, 0.5)
        block.temperature_c = float(np.clip(block.temperature_c, 30.0, 75.0))

        # Weibull failure probability
        lam = block.pe_max * 0.63  # characteristic life
        failure_prob = 1 - exp(-((block.pe_count / lam) ** self.weibull_k))
        failed = self.rng.random() < failure_prob
        if failed:
            block.is_runtime_bad = True

        # WLHM wordline decay (activates tier 4)
        if self.up2_bbm_ref is not None:
            decay_count = max(1, int(wear_ratio * 10))
            for _ in range(decay_count):
                wl_id = int(self._wl_rng.randint(0, self.total_wordlines))
                decay = 1.0 - 0.001 * (1.0 + wear_ratio * 9)
                self.up2_bbm_ref.wlhm.decay_wordline(block.pba, wl_id, decay)

        # Read disturb resets on erase
        block.read_count = 0

        return {
            'pba': block.pba,
            'pe_count': block.pe_count,
            'latency': round(block.last_erase_latency_us, 2),
            'failed': failed,
        }

    def perform_read(self, block: NANDBlock) -> dict:
        block.read_count += 1

        # Arrhenius exponential BER model (replaces linear)
        BER_0 = 1e-6        # fresh cell baseline
        ALPHA = 3.5          # wear acceleration exponent
        BETA_T = 0.8         # Arrhenius temperature coefficient
        T_REF = 25.0         # reference temperature celsius

        wear_ratio = block.pe_count / block.pe_max
        T_celsius = block.temperature_c
        disturb_factor = (block.read_count / 10000) ** 1.2

        ber = (BER_0
               * np.exp(ALPHA * wear_ratio)
               * np.exp(BETA_T * (T_celsius - T_REF) / T_REF)
               * (1 + 5 * disturb_factor))
        ber = float(np.clip(ber, 1e-9, 1.0))

        page_bits = 131072  # 16KB page
        errors = int(self.rng.poisson(ber * page_bits))
        block.ecc_errors_recent = errors
        block.ecc_errors_total += errors

        # Vref shift
        vref_shift = -15 * (block.pe_count / block.pe_max) ** 1.5

        return {
            'pba': block.pba,
            'errors': errors,
            'ber': ber,
            'vref_shift': round(vref_shift, 3),
            'needs_soft_read': errors > 40,
            'temperature_c': round(T_celsius, 1),
        }

    def perform_program(self, block: NANDBlock) -> dict:
        base_time = 500.0  # microseconds
        wear_degradation = 1 + 2.0 * (block.pe_count / block.pe_max) ** 2
        prog_time = base_time * wear_degradation + self.rng.normal(0, 20)
        prog_time = max(100.0, prog_time)

        block.program_times.append(prog_time)
        if len(block.program_times) > 20:
            block.program_times = block.program_times[-20:]

        return {
            'pba': block.pba,
            'program_time_us': round(prog_time, 2),
        }

    def get_block_features(self, block: NANDBlock) -> list:
        """Returns 6-element normalized feature vector [0.0–1.0].

        Uses cached latency to avoid redundant physics computation.
        """
        # Cache: only recompute latency if PE count changed
        if block._cached_at_pe != block.pe_count:
            wear = block.pe_count / max(block.pe_max, 1)
            verify_loops = 5 + 50 * wear
            block._cached_latency_ns = (1.0 * verify_loops) * 1000
            block._cached_at_pe = block.pe_count

        vref_shift = -15 * (block.pe_count / block.pe_max) ** 1.5
        return [
            min(1.0, block.last_erase_latency_us / 500.0),               # F0
            min(1.0, block.avg_ecc_per_read / 100.0),                     # F1
            max(0.0, min(1.0, (vref_shift + 15) / 30.0)),                 # F2
            block.pe_count / block.pe_max,                                 # F3
            min(1.0, block.read_count / 50000.0),                         # F4
            min(1.0, block.program_time_deviation / 200.0),               # F5
        ]
