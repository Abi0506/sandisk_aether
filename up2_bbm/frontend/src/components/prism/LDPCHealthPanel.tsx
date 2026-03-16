import React, { useEffect, useState } from 'react';
import {
  BarChart, Bar, XAxis, YAxis, Tooltip,
  Cell, ResponsiveContainer,
} from 'recharts';
import { getApiBase } from '../../utils/backendBase';

interface Props {
  blocks: any[];
}

const RATE_COLORS = ['#22c55e', '#22c55e', '#eab308', '#f97316', '#ef4444'];
const RATE_LABELS = ['7/8', '7/8', '13/16', '3/4', '5/8'];

export default function LDPCHealthPanel({ blocks }: Props) {
  const [ldpcStatus, setLdpcStatus] = useState<any>(null);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      try {
        const url = `${getApiBase()}/prism/ldpc/status?limit=6`;
        const r = await fetch(url);
        if (!r.ok) return;
        const d = await r.json();
        if (!cancelled) setLdpcStatus(d);
      } catch {
        if (!cancelled) setLdpcStatus(null);
      }
    };

    load();
    const id = window.setInterval(load, 2000);
    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, []);

  const rateDistribution = [0, 1, 2, 3, 4].map((r) => ({
    rate: RATE_LABELS[r],
    count: blocks.filter((b) => (b.ldpc_rate_code ?? 0) === r).length,
    color: RATE_COLORS[r],
  }));

  const saturatedFromBlocks = blocks.filter((b) => (b.s10_sat ?? 0) > 0.5).length;
  const avgLIDFromBlocks =
    blocks.reduce((a, b) => a + (b.s10_lid ?? 0), 0) /
    Math.max(blocks.length, 1);
  const tier4FromBlocks = blocks.filter((b) => (b.ldpc_rate_code ?? 0) === 4).length;

  const history = Array.isArray(ldpcStatus?.history) ? ldpcStatus.history : [];
  const recent = history.slice(-20);
  const derivedAvgLID = Math.min(1, Math.max(0, Number(ldpcStatus?.config?.max_iter ?? 0) / 50));
  const derivedSaturated = recent.filter((h: any) => String(h?.mode) === 'ultra_robust').length;
  const derivedTier4 = recent.filter((h: any) => String(h?.mode) === 'ultra_robust').length;

  // Prefer direct block-level telemetry; fall back to controller activity when decoder internals are unavailable.
  const avgLID = avgLIDFromBlocks > 0 ? avgLIDFromBlocks : derivedAvgLID;
  const saturated = saturatedFromBlocks > 0 ? saturatedFromBlocks : derivedSaturated;
  const tier4Count = tier4FromBlocks > 0 ? tier4FromBlocks : derivedTier4;

  return (
    <div className="bg-gray-900 rounded-lg p-3 border border-gray-800">
      <h3 className="text-xs font-semibold text-gray-300 mb-2 tracking-wide uppercase">
        LDPC Adaptive Health
      </h3>

      {/* Stats row */}
      <div className="grid grid-cols-3 gap-2 mb-3">
        <div className="bg-gray-950 rounded p-2 text-center">
          <div className="text-lg font-bold text-blue-400">
            {(avgLID * 100).toFixed(1)}%
          </div>
          <div className="text-[9px] text-gray-500 uppercase">Avg Iter Depth</div>
        </div>
        <div className="bg-gray-950 rounded p-2 text-center">
          <div className="text-lg font-bold text-yellow-400">{saturated}</div>
          <div className="text-[9px] text-gray-500 uppercase">Saturation Events</div>
        </div>
        <div className="bg-gray-950 rounded p-2 text-center">
          <div className="text-lg font-bold text-red-400">{tier4Count}</div>
          <div className="text-[9px] text-gray-500 uppercase">5/8 Rate Blocks</div>
        </div>
      </div>

      {/* Bar chart */}
      <div className="text-[9px] text-gray-500 mb-1 uppercase">
        Code rate distribution across blocks
      </div>
      <ResponsiveContainer width="100%" height={120}>
        <BarChart data={rateDistribution} barCategoryGap="20%">
          <XAxis
            dataKey="rate"
            tick={{ fontSize: 10, fill: '#9ca3af' }}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            tick={{ fontSize: 10, fill: '#6b7280' }}
            axisLine={false}
            tickLine={false}
            width={30}
          />
          <Tooltip
            contentStyle={{
              background: '#111',
              border: 'none',
              borderRadius: 6,
              fontSize: 11,
              color: '#e5e7eb',
            }}
          />
          <Bar dataKey="count" radius={[4, 4, 0, 0]}>
            {rateDistribution.map((entry, idx) => (
              <Cell key={idx} fill={entry.color} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>

      <div className="mt-3 pt-2 border-t border-gray-800">
        <div className="text-[9px] text-gray-500 mb-1 uppercase">LDPC controller mode</div>
        <div className="text-xs text-cyan-300 font-semibold">
          {ldpcStatus?.mode || 'unavailable'}
        </div>
        {ldpcStatus?.config && (
          <div className="text-[10px] text-gray-500 mt-1">
            rate={ldpcStatus.config.code_rate} | iter={ldpcStatus.config.max_iter} | q={ldpcStatus.config.quant_bits}
          </div>
        )}
        {!!ldpcStatus?.history?.length && (
          <div className="mt-2 max-h-24 overflow-y-auto space-y-1">
            {ldpcStatus.history.slice(-4).reverse().map((h: any, idx: number) => (
              <div key={idx} className="text-[10px] text-gray-400 bg-gray-950 rounded px-2 py-1">
                {h.mode} | block {h.block_id ?? '-'} | {h.reason}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
