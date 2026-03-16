import numpy as np


class WeibullSurvivalPredictor:

    def __init__(self):
        self._history: dict[int, list] = {}
        self.WINDOW = 20

    def update(self, block_id: int, f_fused: float, pe_cycles: int):
        h = self._history.setdefault(block_id, [])
        h.append((pe_cycles, f_fused))
        if len(h) > self.WINDOW:
            h.pop(0)

    def estimate_beta(self, block_id: int) -> float:
        h = self._history.get(block_id, [])
        if len(h) < 5:
            return 1.0
        pe_vals = np.array([x[0] for x in h], dtype=float)
        f_vals = np.array([x[1] for x in h], dtype=float)
        safe_f = np.clip(f_vals, 1e-6, 1 - 1e-6)
        y = np.log(-np.log(1 - safe_f))
        x = np.log(np.clip(pe_vals, 1, None))
        if len(np.unique(x)) < 2:
            return 1.0
        coeffs = np.polyfit(x, y, 1)
        return float(np.clip(coeffs[0], 0.1, 10.0))

    def predict_failure_cycles(self, block_id: int, pe_now: int, rated_pe: int) -> int:
        beta = self.estimate_beta(block_id)
        lam = rated_pe / (np.log(2) ** (1.0 / beta))
        try:
            pe_at_80 = lam * ((-np.log(0.20)) ** (1.0 / beta))
            remaining = int(max(0, pe_at_80 - pe_now))
            return min(remaining, 65535)
        except Exception:
            return 65535

    def predict_failure_cycles_with_ci(
        self, block_id: int, pe_now: int,
        rated_pe: int, confidence: float = 0.80
    ) -> tuple:
        """Returns (ctf_lower, ctf_point, ctf_upper)."""
        ctf_point = self.predict_failure_cycles(block_id, pe_now, rated_pe)
        h = self._history.get(block_id, [])
        if len(h) < 5:
            return (0, ctf_point, rated_pe)

        n_bootstrap = 50
        boot_ctfs = []
        for _ in range(n_bootstrap):
            idx = np.random.randint(0, len(h), size=len(h))
            sample = [h[i] for i in idx]
            pe_s = np.array([x[0] for x in sample], dtype=float)
            f_s = np.array([x[1] for x in sample], dtype=float)
            sf = np.clip(f_s, 1e-6, 1 - 1e-6)
            y = np.log(-np.log(1 - sf))
            x = np.log(np.clip(pe_s, 1, None))
            if len(np.unique(x)) < 2:
                continue
            try:
                c = np.polyfit(x, y, 1)
                b = float(np.clip(c[0], 0.1, 10.0))
                l = rated_pe / (np.log(2) ** (1.0 / b))
                p = l * ((-np.log(0.20)) ** (1.0 / b))
                boot_ctfs.append(int(np.clip(p - pe_now, 0, 65535)))
            except Exception:
                continue

        if len(boot_ctfs) < 10:
            return (0, ctf_point, rated_pe)

        alpha = (1.0 - confidence) / 2.0
        lo = int(np.percentile(boot_ctfs, alpha * 100))
        hi = int(np.percentile(boot_ctfs, (1 - alpha) * 100))
        return (lo, ctf_point, hi)

    def get_phase(self, block_id: int) -> str:
        b = self.estimate_beta(block_id)
        if b < 1.0:
            return 'INFANT'
        if b < 2.0:
            return 'STABLE'
        return 'WEAR_OUT'

    def failure_prob(
        self,
        block_id: int,
        erase_count: int,
        rated_pe: int,
        horizon_H: int,
        beta: float,
        eta_est: float,
    ) -> float:
        """Compatibility API: probability of failure within horizon_H cycles."""
        beta = float(np.clip(beta, 0.1, 10.0))
        eta_est = max(float(eta_est), 1e-6)
        ecr = erase_count / max(1, rated_pe)
        future_ecr = ecr + horizon_H / max(1, rated_pe)
        ratio = max(future_ecr / eta_est, 0.0)
        try:
            survival = float(np.exp(-(ratio ** beta)))
            return float(np.clip(1.0 - survival, 0.0, 1.0))
        except Exception:
            return 1.0

    def ctf(
        self,
        block_id: int,
        erase_count: int,
        rated_pe: int,
        horizon_H: int,
        beta: float,
        eta_est: float,
    ) -> int:
        """Compatibility API: cycles to failure proxy (remaining cycles)."""
        p = self.failure_prob(block_id, erase_count, rated_pe, horizon_H, beta, eta_est)
        self.update(block_id, p, erase_count)
        return self.predict_failure_cycles(block_id, erase_count, rated_pe)


WeibullSurvival = WeibullSurvivalPredictor
