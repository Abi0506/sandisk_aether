import React, { useState, useEffect, useCallback } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, Area, ComposedChart } from 'recharts';
import { getApiBase } from '../../utils/backendBase';

interface HistoryPoint {
  step: number;
  cycle: number;
  R: number;
  R_lo: number;
  R_hi: number;
  f_fused: number;
  beta: number;
  phase: string;
}

interface Props {
  selectedBlockId: number | null;
}

export default function DegradationChart({ selectedBlockId }: Props) {
  const [history, setHistory] = useState<HistoryPoint[]>([]);
  const [loading, setLoading] = useState(false);

  const fetchHistory = useCallback(async (blockId: number) => {
    setLoading(true);
    try {
      const res = await fetch(`${getApiBase()}/prism/blocks/${blockId}/history?n=200`);
      if (res.ok) {
        const data = await res.json();
        setHistory(data);
      }
    } catch { /* ignore */ }
    setLoading(false);
  }, []);

  useEffect(() => {
    if (selectedBlockId !== null) {
      fetchHistory(selectedBlockId);
      const interval = setInterval(() => fetchHistory(selectedBlockId), 3000);
      return () => clearInterval(interval);
    }
    setHistory([]);
  }, [selectedBlockId, fetchHistory]);

  if (selectedBlockId === null) {
    return (
      <div className="bg-gray-900 rounded-lg p-4 text-center text-gray-500 text-xs">
        Click a block in the heatmap to view degradation
      </div>
    );
  }

  return (
    <div className="bg-gray-900 rounded-lg p-3">
      <h3 className="text-xs font-semibold text-gray-400 mb-2">
        Block {selectedBlockId} — Degradation Trajectory
        {loading && <span className="ml-2 text-gray-600">refreshing…</span>}
      </h3>
      {history.length === 0 ? (
        <div className="text-gray-600 text-xs text-center py-8">No data yet</div>
      ) : (
        <ResponsiveContainer width="100%" height={220}>
          <ComposedChart data={history} margin={{ top: 5, right: 10, left: 0, bottom: 5 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
            <XAxis dataKey="step" tick={{ fill: '#6b7280', fontSize: 9 }} />
            <YAxis domain={[0, 1]} tick={{ fill: '#6b7280', fontSize: 9 }} />
            <Tooltip
              contentStyle={{ backgroundColor: '#1f2937', border: 'none', fontSize: 10 }}
              labelStyle={{ color: '#9ca3af' }}
            />
            <Legend wrapperStyle={{ fontSize: 9 }} />
            <Area dataKey="R_hi" stroke="none" fill="#ef444433" name="CI upper" />
            <Area dataKey="R_lo" stroke="none" fill="#3b82f633" name="CI lower" />
            <Line type="monotone" dataKey="R" stroke="#ef4444" strokeWidth={2} dot={false} name="Risk R" />
            <Line type="monotone" dataKey="f_fused" stroke="#60a5fa" strokeWidth={1} dot={false} name="F_fused" />
          </ComposedChart>
        </ResponsiveContainer>
      )}
    </div>
  );
}
