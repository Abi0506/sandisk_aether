"""Feature extraction from NANDBlock telemetry."""
from __future__ import annotations
import numpy as np
from core.nand_block import NANDBlock
from core.nand_physics import NANDPhysicsModel


FEATURE_NAMES = [
    'F0_erase_lat', 'F1_avg_ecc', 'F2_vref_shift',
    'F3_pe_norm', 'F4_read_disturb', 'F5_prog_dev',
]


def extract_features(block: NANDBlock, physics: NANDPhysicsModel) -> list[float]:
    """Extract normalized 6-element feature vector for a block."""
    return physics.get_block_features(block)


def extract_features_batch(
    blocks: list[NANDBlock], physics: NANDPhysicsModel
) -> np.ndarray:
    """Extract feature matrix for all blocks."""
    return np.array([extract_features(b, physics) for b in blocks])
