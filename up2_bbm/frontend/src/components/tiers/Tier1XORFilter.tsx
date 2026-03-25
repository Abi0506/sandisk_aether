import React, { useState, useEffect, useRef } from 'react';

const FILTER_SIZE = 12;
const FACTORY_BAD = new Set([3, 7, 11, 15, 23, 29, 41]);

function xorHash(blockId: number, seed: number): number {
  return ((blockId * seed * 2654435761) >>> 0) % FILTER_SIZE;
}

function isBlockBad(blockId: number): boolean {
  return FACTORY_BAD.has(blockId);
}

interface ProbeStep {
  h1: number;
  h2: number;
  h3: number;
  match: boolean;
}

export default function Tier1XORFilter() {
  const [blockId, setBlockId] = useState('');
  const [probe, setProbe] = useState<ProbeStep | null>(null);
  const [result, setResult] = useState<'healthy' | 'bad' | null>(null);
  const [animStep, setAnimStep] = useState(0);
  const [probing, setProbing] = useState(false);
  const [history, setHistory] = useState<{ id: number; result: string }[]>([]);
  const animRef = useRef<number | null>(null);

  const filter = Array.from({ length: FILTER_SIZE }, (_, i) => ({
    idx: i,
    active: [...FACTORY_BAD].some(
      (b) => xorHash(b, 2246822519) === i || xorHash(b, 3266489917) === i || xorHash(b, 668265263) === i
    ),
  }));

  const runProbe = () => {
    const id = parseInt(blockId, 10);
    if (isNaN(id) || id < 0) return;
    setResult(null);
    setAnimStep(0);
    setProbing(true);

    const h1 = xorHash(id, 2246822519);
    const h2 = xorHash(id, 3266489917);
    const h3 = xorHash(id, 668265263);
    const match = isBlockBad(id);
    setProbe({ h1, h2, h3, match });

    let step = 0;
    if (animRef.current) clearInterval(animRef.current);
    animRef.current = window.setInterval(() => {
      step++;
      setAnimStep(step);
      if (step >= 4) {
        clearInterval(animRef.current!);
        setProbing(false);
        setResult(match ? 'bad' : 'healthy');
        setHistory((prev) => [{ id, result: match ? 'BAD (factory)' : 'HEALTHY' }, ...prev].slice(0, 8));
      }
    }, 350);
  };

  useEffect(() => () => { if (animRef.current !== null) clearInterval(animRef.current); }, []);

  return (
    <div className="space-y-4">
      {/* Description */}
      <div className="bg-gray-900 rounded-lg p-4 border border-teal-900/40">
        <div className="flex items-center gap-2 mb-2">
          <span className="text-teal-400 font-bold text-sm">Tier 1</span>
          <span className="text-gray-200 font-semibold">XOR Filter — Factory Sentinel</span>
          <span className="ml-auto text-[10px] bg-teal-900/50 text-teal-300 px-2 py-0.5 rounded">1.23 bits/entry</span>
        </div>
        <p className="text-xs text-gray-400 leading-relaxed">
          An immutable XOR filter stores all factory-identified bad blocks using just <strong className="text-teal-300">1.23 bits per entry</strong>.
          Three hash functions probe the filter simultaneously — if the XOR of the three slots matches the stored fingerprint, the block is flagged bad.
          This acts as the <em>first gate</em>, eliminating 99%+ of lookups before they touch any runtime tier.
        </p>
        <div className="mt-2 flex gap-3 text-[10px] text-gray-500">
          <span className="text-teal-400">• Zero false negatives</span>
          <span>• O(1) single XOR lookup</span>
          <span>• Faster than Bloom filter</span>
        </div>
      </div>

      {/* Interactive Simulation */}
      <div className="bg-gray-900 rounded-lg p-4 border border-gray-800">
        <div className="text-xs font-semibold text-gray-300 mb-3">Interactive Probe</div>
        <div className="flex gap-2 mb-4">
          <input
            type="number"
            min={0}
            max={63}
            value={blockId}
            onChange={(e) => setBlockId(e.target.value)}
            placeholder="Block ID (0–63)"
            className="flex-1 bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-xs text-white placeholder-gray-600 focus:border-teal-500 outline-none"
          />
          <button
            onClick={runProbe}
            disabled={probing}
            className="px-3 py-1.5 bg-teal-700 hover:bg-teal-600 disabled:opacity-50 text-white text-xs rounded font-semibold transition-colors"
          >
            Probe
          </button>
        </div>

        {/* Filter slots visualisation */}
        <div className="mb-3">
          <div className="text-[10px] text-gray-500 mb-1">XOR Filter Slots (fingerprint table)</div>
          <div className="flex gap-1 flex-wrap">
            {filter.map(({ idx, active }) => {
              const isH1 = probe && probe.h1 === idx && animStep >= 1;
              const isH2 = probe && probe.h2 === idx && animStep >= 2;
              const isH3 = probe && probe.h3 === idx && animStep >= 3;
              const probeHit = isH1 || isH2 || isH3;
              return (
                <div
                  key={idx}
                  className={`w-8 h-8 rounded flex items-center justify-center text-[9px] font-mono transition-all duration-300 ${
                    probeHit
                      ? 'bg-teal-500 text-white scale-125 shadow-lg shadow-teal-500/50'
                      : active
                      ? 'bg-red-900 text-red-300'
                      : 'bg-gray-800 text-gray-600'
                  }`}
                  title={`Slot ${idx}: ${active ? 'occupied (bad block fingerprint)' : 'empty'}`}
                >
                  {idx}
                </div>
              );
            })}
          </div>
        </div>

        {/* Hash probes */}
        {probe && (
          <div className="space-y-1 text-xs font-mono mb-3">
            {[
              { label: 'H1(seed=2246…)', slot: probe.h1, active: animStep >= 1 },
              { label: 'H2(seed=3266…)', slot: probe.h2, active: animStep >= 2 },
              { label: 'H3(seed=6682…)', slot: probe.h3, active: animStep >= 3 },
            ].map(({ label, slot, active }) => (
              <div key={label} className={`flex gap-2 items-center transition-opacity duration-300 ${active ? 'opacity-100' : 'opacity-30'}`}>
                <span className="text-teal-400 w-36">{label}</span>
                <span className="text-gray-300">→ slot [{slot}]</span>
                {active && <span className="w-2 h-2 rounded-full bg-teal-400 animate-ping" />}
              </div>
            ))}
          </div>
        )}

        {/* Result */}
        {result && (
          <div className={`rounded-lg p-3 text-center text-sm font-bold transition-all duration-500 ${
            result === 'bad'
              ? 'bg-red-900/60 border border-red-700 text-red-300'
              : 'bg-teal-900/60 border border-teal-700 text-teal-300'
          }`}>
            {result === 'bad'
              ? '🔴 BAD BLOCK — Factory Defect Detected'
              : '✅ HEALTHY — Passes Factory Sentinel'}
          </div>
        )}
      </div>

      {/* History */}
      {history.length > 0 && (
        <div className="bg-gray-900 rounded-lg p-3 border border-gray-800">
          <div className="text-[10px] text-gray-500 mb-2 font-semibold uppercase tracking-wider">Probe History</div>
          <div className="space-y-1">
            {history.map((h, i) => (
              <div key={i} className="flex gap-2 text-[10px] font-mono">
                <span className="text-gray-600 w-16">Block #{h.id}</span>
                <span className={h.result.includes('BAD') ? 'text-red-400' : 'text-teal-400'}>{h.result}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Module interaction */}
      <div className="bg-gray-900/50 rounded-lg p-3 border border-gray-800 text-xs text-gray-500">
        <span className="text-gray-300 font-semibold">Module Interaction: </span>
        Acts as the <span className="text-teal-400">first gate</span>. If a block passes (XOR mismatch), the query never touches Tier 2 (RHB). Only bad-block hits escalate to runtime tiers.
      </div>
    </div>
  );
}
