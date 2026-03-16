"""Hybrid minimization engine (K-map for <=4 vars, QM for >=5 vars)."""
from __future__ import annotations

from prism_fw.lmcore.qm_minimizer import QMMinimizer
from prism_fw.logic_optimizer.boolean_parser import BooleanParser
from prism_fw.logic_optimizer.firmware_cost_model import FirmwareCostModel
from prism_fw.logic_optimizer.minterm_generator import MintermGenerator
from prism_fw.logic_optimizer.petrick_solver import PetrickSolver


class HybridMinimizer:
    def __init__(self):
        self._gen = MintermGenerator()
        self._parser = BooleanParser()
        self._cost = FirmwareCostModel()
        self._qm = QMMinimizer()
        self._petrick = PetrickSolver()

    def optimize(self, expression: str) -> dict:
        spec = self._gen.from_expression(expression)
        variables = spec["variables"]
        minterms = spec["minterms"]
        n_vars = len(variables)

        if n_vars <= 4:
            method = "kmap"
            implicants = self._kmap_minimize(minterms, n_vars)
        else:
            method = "quine_mccluskey"
            implicants = self._qm.minimize(minterms, dontcares=[], n_vars=n_vars)

        optimized = self._implicants_to_expr(implicants, variables)

        original_ast = self._parser.parse(expression)
        optimized_ast = self._parser.parse(optimized)
        before = self._cost.estimate(original_ast)
        after = self._cost.estimate(optimized_ast)

        return {
            "method": method,
            "input_expression": expression,
            "optimized_expression": optimized,
            "variables": variables,
            "operation_count": after["operation_count"],
            "logic_depth": after["logic_depth"],
            "estimated_cpu_cycles": after["estimated_cpu_cycles"],
            "before_cost": before,
            "after_cost": after,
            "implicants": [(v, m) for v, m in implicants],
        }

    def _kmap_minimize(self, minterms: list[int], n_vars: int) -> list[tuple[int, int]]:
        # Use canonical implicant generation, then Petrick exact cover for small var count.
        prime = self._qm.minimize(minterms, dontcares=[], n_vars=n_vars)
        required = set(minterms)
        coverage = {}
        for imp in prime:
            cov = set()
            v, m = imp
            for mt in required:
                if self._covers(v, m, mt, n_vars):
                    cov.add(mt)
            if cov:
                coverage[imp] = cov
        return self._petrick.solve(coverage, required)

    @staticmethod
    def _covers(val: int, mask: int, minterm: int, n_vars: int) -> bool:
        for bit in range(n_vars):
            if mask & (1 << bit):
                continue
            if ((val >> bit) & 1) != ((minterm >> bit) & 1):
                return False
        return True

    def _implicants_to_expr(self, implicants: list[tuple[int, int]], variables: list[str]) -> str:
        if not implicants:
            return "0"

        terms = []
        for val, mask in implicants:
            literals = []
            for bit, name in enumerate(variables):
                if mask & (1 << bit):
                    continue
                if (val >> bit) & 1:
                    literals.append(name)
                else:
                    literals.append(f"!{name}")
            if not literals:
                return "1"
            terms.append(" & ".join(literals))

        # Algebraic factoring for common literal prefixes.
        return self._factor_terms(terms)

    @staticmethod
    def _factor_terms(terms: list[str]) -> str:
        if len(terms) < 2:
            return terms[0]

        split_terms = [set(t.replace(" ", "").split("&")) for t in terms]
        common = set.intersection(*split_terms)
        if not common:
            return " | ".join(f"({t})" for t in terms)

        common_part = " & ".join(sorted(common))
        reduced = []
        for st in split_terms:
            rem = sorted(st - common)
            reduced.append(" & ".join(rem) if rem else "1")
        reduced_part = " | ".join(f"({r})" for r in reduced)
        return f"{common_part} & ({reduced_part})"
