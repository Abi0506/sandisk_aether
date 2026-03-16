import React, { useRef, useEffect } from 'react';

interface Action {
  block_id: number;
  state: string;
  actions: string[];
  R: number;
  timestamp: number;
}

interface Props {
  actions: Action[];
}

const STATE_COLORS: Record<string, string> = {
  NORMAL: 'text-green-400',
  ELEVATED_MONITORING: 'text-blue-400',
  ACTIVE_MITIGATION: 'text-amber-400',
  AGGRESSIVE_INTERVENTION: 'text-orange-400',
  IMMEDIATE_RETIREMENT: 'text-red-400',
};

export default function AMPEActionFeed({ actions }: Props) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [actions.length]);

  return (
    <div className="bg-gray-900 rounded-lg p-3">
      <h3 className="text-xs font-semibold text-gray-400 mb-2">
        AMPE Action Feed
        <span className="ml-2 text-gray-600 font-normal">{actions.length} events</span>
      </h3>
      <div className="max-h-48 overflow-y-auto text-[10px] font-mono space-y-0.5">
        {actions.length === 0 ? (
          <div className="text-gray-600 text-center py-4">No actions yet</div>
        ) : (
          actions.slice(-50).map((a, i) => (
            <div key={i} className="flex items-center gap-2 px-1 py-0.5 hover:bg-gray-800 rounded">
              <span className="text-gray-600 w-6 text-right">{a.block_id}</span>
              <span className={`w-36 truncate ${STATE_COLORS[a.state] ?? 'text-gray-400'}`}>
                {a.state}
              </span>
              <span className="text-gray-500 flex-1 truncate">
                {a.actions.join(', ')}
              </span>
              <span className="text-gray-600 w-12 text-right">
                R={a.R.toFixed(2)}
              </span>
            </div>
          ))
        )}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
