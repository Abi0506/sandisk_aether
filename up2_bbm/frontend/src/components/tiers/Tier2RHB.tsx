import React, { useState, useRef } from 'react';

interface RHBEntry {
  blockId: number;
  failedAt: string;
  peCount: number;
  confirmed: boolean;
}

const INITIAL_ENTRIES: RHBEntry[] = [
  { blockId: 3,  failedAt: 'runtime write',  peCount: 1204, confirmed: true },
  { blockId: 47, failedAt: 'runtime erase',  peCount: 3891, confirmed: true },
];

export default function Tier2RHB() {
  const [entries, setEntries] = useState<RHBEntry[]>(INITIAL_ENTRIES);
  const [simBlock, setSimBlock] = useState('');
  const [capturing, setCapturing] = useState<number | null>(null);
  const [showValidate, setShowValidate] = useState<number | null>(null);
  const captureRef = useRef<number | null>(null);

  const simulateFail = () => {
    const id = parseInt(simBlock, 10);
    if (isNaN(id) || id < 0 || id > 255) return;
    if (entries.find((e) => e.blockId === id)) return;
    setCapturing(id);
    if (captureRef.current) clearTimeout(captureRef.current);
    captureRef.current = window.setTimeout(() => {
      setEntries((prev) => [
        ...prev,
        { blockId: id, failedAt: 'simulated write', peCount: Math.floor(Math.random() * 4000) + 500, confirmed: false },
      ]);
      setCapturing(null);
      captureRef.current = window.setTimeout(() => {
        setEntries((prev) =>
          prev.map((e) => (e.blockId === id ? { ...e, confirmed: true } : e))
        );
      }, 800);
    }, 900);
  };

  const validateAI = (id: number) => {
    setShowValidate(id);
    setTimeout(() => setShowValidate(null), 2000);
  };

  return (
    <div className="space-y-4">
      {/* Description */}
      <div className="bg-gray-900 rounded-lg p-4 border border-amber-900/40">
        <div className="flex items-center gap-2 mb-2">
          <span className="text-amber-400 font-bold text-sm">Tier 2</span>
          <span className="text-gray-200 font-semibold">RHB — Runtime Health Buffer</span>
          <span className="ml-auto text-[10px] bg-amber-900/50 text-amber-300 px-2 py-0.5 rounded">Cuckoo O(1)</span>
        </div>
        <p className="text-xs text-gray-400 leading-relaxed">
          The RHB manages blocks that fail during <strong className="text-amber-300">active drive operation</strong>.
          It uses a Cuckoo Metadata Table for guaranteed two-probe O(1) lookup, acting as "Ground Truth"
          to correct any rare false positives from Tier 1. When a simulated write fails,
          the block turns <em>amber</em> and is captured into the RHB for deterministic tracking.
        </p>
        <div className="mt-2 flex gap-3 text-[10px] text-gray-500">
          <span className="text-amber-400">• Deterministic O(1) worst-case</span>
          <span>• Corrects Tier 1 false positives</span>
          <span>• Validates AI predictions</span>
        </div>
      </div>

      {/* Simulation panel */}
      <div className="bg-gray-900 rounded-lg p-4 border border-gray-800">
        <div className="text-xs font-semibold text-gray-300 mb-3">Simulate Write Failure</div>
        <div className="flex gap-2 mb-4">
          <input
            type="number"
            min={0}
            max={255}
            value={simBlock}
            onChange={(e) => setSimBlock(e.target.value)}
            placeholder="Block ID (0–255)"
            className="flex-1 bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-xs text-white placeholder-gray-600 focus:border-amber-500 outline-none"
          />
          <button
            onClick={simulateFail}
            disabled={capturing !== null}
            className="px-3 py-1.5 bg-amber-700 hover:bg-amber-600 disabled:opacity-50 text-white text-xs rounded font-semibold transition-colors"
          >
            Inject Failure
          </button>
        </div>

        {/* Capture animation */}
        {capturing !== null && (
          <div className="flex items-center gap-2 bg-amber-900/30 border border-amber-800 rounded p-2 mb-3 text-xs animate-pulse">
            <span className="w-3 h-3 rounded-full bg-amber-400 animate-bounce" />
            <span className="text-amber-300">Block #{capturing} write failed — capturing into RHB…</span>
          </div>
        )}

        {/* RHB table */}
        <div className="space-y-1">
          <div className="text-[10px] text-gray-500 mb-1 font-semibold uppercase tracking-wider">RHB Entries</div>
          {entries.length === 0 && (
            <div className="text-gray-600 text-xs text-center py-4">No entries yet</div>
          )}
          {entries.map((e) => (
            <div
              key={e.blockId}
              className={`rounded px-3 py-2 flex items-center gap-2 text-xs border transition-all duration-500 ${
                e.confirmed
                  ? 'bg-red-950/40 border-red-800/50'
                  : 'bg-amber-950/40 border-amber-800/50 animate-pulse'
              }`}
            >
              <span className={`w-2 h-2 rounded-full ${e.confirmed ? 'bg-red-500' : 'bg-amber-400'}`} />
              <span className="font-mono text-gray-300 w-16">Block #{e.blockId}</span>
              <span className="text-gray-500 flex-1">via {e.failedAt}</span>
              <span className="text-gray-400 font-mono">PE:{e.peCount}</span>
              <span className={`text-[9px] px-1 rounded ${e.confirmed ? 'bg-red-900 text-red-300' : 'bg-amber-900 text-amber-300'}`}>
                {e.confirmed ? 'CONFIRMED' : 'PENDING'}
              </span>
              <button
                onClick={() => validateAI(e.blockId)}
                className="text-[9px] px-1 py-0.5 bg-purple-900 hover:bg-purple-800 text-purple-300 rounded transition-colors"
              >
                AI Validate
              </button>
            </div>
          ))}
        </div>

        {showValidate !== null && (
          <div className="mt-3 bg-purple-900/30 border border-purple-800 rounded p-2 text-xs text-purple-300 animate-pulse">
            ✓ PRISM-FW AI confirms Block #{showValidate} as high-risk — RHB marking as BAD
          </div>
        )}
      </div>

      {/* Module interaction */}
      <div className="bg-gray-900/50 rounded-lg p-3 border border-gray-800 text-xs text-gray-500">
        <span className="text-gray-300 font-semibold">Module Interaction: </span>
        The RHB validates triggers from the <span className="text-purple-400">PRISM-FW AI engine</span>. When AI predicts failure (high R score), the RHB confirms and marks the block as Bad.
        It also feeds block metadata to <span className="text-teal-400">Tier 3 (Cuckoo Index)</span> for rich diagnostic storage.
      </div>
    </div>
  );
}
