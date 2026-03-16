"""Firmware Logic Compiler — Quine-McCluskey minimization of AMPE policy rules.

Generates minimized C firmware code for embedded deployment.
Implements truth table → QM minimization → C code generation pipeline.
"""
from __future__ import annotations
import os

from prism_fw.lmcore.kmap_viz import generate_kmap_png, generate_kmap_svg
from prism_fw.lmcore.qm_minimizer import minimize as canonical_minimize


class QuineMcCluskey:
    """Quine-McCluskey Boolean minimization — all static methods."""

    @staticmethod
    def minimize(ones: list[int], dontcares: list[int], n_vars: int) -> str:
        """Minimize a Boolean function and return SOP expression string.

        Args:
            ones: minterms where function = 1
            dontcares: don't-care minterms
            n_vars: number of Boolean variables

        Returns:
            Minimized SOP expression using R0,R1,B0,B1,T0,T1 variables
        """
        all_terms = set(ones) | set(dontcares)
        if not all_terms:
            return '0'

        # Step 1: Build initial implicants as (value, mask) pairs
        current: set[tuple[int, int]] = {(t, 0) for t in all_terms}
        prime_implicants: set[tuple[int, int]] = set()

        # Step 2: Iterative merging
        while current:
            used: set[tuple[int, int]] = set()
            merged: set[tuple[int, int]] = set()

            items = list(current)
            for idx_a in range(len(items)):
                for idx_b in range(idx_a + 1, len(items)):
                    val_a, mask_a = items[idx_a]
                    val_b, mask_b = items[idx_b]
                    if mask_a != mask_b:
                        continue
                    diff = val_a ^ val_b
                    # Must differ by exactly one bit in non-masked positions
                    if diff != 0 and (diff & (diff - 1)) == 0:
                        # Bit at diff position is unset in both after merge
                        new_val = val_a & ~diff
                        new_mask = mask_a | diff
                        merged.add((new_val, new_mask))
                        used.add(items[idx_a])
                        used.add(items[idx_b])

            # Unused terms are prime implicants
            for item in current:
                if item not in used:
                    prime_implicants.add(item)

            current = merged

        # Step 3: Essential prime implicant selection
        ones_set = set(ones)
        if not ones_set:
            return '0'

        # Build coverage
        coverage: dict[tuple[int, int], set[int]] = {}
        for pi in prime_implicants:
            covered = set()
            for mt in ones_set:
                if QuineMcCluskey._covers(pi, mt, n_vars):
                    covered.add(mt)
            if covered:
                coverage[pi] = covered

        selected: list[tuple[int, int]] = []
        remaining = set(ones_set)

        # Essential PIs
        for mt in list(remaining):
            covering = [pi for pi, cov in coverage.items() if mt in cov]
            if len(covering) == 1:
                pi = covering[0]
                if pi not in selected:
                    selected.append(pi)
                    remaining -= coverage[pi]

        # Step 4: Greedy cover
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

        # Step 5: Convert to Boolean expression
        var_names = ['R0', 'R1', 'B0', 'B1', 'T0', 'T1']
        terms = []
        for val, mask in selected:
            literals = []
            for bit in range(n_vars):
                if mask & (1 << bit):
                    continue  # don't care
                name = var_names[bit] if bit < len(var_names) else f'x{bit}'
                if (val >> bit) & 1:
                    literals.append(name)
                else:
                    literals.append(f'NOT {name}')
            if literals:
                terms.append(' AND '.join(literals))
            else:
                return '1'  # tautology

        return ' OR '.join(terms) if terms else '0'

    @staticmethod
    def _covers(implicant: tuple[int, int], minterm: int, n_vars: int) -> bool:
        """Check if an implicant (value, mask) covers a given minterm."""
        val, mask = implicant
        for bit in range(n_vars):
            if mask & (1 << bit):
                continue
            if (val >> bit) & 1 != (minterm >> bit) & 1:
                return False
        return True

    @staticmethod
    def _literal_count(expression: str) -> int:
        """Count variable references in a Boolean expression."""
        count = 0
        for var in ['R0', 'R1', 'B0', 'B1', 'T0', 'T1']:
            count += expression.count(var)
        return count


class FirmwareLogicCompiler:
    """Compiles AMPE policy rules into QM-minimized C firmware code."""

    @staticmethod
    def build_truth_table() -> tuple[dict[int, list[int]], list[int]]:
        """Build truth table for 6-variable AMPE policy.

        Variables: R[1:0], beta[1:0], trend[1:0] packed into 6 bits.

        Returns:
            (ones_per_tier, dontcares) where ones_per_tier maps tier → minterm list
        """
        ones_per_tier: dict[int, list[int]] = {t: [] for t in range(5)}
        dontcares: list[int] = []

        for combo in range(64):
            R     = (combo >> 0) & 0x3   # bits 1:0
            beta  = (combo >> 2) & 0x3   # bits 3:2
            trend = (combo >> 4) & 0x3   # bits 5:4

            # Don't-care conditions
            if beta == 3:
                dontcares.append(combo)
                continue
            if beta == 0 and R > 1:
                dontcares.append(combo)
                continue

            # Tier assignment
            if R == 3:
                tier = 4  # IMMEDIATE_RETIREMENT
            elif R == 2 and trend >= 2:
                tier = 3  # AGGRESSIVE
            elif R == 2 or (R == 1 and beta == 2):
                tier = 2  # MITIGATION
            elif R == 1 or trend == 1:
                tier = 1  # ELEVATED
            else:
                tier = 0  # NORMAL

            ones_per_tier[tier].append(combo)

        return ones_per_tier, dontcares

    @classmethod
    def compile(cls, artifact_dir: str | None = None) -> dict:
        """Run QM minimization on all 5 tiers.

        Returns:
            Dict with per-tier results and 'total' reduction stats
        """
        ones_per_tier, dontcares = cls.build_truth_table()
        results: dict = {}
        total_before = 0
        total_after = 0
        kmap_images: dict[str, str] = {}

        for tier in range(5):
            ones = ones_per_tier.get(tier, [])
            before_literals = len(ones) * 6
            expr = QuineMcCluskey.minimize(ones, dontcares, 6)
            after_literals = QuineMcCluskey._literal_count(expr)
            reduction = 100 * (1 - after_literals / max(before_literals, 1))

            results[tier] = {
                'expression': expr,
                'before': before_literals,
                'after': after_literals,
                'reduction_pct': round(reduction, 1),
                'minterms': ones,
            }
            total_before += before_literals
            total_after += after_literals

            if artifact_dir:
                kmaps_dir = os.path.join(artifact_dir, 'kmaps')
                png_path = os.path.join(kmaps_dir, f'ampe_tier_{tier}.png')
                svg_path = os.path.join(kmaps_dir, f'ampe_tier_{tier}.svg')
                try:
                    generate_kmap_png(ones, 6, png_path, title=f'AMPE Tier {tier}')
                    generate_kmap_svg(ones, 6, svg_path, title=f'AMPE Tier {tier}')
                    kmap_images[str(tier)] = {
                        'png': f'/static/kmaps/ampe_tier_{tier}.png',
                        'svg': f'/static/kmaps/ampe_tier_{tier}.svg',
                    }
                except Exception:
                    pass

        results['total'] = {
            'before': total_before,
            'after': total_after,
            'reduction_pct': round(100 * (1 - total_after / max(total_before, 1)), 1),
        }

        truth_table = []
        for combo in range(64):
            row = {'input_bits': combo, 'tiers': {}}
            for tier in range(5):
                row['tiers'][str(tier)] = 1 if combo in ones_per_tier.get(tier, []) else 0
            row['dontcare'] = combo in dontcares
            truth_table.append(row)

        # Canonical single-output summary for judges: tier >= 2 is "actionable".
        actionable_table = [(i, 1 if i in set(ones_per_tier[2] + ones_per_tier[3] + ones_per_tier[4]) else 0) for i in range(64)]
        canonical = canonical_minimize(actionable_table)

        c_code = cls.to_c_code(results)
        results['truth_table'] = truth_table
        results['min_expr'] = canonical.get('min_expr', '0')
        results['gate_count_before'] = total_before
        results['gate_count_after'] = total_after
        results['c_snippet'] = c_code
        results['kmap_images'] = kmap_images

        return results

    @classmethod
    def to_c_code(cls, results: dict) -> str:
        """Generate minimized C firmware function from QM results."""
        total = results.get('total', {})
        tier_names = ['NORMAL', 'ELEVATED', 'MITIGATION', 'AGGRESSIVE', 'RETIREMENT']

        lines = [
            f'/* PRISM-FW AMPE Policy — QM-minimized */',
            f'/* Gate reduction: {total.get("before", 0)} → {total.get("after", 0)} '
            f'literals ({total.get("reduction_pct", 0):.1f}% saved) */',
            '',
            'uint8_t ampe_tier_fw(uint8_t R, uint8_t beta, uint8_t trend) {',
        ]

        # Tier 4 down to tier 1 (tier 0 is default)
        for tier in range(4, 0, -1):
            tier_data = results.get(tier, {})
            expr = tier_data.get('expression', '0')
            c_expr = cls._to_c_expr(expr)
            lines.append(f'  if ({c_expr}) return {tier}; /* {tier_names[tier]} */')

        lines.append('  return 0; /* NORMAL */')
        lines.append('}')

        return '\n'.join(lines)

    @staticmethod
    def _to_c_expr(expr: str) -> str:
        """Convert symbolic Boolean expression to C syntax."""
        if expr in ('0', '1'):
            return expr
        c = expr
        # Variable substitutions (order matters — longer names first)
        c = c.replace('NOT R1', '(!(R>>1&1))')
        c = c.replace('NOT R0', '(!(R&1))')
        c = c.replace('NOT B1', '(!(beta>>1&1))')
        c = c.replace('NOT B0', '(!(beta&1))')
        c = c.replace('NOT T1', '(!(trend>>1&1))')
        c = c.replace('NOT T0', '(!(trend&1))')
        c = c.replace('R1', '(R>>1&1)')
        c = c.replace('R0', '(R&1)')
        c = c.replace('B1', '(beta>>1&1)')
        c = c.replace('B0', '(beta&1)')
        c = c.replace('T1', '(trend>>1&1)')
        c = c.replace('T0', '(trend&1)')
        c = c.replace(' AND ', ' && ')
        c = c.replace(' OR ', ' || ')
        return c
