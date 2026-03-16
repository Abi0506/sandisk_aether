import React, { useEffect, useState } from 'react';
import { getApiBase } from '../../utils/backendBase';

const TIER_COLORS = [
  'text-green-400',
  'text-blue-400',
  'text-yellow-400',
  'text-orange-400',
  'text-red-400',
];
const TIER_NAMES = ['Normal', 'Elevated', 'Mitigation', 'Aggressive', 'Retirement'];

export default function QMPolicyPanel() {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const url = `${getApiBase()}/prism/lmcore/policy-logic`;

    fetch(url)
      .then((r) => r.json())
      .then((d) => {
        setData(d);
        setLoading(false);
      })
      .catch(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="bg-gray-900 rounded-lg p-3 border border-gray-800 animate-pulse">
        <p className="text-xs text-gray-500">Loading QM policy logic...</p>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="bg-gray-900 rounded-lg p-3 border border-gray-800">
        <p className="text-xs text-gray-500">Policy logic unavailable</p>
      </div>
    );
  }

  const tiers = data.tiers || {};
  const total = tiers.total || {};
  const kmapImages = data.kmap_images || {};
  const minExpr = data.min_expr || '0';
  const truthRows = (data.truth_table || []).length;
  const actionableRows = (data.truth_table || []).filter((r: any) => {
    const t = r?.tiers || {};
    return t['2'] || t['3'] || t['4'];
  }).length;

  return (
    <div className="bg-gray-900 rounded-lg p-3 border border-gray-800 font-mono text-xs">
      <h3 className="text-xs font-semibold text-gray-300 mb-2 tracking-wide uppercase">
        QM Policy Logic
      </h3>

      {/* Gate count header */}
      <div className="flex gap-3 text-[10px] mb-2">
        <span className="text-gray-500">
          Before: <span className="text-gray-400">{total.before ?? 0}</span>
        </span>
        <span className="text-gray-500">
          After: <span className="text-green-400">{total.after ?? 0}</span>
        </span>
        <span className="text-gray-500">
          Saved: <span className="text-green-400">{total.reduction_pct ?? 0}%</span>
        </span>
      </div>

      <div className="bg-gray-950 rounded p-2 mb-2 border border-gray-800">
        <div className="text-[10px] text-gray-500 uppercase">Canonical minimized policy</div>
        <div className="text-[10px] text-green-400 break-all">{minExpr}</div>
        <div className="text-[9px] text-gray-600 mt-1">
          Truth rows: {truthRows} | Actionable rows: {actionableRows}
        </div>
      </div>

      <div className="border-t border-gray-800 pt-2 space-y-2">
        {[0, 1, 2, 3, 4].map((tier) => {
          const t = tiers[tier] || tiers[String(tier)] || {};
          return (
            <div key={tier}>
              <div className={`font-bold ${TIER_COLORS[tier]}`}>
                T{tier}: {TIER_NAMES[tier]}
              </div>
              <div className="text-gray-500 break-all leading-relaxed">
                {t.expression || '—'}
              </div>
              <div className="text-gray-600 text-[9px]">
                {t.after ?? 0} literals · {t.reduction_pct ?? 0}% reduction
              </div>
            </div>
          );
        })}
      </div>

      <details className="mt-3">
        <summary className="text-[10px] text-gray-500 cursor-pointer hover:text-gray-300">
          Generated C firmware code
        </summary>
        <pre className="mt-1 bg-black rounded p-2 text-green-400 text-[9px] font-mono overflow-x-auto max-h-48 overflow-y-auto whitespace-pre-wrap">
          {data.c_code || data.c_snippet || '/* unavailable */'}
        </pre>
      </details>

      <details className="mt-2">
        <summary className="text-[10px] text-gray-500 cursor-pointer hover:text-gray-300">
          Karnaugh maps (tiers)
        </summary>
        <div className="mt-2 grid grid-cols-1 sm:grid-cols-2 gap-2">
          {[0, 1, 2, 3, 4].map((tier) => {
            const img = kmapImages[String(tier)] || {};
            const src = img.svg || img.png;
            if (!src) return null;
            return (
              <a
                key={tier}
                href={src}
                target="_blank"
                rel="noreferrer"
                className="bg-black border border-gray-800 rounded p-2 block hover:border-gray-600"
              >
                <div className={`text-[10px] mb-1 ${TIER_COLORS[tier]}`}>Tier {tier} K-map</div>
                <img src={src} alt={`Tier ${tier} K-map`} className="w-full rounded" />
              </a>
            );
          })}
        </div>
      </details>
    </div>
  );
}
