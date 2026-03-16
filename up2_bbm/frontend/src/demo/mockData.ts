import type { BlockState, SimulationSnapshot } from '../types/simulation';

function clamp(v: number, lo: number, hi: number) {
  return Math.max(lo, Math.min(hi, v));
}

function makeBlock(pba: number, step: number): BlockState {
  const peMax = 3000;
  const wear = clamp((step * 4 + (pba % 31) * 3) / peMax, 0, 1);
  const health = clamp(100 - wear * 100 + (Math.random() - 0.5) * 8, 0, 100);
  const isRuntimeBad = health < 8;
  const isPreBad = !isRuntimeBad && health < 22;
  return {
    pba,
    pe_count: Math.floor(wear * peMax),
    pe_max: peMax,
    health_score: Number(health.toFixed(2)),
    is_factory_bad: pba % 97 === 0,
    is_runtime_bad: isRuntimeBad,
    is_pre_bad: isPreBad,
    ecc_errors_recent: Math.floor((1 - health / 100) * 120),
    ecc_errors_total: Math.floor((1 - health / 100) * 1500),
    last_erase_latency_us: 40 + (1 - health / 100) * 420,
    read_count: 100 + step * 20 + (pba % 11) * 7,
    wl_bitmap: Math.floor((1 - health / 100) * 0xff),
    zone_id: pba % 4,
    program_time_deviation: (1 - health / 100) * 1.4,
    avg_ecc_per_read: (1 - health / 100) * 0.6,
  };
}

export function generateMockSnapshot(step: number): SimulationSnapshot {
  const totalBlocks = 256;
  const blocks = Array.from({ length: totalBlocks }, (_, i) => makeBlock(i, step));
  const badCount = blocks.filter((b) => b.is_runtime_bad || b.is_factory_bad || b.is_pre_bad).length;

  const mlPredictions = blocks
    .filter((b) => !b.is_runtime_bad && !b.is_factory_bad)
    .map((b) => {
      const failProb = clamp((100 - b.health_score) / 100 + Math.random() * 0.12, 0, 0.99);
      return {
        pba: b.pba,
        failure_probability: Number(failProb.toFixed(4)),
        will_fail: failProb > 0.62,
        optimal_vref_shift: Number(((1 - b.health_score / 100) * 120).toFixed(2)),
        shap_top3: [
          { signal: 'wear_ratio', contribution: Number((0.3 + Math.random() * 0.2).toFixed(4)), direction: 'increasing_risk' as const },
          { signal: 'rber', contribution: Number((0.2 + Math.random() * 0.15).toFixed(4)), direction: 'increasing_risk' as const },
          { signal: 'temperature', contribution: Number((-0.1 + Math.random() * 0.1).toFixed(4)), direction: 'decreasing_risk' as const },
        ],
        explanation: 'wear_ratio is the primary risk driver',
      };
    })
    .sort((a, b) => b.failure_probability - a.failure_probability)
    .slice(0, 20);

  return {
    step,
    blocks,
    up2_stats: {
      total_bad_blocks: badCount,
      csbf_memory_kb: 0.125,
      rhb_memory_kb: Number((0.005 * badCount).toFixed(4)),
      total_memory_kb: Number((0.125 + 0.005 * badCount).toFixed(4)),
      query_count: step * 20,
      false_positive_rate: 0.004,
      p50_latency_ns: 90,
      p99_latency_ns: 450,
      p999_latency_ns: 980,
      zsl_append_count: Math.floor(step * 0.8),
      zsl_vs_bbt_wear_ratio: 0.72,
      wlhm_recovered_mb: Number((step * 0.03).toFixed(2)),
    },
    baseline_stats: {
      bad_count: badCount,
      memory_kb: 0.25,
      p50_latency_ns: 220,
      p99_latency_ns: 1300,
      erase_count: step * 7,
    },
    new_events: [],
    total_bad_blocks_up2: badCount,
    total_bad_blocks_baseline: badCount,
    predictive_catches: Math.floor(step * 0.6),
    ml_predictions: mlPredictions,
  };
}
