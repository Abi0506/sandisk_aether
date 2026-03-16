FAILURE_SIGNATURES = {
    'OXIDE_DEGRADATION': {
        'description': 'Steady Vref drift + rising RBER, oxide charge trapping',
        'primary_signals': ['S6_VSI', 'S2_ECD'],
        'trigger': lambda s: s[5] > 0.6 and s[1] > 0.5,
        'recommended_action': 'Reduce write frequency, increase ECC strength',
        'typical_ctf_range': (200, 800),
        'severity': 'WARNING',
    },
    'WEAR_OUT': {
        'description': 'P/E cycle limit approaching, all signals degrading together',
        'primary_signals': ['S1_ECR', 'S3_RDA', 'S4_PLD'],
        'trigger': lambda s: s[0] > 0.7 and s[2] > 0.6 and s[3] > 0.6,
        'recommended_action': 'Schedule replacement within next maintenance window',
        'typical_ctf_range': (0, 300),
        'severity': 'CRITICAL',
    },
    'THERMAL_STRESS': {
        'description': 'Temperature spike causing accelerated BER increase',
        'primary_signals': ['S7_WLG', 'S2_ECD'],
        'trigger': lambda s: s[6] > 0.7 and s[1] > 0.4,
        'recommended_action': 'Improve cooling, reduce workload intensity',
        'typical_ctf_range': (500, 2000),
        'severity': 'WARNING',
    },
    'WRITE_DISTURB': {
        'description': 'Adjacent block interference causing patterned ECC spikes',
        'primary_signals': ['S1_ECR', 'S8_CMR'],
        'trigger': lambda s: s[0] > 0.5 and s[7] > 0.4 and s[1] < 0.3,
        'recommended_action': 'Increase ECC iterations, redistribute writes',
        'typical_ctf_range': (800, 3000),
        'severity': 'INFO',
    },
    'RETENTION_DECAY': {
        'description': 'Long retention time causing charge leakage on aged cells',
        'primary_signals': ['S9_RGV', 'S6_VSI'],
        'trigger': lambda s: s[8] > 0.65 and s[5] > 0.4,
        'recommended_action': 'Schedule refresh read cycle, prioritize migration',
        'typical_ctf_range': (100, 500),
        'severity': 'CRITICAL',
    },
    'FACTORY_LATENT': {
        'description': 'Early-life failure, factory defect manifesting under load',
        'primary_signals': ['S3_RDA', 'S5_VSI'],
        'trigger': lambda s: s[2] > 0.4 and s[4] < 0.1,
        'recommended_action': 'Immediate replacement, check adjacent blocks',
        'typical_ctf_range': (0, 50),
        'severity': 'FATAL',
    },
}


class FailurePatternMatcher:
    def match(self, signals_normalized: list) -> dict:
        s = signals_normalized
        matched = []
        for name, sig in FAILURE_SIGNATURES.items():
            try:
                if sig['trigger'](s):
                    matched.append({
                        'pattern': name,
                        'description': sig['description'],
                        'primary_signals': sig['primary_signals'],
                        'recommended_action': sig['recommended_action'],
                        'severity': sig['severity'],
                        'ctf_range': sig['typical_ctf_range'],
                    })
            except Exception:
                pass
        if not matched:
            return {
                'pattern': 'NORMAL',
                'severity': 'INFO',
                'description': 'No known failure pattern detected',
            }
        sev_order = ['INFO', 'WARNING', 'CRITICAL', 'FATAL']
        matched.sort(key=lambda x: sev_order.index(x['severity']), reverse=True)
        return matched[0]
