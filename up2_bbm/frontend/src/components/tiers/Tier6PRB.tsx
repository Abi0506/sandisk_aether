import React, { useState, useEffect, useRef } from 'react';

interface StagedBlock {
  id: number;
  ctf: number;
  peCount: number;
  migrated: boolean;
  migrating: boolean;
}

export default function Tier6PRB() {
  const [queue, setQueue] = useState<StagedBlock[]>([
    { id: 14,  ctf: 342, peCount: 3201, migrated: false, migrating: false },
    { id: 67,  ctf: 478, peCount: 2890, migrated: false, migrating: false },
    { id: 103, ctf: 121, peCount: 3755, migrated: false, migrating: false },
  ]);
  const [newCtf, setNewCtf] = useState('');
  const [newId, setNewId] = useState('');
  const [migratingIdle, setMigratingIdle] = useState(false);
  const [blockedWriteId, setBlockedWriteId] = useState<number | null>(null);
  const timerRef = useRef<number | null>(null);

  const stageBlock = () => {
    const id = parseInt(newId, 10);
    const ctf = parseInt(newCtf, 10);
    if (isNaN(id) || isNaN(ctf) || ctf >= 500) return;
    if (queue.find((b) => b.id === id)) return;
    setQueue((prev) => [...prev, { id, ctf, peCount: Math.floor(Math.random() * 3000) + 1000, migrated: false, migrating: false }]
      .sort((a, b) => a.ctf - b.ctf));
    setNewId('');
    setNewCtf('');
  };

  const blockWrite = (id: number) => {
    setBlockedWriteId(id);
    setTimeout(() => setBlockedWriteId(null), 2000);
  };

  const runIdleMigration = () => {
    if (migratingIdle) return;
    setMigratingIdle(true);
    const pending = queue.filter((b) => !b.migrated && !b.migrating);
    if (pending.length === 0) { setMigratingIdle(false); return; }

    const target = pending[0];
    setQueue((prev) => prev.map((b) => b.id === target.id ? { ...b, migrating: true } : b));

    timerRef.current = window.setTimeout(() => {
      setQueue((prev) => prev.map((b) => b.id === target.id ? { ...b, migrating: false, migrated: true } : b));
      setMigratingIdle(false);
    }, 1500);
  };

  useEffect(() => () => { if (timerRef.current !== null) clearTimeout(timerRef.current); }, []);

  const ctfBar = (ctf: number) => Math.round(Math.min(100, (ctf / 500) * 100));

  return (
    <div className="space-y-4">
      {/* Description */}
      <div className="bg-gray-900 rounded-lg p-4 border border-orange-900/40">
        <div className="flex items-center gap-2 mb-2">
          <span className="text-orange-400 font-bold text-sm">Tier 6</span>
          <span className="text-gray-200 font-semibold">PRB — Predictive Risk Buffer</span>
          <span className="ml-auto text-[10px] bg-orange-900/50 text-orange-300 px-2 py-0.5 rounded">CTF &lt; 500</span>
        </div>
        <p className="text-xs text-gray-400 leading-relaxed">
          A pre-retirement <strong className="text-orange-300">staging zone</strong> for at-risk blocks.
          When the Weibull Survival Predictor calculates that a block has fewer than
          <em> 500 cycles to failure (CTF)</em>, it is staged here.
          Staged blocks are <strong>blocked from new writes</strong> while existing data is
          lazily migrated to fresh blocks during idle time.
        </p>
        <div className="mt-2 flex gap-3 text-[10px] text-gray-500">
          <span className="text-orange-400">• Blocks writes to at-risk blocks</span>
          <span>• Lazy migration during idle</span>
          <span>• CTF from Weibull predictor</span>
        </div>
      </div>

      {/* Stage new block */}
      <div className="bg-gray-900 rounded-lg p-4 border border-gray-800">
        <div className="text-xs font-semibold text-gray-300 mb-3">Stage At-Risk Block</div>
        <div className="flex gap-2 mb-4">
          <input
            type="number"
            value={newId}
            onChange={(e) => setNewId(e.target.value)}
            placeholder="Block ID"
            className="w-24 bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-xs text-white placeholder-gray-600 focus:border-orange-500 outline-none"
          />
          <input
            type="number"
            value={newCtf}
            onChange={(e) => setNewCtf(e.target.value)}
            placeholder="CTF (< 500)"
            className="w-28 bg-gray-800 border border-gray-700 rounded px-2 py-1.5 text-xs text-white placeholder-gray-600 focus:border-orange-500 outline-none"
          />
          <button onClick={stageBlock} className="px-3 py-1.5 bg-orange-700 hover:bg-orange-600 text-white text-xs rounded font-semibold">
            Stage
          </button>
          <button
            onClick={runIdleMigration}
            disabled={migratingIdle}
            className="px-3 py-1.5 bg-blue-700 hover:bg-blue-600 disabled:opacity-50 text-white text-xs rounded font-semibold"
          >
            Idle Migrate
          </button>
        </div>

        {/* Priority queue */}
        <div className="space-y-2">
          <div className="text-[10px] text-gray-500 font-semibold uppercase tracking-wider mb-1">Cooling Zone (sorted by CTF ↑)</div>
          {queue.length === 0 && <div className="text-gray-600 text-xs text-center py-4">No staged blocks</div>}
          {queue.map((b) => (
            <div
              key={b.id}
              className={`rounded-lg p-2 border transition-all duration-500 ${
                b.migrated
                  ? 'bg-green-950/30 border-green-800/40'
                  : b.migrating
                  ? 'bg-blue-950/30 border-blue-800 animate-pulse'
                  : 'bg-orange-950/30 border-orange-800/40'
              }`}
            >
              <div className="flex items-center gap-2 text-xs">
                <span className={`font-mono font-semibold w-16 ${b.migrated ? 'text-green-400' : b.migrating ? 'text-blue-400' : 'text-orange-300'}`}>
                  Block #{b.id}
                </span>
                <span className="text-gray-400 flex-1">PE:{b.peCount}</span>
                <span className={`text-[9px] px-1 rounded ${
                  b.migrated ? 'bg-green-900 text-green-300' : b.migrating ? 'bg-blue-900 text-blue-300' : 'bg-orange-900 text-orange-300'
                }`}>
                  {b.migrated ? 'MIGRATED' : b.migrating ? 'MIGRATING…' : 'STAGED'}
                </span>
                {!b.migrated && (
                  <button
                    onClick={() => blockWrite(b.id)}
                    className="text-[9px] px-1 py-0.5 bg-red-900 hover:bg-red-800 text-red-300 rounded"
                  >
                    Try Write
                  </button>
                )}
              </div>
              {/* CTF bar */}
              <div className="mt-1 flex items-center gap-2">
                <span className="text-[9px] text-gray-600 w-8">CTF</span>
                <div className="flex-1 h-1.5 bg-gray-800 rounded overflow-hidden">
                  <div
                    className={`h-full rounded transition-all duration-300 ${
                      b.ctf < 200 ? 'bg-red-500' : b.ctf < 350 ? 'bg-orange-500' : 'bg-amber-400'
                    }`}
                    style={{ width: `${ctfBar(b.ctf)}%` }}
                  />
                </div>
                <span className="text-[9px] text-gray-400 w-8">{b.ctf}</span>
              </div>
            </div>
          ))}
        </div>

        {blockedWriteId !== null && (
          <div className="mt-3 bg-red-900/30 border border-red-800 rounded p-2 text-xs text-red-300 text-center animate-pulse">
            ⛔ Write to Block #{blockedWriteId} BLOCKED — block staged in PRB cooling zone
          </div>
        )}
      </div>

      {/* Module interaction */}
      <div className="bg-gray-900/50 rounded-lg p-3 border border-gray-800 text-xs text-gray-500">
        <span className="text-gray-300 font-semibold">Module Interaction: </span>
        Receives <span className="text-purple-400">CTF estimates from PRISM-FW Weibull Predictor</span>.
        Lazy migration targets are written via <span className="text-blue-400">ZSL (Tier 4)</span>.
        After full migration, block moves to <span className="text-red-400">RHB (Tier 2)</span> for permanent retirement.
      </div>
    </div>
  );
}
