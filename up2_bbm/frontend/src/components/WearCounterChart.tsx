import React from 'react';
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import type { SimulationSnapshot } from '../types/simulation';

interface Props {
  history: SimulationSnapshot[];
}

export default function WearCounterChart({ history }: Props) {
  const data = history.map((snap) => ({
    step: snap.step,
    zsl_appends: snap.up2_stats.zsl_append_count,
    bbt_erases: snap.baseline_stats.erase_count,
  }));

  const lastSnap = history.length > 0 ? history[history.length - 1] : null;
  const ratio = lastSnap
    ? (lastSnap.baseline_stats.erase_count / Math.max(1, lastSnap.up2_stats.zsl_append_count)).toFixed(1)
    : '—';

  return (
    <div className="bg-gray-900 rounded-lg p-4">
      <h3 className="text-sm font-semibold text-gray-300 mb-1">Wear Counter (BBT Erases vs ZSL Appends)</h3>
      <div className="text-xs text-yellow-400 mb-3">
        Baseline is {ratio}× more wear than UP²-BBM
      </div>
      <ResponsiveContainer width="100%" height={200}>
        <AreaChart data={data} margin={{ left: 10, right: 10, top: 5, bottom: 5 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
          <XAxis dataKey="step" tick={{ fill: '#9CA3AF', fontSize: 10 }} />
          <YAxis tick={{ fill: '#9CA3AF', fontSize: 10 }} />
          <Tooltip
            contentStyle={{ backgroundColor: '#1F2937', border: '1px solid #374151', borderRadius: 6, fontSize: 12 }}
          />
          <Legend wrapperStyle={{ fontSize: 11 }} />
          <Area type="monotone" dataKey="zsl_appends" stroke="#3B82F6" fill="#3B82F6" fillOpacity={0.2} name="UP²-BBM ZSL" />
          <Area type="monotone" dataKey="bbt_erases" stroke="#DC2626" fill="#DC2626" fillOpacity={0.2} name="Baseline Erases" />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
