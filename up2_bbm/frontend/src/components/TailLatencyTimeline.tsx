import React from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import type { SimulationSnapshot } from '../types/simulation';

interface Props {
  history: SimulationSnapshot[];
}

export default function TailLatencyTimeline({ history }: Props) {
  const data = history.map((snap) => ({
    step: snap.step,
    up2_p99: snap.up2_stats.p99_latency_ns,
    baseline_p99: snap.baseline_stats.p99_latency_ns,
  }));

  return (
    <div className="bg-gray-900 rounded-lg p-4">
      <h3 className="text-sm font-semibold text-gray-300 mb-3">Tail Latency Timeline (P99)</h3>
      <ResponsiveContainer width="100%" height={200}>
        <LineChart data={data} margin={{ left: 10, right: 10, top: 5, bottom: 5 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
          <XAxis dataKey="step" tick={{ fill: '#9CA3AF', fontSize: 10 }} />
          <YAxis tick={{ fill: '#9CA3AF', fontSize: 10 }} />
          <Tooltip
            contentStyle={{ backgroundColor: '#1F2937', border: '1px solid #374151', borderRadius: 6, fontSize: 12 }}
            formatter={(v: number) => `${v.toFixed(1)} ns`}
          />
          <Line type="monotone" dataKey="up2_p99" stroke="#3B82F6" strokeWidth={1.5} dot={false} name="UP²-BBM P99" />
          <Line type="monotone" dataKey="baseline_p99" stroke="#DC2626" strokeWidth={1.5} dot={false} name="Baseline P99" />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
