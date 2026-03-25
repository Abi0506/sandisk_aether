import React, { useState } from 'react';
import Tier1XORFilter from './tiers/Tier1XORFilter';
import Tier2RHB from './tiers/Tier2RHB';
import Tier3CuckooIndex from './tiers/Tier3CuckooIndex';
import Tier4ZSL from './tiers/Tier4ZSL';
import Tier5WLHM from './tiers/Tier5WLHM';
import Tier6PRB from './tiers/Tier6PRB';
import Tier7SMT from './tiers/Tier7SMT';

const TIERS = [
  { num: 1, label: 'XOR Filter',      sub: 'Factory Sentinel',     color: 'text-teal-400',   border: 'border-teal-700',   bg: 'bg-teal-900/20' },
  { num: 2, label: 'RHB',             sub: 'Runtime Health Buffer', color: 'text-amber-400',  border: 'border-amber-700',  bg: 'bg-amber-900/20' },
  { num: 3, label: 'Cuckoo Index',    sub: 'Metadata Lookup',      color: 'text-cyan-400',   border: 'border-cyan-700',   bg: 'bg-cyan-900/20' },
  { num: 4, label: 'ZSL',             sub: 'Zone-Structured Log',  color: 'text-blue-400',   border: 'border-blue-700',   bg: 'bg-blue-900/20' },
  { num: 5, label: 'WLHM',            sub: 'Word-Line Recovery',   color: 'text-green-400',  border: 'border-green-700',  bg: 'bg-green-900/20' },
  { num: 6, label: 'PRB',             sub: 'Predictive Risk Buf',  color: 'text-orange-400', border: 'border-orange-700', bg: 'bg-orange-900/20' },
  { num: 7, label: 'SMT',             sub: 'Secure Metadata Tree', color: 'text-purple-400', border: 'border-purple-700', bg: 'bg-purple-900/20' },
] as const;

const TIER_COMPONENTS = [
  <Tier1XORFilter key={1} />,
  <Tier2RHB key={2} />,
  <Tier3CuckooIndex key={3} />,
  <Tier4ZSL key={4} />,
  <Tier5WLHM key={5} />,
  <Tier6PRB key={6} />,
  <Tier7SMT key={7} />,
];

const INTERACTION_MAP: Record<number, string> = {
  1: 'Gate 1 of 7 — passes clean blocks immediately; only bad hits reach Tier 2',
  2: 'Catches runtime failures; confirms AI predictions; feeds Tier 3 metadata',
  3: 'Stores rich metadata for every retired block; feeds HERALD OOB channel',
  4: 'Persistence backbone — all tier updates are appended here before NAND writes',
  5: 'Triggered by AMPE Tier 2; WLG signal feeds PRISM-FW TFE for predictions',
  6: 'Receives CTF from PRISM-FW Weibull; lazy migration through ZSL',
  7: 'Root hash included in HERALD packets; verifies metadata integrity end-to-end',
};

export default function TierSimulator() {
  const [activeTier, setActiveTier] = useState(0);

  return (
    <div className="space-y-4">
      {/* Tier selector row */}
      <div className="flex gap-1.5 flex-wrap">
        {TIERS.map((t, i) => (
          <button
            key={t.num}
            onClick={() => setActiveTier(i)}
            className={`flex flex-col items-center px-2 py-1.5 rounded border transition-all duration-200 text-center min-w-[72px] ${
              activeTier === i
                ? `${t.border} ${t.bg} ${t.color}`
                : 'border-gray-800 bg-gray-900/50 text-gray-500 hover:border-gray-700 hover:text-gray-300'
            }`}
          >
            <span className={`text-[9px] font-bold ${activeTier === i ? '' : 'text-gray-600'}`}>TIER {t.num}</span>
            <span className="text-[10px] font-semibold leading-tight">{t.label}</span>
            <span className="text-[8px] opacity-70 leading-tight">{t.sub}</span>
          </button>
        ))}
      </div>

      {/* Pipeline flow arrow */}
      <div className="flex items-center gap-1 text-[9px] text-gray-600 overflow-x-auto pb-1">
        {TIERS.map((t, i) => (
          <React.Fragment key={t.num}>
            <span className={`${activeTier === i ? t.color : ''} font-mono whitespace-nowrap`}>T{t.num}:{t.label}</span>
            {i < TIERS.length - 1 && <span className="text-gray-700 shrink-0">→</span>}
          </React.Fragment>
        ))}
      </div>

      {/* Interaction callout */}
      <div className="bg-gray-900/60 border border-gray-800 rounded-lg px-3 py-2 text-xs">
        <span className={`font-semibold ${TIERS[activeTier].color}`}>
          Tier {TIERS[activeTier].num} Interaction:
        </span>{' '}
        <span className="text-gray-400">{INTERACTION_MAP[activeTier + 1]}</span>
      </div>

      {/* Active tier content */}
      <div>{TIER_COMPONENTS[activeTier]}</div>
    </div>
  );
}
