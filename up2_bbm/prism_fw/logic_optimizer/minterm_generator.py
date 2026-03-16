"""Truth-table and minterm generation helpers."""
from __future__ import annotations

from prism_fw.logic_optimizer.boolean_parser import BooleanParser


class MintermGenerator:
    def __init__(self):
        self._parser = BooleanParser()

    def from_expression(self, expression: str) -> dict:
        ast = self._parser.parse(expression)
        variables = self._parser.variables(ast)
        rows = []
        minterms = []

        for bits in range(1 << len(variables)):
            env = {variables[i]: bool((bits >> i) & 1) for i in range(len(variables))}
            out = self._parser.evaluate(ast, env)
            rows.append((bits, 1 if out else 0))
            if out:
                minterms.append(bits)

        return {
            "variables": variables,
            "truth_table": rows,
            "minterms": minterms,
            "ast": ast,
        }
