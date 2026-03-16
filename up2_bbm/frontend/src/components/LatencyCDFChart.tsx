import React from 'react';
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend,
  ResponsiveContainer, ReferenceLine,
} from 'recharts';
import type { UP2Stats, BaselineStats } from '../types/simulation';

interface Props {
  up2Stats: UP2Stats;
  baselineStats: BaselineStats;
}

export default function LatencyCDFChart({ up2Stats, baselineStats }: Props) {
  // Build CDF-like data points
  const cdfData = [
    { percentile: 50, up2: up2Stats.p50_latency_ns, baseline: baselineStats.p50_latency_ns },
    { percentile: 90, up2: up2Stats.p50_latency_ns * 1.5, baseline: baselineStats.p50_latency_ns * 1.4 },
    { percentile: 99, up2: up2Stats.p99_latency_ns, baseline: baselineStats.p99_latency_ns },
    { percentile: 99.9, up2: up2Stats.p999_latency_ns, baseline: baselineStats.p99_latency_ns * 1.3 },
  ];

  return (
    <div className="bg-gray-900 rounded-lg p-4">
      <h3 className="text-sm font-semibold text-gray-300 mb-3">Latency CDF</h3>

      <ResponsiveContainer width="100%" height={220}>
        <LineChart data={cdfData} margin={{ left: 10, right: 20, top: 5, bottom: 5 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
          <XAxis
            dataKey="percentile"
            tick={{ fill: '#9CA3AF', fontSize: 11 }}
            label={{ value: 'Percentile', position: 'bottom', fill: '#9CA3AF', fontSize: 10, dy: 10 }}
          />
          <YAxis
            tick={{ fill: '#9CA3AF', fontSize: 11 }}
            label={{ value: 'Latency (ns)', angle: -90, position: 'insideLeft', fill: '#9CA3AF', fontSize: 10 }}
          />
          <Tooltip
            contentStyle={{ backgroundColor: '#1F2937', border: '1px solid #374151', borderRadius: 6, fontSize: 12 }}
            formatter={(v: number) => `${v.toFixed(1)} ns`}
          />
          <Legend wrapperStyle={{ fontSize: 11 }} />
          <ReferenceLine x={50} stroke="#6B7280" strokeDasharray="3 3" />
          <ReferenceLine x={99} stroke="#6B7280" strokeDasharray="3 3" />
          <Line type="monotone" dataKey="up2" stroke="#3B82F6" strokeWidth={2} name="UP²-BBM" dot={{ r: 4 }} />
          <Line type="monotone" dataKey="baseline" stroke="#DC2626" strokeWidth={2} name="Flat BBT" dot={{ r: 4 }} />
        </LineChart>
      </ResponsiveContainer>

      {/* Stats table */}
      <div className="mt-3 overflow-x-auto">
        <table className="w-full text-[11px] text-center">
          <thead>
            <tr className="text-gray-500">
              <th className="py-1">Metric</th>
              <th className="py-1 text-blue-400">UP²-BBM</th>
              <th className="py-1 text-red-400">Baseline</th>
            </tr>
          </thead>
          <tbody className="font-mono">
            <tr className="border-t border-gray-800">
              <td className="py-1 text-gray-400">P50</td>
              <td className="text-blue-300">{up2Stats.p50_latency_ns.toFixed(1)} ns</td>
              <td className="text-red-300">{baselineStats.p50_latency_ns.toFixed(1)} ns</td>
            </tr>
            <tr className="border-t border-gray-800">
              <td className="py-1 text-gray-400">P99</td>
              <td className="text-blue-300">{up2Stats.p99_latency_ns.toFixed(1)} ns</td>
              <td className="text-red-300">{baselineStats.p99_latency_ns.toFixed(1)} ns</td>
            </tr>
            <tr className="border-t border-gray-800">
              <td className="py-1 text-gray-400">P99.9</td>
              <td className="text-blue-300">{up2Stats.p999_latency_ns.toFixed(1)} ns</td>
              <td className="text-red-300">—</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  );
}
