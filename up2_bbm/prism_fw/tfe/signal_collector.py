"""Signal Collector — collects 10 telemetry signals from NAND simulator and BBM tiers."""
from __future__ import annotations
import math
import sys
import os

# Ensure project root is importable
_project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)


class SignalCollector:
    """Collects 10 raw telemetry signals from NAND simulator and BBM tiers.

    Signals:
        S1  ECR  - Erase Count Ratio (erase_count / rated_pe)
        S2  ECD  - ECC bits corrected (from WLHM / block telemetry)
        S3  RDA  - Read Disturb Accumulator
        S4  PLD  - Program Latency Drift
        S5  VSI  - Vref Shift Index
        S6  TSS  - Thermal Stress Score (Arrhenius-based)
        S7  WLG  - Word-Line BER Gradient (stdev of per-WL health)
        S8  CMR  - CSBF Miss Rate
        S9  RGV  - RHB Growth Velocity
        S10 LID  - LDPC Iteration Depth
    """

    SIGNAL_NAMES = [
        'S1_ECR', 'S2_ECD', 'S3_RDA', 'S4_PLD', 'S5_VSI',
        'S6_TSS', 'S7_WLG', 'S8_CMR', 'S9_RGV', 'S10_LID',
    ]

    def __init__(self, nand_sim, bbm_tiers):
        """
        Args:
            nand_sim: NANDPhysicsModel instance from backend.core.nand_physics
            bbm_tiers: UP2BBM instance from backend.core.up2_bbm
        """
        self.nand_sim = nand_sim
        self.bbm = bbm_tiers
        self._thermal_accumulator: dict[int, float] = {}
        self._prev_bad_count: int = len(bbm_tiers.bad_blocks)
        self._prev_rhb_size: int = 0
        self._rhb_growth_history: list[int] = []

        # Try importing SLIM-LDPC for S10
        self._ldpc_codec = None
        try:
            from prism_fw.slim_ldpc.decoder import SLIMLDPCCodec
            self._ldpc_codec = SLIMLDPCCodec(mode="normal")
        except Exception:
            pass

    def collect(self, block_id: int) -> dict[str, float]:
        """Collect 10 raw telemetry signals for a given block.

        Args:
            block_id: Physical Block Address

        Returns:
            Dictionary mapping signal name to raw float value
        """
        block = self.nand_sim.blocks[block_id]

        # S1: ECR — Erase Count Ratio
        s1_ecr = block.pe_count / max(1, block.pe_max)

        # S2: ECD — ECC corrected bits (recent)
        s2_ecd = float(block.ecc_errors_recent)

        # S3: RDA — Read Disturb Accumulator
        s3_rda = float(block.read_count)

        # S4: PLD — Program Latency Drift (deviation from baseline 500µs)
        baseline_prog = 500.0
        if block.program_times:
            avg_prog = sum(block.program_times) / len(block.program_times)
            s4_pld = max(0.0, (avg_prog - baseline_prog) / baseline_prog)
        else:
            s4_pld = 0.0

        # S5: VSI — Vref Shift Index (based on physics model)
        vref_shift = -15.0 * (block.pe_count / max(1, block.pe_max)) ** 1.5
        s5_vsi = abs(vref_shift)

        # S6: TSS — Thermal Stress Score (Arrhenius: sum(max(0, T-60)*dt))
        # Simulated thermal profile based on block activity
        temp_estimate = 35.0 + 30.0 * (block.pe_count / max(1, block.pe_max))
        thermal_stress = max(0.0, temp_estimate - 60.0)
        if block_id not in self._thermal_accumulator:
            self._thermal_accumulator[block_id] = 0.0
        self._thermal_accumulator[block_id] += thermal_stress
        s6_tss = self._thermal_accumulator[block_id]

        # S7: WLG — Word-Line BER Gradient (stdev of per-WL health)
        wl_bitmap = self.bbm.wlhm.wl_index.get(block_id, 0xFFFFFFFF)
        wl_bits = [(wl_bitmap >> i) & 1 for i in range(32)]
        if sum(wl_bits) < 32:
            mean_wl = sum(wl_bits) / 32.0
            variance = sum((b - mean_wl) ** 2 for b in wl_bits) / 32.0
            s7_wlg = math.sqrt(variance)
        else:
            s7_wlg = 0.0

        # S8: CMR — CSBF Miss Rate
        if self.bbm.csbf.query_count > 0:
            s8_cmr = self.bbm.false_positives / max(1, self.bbm.csbf.query_count)
        else:
            s8_cmr = 0.0

        # S9: RGV — RHB Growth Velocity
        current_rhb_size = len(self.bbm.bad_blocks)
        growth = current_rhb_size - self._prev_bad_count
        self._rhb_growth_history.append(growth)
        if len(self._rhb_growth_history) > 100:
            self._rhb_growth_history = self._rhb_growth_history[-100:]
        s9_rgv = sum(self._rhb_growth_history) / max(1, len(self._rhb_growth_history))
        self._prev_bad_count = current_rhb_size

        # S10: LID — LDPC Iteration Depth
        s10_lid = 0.0
        if self._ldpc_codec is not None:
            try:
                s10_lid = self._ldpc_codec.get_last_iteration_depth()
            except Exception:
                s10_lid = 0.0

        return {
            'S1_ECR': s1_ecr,
            'S2_ECD': s2_ecd,
            'S3_RDA': s3_rda,
            'S4_PLD': s4_pld,
            'S5_VSI': s5_vsi,
            'S6_TSS': s6_tss,
            'S7_WLG': s7_wlg,
            'S8_CMR': s8_cmr,
            'S9_RGV': s9_rgv,
            'S10_LID': s10_lid,
        }
