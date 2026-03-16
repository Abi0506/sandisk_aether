"""Signal Normalizer — per-signal min-max normalization with fixed-point support."""
from __future__ import annotations


class SignalNormalizer:
    """Min-max normalization for each signal to [0,1].

    Bounds are derived from NAND datasheet specs and expected operational ranges.
    Supports both float and integer-compatible fixed-point (0-1000) output.
    """

    # Per-signal [min, max] bounds from NAND datasheet specs
    SIGNAL_BOUNDS: dict[str, tuple[float, float]] = {
        'S1_ECR': (0.0, 1.0),       # Erase Count Ratio: 0 to rated PE
        'S2_ECD': (0.0, 100.0),     # ECC corrected bits per read
        'S3_RDA': (0.0, 50000.0),   # Read disturb accumulator
        'S4_PLD': (0.0, 3.0),       # Program latency drift ratio
        'S5_VSI': (0.0, 15.0),      # Vref shift magnitude in mV
        'S6_TSS': (0.0, 5000.0),    # Thermal stress score (cumulative)
        'S7_WLG': (0.0, 0.5),       # Word-line BER gradient (stdev)
        'S8_CMR': (0.0, 0.1),       # CSBF miss rate
        'S9_RGV': (0.0, 5.0),       # RHB growth velocity
        'S10_LID': (0.0, 1.0),      # LDPC iteration depth ratio
    }

    @staticmethod
    def _clamp(value: float, lo: float, hi: float) -> float:
        if value < lo:
            return lo
        if value > hi:
            return hi
        return value

    def normalize(self, raw_signals: dict[str, float]) -> dict[str, float]:
        """Normalize raw signals to [0, 1] using per-signal bounds.

        Args:
            raw_signals: Dictionary of raw signal values

        Returns:
            Dictionary of normalized signal values in [0, 1]
        """
        result = {}
        for name, value in raw_signals.items():
            lo, hi = self.SIGNAL_BOUNDS.get(name, (0.0, 1.0))
            span = hi - lo
            if span == 0:
                result[name] = 0.0
            else:
                norm = (value - lo) / span
                result[name] = self._clamp(norm, 0.0, 1.0)
        return result

    def normalize_fixed_point(self, raw_signals: dict[str, float]) -> dict[str, int]:
        """Normalize raw signals to fixed-point [0, 1000] for integer-only firmware.

        All arithmetic uses multiply-by-1000 and integer division for
        fixed-point compatibility on resource-constrained controllers.

        Args:
            raw_signals: Dictionary of raw signal values

        Returns:
            Dictionary of normalized signal values as int in [0, 1000]
        """
        result = {}
        for name, value in raw_signals.items():
            lo, hi = self.SIGNAL_BOUNDS.get(name, (0.0, 1.0))
            span = hi - lo
            if span == 0:
                result[name] = 0
            else:
                # Integer-compatible: (value - lo) * 1000 // span
                val_shifted = int((value - lo) * 1000)
                norm_int = val_shifted * 1000 // int(span * 1000)
                if norm_int < 0:
                    norm_int = 0
                elif norm_int > 1000:
                    norm_int = 1000
                result[name] = norm_int
        return result
