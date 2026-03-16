export interface BlockState {
  pba: number;
  pe_count: number;
  pe_max: number;
  health_score: number;
  is_factory_bad: boolean;
  is_runtime_bad: boolean;
  is_pre_bad: boolean;
  ecc_errors_recent: number;
  ecc_errors_total: number;
  last_erase_latency_us: number;
  read_count: number;
  wl_bitmap: number;
  zone_id: number;
  program_time_deviation: number;
  avg_ecc_per_read: number;
}

export interface UP2Stats {
  total_bad_blocks: number;
  csbf_memory_kb: number;
  rhb_memory_kb: number;
  total_memory_kb: number;
  query_count: number;
  false_positive_rate: number;
  csbf_false_positive_rate?: number;
  memory_saving_vs_flat_pct?: number;
  lookup_complexity?: string;
  p50_latency_ns: number;
  p99_latency_ns: number;
  p999_latency_ns: number;
  zsl_append_count: number;
  zsl_vs_bbt_wear_ratio: number;
  wlhm_recovered_mb: number;
  wlhm_active_blocks?: number;
  wlhm_total_degraded_wordlines?: number;
}

export interface BaselineStats {
  bad_count: number;
  memory_kb: number;
  p50_latency_ns: number;
  p99_latency_ns: number;
  erase_count: number;
}

export interface MLPrediction {
  pba: number;
  failure_probability: number;
  will_fail: boolean;
  optimal_vref_shift: number;
  features?: number[];
  health_score?: number;
  shap_top3?: Array<{
    signal: string;
    contribution: number;
    direction: 'increasing_risk' | 'decreasing_risk';
  }>;
  explanation?: string;
}

export interface SimEvent {
  pba: number;
  event: string;
  predictive: boolean;
  pe_count?: number;
  health_score?: number;
}

export interface SimulationSnapshot {
  step: number;
  blocks: BlockState[];
  up2_stats: UP2Stats;
  baseline_stats: BaselineStats;
  new_events: SimEvent[];
  total_bad_blocks_up2: number;
  total_bad_blocks_baseline: number;
  predictive_catches: number;
  ml_predictions: MLPrediction[];
}
