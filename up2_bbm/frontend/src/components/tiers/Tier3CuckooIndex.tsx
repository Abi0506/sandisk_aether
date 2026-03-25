import React, { useState, useRef } from 'react';

const TABLE_SIZE = 8;

interface CuckooSlot {
  key: number | null;
  meta: string | null;
}

function initTables(): [CuckooSlot[], CuckooSlot[]] {
  const t1: CuckooSlot[] = Array.from({ length: TABLE_SIZE }, () => ({ key: null, meta: null }));
  const t2: CuckooSlot[] = Array.from({ length: TABLE_SIZE }, () => ({ key: null, meta: null }));
  // Pre-populate with some entries
  [[3, 'PLD+VSI', 0], [47, 'ECR+ECD', 2], [11, 'WLG', 5]].forEach(([k, m, slot]) => {
    t1[slot as number] = { key: k as number, meta: m as string };
  });
  [[7, 'RDA+TSS', 1], [29, 'CMR', 4]].forEach(([k, m, slot]) => {
    t2[slot as number] = { key: k as number, meta: m as string };
  });
  return [t1, t2];
}

// FNV-1a derived hash seeds for Cuckoo table probing
const HASH_SEED_1 = 2654435761;
const HASH_SEED_2 = 2246822519;

function h1(k: number) { return ((k * HASH_SEED_1) >>> 0) % TABLE_SIZE; }
function h2(k: number) { return ((k * HASH_SEED_2) >>> 0) % TABLE_SIZE; }

type AnimState = null | { probe1: number; probe2: number; found: 't1' | 't2' | 'miss'; evict?: boolean };

export default function Tier3CuckooIndex() {
  const [tables, setTables] = useState<[CuckooSlot[], CuckooSlot[]]>(initTables());
  const [query, setQuery] = useState('');
  const [anim, setAnim] = useState<AnimState>(null);
  const [result, setResult] = useState<string | null>(null);
  const [probing, setProbing] = useState(false);
  const [evictAnim, setEvictAnim] = useState(false);
  const timer = useRef<number | null>(null);

  const lookup = () => {
    const k = parseInt(query, 10);
    if (isNaN(k)) return;
    setResult(null);
    setProbing(true);
    setEvictAnim(false);
    const p1 = h1(k);
    const p2 = h2(k);
    const found1 = tables[0][p1].key === k;
    const found2 = tables[1][p2].key === k;

    // Step 1: show probe 1
    setAnim({ probe1: p1, probe2: -1, found: 'miss' });
    if (timer.current) clearTimeout(timer.current);
    timer.current = window.setTimeout(() => {
      // Step 2: show probe 2
      setAnim({ probe1: p1, probe2: p2, found: 'miss' });
      timer.current = window.setTimeout(() => {
        const hit = found1 ? 't1' : found2 ? 't2' : 'miss';
        setAnim({ probe1: p1, probe2: p2, found: hit });
        const meta = found1 ? tables[0][p1].meta : found2 ? tables[1][p2].meta : null;
        setResult(meta ? `Found: signals=${meta}` : 'Not in RHB — block healthy');
        setProbing(false);
      }, 400);
    }, 400);
  };

  const insertWithEvict = () => {
    const k = Math.floor(Math.random() * 200) + 50;
    setEvictAnim(true);
    const p1 = h1(k);
    setAnim({ probe1: p1, probe2: -1, found: 'miss', evict: true });
    timer.current = window.setTimeout(() => {
      setTables(([t1Old, t2Old]) => {
        const t1 = [...t1Old];
        const t2 = [...t2Old];
        const displaced = t1[p1].key;
        t1[p1] = { key: k, meta: 'NEW' };
        if (displaced !== null) {
          const p2x = h2(displaced);
          t2[p2x] = { key: displaced, meta: t1Old[p1].meta };
        }
        return [t1, t2];
      });
      setEvictAnim(false);
      setAnim(null);
    }, 900);
  };

  const [t1, t2] = tables;

  return (
    <div className="space-y-4">
      {/* Description */}
      <div className="bg-gray-900 rounded-lg p-4 border border-cyan-900/40">
        <div className="flex items-center gap-2 mb-2">
          <span className="text-cyan-400 font-bold text-sm">Tier 3</span>
          <span className="text-gray-200 font-semibold">Cuckoo Metadata Index</span>
          <span className="ml-auto text-[10px] bg-cyan-900/50 text-cyan-300 px-2 py-0.5 rounded">2-probe O(1)</span>
        </div>
        <p className="text-xs text-gray-400 leading-relaxed">
          Embedded within the RHB, this Cuckoo Hash index provides <strong className="text-cyan-300">mathematically provable O(1)</strong> worst-case lookup
          using exactly <em>two memory probes</em>. It stores rich diagnostic metadata for every failed block —
          failure reason, P/E cycles, Weibull β, and final LDPC code rate.
          When a slot collision occurs, the "cuckoo" evicts one entry to its alternate slot.
        </p>
        <div className="mt-2 flex gap-3 text-[10px] text-gray-500">
          <span className="text-cyan-400">• 2 probes max, always</span>
          <span>• Stores failure metadata</span>
          <span>• HERALD OOB data source</span>
        </div>
      </div>

      {/* Simulation */}
      <div className="bg-gray-900 rounded-lg p-4 border border-gray-800">
        <div className="text-xs font-semibold text-gray-300 mb-3">Dual-Probe Lookup & Insertion</div>
        <div className="flex gap-2 mb-4">
          <input
            type="number"
            min={0}
            max={255}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Block ID to look up"
            className="flex-1 bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-xs text-white placeholder-gray-600 focus:border-cyan-500 outline-none"
          />
          <button
            onClick={lookup}
            disabled={probing}
            className="px-3 py-1.5 bg-cyan-700 hover:bg-cyan-600 disabled:opacity-50 text-white text-xs rounded font-semibold"
          >
            Lookup
          </button>
          <button
            onClick={insertWithEvict}
            disabled={probing || evictAnim}
            className="px-3 py-1.5 bg-orange-700 hover:bg-orange-600 disabled:opacity-50 text-white text-xs rounded font-semibold"
            title="Insert random block, triggering cuckoo eviction"
          >
            Insert+Evict
          </button>
        </div>

        {/* Two tables side by side */}
        <div className="grid grid-cols-2 gap-3">
          {[
            { label: 'Table 1 (H1)', slots: t1, active: anim?.probe1 },
            { label: 'Table 2 (H2)', slots: t2, active: anim?.probe2 },
          ].map(({ label, slots, active }, ti) => (
            <div key={label}>
              <div className="text-[10px] text-gray-500 mb-1">{label}</div>
              <div className="space-y-0.5">
                {(slots as CuckooSlot[]).map((slot, idx) => {
                  const isProbe = active === idx;
                  const isHit = isProbe && anim?.found === (ti === 0 ? 't1' : 't2');
                  return (
                    <div
                      key={idx}
                      className={`flex items-center gap-1 px-2 py-1 rounded text-[10px] font-mono transition-all duration-300 ${
                        isHit
                          ? 'bg-cyan-600 text-white scale-105'
                          : isProbe
                          ? 'bg-cyan-900/60 text-cyan-300 ring-1 ring-cyan-500'
                          : slot.key !== null
                          ? 'bg-gray-800 text-gray-300'
                          : 'bg-gray-900/50 text-gray-700'
                      }`}
                    >
                      <span className="text-gray-600 w-4">{idx}</span>
                      {slot.key !== null ? (
                        <>
                          <span className="text-amber-300 w-8">#{slot.key}</span>
                          <span className="text-gray-400 truncate">{slot.meta}</span>
                        </>
                      ) : (
                        <span className="text-gray-700">—</span>
                      )}
                      {isProbe && !isHit && (
                        <span className="ml-auto w-2 h-2 rounded-full bg-cyan-400 animate-ping" />
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          ))}
        </div>

        {evictAnim && (
          <div className="mt-3 bg-orange-900/30 border border-orange-800 rounded p-2 text-xs text-orange-300 animate-bounce">
            🐦 Cuckoo eviction in progress — displacing entry to alternate slot…
          </div>
        )}

        {result && !probing && (
          <div className={`mt-3 rounded p-2 text-xs text-center font-semibold ${
            result.includes('Found') ? 'bg-cyan-900/40 text-cyan-300 border border-cyan-800' : 'bg-gray-800 text-gray-400'
          }`}>
            {result}
          </div>
        )}
      </div>

      {/* Module interaction */}
      <div className="bg-gray-900/50 rounded-lg p-3 border border-gray-800 text-xs text-gray-500">
        <span className="text-gray-300 font-semibold">Module Interaction: </span>
        Stores the "why" behind every failure. Data flows to <span className="text-green-400">HERALD OOB (Tier 7)</span> for encrypted broadcast,
        and to <span className="text-teal-400">PRISM-FW</span> for SHAP explanation overlays.
      </div>
    </div>
  );
}
