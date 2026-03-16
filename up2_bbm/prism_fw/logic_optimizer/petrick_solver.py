"""Petrick method style minimum-cover selector."""
from __future__ import annotations

from itertools import combinations


class PetrickSolver:
    def solve(self, implicant_to_minterms: dict[tuple[int, int], set[int]], required_minterms: set[int]) -> list[tuple[int, int]]:
        implicants = list(implicant_to_minterms.keys())
        if not required_minterms:
            return []

        for size in range(1, len(implicants) + 1):
            best = None
            for combo in combinations(implicants, size):
                covered = set()
                literal_cost = 0
                for imp in combo:
                    covered |= implicant_to_minterms[imp]
                    _v, mask = imp
                    literal_cost += 64 - bin(mask).count("1")
                if required_minterms.issubset(covered):
                    score = (size, literal_cost)
                    if best is None or score < best[0]:
                        best = (score, list(combo))
            if best is not None:
                return best[1]

        return implicants
