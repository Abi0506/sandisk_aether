import React from 'react';
import type { MLPrediction } from '../types/simulation';

interface Props {
  predictions: MLPrediction[];
  predictiveCatches: number;
}

export default function MLPredictionPanel({ predictions, predictiveCatches }: Props) {
  const atRisk = predictions.filter((p) => p.will_fail);
  const avgVref =
    predictions.length > 0
      ? predictions.reduce((s, p) => s + Math.abs(p.optimal_vref_shift), 0) / predictions.length
      : 0;

  return (
    <div className="bg-gray-900 rounded-lg p-4">
      <h3 className="text-sm font-semibold text-gray-300 mb-3">TinyML Predictions</h3>

      {/* Aggregate stats */}
      <div className="grid grid-cols-2 gap-2 mb-3 text-center text-[11px]">
        <div className="bg-gray-800 rounded p-2">
          <div className="text-blue-400 font-mono text-lg">{predictions.length}</div>
          <div className="text-gray-500">Monitored</div>
        </div>
        <div className="bg-gray-800 rounded p-2">
          <div className="text-purple-400 font-mono text-lg">{predictiveCatches}</div>
          <div className="text-gray-500">Predictive Catches</div>
        </div>
        <div className="bg-gray-800 rounded p-2">
          <div className="text-red-400 font-mono text-lg">{atRisk.length}</div>
          <div className="text-gray-500">At Risk</div>
        </div>
        <div className="bg-gray-800 rounded p-2">
          <div className="text-cyan-400 font-mono text-lg">{avgVref.toFixed(1)} mV</div>
          <div className="text-gray-500">Avg |Vref|</div>
        </div>
      </div>

      {/* Prediction list */}
      <div className="space-y-1 max-h-[280px] overflow-y-auto scrollbar-thin">
        {predictions.slice(0, 30).map((pred) => (
          <div
            key={pred.pba}
            className="flex items-center gap-2 bg-gray-800 rounded px-2 py-1 text-[11px]"
          >
            {/* PBA badge */}
            <span
              className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${
                pred.will_fail
                  ? 'bg-purple-900 text-purple-300'
                  : 'bg-green-900 text-green-300'
              }`}
            >
              #{pred.pba}
            </span>

            {/* Failure probability bar */}
            <div className="flex-1 h-2 bg-gray-700 rounded overflow-hidden">
              <div
                className="h-full rounded transition-all"
                style={{
                  width: `${(pred.failure_probability * 100).toFixed(0)}%`,
                  backgroundColor: pred.failure_probability > 0.5 ? '#DC2626' : '#22C55E',
                }}
              />
            </div>
            <span className="text-gray-400 w-10 text-right font-mono">
              {(pred.failure_probability * 100).toFixed(0)}%
            </span>

            {/* Vref badge */}
            <span className="text-cyan-400 font-mono w-16 text-right">
              {pred.optimal_vref_shift.toFixed(1)} mV
            </span>
          </div>
        ))}
        {predictions.length === 0 && (
          <div className="text-center text-gray-600 py-4 text-xs">No predictions yet</div>
        )}
      </div>
    </div>
  );
}
