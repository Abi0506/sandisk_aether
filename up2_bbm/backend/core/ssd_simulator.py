"""Compatibility adapter for legacy SSD simulator imports.

This maps SSDSimulator to the existing FTLSimulator implementation.
"""
from __future__ import annotations

from ftl.ftl_simulator import FTLSimulator


class SSDSimulator(FTLSimulator):
    """Backward-compatible alias of FTLSimulator."""

