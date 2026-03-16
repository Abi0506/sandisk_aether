import React, { useState, useEffect, useCallback } from 'react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts';
import { getApiBase } from '../../utils/backendBase';

interface SignalData {
  name: string;
  contribution: number;
  normalized: number;
}

interface Props {
  selectedBlockId: number | null;
}

const SIGNAL_COLORS: Record<string, string> = {
  S1_ECR: '#ef4444', S2_ECD: '#f97316', S3_RDA: '#eab308',
  S4_PLD: '#22c55e', S5_VSI: '#14b8a6', S6_TSS: '#3b82f6',
  S7_WLG: '#8b5cf6', S8_CMR: '#ec4899', S9_RGV: '#6366f1',
  S10_LID: '#a855f7',
};

export default function SignalAttribution({ selectedBlockId }: Props) {
  const [signals, setSignals] = useState<SignalData[]>([]);

  const fetchSignals = useCallback(async (blockId: number) => {
    try {
      const res = await fetch(`${getApiBase()}/prism/blocks/${blockId}/signals`);
      if (res.ok) {
        const data = await res.json();
        const contrib = data.contributions ?? {};
        const norm = data.normalized ?? {};
        const arr: SignalData[] = Object.keys(contrib).map((name) => ({
          name,
          contribution: contrib[name] ?? 0,
          normalized: norm[name] ?? 0,
        }));
        arr.sort((a, b) => b.contribution - a.contribution);
        setSignals(arr);
      }
    } catch { /* ignore */ }
  }, []);

  useEffect(() => {
    if (selectedBlockId !== null) {
      fetchSignals(selectedBlockId);
      const interval = setInterval(() => fetchSignals(selectedBlockId), 3000);
      return () => clearInterval(interval);
    }
    setSignals([]);
  }, [selectedBlockId, fetchSignals]);

  if (selectedBlockId === null) {
    return (
      <div className="bg-gray-900 rounded-lg p-4 text-center text-gray-500 text-xs">
        Select a block to view signal attribution
      </div>
    );
  }

  return (
    <div className="bg-gray-900 rounded-lg p-3">
      <h3 className="text-xs font-semibold text-gray-400 mb-2">
        Block {selectedBlockId} — Signal Contributions
      </h3>
      {signals.length === 0 ? (
        <div className="text-gray-600 text-xs text-center py-8">No data</div>
      ) : (
        <ResponsiveContainer width="100%" height={200}>
          <BarChart data={signals} layout="vertical" margin={{ left: 50, right: 10 }}>
            <XAxis type="number" domain={[0, 'auto']} tick={{ fill: '#6b7280', fontSize: 9 }} />
            <YAxis type="category" dataKey="name" tick={{ fill: '#9ca3af', fontSize: 9 }} width={55} />
            <Tooltip
              contentStyle={{ backgroundColor: '#1f2937', border: 'none', fontSize: 10 }}
              formatter={(value: number) => value.toFixed(4)}
            />
            <Bar dataKey="contribution" name="Contribution">
              {signals.map((s) => (
                <Cell key={s.name} fill={SIGNAL_COLORS[s.name] ?? '#6b7280'} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      )}
    </div>
  );
}
