"""Firmware policy expression cost model."""
from __future__ import annotations


class FirmwareCostModel:
    WEIGHTS = {
        "AND": 2,
        "OR": 1,
        "NOT": 3,
    }

    def estimate(self, ast) -> dict:
        ops = {"AND": 0, "OR": 0, "NOT": 0}
        depth = self._depth(ast, ops)
        cycles = (
            ops["AND"] * self.WEIGHTS["AND"]
            + ops["OR"] * self.WEIGHTS["OR"]
            + ops["NOT"] * self.WEIGHTS["NOT"]
        )
        return {
            "operation_count": int(sum(ops.values())),
            "logic_depth": int(depth),
            "estimated_cpu_cycles": int(cycles),
            "op_breakdown": ops,
        }

    def _depth(self, node, ops: dict[str, int]) -> int:
        kind = node[0]
        if kind == "var":
            return 0
        if kind == "not":
            ops["NOT"] += 1
            return 1 + self._depth(node[1], ops)
        if kind == "and":
            ops["AND"] += 1
            return 1 + max(self._depth(node[1], ops), self._depth(node[2], ops))
        if kind == "or":
            ops["OR"] += 1
            return 1 + max(self._depth(node[1], ops), self._depth(node[2], ops))
        raise ValueError(f"unknown node: {kind}")
