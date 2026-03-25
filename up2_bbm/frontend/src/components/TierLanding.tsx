import React, { useEffect, useState } from 'react';

const TIERS = [
  {
    num: 1,
    label: 'XOR Filter',
    sub: 'Factory Sentinel',
    color: 'text-teal-400',
    border: 'border-teal-800',
    accent: 'bg-teal-400',
    badge: '1.23 bits/entry',
    desc: 'Immutable filter storing all factory-identified bad blocks. Uses a 3-way peeling algorithm for single-XOR lookup with zero false negatives.',
    key_facts: ['O(1) lookup — single XOR op', '99%+ queries eliminated at gate', 'Faster than Bloom filter'],
  },
  {
    num: 2,
    label: 'RHB',
    sub: 'Runtime Health Buffer',
    color: 'text-amber-400',
    border: 'border-amber-800',
    accent: 'bg-amber-400',
    badge: 'Cuckoo O(1)',
    desc: 'Tracks blocks that fail during active operation. Serves as Ground Truth validator to correct any rare Tier 1 false positives and confirm AI predictions.',
    key_facts: ['Two-probe guaranteed O(1)', 'Validates PRISM-FW predictions', 'Deterministic bad-block tracking'],
  },
  {
    num: 3,
    label: 'Cuckoo Index',
    sub: 'Metadata Lookup',
    color: 'text-cyan-400',
    border: 'border-cyan-800',
    accent: 'bg-cyan-400',
    badge: '2-probe worst case',
    desc: 'High-speed metadata index with mathematically provable O(1) worst-case access. Stores failure reason, Weibull β, P/E cycles, and final LDPC code rate.',
    key_facts: ['2 memory probes max', 'Stores full diagnostic history', 'Powers HERALD OOB channel'],
  },
  {
    num: 4,
    label: 'ZSL',
    sub: 'Zone-Structured Log',
    color: 'text-blue-400',
    border: 'border-blue-800',
    accent: 'bg-blue-400',
    badge: 'Wear-aware',
    desc: 'Append-only, wear-aware persistence layer. Distributes metadata writes across wear zones so the BBT itself does not wear out NAND. CRC-verified on every boot.',
    key_facts: ['Append-only — no in-place writes', 'Prevents management wear', 'Dual-copy CRC on power-loss recovery'],
  },
  {
    num: 5,
    label: 'WLHM',
    sub: 'Word-Line Health Matrix',
    color: 'text-green-400',
    border: 'border-green-800',
    accent: 'bg-green-400',
    badge: 'Sub-block recovery',
    desc: 'Surgical sub-block recovery. Instead of retiring an entire 8 MB block, WLHM reclaims individual healthy word-lines from degraded blocks, saving storage.',
    key_facts: ['Word-line granularity', 'Triggered by AMPE Tier 2', 'WLG signal feeds AI predictor'],
  },
  {
    num: 6,
    label: 'PRB',
    sub: 'Predictive Risk Buffer',
    color: 'text-orange-400',
    border: 'border-orange-800',
    accent: 'bg-orange-400',
    badge: 'CTF < 500',
    desc: 'Pre-retirement staging zone for at-risk blocks. Blocks with fewer than 500 Cycles to Failure are staged here; writes are blocked and data is lazily migrated.',
    key_facts: ['Blocks writes before failure', 'Lazy migration during idle', 'CTF from Weibull Survival Predictor'],
  },
  {
    num: 7,
    label: 'SMT',
    sub: 'Secure Metadata Tree',
    color: 'text-purple-400',
    border: 'border-purple-800',
    accent: 'bg-purple-400',
    badge: 'HMAC-SHA256',
    desc: 'Merkle tree over all BBT entries with HMAC-SHA256 signing. A single bit of silent corruption or tampering causes the Root Hash to fail verification instantly.',
    key_facts: ['Detects 1-bit corruption', 'Cryptographic integrity for all metadata', 'Root hash in every HERALD packet'],
  },
];

const CARD_ANIMATION_DELAY_MS = 80;

export default function TierLanding({ onSimulate }: { onSimulate?: (tier: number) => void }) {
  const [visible, setVisible] = useState<boolean[]>(Array(TIERS.length).fill(false));
  const [highlighted, setHighlighted] = useState<number | null>(null);

  useEffect(() => {
    TIERS.forEach((_, i) => {
      setTimeout(() => {
        setVisible((prev) => {
          const next = [...prev];
          next[i] = true;
          return next;
        });
      }, CARD_ANIMATION_DELAY_MS * i);
    });
  }, []);

  return (
    <div className="space-y-6">
      {/* Hero */}
      <div className="text-center space-y-1 py-2">
        <h2 className="text-xl font-black text-white tracking-tight">
          UP2-BBM <span className="text-teal-400">7-Tier Architecture</span>
        </h2>
        <p className="text-xs text-gray-500 max-w-lg mx-auto">
          A self-healing, cryptographically secured bad-block management pipeline that closes the loop
          between AI-driven failure prediction and hardware-level error correction.
        </p>
      </div>

      {/* Pipeline arrow connecting tiers */}
      <div className="flex items-center gap-0 overflow-x-auto pb-1">
        {TIERS.map((t, i) => (
          <React.Fragment key={t.num}>
            <div
              className={`flex flex-col items-center cursor-pointer min-w-[80px] transition-all duration-200 ${
                highlighted === i ? 'opacity-100 scale-105' : highlighted !== null ? 'opacity-50' : 'opacity-100'
              }`}
              onMouseEnter={() => setHighlighted(i)}
              onMouseLeave={() => setHighlighted(null)}
              onClick={() => onSimulate?.(i)}
            >
              <div className={`w-8 h-8 rounded-full border-2 ${t.border} flex items-center justify-center text-xs font-bold ${t.color}`}>
                {t.num}
              </div>
              <div className={`text-[9px] mt-0.5 ${t.color} font-semibold text-center`}>{t.label}</div>
            </div>
            {i < TIERS.length - 1 && (
              <div className="flex items-center shrink-0">
                <div className="w-4 h-0.5 bg-gray-700" />
                <div className="w-0 h-0 border-t-2 border-b-2 border-l-4 border-transparent border-l-gray-600" />
              </div>
            )}
          </React.Fragment>
        ))}
      </div>

      {/* Tier cards grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4 gap-3">
        {TIERS.map((t, i) => (
          <div
            key={t.num}
            className={`rounded-xl border ${t.border} bg-gray-900/80 p-4 cursor-pointer transition-all duration-300 ${
              visible[i] ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-4'
            } hover:bg-gray-800/80 hover:shadow-lg`}
            style={{ transitionDelay: `${i * 40}ms` }}
            onClick={() => onSimulate?.(i)}
          >
            {/* Header */}
            <div className="flex items-start justify-between mb-2">
              <div>
                <div className="flex items-center gap-1.5">
                  <span className={`text-[9px] font-bold ${t.color} opacity-70`}>TIER {t.num}</span>
                  <span className={`text-[9px] px-1.5 py-0.5 rounded font-mono ${t.color} border ${t.border}`}>{t.badge}</span>
                </div>
                <div className={`text-sm font-bold ${t.color} mt-0.5`}>{t.label}</div>
                <div className="text-xs text-gray-500">{t.sub}</div>
              </div>
              {/* animated pulse dot */}
              <span className={`w-2 h-2 rounded-full ${t.accent} mt-1 animate-pulse`} />
            </div>

            {/* Description */}
            <p className="text-xs text-gray-400 leading-relaxed mb-3">{t.desc}</p>

            {/* Key facts */}
            <ul className="space-y-1">
              {t.key_facts.map((f) => (
                <li key={f} className="flex items-center gap-1.5 text-[10px] text-gray-500">
                  <span className={`w-1 h-1 rounded-full ${t.accent} shrink-0`} />
                  {f}
                </li>
              ))}
            </ul>

            {/* Simulate CTA */}
            <div className={`mt-3 text-[10px] ${t.color} font-semibold opacity-0 group-hover:opacity-100 transition-opacity text-right`}>
              Click to simulate →
            </div>
          </div>
        ))}
      </div>

      {/* Interaction flow description */}
      <div className="bg-gray-900 rounded-xl border border-gray-800 p-4">
        <div className="text-xs font-bold text-gray-300 mb-3">How the Tiers Interact</div>
        <div className="space-y-1.5 text-xs text-gray-400">
          <div className="flex gap-2">
            <span className="text-teal-400 shrink-0">T1→T2</span>
            <span>Factory gate passes clean blocks instantly; only flagged blocks enter the runtime pipeline</span>
          </div>
          <div className="flex gap-2">
            <span className="text-amber-400 shrink-0">T2→T3</span>
            <span>RHB captures runtime failures and writes rich diagnostic metadata into the Cuckoo Index</span>
          </div>
          <div className="flex gap-2">
            <span className="text-cyan-400 shrink-0">T3→T4</span>
            <span>Cuckoo Index entries are persisted via ZSL to wear-levelled NAND zones</span>
          </div>
          <div className="flex gap-2">
            <span className="text-green-400 shrink-0">T5↔AI</span>
            <span>WLHM receives AMPE Tier-2 triggers; its WLG signal feeds back into PRISM-FW's TFE</span>
          </div>
          <div className="flex gap-2">
            <span className="text-orange-400 shrink-0">T6←AI</span>
            <span>PRB receives Cycles-to-Failure estimates from the Weibull Survival Predictor and stages blocks before they die</span>
          </div>
          <div className="flex gap-2">
            <span className="text-purple-400 shrink-0">T7→OOB</span>
            <span>SMT Root Hash is included in every HERALD OOB packet, ensuring broadcast data is cryptographically authenticated</span>
          </div>
        </div>
      </div>
    </div>
  );
}
