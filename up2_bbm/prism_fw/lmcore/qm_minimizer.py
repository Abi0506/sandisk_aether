"""Quine-McCluskey Logic Minimizer — PS-2 Integration.

Minimizes boolean expressions for health state machine transitions
and SLIM-LDPC encoder XOR logic.
"""
from __future__ import annotations
from itertools import combinations
from typing import Dict, List, Tuple


class QMMinimizer:
    """Quine-McCluskey logic minimization engine.

    Minimizes boolean functions given minterms and don't-cares.
    """

    def minimize(
        self, minterms: list[int], dontcares: list[int], n_vars: int
    ) -> list[tuple[int, int]]:
        """Minimize a boolean function using Quine-McCluskey algorithm.

        Args:
            minterms: List of minterm indices where function = 1
            dontcares: List of don't-care minterm indices
            n_vars: Number of boolean variables

        Returns:
            List of (value, mask) prime implicant pairs.
            mask bit = 1 means that variable is 'don't care' in the implicant.
        """
        all_terms = set(minterms) | set(dontcares)
        if not all_terms:
            return []

        # Step 1: Group by Hamming weight
        groups: dict[int, set[tuple[int, int]]] = {}
        for term in all_terms:
            weight = bin(term).count('1')
            groups.setdefault(weight, set()).add((term, 0))  # (value, mask)

        # Step 2: Iteratively merge pairs differing by exactly 1 bit
        prime_implicants: set[tuple[int, int]] = set()
        while groups:
            new_groups: dict[int, set[tuple[int, int]]] = {}
            used: set[tuple[int, int]] = set()
            weights = sorted(groups.keys())

            for i in range(len(weights) - 1):
                w1, w2 = weights[i], weights[i + 1]
                if w2 - w1 != 1:
                    continue
                for val1, mask1 in groups[w1]:
                    for val2, mask2 in groups[w2]:
                        if mask1 != mask2:
                            continue
                        diff = val1 ^ val2
                        # Must differ by exactly 1 bit (XOR is power of 2)
                        if diff != 0 and (diff & (diff - 1)) == 0:
                            new_val = val1 & val2
                            new_mask = mask1 | diff
                            new_weight = bin(new_val).count('1')
                            new_groups.setdefault(new_weight, set()).add(
                                (new_val, new_mask)
                            )
                            used.add((val1, mask1))
                            used.add((val2, mask2))

            # Unused terms are prime implicants
            for w, terms in groups.items():
                for t in terms:
                    if t not in used:
                        prime_implicants.add(t)

            groups = new_groups

        # Step 3: Select minimum cover (Petrick's method simplified)
        # Only cover essential minterms (not don't-cares)
        minterm_set = set(minterms)
        if not minterm_set:
            return list(prime_implicants)

        # Build coverage chart
        coverage: dict[tuple[int, int], set[int]] = {}
        for pi in prime_implicants:
            val, mask = pi
            covered = set()
            for mt in minterm_set:
                if self._covers(val, mask, mt, n_vars):
                    covered.add(mt)
            if covered:
                coverage[pi] = covered

        # Greedy minimum cover
        selected: list[tuple[int, int]] = []
        remaining = set(minterm_set)

        # First: select essential prime implicants
        for mt in list(remaining):
            covering_pis = [pi for pi, cov in coverage.items() if mt in cov]
            if len(covering_pis) == 1:
                pi = covering_pis[0]
                if pi not in selected:
                    selected.append(pi)
                    remaining -= coverage[pi]

        # Then: greedy cover remaining
        while remaining:
            best_pi = None
            best_count = 0
            for pi, cov in coverage.items():
                if pi in selected:
                    continue
                overlap = len(cov & remaining)
                if overlap > best_count:
                    best_count = overlap
                    best_pi = pi
            if best_pi is None:
                break
            selected.append(best_pi)
            remaining -= coverage[best_pi]

        return selected

    @staticmethod
    def _covers(val: int, mask: int, minterm: int, n_vars: int) -> bool:
        """Check if a prime implicant (val, mask) covers a minterm."""
        for bit in range(n_vars):
            if mask & (1 << bit):
                continue  # don't care
            if (val >> bit) & 1 != (minterm >> bit) & 1:
                return False
        return True

    def to_sop_string(self, implicants: list[tuple[int, int]], n_vars: int) -> str:
        """Convert prime implicants to Sum-of-Products string.

        Args:
            implicants: List of (value, mask) pairs
            n_vars: Number of variables

        Returns:
            Human-readable SOP expression like "A'B + AC + BC'"
        """
        if not implicants:
            return "0"

        var_names = [chr(ord('A') + i) for i in range(min(n_vars, 26))]
        terms = []

        for val, mask in implicants:
            literals = []
            for bit in range(n_vars):
                if mask & (1 << bit):
                    continue  # don't care
                name = var_names[bit] if bit < len(var_names) else f"x{bit}"
                if (val >> bit) & 1:
                    literals.append(name)
                else:
                    literals.append(f"{name}'")
            if not literals:
                return "1"  # all don't-care = tautology
            terms.append("".join(literals))

        return " + ".join(terms)

    def kmap_display(self, minterms: list[int], n_vars: int) -> str:
        """ASCII Karnaugh map display for n_vars <= 4.

        Args:
            minterms: List of minterm indices
            n_vars: Number of variables (max 4)

        Returns:
            ASCII grid string using Gray code ordering
        """
        if n_vars > 4:
            return "K-map display limited to 4 variables"

        minterm_set = set(minterms)

        if n_vars <= 2:
            gray_1 = [0, 1]
            rows = gray_1 if n_vars >= 1 else [0]
            cols = gray_1 if n_vars >= 2 else [0]
        elif n_vars == 3:
            rows = [0, 1]
            cols = [0, 1, 3, 2]  # Gray code: 00, 01, 11, 10
        else:  # n_vars == 4
            rows = [0, 1, 3, 2]  # Gray code
            cols = [0, 1, 3, 2]

        if n_vars <= 2:
            row_bits = 1 if n_vars >= 1 else 0
        elif n_vars == 3:
            row_bits = 1
        else:
            row_bits = 2
        col_bits = n_vars - row_bits

        lines = []
        # Header
        col_labels = [format(c, f'0{col_bits}b') for c in cols]
        header = "     " + "  ".join(col_labels)
        lines.append(header)
        lines.append("    " + "-" * (len(cols) * 3 + 1))

        for r in rows:
            row_label = format(r, f'0{row_bits}b') if row_bits > 0 else ""
            cells = []
            for c in cols:
                idx = (r << col_bits) | c
                cells.append(" 1" if idx in minterm_set else " 0")
            lines.append(f" {row_label} |{'  '.join(cells)} |")

        lines.append("    " + "-" * (len(cols) * 3 + 1))
        return "\n".join(lines)


def minimize(truth_table: List[Tuple[int, int]]) -> Dict:
    """Canonical minimization API used by firmware policy compiler.

    Args:
        truth_table: list of (input_bits, output_bit) pairs.

    Returns:
        {
          "min_expr": str,
          "gate_count_before": int,
          "gate_count_after": int,
          "c_snippet": str,
        }
    """
    if not truth_table:
        return {
            'min_expr': '0',
            'gate_count_before': 0,
            'gate_count_after': 0,
            'c_snippet': 'uint8_t evaluate(uint8_t in_bits) { return 0; }',
        }

    max_input = max(inp for inp, _ in truth_table)
    n_vars = max(1, max_input.bit_length())
    ones = sorted(inp for inp, out in truth_table if int(out) == 1)

    qm = QMMinimizer()
    implicants = qm.minimize(ones, dontcares=[], n_vars=n_vars)
    min_expr = qm.to_sop_string(implicants, n_vars)

    # Pre-minimization gate proxy: all-ones minterms expanded to full literals.
    gate_count_before = len(ones) * n_vars

    # Post-minimization gate proxy: literal occurrences in SOP terms.
    terms = [t.strip() for t in min_expr.split('+') if t.strip()]
    gate_count_after = sum(term.count("'") + sum(ch.isalpha() for ch in term) for term in terms)
    if min_expr in ('0', '1'):
        gate_count_after = 0

    c_terms = []
    for term in terms:
        literals = []
        idx = 0
        while idx < len(term):
            ch = term[idx]
            if ch.isalpha():
                bit = ord(ch.upper()) - ord('A')
                neg = idx + 1 < len(term) and term[idx + 1] == "'"
                if neg:
                    literals.append(f'(!(in_bits>>{bit}&1))')
                    idx += 1
                else:
                    literals.append(f'((in_bits>>{bit}&1))')
            idx += 1
        if literals:
            c_terms.append('(' + ' && '.join(literals) + ')')

    c_expr = ' || '.join(c_terms) if c_terms else ('1' if min_expr == '1' else '0')
    c_snippet = f'uint8_t evaluate(uint8_t in_bits) {{ return ({c_expr}) ? 1 : 0; }}'

    return {
        'min_expr': min_expr,
        'gate_count_before': int(gate_count_before),
        'gate_count_after': int(gate_count_after),
        'c_snippet': c_snippet,
    }
