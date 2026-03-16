import React, { useEffect, useState, useRef } from 'react';

const SIG_NAMES = ['ECR', 'ECD', 'RDA', 'PLD', 'VSI', 'TSS', 'WLG', 'CMR', 'RGV', 'LID'];

const TIER_BADGE = ['NORMAL', 'ELEVATED', 'MITIGATION', 'AGGRESSIVE', 'RETIRE'];
const TIER_COLOR = [
  'bg-green-900 text-green-300',
  'bg-blue-900 text-blue-300',
  'bg-yellow-900 text-yellow-300',
  'bg-orange-900 text-orange-300',
  'bg-red-900 text-red-300',
];
const RATE_NAME = ['7/8', '7/8', '13/16', '3/4', '5/8'];

interface OOBPacket {
  packet_type: number;
  seq: number;
  block_id: number;
  risk: number;
  tier: number;
  phase: number;
  pe: number;
  top_sig: number;
  sig_wt: number;
  ctf: number;
  ldpc_rate: number;
  temp: number;
  ber: number;
  ci_width: number;
  channel: 'BLE' | 'UART';
  timestamp: number;
}

interface Props {
  alerts: any[];
}

export default function HeraldV2Tab({ alerts }: Props) {
  const [packets, setPackets] = useState<OOBPacket[]>([]);
  const [vault, setVault] = useState<OOBPacket[]>([]);
  const logRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!alerts || alerts.length === 0) return;

    const last50 = alerts.slice(-50);
    const mapped: OOBPacket[] = last50.map((a: any, i: number) => ({
      packet_type: a.pkt_type ?? a.packet_type ?? 0x01,
      seq: a.seq ?? i,
      block_id: a.block_id ?? a.bid ?? 0,
      risk: a.risk ?? (a.R != null ? Math.round(a.R * 255) : 0),
      tier: a.tier ?? a.ampe_tier ?? 0,
      phase: a.phase ?? a.beta_phase ?? 0,
      pe: a.pe ?? a.pe_cycles ?? 0,
      top_sig: a.top_sig ?? a.top_signal_id ?? 0,
      sig_wt: a.sig_wt ?? 0,
      ctf: a.ctf ?? a.cycles_to_failure ?? 65535,
      ldpc_rate: a.ldpc_rate ?? a.ldpc_rate_code ?? 0,
      temp: a.temp ?? a.temperature ?? 40,
      ber: a.ber ?? 0,
      ci_width: a.ci_width ?? 0,
      channel: i % 2 === 0 ? 'BLE' : 'UART',
      timestamp: a.timestamp ?? Date.now() / 1000,
    }));

    setPackets(mapped);
    setVault((prev) => {
      const lastGasps = mapped.filter((p) => p.packet_type === 3 || p.packet_type === 0x03);
      if (lastGasps.length === 0) return prev;
      return [...prev, ...lastGasps].slice(-20);
    });
  }, [alerts]);

  useEffect(() => {
    logRef.current?.scrollTo(0, logRef.current.scrollHeight);
  }, [packets]);

  return (
    <div className="bg-gray-900 rounded-lg p-3 border border-gray-800 space-y-3">
      <h3 className="text-xs font-semibold text-gray-300 tracking-wide uppercase">
        HERALD V2 — OOB Communication
      </h3>

      {/* Row 1: Dual channel status */}
      <div className="flex items-center gap-4 text-[10px]">
        <div className="flex items-center gap-1.5">
          <span className="w-2 h-2 rounded-full bg-green-500 animate-pulse" />
          <span className="text-green-400 font-mono">BLE sim</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="w-2 h-2 rounded-full bg-blue-500 animate-pulse" />
          <span className="text-blue-400 font-mono">UART sim</span>
        </div>
        <div className="ml-auto text-gray-600 font-mono">
          advert: PRISM-SSD-
          {packets.length > 0 ? packets[packets.length - 1].risk : '?'}-
          {packets.length > 0 ? TIER_BADGE[Math.min(packets[packets.length - 1].tier, 4)].slice(0, 3) : '???'}
        </div>
      </div>

      {/* Row 2: Scrollable packet timeline */}
      <div
        ref={logRef}
        className="max-h-64 overflow-y-auto space-y-1 scrollbar-thin"
      >
        {packets.length === 0 && (
          <div className="text-gray-600 text-xs text-center py-4">
            No OOB packets received yet
          </div>
        )}
        {packets.map((pkt, i) => {
          const isLastGasp = pkt.packet_type === 3 || pkt.packet_type === 0x03;
          const isHighRisk = pkt.tier >= 3;
          return (
            <div
              key={i}
              className={`rounded px-2 py-1 flex flex-wrap items-center gap-1.5 text-[10px] font-mono border ${
                isLastGasp
                  ? 'bg-red-950/50 border-red-800'
                  : isHighRisk
                  ? 'bg-orange-950/30 border-orange-900'
                  : 'bg-gray-950 border-gray-800'
              }`}
            >
              {/* Channel badge */}
              <span
                className={`px-1 rounded text-[8px] font-bold ${
                  pkt.channel === 'BLE'
                    ? 'bg-green-900 text-green-300'
                    : 'bg-blue-900 text-blue-300'
                }`}
              >
                {pkt.channel}
              </span>

              {/* Last gasp badge */}
              {isLastGasp && (
                <span className="px-1 rounded bg-red-700 text-red-100 text-[8px] font-bold animate-pulse">
                  LAST GASP
                </span>
              )}

              {/* Tier badge */}
              <span
                className={`px-1 rounded text-[8px] ${
                  TIER_COLOR[Math.min(pkt.tier, 4)]
                }`}
              >
                {TIER_BADGE[Math.min(pkt.tier, 4)]}
              </span>

              {/* Summary */}
              <span className="text-gray-400">
                blk#{pkt.block_id} R={Math.round((pkt.risk / 255) * 100)}%
                sig={SIG_NAMES[pkt.top_sig] ?? '?'}
                ctf={pkt.ctf < 65535 ? pkt.ctf : '∞'}
              </span>

              {/* LDPC rate */}
              <span className="text-gray-600 ml-auto">
                LDPC:{RATE_NAME[Math.min(pkt.ldpc_rate, 4)]}
              </span>
            </div>
          );
        })}
      </div>

      {/* Row 3: Post-mortem vault */}
      {vault.length > 0 && (
        <div className="border border-red-900 rounded-lg p-2">
          <h4 className="text-[10px] text-red-400 font-semibold mb-1 uppercase">
            Post-mortem vault ({vault.length} entries)
          </h4>
          <div className="space-y-1">
            {vault.map((entry, i) => (
              <details key={i}>
                <summary className="text-[10px] text-gray-400 cursor-pointer hover:text-gray-200">
                  Block #{entry.block_id} — {new Date(entry.timestamp * 1000).toLocaleTimeString()}
                </summary>
                <div className="bg-black rounded p-2 text-[9px] font-mono text-gray-300 mt-1 space-y-0.5">
                  <div>Risk at death: <span className="text-red-400">{Math.round((entry.risk / 255) * 100)}%</span></div>
                  <div>P/E cycles: <span className="text-yellow-400">{entry.pe}</span></div>
                  <div>Temperature: <span className="text-orange-400">{entry.temp}°C</span></div>
                  <div>Top signal: <span className="text-blue-400">{SIG_NAMES[entry.top_sig] ?? 'N/A'}</span></div>
                  <div>LDPC rate: <span className="text-green-400">{RATE_NAME[Math.min(entry.ldpc_rate, 4)]}</span></div>
                </div>
              </details>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
