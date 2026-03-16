from datetime import datetime, timedelta
from dataclasses import dataclass

OPS_PER_DAY = 50000


@dataclass
class MaintenanceWindow:
    label: str
    date: str
    days_from_now: int
    risk_at_date: float
    life_wasted_pct: float
    recommendation: str


class MaintenanceWindowOptimizer:
    def compute_windows(
        self, ctf_lo: int, ctf_point: int, ctf_hi: int,
        pe_per_day: int = OPS_PER_DAY,
    ) -> list[MaintenanceWindow]:
        today = datetime.now()

        days_lo = max(1, ctf_lo // max(1, pe_per_day))
        days_point = max(1, ctf_point // max(1, pe_per_day))
        days_hi = max(1, ctf_hi // max(1, pe_per_day))

        early_days = max(1, int(days_lo * 0.80))
        early_waste = round(100.0 * (1 - early_days / max(1, days_hi)), 1)

        opt_days = max(1, int(days_point * 0.90))
        opt_risk = round(0.15, 2)

        late_risk = round(0.45, 2)

        return [
            MaintenanceWindow(
                label='EARLY',
                date=(today + timedelta(days=early_days)).strftime('%Y-%m-%d'),
                days_from_now=early_days,
                risk_at_date=0.05,
                life_wasted_pct=early_waste,
                recommendation=f'Replace in {early_days} days. Safe but wastes {early_waste}% drive life.',
            ),
            MaintenanceWindow(
                label='OPTIMAL',
                date=(today + timedelta(days=opt_days)).strftime('%Y-%m-%d'),
                days_from_now=opt_days,
                risk_at_date=opt_risk,
                life_wasted_pct=round(100 * (1 - opt_days / max(1, days_hi)), 1),
                recommendation=f'Optimal: replace in {opt_days} days. Balances risk and drive utilisation.',
            ),
            MaintenanceWindow(
                label='LATE',
                date=(today + timedelta(days=days_hi)).strftime('%Y-%m-%d'),
                days_from_now=days_hi,
                risk_at_date=late_risk,
                life_wasted_pct=0.0,
                recommendation=f'Maximum life: replace in {days_hi} days. {int(late_risk * 100)}% failure risk.',
            ),
        ]

    def to_dict(self, windows: list[MaintenanceWindow]) -> list[dict]:
        return [{
            'label': w.label,
            'date': w.date,
            'days_from_now': w.days_from_now,
            'risk_at_date': w.risk_at_date,
            'life_wasted_pct': w.life_wasted_pct,
            'recommendation': w.recommendation,
        } for w in windows]
