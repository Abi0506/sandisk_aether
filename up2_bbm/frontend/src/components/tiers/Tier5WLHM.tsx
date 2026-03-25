import React, { useState } from 'react';

const WL_COUNT = 32;
const WL_PER_ROW = 8;

interface WordLine {
  idx: number;
  state: 'healthy' | 'failed' | 'recovering' | 'recovered';
}

function makeWordLines(): WordLine[] {
  return Array.from({ length: WL_COUNT }, (_, i) => ({
    idx: i,
    state: [2, 5, 11, 17, 23, 28].includes(i) ? 'failed' : 'healthy',
  }));
}

export default function Tier5WLHM() {
  const [wordLines, setWordLines] = useState<WordLine[]>(makeWordLines());
  const [recovering, setRecovering] = useState(false);
  const [recoveredMB, setRecoveredMB] = useState(0);
  const [blockRetired, setBlockRetired] = useState(false);

  const failedCount = wordLines.filter((w) => w.state === 'failed').length;
  const recoveredCount = wordLines.filter((w) => w.state === 'recovered').length;

  const startRecovery = () => {
    if (recovering) return;
    setRecovering(true);
    const healthy = wordLines
      .map((w, i) => ({ ...w, origIdx: i }))
      .filter((w) => w.state === 'healthy');

    let delay = 0;
    healthy.forEach((wl) => {
      delay += 200;
      setTimeout(() => {
        setWordLines((prev) => {
          const next = [...prev];
          next[wl.origIdx] = { ...next[wl.origIdx], state: 'recovering' };
          return next;
        });
        setTimeout(() => {
          setWordLines((prev) => {
            const next = [...prev];
            next[wl.origIdx] = { ...next[wl.origIdx], state: 'recovered' };
            return next;
          });
          setRecoveredMB((m) => +(m + 0.125).toFixed(3));
        }, 300);
      }, delay);
    });

    setTimeout(() => setRecovering(false), delay + 500);
  };

  const injectFail = () => {
    const healthyIdx = wordLines.findIndex((w) => w.state === 'healthy');
    if (healthyIdx === -1) return;
    setWordLines((prev) => {
      const next = [...prev];
      next[healthyIdx] = { ...next[healthyIdx], state: 'failed' };
      return next;
    });
  };

  const reset = () => {
    setWordLines(makeWordLines());
    setRecoveredMB(0);
    setRecovering(false);
    setBlockRetired(false);
  };

  const stateColor = (s: WordLine['state']) => {
    switch (s) {
      case 'healthy':    return 'bg-teal-700';
      case 'failed':     return 'bg-red-700';
      case 'recovering': return 'bg-amber-500 animate-pulse';
      case 'recovered':  return 'bg-teal-400';
    }
  };

  const savings = ((recoveredCount / WL_COUNT) * 100).toFixed(0);

  return (
    <div className="space-y-4">
      {/* Description */}
      <div className="bg-gray-900 rounded-lg p-4 border border-green-900/40">
        <div className="flex items-center gap-2 mb-2">
          <span className="text-green-400 font-bold text-sm">Tier 5</span>
          <span className="text-gray-200 font-semibold">WLHM — Word-Line Health Matrix</span>
          <span className="ml-auto text-[10px] bg-green-900/50 text-green-300 px-2 py-0.5 rounded">Sub-block recovery</span>
        </div>
        <p className="text-xs text-gray-400 leading-relaxed">
          A <strong className="text-green-300">surgical sub-block recovery</strong> tool. Instead of retiring an entire 4–8MB block
          due to a single word-line failure, WLHM tracks the health of individual word-lines (rows)
          and reclaims the healthy ones. This prevents permanent capacity loss from partially degraded blocks.
        </p>
        <div className="mt-2 flex gap-3 text-[10px] text-gray-500">
          <span className="text-green-400">• Reclaims healthy WLs</span>
          <span>• Triggered by AMPE Tier 2</span>
          <span>• WLG signal feeds PRISM-FW</span>
        </div>
      </div>

      {/* Simulation */}
      <div className="bg-gray-900 rounded-lg p-4 border border-gray-800">
        <div className="flex items-center gap-2 mb-3">
          <div className="text-xs font-semibold text-gray-300">Word-Line Recovery Grid</div>
          <div className="ml-auto flex gap-1.5">
            <button onClick={injectFail} className="px-2 py-1 text-[10px] bg-red-800 hover:bg-red-700 text-white rounded">Fail WL</button>
            <button
              onClick={startRecovery}
              disabled={recovering}
              className="px-2 py-1 text-[10px] bg-green-700 hover:bg-green-600 disabled:opacity-50 text-white rounded"
            >
              Recover
            </button>
            <button onClick={reset} className="px-2 py-1 text-[10px] bg-gray-700 hover:bg-gray-600 text-white rounded">Reset</button>
          </div>
        </div>

        {/* WL grid */}
        <div
          className="grid gap-1 mb-3"
          style={{ gridTemplateColumns: `repeat(${WL_PER_ROW}, 1fr)` }}
        >
          {wordLines.map((wl) => (
            <div
              key={wl.idx}
              className={`h-5 rounded-sm transition-all duration-300 ${stateColor(wl.state)}`}
              title={`Word-line ${wl.idx}: ${wl.state}`}
            />
          ))}
        </div>

        {/* Legend */}
        <div className="flex gap-3 text-[10px] text-gray-500 mb-3">
          {[
            { color: 'bg-teal-700', label: 'Healthy' },
            { color: 'bg-red-700', label: 'Failed' },
            { color: 'bg-amber-500', label: 'Recovering' },
            { color: 'bg-teal-400', label: 'Recovered' },
          ].map(({ color, label }) => (
            <span key={label} className="flex items-center gap-1">
              <span className={`w-3 h-3 rounded-sm ${color}`} />
              {label}
            </span>
          ))}
        </div>

        {/* Metrics */}
        <div className="grid grid-cols-3 gap-2">
          <div className="bg-gray-800 rounded p-2 text-center">
            <div className="text-red-400 text-sm font-bold">{failedCount}</div>
            <div className="text-[9px] text-gray-500">Failed WLs</div>
          </div>
          <div className="bg-gray-800 rounded p-2 text-center">
            <div className="text-teal-400 text-sm font-bold">{recoveredCount}</div>
            <div className="text-[9px] text-gray-500">Recovered WLs</div>
          </div>
          <div className="bg-gray-800 rounded p-2 text-center">
            <div className="text-green-400 text-sm font-bold">{recoveredMB} MB</div>
            <div className="text-[9px] text-gray-500">Storage Saved</div>
          </div>
        </div>

        {recoveredCount > 0 && (
          <div className="mt-2 bg-green-900/30 border border-green-800/50 rounded p-2 text-xs text-green-300 text-center">
            ✓ WLHM recovered {savings}% of word-lines — block spared from retirement
          </div>
        )}
      </div>

      {/* Module interaction */}
      <div className="bg-gray-900/50 rounded-lg p-3 border border-gray-800 text-xs text-gray-500">
        <span className="text-gray-300 font-semibold">Module Interaction: </span>
        Triggered by <span className="text-amber-400">AMPE Tier 2 (Active Mitigation)</span>. The WLG (Word-Line Gradient) signal feeds back into
        <span className="text-purple-400"> PRISM-FW TFE</span> as a degradation indicator.
      </div>
    </div>
  );
}
