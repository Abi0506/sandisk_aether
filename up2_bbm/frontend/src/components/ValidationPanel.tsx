import React from 'react';

type Props = {
  report?: {
    mae_percent?: number;
    within_10pct_accuracy?: number;
    within_20pct_accuracy?: number;
    physics_advantage?: string;
    vs_historical_ml?: string;
  } | null;
};

export default function ValidationPanel({ report }: Props) {
  return (
    <div className="bg-gray-900 rounded-lg p-4">
      <div className="text-sm font-semibold text-gray-300 mb-3">Physics Validation</div>
      <div className="grid grid-cols-3 gap-2 text-xs">
        <div className="bg-gray-800 rounded p-2">
          <div className="text-gray-400">MAE</div>
          <div className="text-gray-100 font-semibold">{report?.mae_percent ?? '-'}%</div>
        </div>
        <div className="bg-gray-800 rounded p-2">
          <div className="text-gray-400">Within 10%</div>
          <div className="text-gray-100 font-semibold">{report?.within_10pct_accuracy ?? '-'}%</div>
        </div>
        <div className="bg-gray-800 rounded p-2">
          <div className="text-gray-400">Within 20%</div>
          <div className="text-gray-100 font-semibold">{report?.within_20pct_accuracy ?? '-'}%</div>
        </div>
      </div>
      <div className="mt-3 text-xs text-green-300">Physics-first: no training failures required</div>
      <div className="mt-1 text-[11px] text-gray-400">{report?.physics_advantage}</div>
      <div className="mt-2 text-[11px] text-amber-300">{report?.vs_historical_ml}</div>
    </div>
  );
}
