from __future__ import annotations

import os
import sys


_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)


def test_logic_optimizer_reduces_cost_and_preserves_equivalence():
    from prism_fw.logic_optimizer.bdd_verifier import BDDVerifier
    from prism_fw.logic_optimizer.hybrid_minimizer import HybridMinimizer

    expr = "(A & B & C) | (A & B & D)"
    opt = HybridMinimizer().optimize(expr)

    optimized = opt["optimized_expression"]
    assert "A" in optimized and "B" in optimized
    assert opt["after_cost"]["estimated_cpu_cycles"] <= opt["before_cost"]["estimated_cpu_cycles"]

    verifier = BDDVerifier()
    assert verifier.equivalent(expr, optimized)
