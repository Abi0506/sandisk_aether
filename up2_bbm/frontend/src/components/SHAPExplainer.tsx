import React from 'react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts';

type SHAPItem = {
  signal: string;
  contribution: number;
  direction: 'increasing_risk' | 'decreasing_risk';
};

type Props = {
  blockId?: number | null;
  blockData?: {
    shap_top3?: SHAPItem[];
    explanation?: string;
    failure_pattern?: {
      pattern?: string;
      description?: string;
      recommended_action?: string;
    };
  } | null;
};

export default function SHAPExplainer({ blockId, blockData }: Props) {
  const data = blockData?.shap_top3 ?? [];

  return (
    <div className="bg-gray-900 rounded-lg p-4">
      <div className="text-sm font-semibold text-gray-300">Why is block #{blockId ?? '-'} at risk?</div>
      <div className="text-xs text-gray-400 mb-3">{blockData?.explanation ?? 'explanation unavailable'}</div>

      {data.length === 0 ? (
        <div className="text-sm text-gray-500">SHAP analysis running...</div>
      ) : (
        <div className="h-56">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} layout="vertical" margin={{ left: 24 }}>
              <XAxis type="number" stroke="#9ca3af" />
              <YAxis type="category" dataKey="signal" stroke="#9ca3af" width={100} />
              <Tooltip
                contentStyle={{ backgroundColor: '#111827', border: '1px solid #374151', borderRadius: 8 }}
                formatter={(v: number) => [Number(v).toFixed(4), 'Contribution']}
              />
              <Bar dataKey="contribution" radius={[4, 4, 4, 4]}>
                {data.map((d, i) => (
                  <Cell key={`${d.signal}-${i}`} fill={d.contribution >= 0 ? '#ef4444' : '#22c55e'} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      <div className="mt-3 text-xs text-gray-300">
        Failure pattern: {blockData?.failure_pattern?.pattern ?? 'NORMAL'}
      </div>
      <div className="text-[11px] text-gray-400">{blockData?.failure_pattern?.description ?? 'No known failure pattern detected'}</div>
      <div className="text-[11px] text-amber-300">{blockData?.failure_pattern?.recommended_action ?? ''}</div>
    </div>
  );
}
