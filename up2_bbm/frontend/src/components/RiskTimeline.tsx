import React, { useMemo } from 'react';
import {
  ComposedChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
} from 'recharts';

type HistoryPoint = {
  step: number;
  R: number;
  state?: string;
  failure_pattern?: { pattern?: string; recommended_action?: string };
  cycles_to_failure?: number;
};

type Props = {
  history: HistoryPoint[];
  selectedBlock?: number | null;
};

export default function RiskTimeline({ history, selectedBlock }: Props) {
  const patternHistory = useMemo(() => {
    const out: Array<{ step: number; pattern: string; action: string }> = [];
    let last = 'NORMAL';
    for (const row of history) {
      const p = row.failure_pattern?.pattern ?? 'NORMAL';
      if (p !== last) {
        out.push({
          step: row.step,
          pattern: p,
          action: row.failure_pattern?.recommended_action ?? 'No action',
        });
        last = p;
      }
    }
    return out.slice(-8);
  }, [history]);

  return (
    <div className="bg-gray-900 rounded-lg p-4">
      <div className="text-sm font-semibold text-gray-300 mb-3">
        Live Risk Timeline {selectedBlock !== null && selectedBlock !== undefined ? `(Block #${selectedBlock})` : ''}
      </div>
      <div className="h-64">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={history}>
            <defs>
              <linearGradient id="riskFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#ef4444" stopOpacity={0.6} />
                <stop offset="100%" stopColor="#22c55e" stopOpacity={0.1} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
            <XAxis dataKey="step" stroke="#9ca3af" />
            <YAxis domain={[0, 1]} stroke="#9ca3af" />
            <Tooltip
              contentStyle={{ backgroundColor: '#111827', border: '1px solid #374151', borderRadius: 8 }}
              formatter={(v: number, key: string, item: any) => {
                if (key === 'R') {
                  const payload = item?.payload ?? {};
                  return [
                    `R=${Number(v).toFixed(3)} | ${payload.state ?? 'N/A'} | ${payload.failure_pattern?.pattern ?? 'NORMAL'} | CTF=${payload.cycles_to_failure ?? 'N/A'}`,
                    'Risk',
                  ];
                }
                return [v, key];
              }}
            />
            <ReferenceLine y={0.3} stroke="#60a5fa" strokeDasharray="6 4" label="ELEVATED" />
            <ReferenceLine y={0.6} stroke="#facc15" strokeDasharray="6 4" label="ACTIVE" />
            <ReferenceLine y={0.8} stroke="#fb923c" strokeDasharray="6 4" label="AGGRESSIVE" />
            <ReferenceLine y={0.95} stroke="#ef4444" label="RETIRE" />
            <Area type="monotone" dataKey="R" stroke="#f43f5e" fill="url(#riskFill)" strokeWidth={2} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <div className="mt-3 text-xs text-gray-300">Pattern History</div>
      <div className="mt-2 space-y-1 text-[11px] text-gray-400 max-h-24 overflow-auto">
        {patternHistory.length === 0 && <div>No pattern transitions detected.</div>}
        {patternHistory.map((entry) => (
          <div key={`${entry.step}-${entry.pattern}`}>
            {entry.step}: {entry.pattern} detected - {entry.action}
          </div>
        ))}
      </div>
    </div>
  );
}
