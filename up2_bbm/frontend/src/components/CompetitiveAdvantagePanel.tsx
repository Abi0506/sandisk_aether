import React from 'react';

type Badge = {
  value: string;
  label: string;
  color: string;
  tooltip: string;
};

const BADGES: Badge[] = [
  { value: '7', label: 'BBM Tiers', color: 'bg-blue-600', tooltip: 'vs NAND Guardian: 3 tiers | Ours: 7 tiers' },
  { value: '6', label: 'Problem Statements', color: 'bg-green-600', tooltip: 'vs NAND Guardian: 5 | Ours: 6' },
  { value: '3', label: 'OOB Channels', color: 'bg-purple-600', tooltip: 'BLE + UART + SMBus' },
  { value: '49', label: 'ML Features', color: 'bg-amber-500', tooltip: 'physics-derived features with derivatives' },
  { value: 'AES-GCM', label: 'Encrypted OOB', color: 'bg-red-600', tooltip: 'competitor unencrypted channel claim' },
  { value: 'WLHM', label: 'Sub-Block Recovery', color: 'bg-teal-600', tooltip: 'competitor retires whole blocks' },
  { value: 'SHAP', label: 'Explainable AI', color: 'bg-indigo-600', tooltip: 'Top-3 signal-level reasons' },
  { value: 'CTF', label: 'Confidence Bands', color: 'bg-orange-600', tooltip: '80% prediction intervals' },
];

export default function CompetitiveAdvantagePanel() {
  return (
    <div className="bg-gray-900 rounded-lg p-3">
      <div className="flex gap-2 overflow-x-auto pb-1">
        {BADGES.map((b) => (
          <div
            key={b.label}
            className={`min-w-[120px] h-[64px] rounded ${b.color} px-2 py-1 text-white flex flex-col justify-center`}
            title={b.tooltip}
          >
            <div className="text-sm font-bold leading-tight">{b.value}</div>
            <div className="text-[11px] leading-tight">{b.label}</div>
          </div>
        ))}
      </div>
      <div className="mt-2 text-xs text-gray-300">
        AETHER: core Four-Tier implementation (CSBF, RHB, ZSL, WLHM) extended to a full 7-tier architecture with cryptographic metadata integrity and sub-block recovery.
      </div>
    </div>
  );
}
