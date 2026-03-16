"""BDD-based logical equivalence verifier."""
from __future__ import annotations

from prism_fw.logic_optimizer.boolean_parser import BooleanParser


class BDDVerifier:
    def __init__(self):
        self._parser = BooleanParser()

    def equivalent(self, expr_a: str, expr_b: str) -> bool:
        ast_a = self._parser.parse(expr_a)
        ast_b = self._parser.parse(expr_b)
        vars_all = sorted(set(self._parser.variables(ast_a)) | set(self._parser.variables(ast_b)))
        bdd_a = self._build_bdd(ast_a, vars_all)
        bdd_b = self._build_bdd(ast_b, vars_all)
        return bdd_a == bdd_b

    def _build_bdd(self, ast, variables: list[str]):
        unique_table: dict[tuple[int, int, int], int] = {}
        memo: dict[tuple[int, tuple[tuple[str, bool], ...]], int] = {}
        # 0: False terminal, 1: True terminal

        def node_id(var_idx: int, env: dict[str, bool]) -> int:
            key = (var_idx, tuple(sorted(env.items())))
            if key in memo:
                return memo[key]

            if var_idx >= len(variables):
                val = self._parser.evaluate(ast, env)
                out = 1 if val else 0
                memo[key] = out
                return out

            var = variables[var_idx]
            env0 = dict(env)
            env1 = dict(env)
            env0[var] = False
            env1[var] = True
            low = node_id(var_idx + 1, env0)
            high = node_id(var_idx + 1, env1)

            if low == high:
                memo[key] = low
                return low

            signature = (var_idx, low, high)
            if signature not in unique_table:
                unique_table[signature] = len(unique_table) + 2
            memo[key] = unique_table[signature]
            return memo[key]

        return node_id(0, {})
