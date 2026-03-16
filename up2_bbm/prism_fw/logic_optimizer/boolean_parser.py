"""Boolean expression parser for firmware policy optimization."""
from __future__ import annotations

import re


class BooleanParser:
    TOKEN_RE = re.compile(r"\s*([A-Za-z_][A-Za-z0-9_]*|\&|\||\!|\~|\(|\))")

    def parse(self, expression: str):
        tokens = self._tokenize(expression)
        output = []
        ops = []
        prec = {"!": 3, "~": 3, "&": 2, "|": 1}
        right_assoc = {"!", "~"}

        for token in tokens:
            if self._is_var(token):
                output.append(("var", token))
            elif token in prec:
                while ops and ops[-1] in prec and (
                    (token not in right_assoc and prec[ops[-1]] >= prec[token])
                    or (token in right_assoc and prec[ops[-1]] > prec[token])
                ):
                    self._pop_op(output, ops.pop())
                ops.append(token)
            elif token == "(":
                ops.append(token)
            elif token == ")":
                while ops and ops[-1] != "(":
                    self._pop_op(output, ops.pop())
                if not ops or ops[-1] != "(":
                    raise ValueError("unbalanced parentheses")
                ops.pop()
            else:
                raise ValueError(f"unknown token: {token}")

        while ops:
            op = ops.pop()
            if op == "(":
                raise ValueError("unbalanced parentheses")
            self._pop_op(output, op)

        if len(output) != 1:
            raise ValueError("invalid boolean expression")
        return output[0]

    def evaluate(self, ast, env: dict[str, int | bool]) -> bool:
        kind = ast[0]
        if kind == "var":
            return bool(env.get(ast[1], False))
        if kind == "not":
            return not self.evaluate(ast[1], env)
        if kind == "and":
            return self.evaluate(ast[1], env) and self.evaluate(ast[2], env)
        if kind == "or":
            return self.evaluate(ast[1], env) or self.evaluate(ast[2], env)
        raise ValueError(f"unsupported AST node: {kind}")

    def variables(self, ast) -> list[str]:
        out = set()

        def walk(node):
            if node[0] == "var":
                out.add(node[1])
                return
            if node[0] == "not":
                walk(node[1])
                return
            walk(node[1])
            walk(node[2])

        walk(ast)
        return sorted(out)

    def _tokenize(self, expression: str) -> list[str]:
        pos = 0
        tokens: list[str] = []
        while pos < len(expression):
            m = self.TOKEN_RE.match(expression, pos)
            if not m:
                raise ValueError(f"invalid token at position {pos}")
            tokens.append(m.group(1))
            pos = m.end()
        return tokens

    @staticmethod
    def _is_var(token: str) -> bool:
        return token[0].isalpha() or token[0] == "_"

    @staticmethod
    def _pop_op(stack: list, op: str) -> None:
        if op in ("!", "~"):
            if not stack:
                raise ValueError("missing operand for NOT")
            a = stack.pop()
            stack.append(("not", a))
            return
        if len(stack) < 2:
            raise ValueError(f"missing operands for {op}")
        b = stack.pop()
        a = stack.pop()
        stack.append(("and", a, b) if op == "&" else ("or", a, b))
