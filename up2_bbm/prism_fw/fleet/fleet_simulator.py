class FleetSimulator:
    """
    Simulates a fleet of SSDs to demonstrate fleet-level intelligence.
    """

    N_DRIVES = 10

    def __init__(self):
        import random
        self.drives = [
            {
                'id': i,
                'serial': f'SSD-{1000+i:04d}',
                'model': ['TLC-3D-NAND', 'MLC-BiCS', 'QLC-V5'][i % 3],
                'wear_offset': random.uniform(-0.1, 0.2),
                'bad_blocks': 0,
                'risk': random.uniform(0.05, 0.25),
                'ampe': 'NORMAL',
                'pattern': 'NORMAL',
                'days_to_failure': random.randint(30, 500),
            }
            for i in range(self.N_DRIVES)
        ]
        self._step = 0

    def step(self):
        import random
        self._step += 1
        for d in self.drives:
            d['wear_offset'] += random.uniform(0.001, 0.005)
            d['risk'] = min(0.99, d['risk'] + random.uniform(0, 0.008))
            d['days_to_failure'] = max(0, d['days_to_failure'] - 1)
            r = d['risk']
            if r >= 0.95:
                d['ampe'] = 'RETIRE'
            elif r >= 0.80:
                d['ampe'] = 'AGGRESSIVE'
            elif r >= 0.60:
                d['ampe'] = 'ACTIVE'
            elif r >= 0.30:
                d['ampe'] = 'ELEVATED'
            else:
                d['ampe'] = 'NORMAL'
        return self.get_status()

    def fleet_alert(self) -> str:
        critical = [d for d in self.drives if d['risk'] > 0.80]
        if not critical:
            return 'Fleet healthy'
        return f'{len(critical)} drives critical — check drives {[d["id"] for d in critical]}'

    def get_status(self) -> dict:
        return {
            'step': self._step,
            'fleet_size': self.N_DRIVES,
            'drives': self.drives,
            'fleet_alert': self.fleet_alert(),
            'critical_count': sum(1 for d in self.drives if d['risk'] > 0.80),
            'average_risk': round(sum(d['risk'] for d in self.drives) / self.N_DRIVES, 3),
        }
