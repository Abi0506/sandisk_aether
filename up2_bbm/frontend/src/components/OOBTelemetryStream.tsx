import React, { useRef, useEffect } from 'react';
import type { SimEvent, SimulationSnapshot } from '../types/simulation';

interface Props {
  snapshot: SimulationSnapshot | null;
  history: SimulationSnapshot[];
}

interface LogEntry {
  step: number;
  text: string;
  color: string;
}

export default function OOBTelemetryStream({ snapshot, history }: Props) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const entries: LogEntry[] = [];

  // Build log entries from history
  for (const snap of history.slice(-50)) {
    // Health packet
    const atRisk = snap.ml_predictions.filter((p) => p.will_fail);
    const topRisk = atRisk.length > 0
      ? atRisk.reduce((best, p) => (p.failure_probability > best.failure_probability ? p : best))
      : null;

    entries.push({
      step: snap.step,
      text: `HEALTH_PACKET | Bad: ${snap.up2_stats.total_bad_blocks} | Pre-Bad: ${snap.predictive_catches} | Top Risk: ${
        topRisk ? `PBA#${topRisk.pba} (${(topRisk.failure_probability * 100).toFixed(0)}%)` : 'None'
      }`,
      color: 'text-green-400',
    });

    // Events
    for (const ev of snap.new_events) {
      if (ev.event === 'PRE_BAD') {
        entries.push({
          step: snap.step,
          text: `ML_PREDICTION | PBA#${String(ev.pba).padStart(3, '0')} | health=${ev.health_score ?? '?'} | ⚠ PRE-BAD`,
          color: 'text-yellow-400',
        });
      } else if (ev.event === 'RUNTIME_BAD') {
        entries.push({
          step: snap.step,
          text: `BLOCK_RETIRED | PBA#${String(ev.pba).padStart(3, '0')} | Reason: RUNTIME_BAD | Predictive: ${ev.predictive}`,
          color: 'text-red-400',
        });
      }
    }

    // ML prediction log entries
    for (const pred of snap.ml_predictions.filter((p) => p.will_fail).slice(0, 2)) {
      entries.push({
        step: snap.step,
        text: `ML_PREDICT  | PBA#${String(pred.pba).padStart(3, '0')} | fail_prob=${pred.failure_probability.toFixed(2)} | vref=${pred.optimal_vref_shift.toFixed(1)}mV`,
        color: 'text-purple-400',
      });
    }
  }

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [entries.length]);

  return (
    <div className="bg-gray-900 rounded-lg p-4">
      <div className="flex items-center gap-2 mb-3">
        <h3 className="text-sm font-semibold text-gray-300">OOB Telemetry Stream</h3>
        <span className="px-2 py-0.5 bg-green-900 text-green-400 text-[9px] rounded-full font-bold animate-pulse">
          INDEPENDENT OF HOST BUS
        </span>
      </div>

      <div
        ref={scrollRef}
        className="bg-black rounded p-2 font-mono text-[10px] leading-relaxed h-[300px] overflow-y-auto scrollbar-thin"
      >
        {entries.length === 0 ? (
          <div className="text-gray-600">Awaiting telemetry...</div>
        ) : (
          entries.slice(-100).map((entry, i) => (
            <div key={i} className={entry.color}>
              <span className="text-gray-600">[Step {String(entry.step).padStart(4, ' ')}]</span>{' '}
              {entry.text}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
