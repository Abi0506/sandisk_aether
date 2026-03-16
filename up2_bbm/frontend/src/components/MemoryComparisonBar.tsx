import React from 'react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, Cell } from 'recharts';
import type { UP2Stats, BaselineStats } from '../types/simulation';

interface Props {
  up2Stats: UP2Stats;
  baselineStats: BaselineStats;
}

export default function MemoryComparisonBar({ up2Stats, baselineStats }: Props) {
  const up2Total = up2Stats.total_memory_kb;
  const baselineTotal = baselineStats.memory_kb;
  const savings = baselineTotal > 0 ? ((1 - up2Total / baselineTotal) * 100) : 0;
  const recoveredKb = up2Stats.wlhm_recovered_mb * 1024;

  const data = [
    {
      name: 'CSBF',
      value: up2Stats.csbf_memory_kb,
      fill: '#3B82F6',
    },
    {
      name: 'RHB',
      value: up2Stats.rhb_memory_kb,
      fill: '#60A5FA',
    },
    {
      name: 'AETHER Total',
      value: up2Total,
      fill: '#2563EB',
    },
    {
      name: 'Flat BBT',
      value: baselineTotal,
      fill: '#DC2626',
    },
  ];

  return (
    <div className="bg-gray-900 rounded-lg p-4">
      <h3 className="text-sm font-semibold text-gray-300 mb-1">
        Memory Usage Comparison
      </h3>
      <div className="text-xs text-green-400 mb-3">
        {savings > 0
          ? `AETHER uses ${savings.toFixed(1)}% less memory than flat BBT`
          : 'Collecting data...'}
      </div>

      <ResponsiveContainer width="100%" height={180}>
        <BarChart data={data} layout="vertical" margin={{ left: 80, right: 20 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
          <XAxis type="number" tick={{ fill: '#9CA3AF', fontSize: 11 }} label={{ value: 'KB', position: 'bottom', fill: '#9CA3AF', fontSize: 10 }} />
          <YAxis type="category" dataKey="name" tick={{ fill: '#9CA3AF', fontSize: 11 }} width={80} />
          <Tooltip
            contentStyle={{ backgroundColor: '#1F2937', border: '1px solid #374151', borderRadius: 6, fontSize: 12 }}
            labelStyle={{ color: '#E5E7EB' }}
            formatter={(v: number) => `${v.toFixed(4)} KB`}
          />
          <Bar dataKey="value" radius={[0, 4, 4, 0]}>
            {data.map((entry, i) => (
              <Cell key={i} fill={entry.fill} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>

      <div className="mt-2 grid grid-cols-4 gap-2 text-center text-[11px]">
        <div className="bg-gray-800 rounded p-2">
          <div className="text-blue-400 font-mono">{up2Total.toFixed(3)} KB</div>
          <div className="text-gray-500">AETHER</div>
        </div>
        <div className="bg-gray-800 rounded p-2">
          <div className="text-red-400 font-mono">{baselineTotal.toFixed(3)} KB</div>
          <div className="text-gray-500">Flat BBT</div>
        </div>
        <div className="bg-gray-800 rounded p-2">
          <div className="text-green-400 font-mono">{recoveredKb.toFixed(1)} KB</div>
          <div className="text-gray-500">WLHM Recovered</div>
        </div>
        <div className="bg-gray-800 rounded p-2">
          <div className="text-purple-400 font-mono">
            {up2Stats.memory_saving_vs_flat_pct?.toFixed(1) ?? '—'}%
          </div>
          <div className="text-gray-500">Memory Saved</div>
        </div>
      </div>

      {/* WLHM Tier 4 Status */}
      <div className="mt-3 bg-gray-800 rounded-lg p-3 border border-gray-700">
        <div className="flex items-center justify-between mb-2">
          <span className="text-xs font-semibold text-gray-400 uppercase tracking-wide">
            WLHM Tier 4 — Wordline Health
          </span>
          {(up2Stats.wlhm_active_blocks ?? 0) > 0 ? (
            <span className="px-2 py-0.5 text-[9px] font-bold rounded bg-green-900 text-green-300 animate-pulse">
              WLHM ACTIVE
            </span>
          ) : (
            <span className="px-2 py-0.5 text-[9px] font-bold rounded bg-gray-700 text-gray-500">
              WLHM DORMANT
            </span>
          )}
        </div>
        <div className="grid grid-cols-3 gap-2 text-center text-[10px]">
          <div>
            <div className="text-yellow-400 font-mono text-sm">
              {up2Stats.wlhm_active_blocks ?? 0}
            </div>
            <div className="text-gray-500">Blocks with degraded WLs</div>
          </div>
          <div>
            <div className="text-orange-400 font-mono text-sm">
              {up2Stats.wlhm_total_degraded_wordlines ?? 0}
            </div>
            <div className="text-gray-500">Total degraded wordlines</div>
          </div>
          <div>
            <div className="text-green-400 font-mono text-sm">
              {(up2Stats.wlhm_recovered_mb ?? 0).toFixed(3)} MB
            </div>
            <div className="text-gray-500">Storage recovered</div>
          </div>
        </div>
      </div>
    </div>
  );
}
