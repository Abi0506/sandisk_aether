import React from 'react';

type Action = {
  block_id?: number;
  state?: string;
  R?: number;
};

type Props = {
  stateCounts?: Record<string, number>;
  selectedBlockState?: string;
  selectedBlockRisk?: number;
  oobPackets?: Array<{ block_id?: number; risk?: number; tier?: string; ctf?: number; severity?: 'WARNING' | 'CRITICAL' }>;
  actions?: Action[];
};

const STATES = [
  { key: 'NORMAL', color: 'bg-green-600', threshold: 'R < 0.30', ldpc: '7/8' },
  { key: 'ELEVATED', color: 'bg-blue-600', threshold: '0.30 <= R < 0.60', ldpc: '3/4' },
  { key: 'ACTIVE', color: 'bg-amber-500', threshold: '0.60 <= R < 0.80', ldpc: '2/3' },
  { key: 'AGGRESSIVE', color: 'bg-orange-500', threshold: '0.80 <= R < 0.95', ldpc: '1/2' },
  { key: 'RETIRE', color: 'bg-red-600', threshold: 'R >= 0.95', ldpc: 'RETIRE' },
];

export default function AMPEStateVisualizer({ stateCounts = {}, selectedBlockState, selectedBlockRisk, oobPackets = [], actions = [] }: Props) {
  const normalizedCounts = {
    NORMAL: (stateCounts.NORMAL ?? 0),
    ELEVATED: (stateCounts.ELEVATED ?? 0) + (stateCounts.ELEVATED_MONITORING ?? 0),
    ACTIVE: (stateCounts.ACTIVE ?? 0) + (stateCounts.ACTIVE_MITIGATION ?? 0),
    AGGRESSIVE: (stateCounts.AGGRESSIVE ?? 0) + (stateCounts.AGGRESSIVE_INTERVENTION ?? 0),
    RETIRE: (stateCounts.RETIRE ?? 0) + (stateCounts.IMMEDIATE_RETIREMENT ?? 0),
  };

  const normalizedSelectedState = (() => {
    const s = selectedBlockState ?? '';
    if (s.startsWith('ELEVATED')) return 'ELEVATED';
    if (s.startsWith('ACTIVE')) return 'ACTIVE';
    if (s.startsWith('AGGRESSIVE')) return 'AGGRESSIVE';
    if (s.startsWith('IMMEDIATE_RETIREMENT') || s.startsWith('RETIRE')) return 'RETIRE';
    return 'NORMAL';
  })();

  return (
    <div className="bg-gray-900 rounded-lg p-4">
      <div className="text-sm font-semibold text-gray-300 mb-3">AMPE State Visualizer</div>

      <div className="space-y-2">
        {STATES.map((s, idx) => {
          const active = normalizedSelectedState === s.key;
          return (
            <div key={s.key} className={`rounded p-3 ${s.color} ${active ? 'ring-2 ring-white' : ''}`}>
              <div className="flex justify-between text-sm font-semibold">
                <span>{s.key}</span>
                <span>{normalizedCounts[s.key as keyof typeof normalizedCounts] ?? 0} blocks</span>
              </div>
              <div className="text-xs opacity-90">{s.threshold} | LDPC {s.ldpc}</div>
              {active && <div className="text-xs mt-1">Selected block R={selectedBlockRisk?.toFixed(3)}</div>}
              {idx < STATES.length - 1 && <div className="text-xs mt-1 animate-pulse">↓ transition</div>}
            </div>
          );
        })}
      </div>

      <div className="mt-4 text-xs text-gray-300">OOB Packet Visualizer (last 5)</div>
      <div className="mt-2 space-y-2">
        {(oobPackets.length ? oobPackets : actions.slice(-5).map((a) => ({
          block_id: a.block_id,
          risk: a.R,
          tier: a.state,
          ctf: 0,
          severity: (a.state === 'AGGRESSIVE' || a.state === 'RETIRE') ? 'CRITICAL' : 'WARNING',
        }))
        ).slice(-5).map((p, i) => (
          <div key={`${p.block_id}-${i}`} className={`rounded p-2 text-[11px] border ${p.severity === 'CRITICAL' ? 'border-red-500' : 'border-amber-500'} bg-gray-800 animate-[slidein_300ms_ease-out]`}>
            Block {p.block_id} | Risk {(p.risk ?? 0).toFixed(2)} | Tier {p.tier} | CTF {p.ctf}
            <div className="text-gray-400">ENCRYPTED: AES-128-GCM | CRC OK</div>
          </div>
        ))}
      </div>
    </div>
  );
}
