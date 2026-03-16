import React from 'react';

type Window = {
  label: string;
  date: string;
  days_from_now: number;
  risk_at_date: number;
  life_wasted_pct?: number;
  recommendation: string;
};

type Props = {
  maintenanceWindows?: Window[];
  blockId?: number | null;
};

export default function MaintenanceCalendar({ maintenanceWindows = [], blockId }: Props) {
  if (maintenanceWindows.length < 3) {
    return (
      <div className="bg-gray-900 rounded-lg p-4 text-sm text-gray-500">
        Maintenance schedule unavailable for block #{blockId ?? '-'}.
      </div>
    );
  }

  const [early, optimal, late] = maintenanceWindows;
  const urgency = optimal.days_from_now < 10 ? 'border-red-500' : optimal.days_from_now < 30 ? 'border-amber-500' : 'border-green-500';

  return (
    <div className="bg-gray-900 rounded-lg p-4">
      <div className="text-sm font-semibold text-gray-300 mb-3">Maintenance Calendar (Block #{blockId ?? '-'})</div>

      <div className="relative h-4 rounded overflow-hidden bg-gray-800">
        <div className="absolute inset-y-0 left-0 bg-green-500/50" style={{ width: '33%' }} />
        <div className="absolute inset-y-0 left-1/3 bg-amber-500/50" style={{ width: '33%' }} />
        <div className="absolute inset-y-0 left-2/3 bg-red-500/40" style={{ width: '34%' }} />
      </div>

      <div className="grid grid-cols-3 gap-2 mt-3 text-xs">
        {[early, optimal, late].map((w) => (
          <div key={w.label} className="bg-gray-800 rounded p-2">
            <div className="font-semibold text-gray-200">{w.label}</div>
            <div className="text-gray-400">{w.date}</div>
            <div className="text-gray-400">in {w.days_from_now} days</div>
            <div className="text-gray-300">Risk: {Math.round(w.risk_at_date * 100)}%</div>
          </div>
        ))}
      </div>

      <div className={`mt-3 rounded border ${urgency} p-3 text-sm text-gray-200`}>
        {optimal.recommendation}
      </div>
    </div>
  );
}
