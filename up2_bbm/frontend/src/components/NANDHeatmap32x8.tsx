import React, { useEffect, useRef, useState } from 'react';
import type { BlockState, MLPrediction } from '../types/simulation';

const COLS = 32;
const ROWS = 8;
const TOTAL = COLS * ROWS;

function riskColor(risk: number, isWrite: boolean, isFail: boolean): string {
  if (isFail) return '#ef4444';
  if (isWrite) return '#2dd4bf';
  if (risk > 0.8) return '#f97316';
  if (risk > 0.5) return '#eab308';
  if (risk > 0.2) return '#3b82f6';
  return '#1e3a5f';
}

interface Props {
  blocks: BlockState[];
  mlPredictions: MLPrediction[];
  onBlockClick?: (pba: number) => void;
}

interface BlockAnim {
  pba: number;
  type: 'write' | 'fail';
  expires: number;
}

const WRITE_ANIM_DURATION_MS = 600;
const FAIL_ANIM_DURATION_MS = 1200;

export default function NANDHeatmap32x8({ blocks, mlPredictions, onBlockClick }: Props) {
  const [anims, setAnims] = useState<Map<number, BlockAnim>>(new Map());
  const [hovered, setHovered] = useState<number | null>(null);
  const prevBlocksRef = useRef<BlockState[]>([]);
  const predMap = new Map<number, MLPrediction>();
  mlPredictions.forEach((p) => predMap.set(p.pba, p));

  // Detect changes in blocks and trigger animations
  useEffect(() => {
    const prev = prevBlocksRef.current;
    const now = Date.now();
    const newAnims = new Map<number, BlockAnim>();

    blocks.slice(0, TOTAL).forEach((block, i) => {
      const prevBlock = prev[i];
      if (!prevBlock) return;

      const justFailed = (block.is_runtime_bad || block.is_factory_bad) &&
        !(prevBlock.is_runtime_bad || prevBlock.is_factory_bad);
      const justWritten = block.pe_count !== prevBlock.pe_count;

      if (justFailed) {
        newAnims.set(block.pba, { pba: block.pba, type: 'fail', expires: now + FAIL_ANIM_DURATION_MS });
      } else if (justWritten) {
        newAnims.set(block.pba, { pba: block.pba, type: 'write', expires: now + WRITE_ANIM_DURATION_MS });
      }
    });

    if (newAnims.size > 0) {
      setAnims((prev2) => {
        const next = new Map(prev2);
        newAnims.forEach((v, k) => next.set(k, v));
        return next;
      });
    }
    prevBlocksRef.current = blocks;
  }, [blocks]);

  // Clean up expired animations
  useEffect(() => {
    const t = setInterval(() => {
      const now = Date.now();
      setAnims((prev) => {
        const next = new Map<number, BlockAnim>();
        prev.forEach((v, k) => { if (v.expires > now) next.set(k, v); });
        return next;
      });
    }, 200);
    return () => clearInterval(t);
  }, []);

  const hoveredBlock = hovered !== null ? blocks.find((b) => b.pba === hovered) : null;
  const hoveredPred = hovered !== null ? predMap.get(hovered) : undefined;

  const cells = Array.from({ length: TOTAL }, (_, i) => {
    const block = blocks[i];
    if (!block) return { pba: i, risk: 0, isFail: false };
    const pred = predMap.get(block.pba);
    const risk = pred ? pred.failure_probability : Math.max(0, Math.min(1, 1 - block.health_score / 100));
    const isFail = block.is_runtime_bad || block.is_factory_bad;
    return { pba: block.pba, risk, isFail };
  });

  return (
    <div className="bg-gray-900 rounded-xl border border-gray-800 p-3">
      <div className="flex items-center justify-between mb-2">
        <h3 className="text-xs font-semibold text-gray-400">NAND Block Heatmap (32×8)</h3>
        <div className="flex gap-2 text-[9px] text-gray-600">
          <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-sm bg-teal-400" /> Write</span>
          <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-sm bg-red-500" /> Fail</span>
          <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-sm bg-orange-500" /> High Risk</span>
          <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-sm bg-[#1e3a5f]" /> Healthy</span>
        </div>
      </div>

      <div
        className="grid gap-[2px]"
        style={{ gridTemplateColumns: `repeat(${COLS}, 1fr)` }}
      >
        {cells.map(({ pba, risk, isFail }) => {
          const anim = anims.get(pba);
          const isWrite = anim?.type === 'write';
          const isFailAnim = anim?.type === 'fail';
          const isHovered = hovered === pba;

          return (
            <div
              key={pba}
              className={`aspect-square rounded-[1px] cursor-pointer transition-colors duration-150 ${
                isWrite ? 'animate-pulse-block' : isFailAnim ? 'animate-fail-flash' : ''
              } ${isHovered ? 'ring-1 ring-white' : ''}`}
              style={{
                backgroundColor: riskColor(risk, isWrite, isFail || isFailAnim),
                opacity: isWrite ? 1 : 0.85,
              }}
              onMouseEnter={() => setHovered(pba)}
              onMouseLeave={() => setHovered(null)}
              onClick={() => onBlockClick?.(pba)}
              title={`Block #${pba} Risk=${(risk * 100).toFixed(0)}%`}
            />
          );
        })}
      </div>

      {/* Hover tooltip */}
      {hoveredBlock && (
        <div className="mt-2 bg-gray-800 rounded p-2 text-[10px] font-mono grid grid-cols-2 gap-x-4 gap-y-0.5">
          <span className="text-teal-300 col-span-2 font-bold">Block #{hoveredBlock.pba}</span>
          <span className="text-gray-500">CTF</span>
          <span className="text-white">{Math.max(0, hoveredBlock.pe_max - hoveredBlock.pe_count)} cycles</span>
          <span className="text-gray-500">P/E Count</span>
          <span className="text-white">{hoveredBlock.pe_count}</span>
          <span className="text-gray-500">ECC Errors</span>
          <span className="text-white">{hoveredBlock.ecc_errors_recent}</span>
          {hoveredPred && (
            <>
              <span className="text-gray-500">Risk Score</span>
              <span className="text-orange-300">{(hoveredPred.failure_probability * 100).toFixed(1)}%</span>
              {hoveredPred.shap_top3?.[0] && (
                <>
                  <span className="text-gray-500">Top Signal</span>
                  <span className="text-purple-300">{hoveredPred.shap_top3[0].signal}</span>
                  <span className="text-gray-500">Top 3 Signals</span>
                  <span className="text-gray-300">{hoveredPred.shap_top3.map((s) => s.signal).join(', ')}</span>
                </>
              )}
            </>
          )}
          <span className="text-gray-500">Status</span>
          <span className={hoveredBlock.is_runtime_bad || hoveredBlock.is_factory_bad ? 'text-red-400' : hoveredBlock.is_pre_bad ? 'text-purple-400' : 'text-green-400'}>
            {hoveredBlock.is_runtime_bad || hoveredBlock.is_factory_bad ? 'BAD' : hoveredBlock.is_pre_bad ? 'PRB STAGED' : 'HEALTHY'}
          </span>
        </div>
      )}
    </div>
  );
}
