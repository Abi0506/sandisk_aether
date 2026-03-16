"""PRISM-FW — Predictive Reliability Intelligence System for Memory (Firmware).

Main orchestrator that wires all PRISM-FW components together:
  TFE (Telemetry Fusion Engine)
  TDM (Temporal Degradation Model)
  EPE (Ensemble Prediction Engine)
  AMPE (Adaptive Maintenance Policy Engine)
  SMART (SMART Analytics Extension)
  HERALD (Out-of-Band Communication)
"""
from __future__ import annotations
import os
import sys
import numpy as np
from collections import deque
from dataclasses import dataclass, field

_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from prism_fw.tfe.signal_collector import SignalCollector
from prism_fw.tfe.normalizer import SignalNormalizer
from prism_fw.tfe.fusion_engine import FusionEngine, PhysicsFeatureEngineer
from prism_fw.tdm.weibull_tracker import WeibullTracker
from prism_fw.tdm.trend_estimator import TrendEstimator
from prism_fw.epe.quantized_forest import QDFPredictor
from prism_fw.epe.isolation_forest import IFADPredictor
from prism_fw.epe.weibull_survival import WeibullSurvival
from prism_fw.epe.ensemble_fusion import EnsembleFusion
from prism_fw.epe.tcn_predictor import TCNLitePredictor
from prism_fw.ampe.policy_engine import PolicyEngine
from prism_fw.ampe.migration_scheduler import MigrationScheduler
from prism_fw.ampe.outcome_tracker import OutcomeTracker
from prism_fw.smart.smart_collector import SmartCollector
from prism_fw.smart.zero_trust_validator import ZeroTrustSMARTValidator
from prism_fw.validation.smart_integrity_validator import SmartIntegrityValidator
from prism_fw.herald.ble_alert import HERALDTransmitter
from prism_fw.ecc.predictive_ecc_controller import PredictiveECCController
from prism_fw.diagnostics.oob_diagnostics import OOBDiagnostics
from prism_fw.logic_optimizer.hybrid_minimizer import HybridMinimizer
from prism_fw.logic_optimizer.bdd_verifier import BDDVerifier
from prism_fw.slim_ldpc.decoder import SLIMLDPCDecoder
from prism_fw.patterns.failure_library import FailurePatternMatcher
from prism_fw.patterns.failure_pattern_library import FailurePatternLibrary
from prism_fw.maintenance.window_optimizer import MaintenanceWindowOptimizer
from prism_fw.workload.workload_classifier import WorkloadClassifier
from prism_fw.core.memory_manager import GLOBAL_CACHE, get_config
from prism_fw.core.ldpc_controller import LDPCController
from prism_fw.fleet.fleet_learning import FleetLearningEngine
from prism_fw.fleet_intelligence.fleet_api import FleetIntelligenceAPI


@dataclass
class BlockRiskReport:
    """Risk assessment report for a single block."""
    block_id: int
    R: float
    R_lo: float
    R_hi: float
    phase: str
    ampe_state: str
    top_signal: str
    signals_dict: dict = field(default_factory=dict)
    beta: float = 1.0
    slope: float = 0.0
    f_fused: float = 0.0
    # LDPC adaptive fields
    ldpc_rate_code: int = 0
    s10_lid: float = 0.0
    s10_syn: float = 0.0
    s10_sat: float = 0.0
    ldpc_mode: str = 'nominal'
    # TCN prediction
    P_TCN: float | None = None
    # AMPE tier int
    ampe_tier_int: int = 0
    # Weibull CTF
    cycles_to_failure: int = 65535
    weibull_beta: float = 1.0
    beta_phase: str = 'STABLE'
    shap_top3: list = field(default_factory=list)
    explanation: str = 'explanation unavailable'
    failure_pattern: dict = field(default_factory=dict)
    maintenance_windows: list = field(default_factory=list)
    trust: dict = field(default_factory=dict)
    feature_count: int = 0
    workload_label: str = 'MIXED_WORKLOAD'
    workload_confidence: float = 0.0
    smart_validation: dict = field(default_factory=dict)
    ecc_mode: str = 'LIGHT_ECC'
    ecc_stage: str = 'SYNDROME_CHECK'


class PRISMEngine:
    """Main PRISM-FW orchestrator.

    Wires TFE → TDM → EPE → AMPE → SMART → HERALD into a single
    step() method that processes all blocks.
    """

    PREDICTION_HORIZON = 2000  # erase cycles lookahead

    def __init__(
        self,
        nand_sim,
        bbm_tiers,
        model_dir: str = "prism_fw/models",
        enable_herald: bool = True,
    ):
        self.nand_sim = nand_sim
        self.bbm = bbm_tiers
        self.artifacts_dir = os.path.join(_project_root, 'backend', 'static')
        os.makedirs(self.artifacts_dir, exist_ok=True)

        # Resolve model directory relative to project root
        if not os.path.isabs(model_dir):
            model_dir = os.path.join(_project_root, model_dir)

        # TFE
        self.signal_collector = SignalCollector(nand_sim, bbm_tiers)
        self.normalizer = SignalNormalizer()
        self.fusion_engine = FusionEngine()
        self.feature_eng = PhysicsFeatureEngineer()

        # TDM
        self.weibull_tracker = WeibullTracker()
        self.trend_estimator = TrendEstimator(window=20)

        # EPE
        qdf_path = os.path.join(model_dir, 'qdf_model.pkl')
        ifad_path = os.path.join(model_dir, 'ifad_model.pkl')
        self.qdf = QDFPredictor(qdf_path)
        self.ifad = IFADPredictor(ifad_path)
        self.weibull_survival = WeibullSurvival()
        self.ensemble = EnsembleFusion()

        # AMPE
        self.herald = HERALDTransmitter(udp_port=5555) if enable_herald else None
        self.policy_engine = PolicyEngine(bbm=bbm_tiers, herald=self.herald)
        self.migration_scheduler = MigrationScheduler()
        self.outcome_tracker = OutcomeTracker()

        # SMART
        self.smart_collector = SmartCollector()
        self.smart_collector.set_engine(self)
        self.pattern_matcher = FailurePatternMatcher()
        self.failure_pattern_library = FailurePatternLibrary()
        self.maint_optimizer = MaintenanceWindowOptimizer()
        self.zt_validator = ZeroTrustSMARTValidator()
        self.smart_validator = SmartIntegrityValidator()
        self.workload_classifier = WorkloadClassifier()
        self.fleet_learner = FleetLearningEngine(n_drives=10)
        self._fleet_drive_id: dict[int, int] = {}
        self.fleet_intelligence = FleetIntelligenceAPI(expected_drives=10)

        # Upgrade 1: Predictive ECC adaptation engine.
        self.predictive_ecc = PredictiveECCController()

        # Upgrade 2: Secure diagnostics and OOB telemetry framework.
        self.oob_diagnostics = OOBDiagnostics(self.herald)

        # Upgrade 3: Logic optimization framework hooks.
        self.logic_optimizer = HybridMinimizer()
        self.logic_bdd = BDDVerifier()
        self.logic_optimization_results: dict = {}

        # LDPC Adaptive Decoder
        self.ldpc_decoder = SLIMLDPCDecoder()
        self.ldpc_controller = LDPCController()

        # TCN-Lite temporal predictor
        tcn_path = os.path.join(model_dir, 'tcn_lite.npz')
        self.tcn = TCNLitePredictor(tcn_path)

        # QM Logic Compiler
        from prism_fw.lmcore.firmware_logic_compiler import FirmwareLogicCompiler
        try:
            self._update_ampe_policy()
        except Exception as e:
            self.qm_results = {}
            self.qm_c_code = '/* QM compilation failed */'
            self.policy_logic_cache = {
                'truth_table': [],
                'min_expr': '0',
                'gate_count_before': 0,
                'gate_count_after': 0,
                'c_snippet': self.qm_c_code,
            }
            print(f'[QM] Warning: {e}')

        # State tracking
        self._last_risk_scores: dict[int, float] = {}
        self._risk_history: dict[int, list[dict]] = {}
        self._step_count = 0
        # Per-block f_fused history for engineered feature (acceleration)
        self._f_fused_history: dict[int, list[float]] = {}
        # Per-block cumulative ECC error count for ecd_ratio feature
        self._ecc_cumulative: dict[int, float] = {}
        # Per-block saturation count for LDPC escalation
        self._saturation_count: dict[int, int] = {}
        # Per-block telemetry windows for workload classification
        self._telemetry_windows: dict[int, deque] = {}
        self._latest_workload_status: dict[int, dict] = {}

    def _update_ampe_policy(self, truth_table=None):
        import json
        from prism_fw.lmcore.firmware_logic_compiler import FirmwareLogicCompiler

        qm_results = FirmwareLogicCompiler.compile(artifact_dir=self.artifacts_dir)
        self.qm_results = qm_results
        self.qm_c_code = qm_results.get('c_snippet', FirmwareLogicCompiler.to_c_code(qm_results))
        self.policy_logic_cache = {
            'truth_table': qm_results.get('truth_table', []),
            'min_expr': qm_results.get('min_expr', '0'),
            'gate_count_before': qm_results.get('gate_count_before', qm_results.get('total', {}).get('before', 0)),
            'gate_count_after': qm_results.get('gate_count_after', qm_results.get('total', {}).get('after', 0)),
            'c_snippet': self.qm_c_code,
            'tiers': qm_results,
            'kmap_images': qm_results.get('kmap_images', {}),
        }

        # Advanced logic optimization report for dashboard visibility.
        self.logic_optimization_results = {}
        tier_expr = qm_results.get(2, {}).get('expression', '')
        if tier_expr:
            expr = tier_expr.replace(' AND ', ' & ').replace(' OR ', ' | ').replace('NOT ', '!')
            try:
                optimized = self.logic_optimizer.optimize(expr)
                is_equivalent = self.logic_bdd.equivalent(expr, optimized.get('optimized_expression', expr))
                optimized['bdd_equivalent'] = is_equivalent
                self.logic_optimization_results = optimized
            except Exception as exc:
                self.logic_optimization_results = {
                    'error': str(exc),
                    'input_expression': expr,
                }

        self.policy_logic_cache['logic_optimization'] = self.logic_optimization_results
        out_path = os.path.join(self.artifacts_dir, 'policy_logic.json')
        with open(out_path, 'w', encoding='utf-8') as f:
            json.dump(self.policy_logic_cache, f, indent=2)

    def step(self, block_ids: list[int]) -> list[BlockRiskReport]:
        """Run one PRISM-FW analysis step on the given blocks.

        Pipeline per block:
          1. Collect 10 signals
          2. Normalize
          3. Fuse (EWA smooth + weighted sum + correlation penalty)
          4. Update Weibull beta and trend slope
          5. QDF inference
          6. IFAD anomaly score
          7. Weibull survival probability
          8. Ensemble fusion → R, CI
          9. AMPE evaluate → policy action
          10. Track history

        Args:
            block_ids: List of Physical Block Addresses to analyze

        Returns:
            List of BlockRiskReport for each block
        """
        self._step_count += 1
        cfg = get_config()
        reports = []

        for block_id in block_ids:
            if block_id >= len(self.nand_sim.blocks):
                continue

            block = self.nand_sim.blocks[block_id]
            if block.is_bad:
                continue

            # 1. Collect raw signals
            raw_signals = self.signal_collector.collect(block_id)

            # 1b. SMART integrity validation before prediction pipeline.
            wear_ratio = min(1.0, block.pe_count / max(1, block.pe_max))
            smart_data = {
                'error_rate': float(raw_signals.get('rber', 0.0)),
                'latency_index': float(raw_signals.get('latency_index', 0.0)) / 500.0,
                'ecc_corrections': min(1.0, float(raw_signals.get('ecc_errors', 0.0)) / 200.0),
            }
            telemetry_data = {
                'error_rate': float(raw_signals.get('rber', 0.0)),
                'latency_index': float(raw_signals.get('latency_index', 0.0)) / 500.0,
                'ecc_corrections': min(1.0, float(raw_signals.get('ecc_errors', 0.0)) / 180.0),
                'wear_ratio': wear_ratio,
            }
            smart_validation = self.smart_validator.validate(smart_data, telemetry_data)

            # 1c. Workload classification from a compact per-block telemetry window.
            if block_id not in self._telemetry_windows:
                self._telemetry_windows[block_id] = deque(maxlen=32)
            curr_writes = float(getattr(block, 'write_count', 0.0))
            curr_reads = float(getattr(block, 'read_count', 0.0))
            prev_sample = self._telemetry_windows[block_id][-1] if self._telemetry_windows[block_id] else None
            sample = {
                'reads': max(0.0, curr_reads - float(prev_sample.get('_read_abs', curr_reads))) if prev_sample else curr_reads,
                'writes': max(0.0, curr_writes - float(prev_sample.get('_write_abs', curr_writes))) if prev_sample else curr_writes,
                'read_lba': int(getattr(block, 'last_read_lba', block_id * 1024)),
                'write_lba': int(getattr(block, 'last_write_lba', block_id * 1024 + int(curr_writes) % 1024)),
                'queue_depth': float(getattr(block, 'queue_depth', 1.0)),
                'write_amplification': float(getattr(block, 'write_amplification', 1.0 + wear_ratio * 0.2)),
                '_read_abs': curr_reads,
                '_write_abs': curr_writes,
            }
            self._telemetry_windows[block_id].append(sample)
            workload = self.workload_classifier.detect_workload(list(self._telemetry_windows[block_id]))
            self._latest_workload_status[block_id] = workload

            # 2. Normalize
            norm_signals = self.normalizer.normalize(raw_signals)

            # Feature engineering: memory-capped 109-feature pipeline.
            ordered_10 = np.array([
                norm_signals.get(name, 0.0)
                for name in SignalCollector.SIGNAL_NAMES
            ], dtype=np.float32)
            ordered = np.concatenate([ordered_10, np.zeros(5, dtype=np.float32)], axis=0)

            all_risks = [self._last_risk_scores.get(i, 0.0) for i in range(len(self.nand_sim.blocks))]
            sorted_risks = sorted(all_risks, reverse=True)
            cut_idx = max(0, min(len(sorted_risks) - 1, int(len(sorted_risks) * cfg.top_risk_fraction))) if sorted_risks else 0
            threshold_val = sorted_risks[cut_idx] if sorted_risks else 0.0
            prev_risk = self._last_risk_scores.get(block_id, 0.0)
            is_high_risk = True
            if cfg.lazy_feature_compute:
                is_high_risk = prev_risk >= threshold_val

            if is_high_risk:
                features_109 = self.feature_eng.extract(block_id, ordered)
                GLOBAL_CACHE.put(block_id, features_109)
            else:
                cached = GLOBAL_CACHE.get(block_id)
                features_109 = cached if cached is not None else np.zeros(109, np.float32)

            # 3. Fuse
            f_fused = self.fusion_engine.update(block_id, norm_signals)

            # 4. Weibull + Trend
            self.weibull_tracker.update(block_id, f_fused, block.pe_count)
            self.trend_estimator.update(block_id, f_fused)
            beta = self.weibull_tracker.get_beta(block_id)
            phase = self.weibull_tracker.get_phase(block_id)
            slope = self.trend_estimator.get_slope(block_id)
            eta_est = self.weibull_tracker.get_eta_est(block_id)

            # 5. QDF inference — build full feature vector with engineered features
            s1 = norm_signals.get('S1_ECR', 0)
            s2 = norm_signals.get('S2_ECD', 0)
            s3 = norm_signals.get('S3_RDA', 0)
            s4 = norm_signals.get('S4_PLD', 0)
            s5 = norm_signals.get('S5_VSI', 0)
            s6 = norm_signals.get('S6_TSS', 0)
            s7 = norm_signals.get('S7_WLG', 0)
            s8 = norm_signals.get('S8_CMR', 0)
            s9 = norm_signals.get('S9_RGV', 0)
            s10 = norm_signals.get('S10_LID', 0)

            # Interaction features (same formulas as generate_training_data.py)
            ecr_x_ecd = s1 * (s2 / 100)
            ecr_x_vsi = s1 * (s5 / 15)
            ecd_x_tss = (s2 / 100) * (s6 / 5000)
            pld_x_wlg = (s4 / 3) * (s7 / 0.5)

            # f_fused acceleration (2nd-order finite difference)
            if block_id not in self._f_fused_history:
                self._f_fused_history[block_id] = []
            self._f_fused_history[block_id].append(f_fused)
            if len(self._f_fused_history[block_id]) > 50:
                self._f_fused_history[block_id] = self._f_fused_history[block_id][-50:]
            hist = self._f_fused_history[block_id]
            f_accel = (hist[-1] - 2 * hist[-2] + hist[-3]) if len(hist) >= 3 else 0.0

            # ECD ratio
            self._ecc_cumulative[block_id] = self._ecc_cumulative.get(block_id, 0) + s2
            pe = max(1, block.pe_count)
            ecd_ratio = s2 / max(1.0, self._ecc_cumulative[block_id] / pe * 100)

            # BER excess: actual ECC errors vs expected for this wear level
            expected_ecc = max(0, 1e-8 * (1 + 150 * (s1 ** 1.8)) * 131072)
            ber_excess = (s2 - expected_ecc) / max(1.0, expected_ecc) if expected_ecc > 0.1 else 0.0

            feature_vec = [
                s1, s2, s3, s4, s5, s6, s7, s8, s9, s10,
                beta, slope,
                ecr_x_ecd, ecr_x_vsi, ecd_x_tss, pld_x_wlg,
                f_accel, ecd_ratio, ber_excess,
            ]
            p_qdf = self.qdf.predict_prob(feature_vec)

            # 6. IFAD anomaly score
            signal_vec_10 = [norm_signals.get(name, 0) for name in SignalCollector.SIGNAL_NAMES]
            p_ifad = self.ifad.anomaly_score(signal_vec_10)

            status = smart_validation.get('status', 'VALID')
            if status == 'INCONSISTENT':
                p_ifad = min(1.0, p_ifad + 0.08)
            elif status == 'CORRUPTED':
                p_ifad = min(1.0, p_ifad + 0.18)

            # 7. Weibull survival
            p_wsp = self.weibull_survival.failure_prob(
                block_id, block.pe_count, block.pe_max,
                self.PREDICTION_HORIZON, beta, eta_est,
            )

            # 7b. TCN-Lite push
            tcn_signal_vec = np.array([
                s1, s2, s3, s4, s5, s6, s7, s8, s9, s10, f_fused
            ], dtype=np.float64)
            P_TCN = self.tcn.push(block_id, tcn_signal_vec)

            # 8. Ensemble fusion (with optional TCN)
            R, R_lo, R_hi = self.ensemble.fuse(
                p_qdf, p_ifad, p_wsp, P_TCN=P_TCN,
                phase=phase, anomaly_score=p_ifad,
                pattern_library=self.failure_pattern_library,
                feature_vector=signal_vec_10,
                pattern_label=f'BLOCK_{block_id}_STEP_{self._step_count}',
            )

            # 9. AMPE
            self.migration_scheduler.update_block_risk(block_id, R)
            action = self.policy_engine.evaluate(
                block_id,
                R,
                R_lo,
                R_hi,
                workload_label=workload.get('workload', 'MIXED_WORKLOAD'),
                workload_confidence=float(workload.get('confidence', 0.5)),
            )
            ampe_tier_int = self.policy_engine._get_tier(R)

            # Pattern match on normalized signals
            pattern = self.pattern_matcher.match(list(np.clip(ordered, 0, 1)))

            # Fleet learning propagation on 10-drive mapping.
            fleet_drive = block_id // 26
            self._fleet_drive_id[block_id] = fleet_drive
            self.fleet_learner.update_drive(
                fleet_drive,
                float(f_fused),
                pattern.get('pattern', 'NORMAL'),
                ordered,
            )
            f_fused_adjusted = self.fleet_learner.get_adjusted_risk(fleet_drive, float(f_fused))

            # Tier-5 fleet telemetry fan-in from per-block runtime state.
            self.fleet_intelligence.ingest_block_telemetry(
                block_id=block_id,
                drive_id=fleet_drive,
                telemetry={
                    'RBER': float(raw_signals.get('rber', 0.0)),
                    'ECC_corrections': float(raw_signals.get('ecc_errors', 0.0)),
                    'block_retirement_rate': 1.0 if action.state == 'IMMEDIATE_RETIREMENT' else 0.0,
                    'latency_deviation': float(raw_signals.get('latency_index', 0.0)),
                    'failure_risk_score': float(R),
                    'phase': phase,
                    'risk_state': action.state,
                },
            )

            # Maintenance windows from CTF CI
            ctf_point = self.weibull_survival.ctf(
                block_id, block.pe_count, block.pe_max,
                self.PREDICTION_HORIZON, beta, eta_est,
            )
            ctf_lo = max(0, int(ctf_point * 0.8))
            ctf_hi = max(ctf_lo + 1, int(ctf_point * 1.2))
            windows = self.maint_optimizer.compute_windows(ctf_lo, ctf_point, ctf_hi)
            windows_dict = self.maint_optimizer.to_dict(windows)

            # Zero-trust SMART validation against physics wear estimate
            trust = self.zt_validator.validate(block_id, raw_signals, wear_ratio, action.state)

            if self.herald is not None and hasattr(self.herald, 'smbus'):
                if action.state in ('AGGRESSIVE_INTERVENTION', 'IMMEDIATE_RETIREMENT'):
                    self.herald.smbus.send_alert(block_id, 'RETIRE' if action.state == 'IMMEDIATE_RETIREMENT' else 'AGGRESSIVE', pattern.get('pattern', 'NORMAL'))

            # 9b. LDPC adaptive rate
            ldpc_mode = self.ldpc_controller.set_mode_for_risk(block_id, R)
            self.ldpc_decoder.set_risk_tier(self.ldpc_controller.mode_to_rate_code(ldpc_mode))
            ldpc_rate_code = self.ldpc_decoder.rate_code
            s10_lid = self.ldpc_decoder.lid_signal
            s10_syn = self.ldpc_decoder.syndrome_signal
            s10_sat = self.ldpc_decoder.saturation_signal

            # Saturation escalation
            if s10_sat > 0.5:
                self._saturation_count[block_id] = self._saturation_count.get(block_id, 0) + 1
            else:
                self._saturation_count[block_id] = 0
            force_escalate = self._saturation_count.get(block_id, 0) >= 3

            # Schedule migrations when needed
            if 'TRIGGER_MIGRATION' in action.actions or 'PRIORITY_MIGRATION' in action.actions:
                self.migration_scheduler.schedule(block_id, R)
            if 'COMPLETE_MIGRATION' in action.actions:
                self.migration_scheduler.schedule(block_id, R)

            # Upgrade 1: Predictive ECC mode update from telemetry + predictions.
            ecc_event = self.predictive_ecc.update_ecc_policy({
                'block_id': block_id,
                'rber': raw_signals.get('rber', 0.0),
                'ecc_correction_count': raw_signals.get('ecc_errors', 0.0),
                'ldpc_iteration_count': raw_signals.get('ldpc_iterations', 0.0),
                'pe_cycles': block.pe_count,
                'pe_max': getattr(block, 'pe_max', 100000),
                'latency_ns': raw_signals.get('latency_index', 0.0),
                'failure_risk_score': R,
                'degradation_trend': slope,
                'remaining_useful_life': ctf_point,
                'syndrome_clean': raw_signals.get('ecc_errors', 0) <= 0,
            })

            # Upgrade 2: Secure diagnostic report emission for critical tiers.
            if action.state in ('AGGRESSIVE_INTERVENTION', 'IMMEDIATE_RETIREMENT'):
                snapshot = self.oob_diagnostics.retrieve_diagnostic_snapshot(
                    smart_metrics=self.smart_collector.get_standard_smart(),
                    ecc_stats={
                        'mode': ecc_event.get('mode', 'LIGHT_ECC'),
                        'stage': ecc_event.get('stage', 'SYNDROME_CHECK'),
                        'ldpc_mode': ldpc_mode,
                        'ldpc_rate_code': ldpc_rate_code,
                        's10_syn': float(s10_syn),
                        's10_sat': float(s10_sat),
                    },
                    bbt_stats=self.bbm.get_stats() if hasattr(self.bbm, 'get_stats') else {},
                    predictive_health={
                        'block_id': block_id,
                        'risk': R,
                        'rul_cycles': ctf_point,
                        'phase': phase,
                    },
                )
                self.oob_diagnostics.send_health_report(snapshot, prefer_channel='BLE')

            # Track risk scores
            self._last_risk_scores[block_id] = R

            # Track history for degradation chart
            if block_id not in self._risk_history:
                self._risk_history[block_id] = []
            self._risk_history[block_id].append({
                'step': self._step_count,
                'cycle': block.pe_count,
                'R': round(R, 4),
                'R_lo': round(R_lo, 4),
                'R_hi': round(R_hi, 4),
                'f_fused': round(f_fused, 4),
                'f_fused_fleet': round(f_fused_adjusted, 4),
                'beta': round(beta, 4),
                'phase': phase,
                'failure_pattern': pattern,
                'maintenance_windows': windows_dict,
                'feature_count': len(features_109),
                'cycles_to_failure': ctf_point,
                'trust': trust,
                'fleet_drive': fleet_drive,
                'ldpc_mode': ldpc_mode,
                'ldpc_rate_code': ldpc_rate_code,
                's10_lid': round(s10_lid, 4),
                's10_syn': round(s10_syn, 4),
                's10_sat': round(s10_sat, 4),
                'risk_mode_tag': action.state,
                'workload': workload,
                'smart_validation': smart_validation,
                'ecc_mode': ecc_event.get('mode', 'LIGHT_ECC'),
                'ecc_stage': ecc_event.get('stage', 'SYNDROME_CHECK'),
            })
            # Keep history bounded
            if len(self._risk_history[block_id]) > 500:
                self._risk_history[block_id] = self._risk_history[block_id][-500:]

            # Find top contributing signal
            contributions = self.fusion_engine.get_contributions(block_id)
            top_signal = max(contributions, key=contributions.get) if contributions else 'S1_ECR'

            # Add IFAD healthy sample if low risk
            if R < 0.2:
                self.ifad.add_healthy_sample(signal_vec_10)

            report = BlockRiskReport(
                block_id=block_id,
                R=round(R, 4),
                R_lo=round(R_lo, 4),
                R_hi=round(R_hi, 4),
                phase=phase,
                ampe_state=action.state,
                top_signal=top_signal,
                signals_dict=dict(norm_signals),
                beta=round(beta, 4),
                slope=round(slope, 6),
                f_fused=round(f_fused, 4),
                ldpc_rate_code=ldpc_rate_code,
                s10_lid=round(s10_lid, 4),
                s10_syn=round(s10_syn, 4),
                s10_sat=round(s10_sat, 4),
                ldpc_mode=ldpc_mode,
                P_TCN=round(P_TCN, 4) if P_TCN is not None else None,
                ampe_tier_int=ampe_tier_int,
                cycles_to_failure=ctf_point,
                weibull_beta=round(beta, 4),
                beta_phase=phase,
                shap_top3=[],
                explanation='explanation unavailable',
                failure_pattern=pattern,
                maintenance_windows=windows_dict,
                trust=trust,
                feature_count=len(features_109),
                workload_label=workload.get('workload', 'MIXED_WORKLOAD'),
                workload_confidence=float(workload.get('confidence', 0.0)),
                smart_validation=smart_validation,
                ecc_mode=ecc_event.get('mode', 'LIGHT_ECC'),
                ecc_stage=ecc_event.get('stage', 'SYNDROME_CHECK'),
            )
            reports.append(report)

            self._last_risk_scores[block_id] = R
            # Extend latest block risk cache with rich metadata used by API/UI.
            if block_id not in self._risk_history or not self._risk_history[block_id]:
                self._risk_history[block_id] = []

            if self._step_count % cfg.gc_every_n_steps == 0:
                import gc
                gc.collect()

        # Advance migration scheduler
        completed_jobs = self.migration_scheduler.step(len(self.nand_sim.blocks))

        # Track completed migrations
        for job_id in completed_jobs:
            self.outcome_tracker.record(job_id, 0, [], {})

        # Periodically attempt IFAD refit
        if self._step_count % 100 == 0:
            self.ifad.maybe_refit()

        # Check migration outcomes
        self.outcome_tracker.check_destinations(self._last_risk_scores)

        # Tier-5 fleet intelligence cycle every step for near-real-time dashboarding.
        try:
            self.fleet_intelligence.run_cycle()
        except Exception:
            pass

        return reports

    def get_block_risk(self, block_id: int) -> dict:
        """Get latest risk info for a single block."""
        R = self._last_risk_scores.get(block_id, 0.0)
        history = self._risk_history.get(block_id, [])
        last = history[-1] if history else {}

        return {
            'block_id': block_id,
            'R': R,
            'R_lo': last.get('R_lo', 0.0),
            'R_hi': last.get('R_hi', 0.0),
            'phase': last.get('phase', 'STABLE'),
            'ampe_state': self.policy_engine.get_state(block_id),
            'beta': last.get('beta', 1.0),
            'slope': last.get('slope', 0.0),
            'f_fused': last.get('f_fused', 0.0),
            'f_fused_fleet': last.get('f_fused_fleet', last.get('f_fused', 0.0)),
            'fleet_drive': last.get('fleet_drive', block_id // 26),
            'ldpc_mode': last.get('ldpc_mode', self.ldpc_controller.get_mode()),
            'risk_mode_tag': last.get('risk_mode_tag', self.policy_engine.get_state(block_id)),
            'failure_pattern': last.get('failure_pattern', {'pattern': 'NORMAL'}),
            'maintenance_windows': last.get('maintenance_windows', []),
            'feature_count': last.get('feature_count', 0),
            'cycles_to_failure': last.get('cycles_to_failure', 0),
            'trust': last.get('trust', {}),
            'workload': last.get('workload', {'workload': 'MIXED_WORKLOAD', 'confidence': 0.0}),
            'smart_validation': last.get('smart_validation', {'status': 'VALID'}),
            'ecc_mode': last.get('ecc_mode', 'LIGHT_ECC'),
            'ecc_stage': last.get('ecc_stage', 'SYNDROME_CHECK'),
        }

    def get_block_history(self, block_id: int, n: int = 100) -> list[dict]:
        """Get risk score history for a block."""
        history = self._risk_history.get(block_id, [])
        return history[-n:]

    def get_all_risks(self) -> list[dict]:
        """Get risk summary for all blocks (for heatmap)."""
        results = []
        for block_id, R in self._last_risk_scores.items():
            hist = self._risk_history.get(block_id, [])
            last = hist[-1] if hist else {}
            results.append({
                'block_id': block_id,
                'R': round(R, 4),
                'state': self.policy_engine.get_state(block_id),
                'failure_pattern': last.get('failure_pattern', {'pattern': 'NORMAL'}),
                'feature_count': last.get('feature_count', 0),
                'ecc_mode': last.get('ecc_mode', 'LIGHT_ECC'),
                'ldpc_mode': last.get('ldpc_mode', self.ldpc_controller.get_mode()),
                'ldpc_rate_code': last.get('ldpc_rate_code', self.ldpc_controller.mode_to_rate_code(self.ldpc_controller.get_mode())),
                's10_lid': last.get('s10_lid', 0.0),
                's10_syn': last.get('s10_syn', 0.0),
                's10_sat': last.get('s10_sat', 0.0),
            })
        return results

    def get_health_summary(self) -> dict:
        """Get overall system health summary."""
        risks = list(self._last_risk_scores.values())
        return {
            'status': 'ok',
            'blocks_total': len(self.nand_sim.blocks),
            'blocks_analyzed': len(risks),
            'R_mean': round(sum(risks) / max(1, len(risks)), 4) if risks else 0.0,
            'R_max': round(max(risks), 4) if risks else 0.0,
            'ampe_states': self.policy_engine.get_state_summary(),
            'migration_queue': self.migration_scheduler.get_queue_status(),
            'ecc': self.predictive_ecc.get_status(limit=100),
            'security': self.oob_diagnostics.get_security_status(),
            'logic_optimization': self.logic_optimization_results,
            'fleet': self.get_fleet_health(),
            'step': self._step_count,
        }

    def get_fleet_status(self) -> dict:
        return self.fleet_intelligence.get_status()

    def get_fleet_alerts(self) -> dict:
        return self.fleet_intelligence.get_alerts()

    def get_fleet_health(self) -> dict:
        return self.fleet_intelligence.get_health()

    def get_ecc_status(self, limit: int = 200) -> dict:
        return self.predictive_ecc.get_status(limit=limit)

    def get_security_diagnostics_status(self) -> dict:
        return self.oob_diagnostics.get_security_status()

    def get_logic_optimization_status(self) -> dict:
        return dict(self.logic_optimization_results)

    def get_workload_status(self, limit: int = 50) -> dict:
        """Get latest workload classifications across blocks."""
        items = []
        for block_id, data in self._latest_workload_status.items():
            items.append({
                'block_id': block_id,
                'workload': data.get('workload', 'MIXED_WORKLOAD'),
                'confidence': data.get('confidence', 0.0),
                'features': data.get('features', {}),
            })
        items.sort(key=lambda x: x.get('confidence', 0.0), reverse=True)
        return {
            'count': len(items),
            'blocks': items[:max(1, limit)],
        }

    def get_failure_pattern_library(self, limit: int = 200) -> dict:
        """Expose self-learning failure pattern library."""
        return self.failure_pattern_library.get_library_snapshot(limit=limit)

    def get_smart_validation_status(self, limit: int = 100) -> dict:
        """Expose SMART integrity validation summary."""
        return self.smart_validator.get_summary(limit=limit)

    def get_maintenance_window(self, horizon_hours: int = 24) -> dict:
        """Provide recommended predictive maintenance window."""
        risks = sorted(self._last_risk_scores.values(), reverse=True)
        peak = risks[0] if risks else 0.0
        curve = [
            {'hour': 0, 'failure_probability': min(1.0, peak * 0.7)},
            {'hour': max(1, horizon_hours // 2), 'failure_probability': min(1.0, peak * 0.9 + 0.03)},
            {'hour': horizon_hours, 'failure_probability': min(1.0, peak * 1.15 + 0.05)},
        ]
        return self.migration_scheduler.calculate_optimal_maintenance_window(
            failure_probability_curve=curve,
            horizon_hours=horizon_hours,
        )

    def inject_fault(self, fault_type: str, **kwargs) -> dict:
        """Inject a fault for demo purposes.

        Args:
            fault_type: 'thermal_spike' or 'read_disturb'
            **kwargs: type-specific parameters

        Returns:
            Dict describing what was injected
        """
        if fault_type == 'thermal_spike':
            block_zone = kwargs.get('block_zone', 0)
            intensity = kwargs.get('intensity', 0.8)
            affected = []
            for block in self.nand_sim.blocks:
                if block.zone_id == block_zone and not block.is_bad:
                    # Boost thermal stress
                    block.pe_count = int(block.pe_count + block.pe_max * intensity * 0.1)
                    block.ecc_errors_recent = int(block.ecc_errors_recent + 20 * intensity)
                    block.read_count = int(block.read_count + 5000 * intensity)
                    affected.append(block.pba)
            return {'fault': 'thermal_spike', 'zone': block_zone, 'affected_blocks': len(affected)}

        elif fault_type == 'read_disturb':
            block_id = kwargs.get('block_id', 0)
            multiplier = kwargs.get('multiplier', 5)
            if block_id < len(self.nand_sim.blocks):
                block = self.nand_sim.blocks[block_id]
                block.read_count = int(block.read_count * multiplier + 10000)
                block.ecc_errors_recent = int(block.ecc_errors_recent + 15 * multiplier)
                return {'fault': 'read_disturb', 'block_id': block_id, 'multiplier': multiplier}

        return {'fault': fault_type, 'status': 'unknown_type'}
