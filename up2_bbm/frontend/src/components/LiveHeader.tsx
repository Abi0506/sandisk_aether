import React, { useEffect, useState } from 'react';

interface LoopStatus {
  bbm: boolean;
  ldpc: boolean;
  ai: boolean;
  oob: boolean;
  sec: boolean;
}

interface Props {
  loopStatus?: LoopStatus;
  step?: number;
}

const defaultStatus: LoopStatus = {
  bbm: true, ldpc: true, ai: true, oob: true, sec: true,
};

const LOOPS: { key: keyof LoopStatus; label: string; color: string }[] = [
  { key: 'bbm',  label: 'BBM',  color: 'text-teal-400' },
  { key: 'ldpc', label: 'LDPC', color: 'text-blue-400' },
  { key: 'ai',   label: 'AI',   color: 'text-purple-400' },
  { key: 'oob',  label: 'OOB',  color: 'text-green-400' },
  { key: 'sec',  label: 'SEC',  color: 'text-amber-400' },
];

export default function LiveHeader({ loopStatus = defaultStatus, step = 0 }: Props) {
  const [now, setNow] = useState(new Date());
  const [livePulse, setLivePulse] = useState(true);

  useEffect(() => {
    const t = setInterval(() => {
      setNow(new Date());
      setLivePulse((p) => !p);
    }, 1000);
    return () => clearInterval(t);
  }, []);

  const allClosed = Object.values(loopStatus).every(Boolean);

  return (
    <div className="bg-gray-950 border-b border-gray-800 px-4 py-2 flex items-center justify-between sticky top-0 z-50 shadow-lg">
      {/* Brand */}
      <div className="flex items-center gap-3">
        <div className="text-lg font-black tracking-widest">
          <span className="text-teal-400">AETHER</span>
          <span className="text-gray-600 text-xs font-normal ml-2">PRISM-FW + UP2-BBM</span>
        </div>
        {/* LIVE pulse */}
        <div className="flex items-center gap-1.5">
          <span
            className="w-2 h-2 rounded-full transition-colors duration-500"
            style={{ backgroundColor: livePulse ? '#22c55e' : '#166534' }}
          />
          <span className="text-[10px] text-green-400 font-mono font-bold tracking-widest">LIVE</span>
        </div>
        <span className="text-[10px] font-mono text-gray-600">STEP {step}</span>
      </div>

      {/* Loops Closed status */}
      <div className="flex items-center gap-2">
        <span className="text-[9px] text-gray-600 uppercase tracking-widest mr-1">Loops Closed</span>
        {LOOPS.map(({ key, label, color }) => {
          const closed = loopStatus[key];
          return (
            <div
              key={key}
              className={`flex items-center gap-1 px-1.5 py-0.5 rounded text-[9px] font-bold border transition-all duration-300 ${
                closed
                  ? `border-gray-700 ${color} bg-gray-900`
                  : 'border-gray-800 text-gray-600 bg-gray-950'
              }`}
              title={`${label} loop: ${closed ? 'CLOSED' : 'OPEN'}`}
            >
              <span
                className={`w-1.5 h-1.5 rounded-full ${closed ? 'bg-current animate-pulse' : 'bg-gray-700'}`}
              />
              {label}
            </div>
          );
        })}
        {allClosed && (
          <span className="text-[9px] text-teal-400 font-bold ml-1 animate-pulse">✓ ALL CLOSED</span>
        )}
      </div>

      {/* Clock */}
      <div className="text-[11px] font-mono text-gray-500 tabular-nums">
        {now.toLocaleTimeString('en-US', { hour12: false })}
      </div>
    </div>
  );
}
