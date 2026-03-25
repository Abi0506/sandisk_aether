import React, { useState, useEffect, useRef } from 'react';

interface ZSLEntry {
  seq: number;
  blockId: number;
  zone: number;
  reason: string;
  crc: 'ok' | 'fail';
}

const ZONES = 4;

const BOOT_CHECK_FAIL_RATE = 0.1;

export default function Tier4ZSL() {
  const [log, setLog] = useState<ZSLEntry[]>([]);
  const [wearCounts, setWearCounts] = useState<number[]>(Array(ZONES).fill(0));
  const [running, setRunning] = useState(false);
  const [bootCheck, setBootCheck] = useState<null | 'checking' | 'pass' | 'fail'>(null);
  const seqRef = useRef(0);
  const timerRef = useRef<number | null>(null);
  const logRef = useRef<HTMLDivElement>(null);

  const appendEntry = () => {
    const zone = Math.floor(Math.random() * ZONES);
    const blockId = Math.floor(Math.random() * 256);
    const entry: ZSLEntry = {
      seq: ++seqRef.current,
      blockId,
      zone,
      reason: ['write fail', 'erase fail', 'AI predict', 'runtime bad'][Math.floor(Math.random() * 4)],
      crc: Math.random() > 0.05 ? 'ok' : 'fail',
    };
    setLog((prev) => [...prev.slice(-30), entry]);
    setWearCounts((prev) => {
      const next = [...prev];
      next[zone]++;
      return next;
    });
  };

  useEffect(() => {
    if (running) {
      timerRef.current = window.setInterval(appendEntry, 600);
    } else {
      if (timerRef.current) clearInterval(timerRef.current);
    }
    return () => { if (timerRef.current) clearInterval(timerRef.current); };
  }, [running]);

  useEffect(() => {
    logRef.current?.scrollTo(0, logRef.current.scrollHeight);
  }, [log]);

  const runBootCheck = () => {
    setBootCheck('checking');
    setTimeout(() => setBootCheck(Math.random() > BOOT_CHECK_FAIL_RATE ? 'pass' : 'fail'), 1200);
  };

  const maxWear = Math.max(...wearCounts, 1);

  const ZONE_COLORS = ['text-teal-400', 'text-blue-400', 'text-purple-400', 'text-amber-400'];
  const ZONE_BG = ['bg-teal-500', 'bg-blue-500', 'bg-purple-500', 'bg-amber-500'];

  return (
    <div className="space-y-4">
      {/* Description */}
      <div className="bg-gray-900 rounded-lg p-4 border border-blue-900/40">
        <div className="flex items-center gap-2 mb-2">
          <span className="text-blue-400 font-bold text-sm">Tier 4</span>
          <span className="text-gray-200 font-semibold">ZSL — Zone-Structured Log</span>
          <span className="ml-auto text-[10px] bg-blue-900/50 text-blue-300 px-2 py-0.5 rounded">Wear-aware</span>
        </div>
        <p className="text-xs text-gray-400 leading-relaxed">
          An append-only, <strong className="text-blue-300">wear-aware persistence layer</strong> that prevents the metadata itself
          from wearing out the NAND. By distributing writes across different wear zones, it ensures
          the bad block records are spread evenly. On boot, a dual-copy CRC check validates
          that records haven't been corrupted during power loss.
        </p>
        <div className="mt-2 flex gap-3 text-[10px] text-gray-500">
          <span className="text-blue-400">• Append-only (no in-place writes)</span>
          <span>• 4-zone wear levelling</span>
          <span>• CRC-verified on boot</span>
        </div>
      </div>

      {/* Controls */}
      <div className="bg-gray-900 rounded-lg p-4 border border-gray-800">
        <div className="flex items-center gap-2 mb-3">
          <div className="text-xs font-semibold text-gray-300">ZSL Live Logger</div>
          <button
            onClick={() => setRunning((r) => !r)}
            className={`ml-auto px-3 py-1 text-xs rounded font-semibold transition-colors ${
              running ? 'bg-red-700 hover:bg-red-600 text-white' : 'bg-blue-700 hover:bg-blue-600 text-white'
            }`}
          >
            {running ? 'Pause' : 'Start'}
          </button>
          <button
            onClick={appendEntry}
            className="px-3 py-1 text-xs bg-gray-700 hover:bg-gray-600 text-white rounded font-semibold"
          >
            +1 Entry
          </button>
          <button
            onClick={runBootCheck}
            className="px-3 py-1 text-xs bg-green-700 hover:bg-green-600 text-white rounded font-semibold"
          >
            Boot CRC
          </button>
        </div>

        {/* Wear level bars */}
        <div className="mb-3">
          <div className="text-[10px] text-gray-500 mb-1">Zone Wear Distribution</div>
          <div className="space-y-1">
            {wearCounts.map((w, i) => (
              <div key={i} className="flex items-center gap-2">
                <span className={`text-[10px] font-mono w-12 ${ZONE_COLORS[i]}`}>Zone {i}</span>
                <div className="flex-1 h-3 bg-gray-800 rounded overflow-hidden">
                  <div
                    className={`h-full ${ZONE_BG[i]} transition-all duration-300 rounded`}
                    style={{ width: `${(w / maxWear) * 100}%` }}
                  />
                </div>
                <span className="text-[10px] font-mono text-gray-500 w-6">{w}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Scrolling log */}
        <div ref={logRef} className="max-h-44 overflow-y-auto space-y-0.5 scrollbar-thin">
          {log.length === 0 && (
            <div className="text-gray-600 text-xs text-center py-4">Press Start to begin logging</div>
          )}
          {log.map((e) => (
            <div key={e.seq} className={`flex items-center gap-1.5 text-[10px] font-mono px-2 py-0.5 rounded ${
              e.crc === 'fail' ? 'bg-red-950/30 border border-red-900/30' : 'hover:bg-gray-800'
            }`}>
              <span className="text-gray-600 w-5">{e.seq}</span>
              <span className={`w-12 ${ZONE_COLORS[e.zone]}`}>Zone {e.zone}</span>
              <span className="text-gray-400 w-16">blk#{e.blockId}</span>
              <span className="text-gray-500 flex-1">{e.reason}</span>
              <span className={e.crc === 'ok' ? 'text-green-400' : 'text-red-400'}>
                CRC:{e.crc.toUpperCase()}
              </span>
            </div>
          ))}
        </div>

        {/* Boot CRC result */}
        {bootCheck && (
          <div className={`mt-3 rounded p-2 text-xs text-center font-semibold ${
            bootCheck === 'checking' ? 'bg-gray-800 text-gray-400 animate-pulse'
            : bootCheck === 'pass' ? 'bg-green-900/40 border border-green-800 text-green-300'
            : 'bg-red-900/40 border border-red-800 text-red-300'
          }`}>
            {bootCheck === 'checking' && '⏳ Running dual-copy CRC verification…'}
            {bootCheck === 'pass' && '✅ Boot CRC PASS — ZSL metadata intact'}
            {bootCheck === 'fail' && '❌ Boot CRC FAIL — ZSL corruption detected, using backup copy'}
          </div>
        )}
      </div>

      {/* Module interaction */}
      <div className="bg-gray-900/50 rounded-lg p-3 border border-gray-800 text-xs text-gray-500">
        <span className="text-gray-300 font-semibold">Module Interaction: </span>
        ZSL is the <span className="text-blue-400">persistence backbone</span>. All tier updates (RHB entries, WLHM records, PRB staging) flow through ZSL before being persisted to NAND. CRC validation on boot ensures cold-start integrity.
      </div>
    </div>
  );
}
