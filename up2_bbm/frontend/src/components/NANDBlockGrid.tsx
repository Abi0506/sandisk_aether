import React, { useState } from 'react';
import type { BlockState, MLPrediction } from '../types/simulation';

function riskFromBlock(block: BlockState, pred?: MLPrediction): number {
  if (pred) return pred.failure_probability;
  return Math.max(0, Math.min(1, 1 - block.health_score / 100));
}

function stateFromRisk(block: BlockState, risk: number): string {
  if (block.is_runtime_bad || block.is_factory_bad || risk > 0.95) return 'RETIRE';
  if (risk > 0.8) return 'AGGRESSIVE';
  if (risk > 0.6) return 'ACTIVE';
  if (risk > 0.3) return 'ELEVATED';
  return 'NORMAL';
}

function getBlockColor(block: BlockState, risk: number): string {
  if (block.is_pre_bad) return '#8B5CF6';
  if (risk > 0.95 || block.is_runtime_bad || block.is_factory_bad) return '#EF4444';
  if (risk > 0.8) return '#F97316';
  if (risk > 0.6) return '#EAB308';
  if (risk > 0.3) return '#3B82F6';
  return '#10B981';
}

interface Props {
  blocks: BlockState[];
  mlPredictions: MLPrediction[];
  onBlockClick?: (pba: number) => void;
}

export default function NANDBlockGrid({ blocks, mlPredictions, onBlockClick }: Props) {
  const [hoveredPba, setHoveredPba] = useState<number | null>(null);
  const [selectedPba, setSelectedPba] = useState<number | null>(null);

  const predMap = new Map<number, MLPrediction>();
  mlPredictions.forEach((p) => predMap.set(p.pba, p));

  const hoveredBlock = hoveredPba !== null ? blocks.find((b) => b.pba === hoveredPba) : null;
  const hoveredPred = hoveredPba !== null ? predMap.get(hoveredPba) : undefined;

  const counters = blocks.reduce(
    (acc, b) => {
      const risk = riskFromBlock(b, predMap.get(b.pba));
      const state = stateFromRisk(b, risk);
      acc[state] += 1;
      if (b.is_pre_bad) acc.PRB += 1;
      return acc;
    },
    { NORMAL: 0, ELEVATED: 0, ACTIVE: 0, AGGRESSIVE: 0, RETIRE: 0, PRB: 0 } as Record<string, number>
  );

  return (
    <div className="bg-gray-900 rounded-lg p-4">
      <h3 className="text-sm font-semibold text-gray-300 mb-3">NAND Block Risk Grid (16x16)</h3>
      <div className="mb-3 text-[11px] text-gray-400 font-mono">
        Normal: {counters.NORMAL} | Elevated: {counters.ELEVATED} | Active: {counters.ACTIVE} | Staged(PRB): {counters.PRB} | Retired: {counters.RETIRE}
      </div>
      <div
        className="grid gap-[3px] mx-auto"
        style={{
          gridTemplateColumns: 'repeat(16, 28px)',
          maxWidth: `${16 * 31}px`,
        }}
      >
        {blocks.slice(0, 256).map((block) => {
          const pred = predMap.get(block.pba);
          const risk = riskFromBlock(block, pred);
          const ampeState = stateFromRisk(block, risk);
          const color = getBlockColor(block, risk);
          const isSelected = selectedPba === block.pba;

          return (
            <div
              key={block.pba}
              className="rounded-[2px] cursor-pointer transition-all duration-150"
              style={{
                backgroundColor: color,
                width: '28px',
                height: '28px',
                border: '1px solid rgba(0,0,0,0.1)',
                boxShadow: isSelected ? '0 0 0 2px rgba(255,255,255,0.65)' : 'none',
                transform: hoveredPba === block.pba ? 'scale(1.4)' : 'scale(1)',
                zIndex: hoveredPba === block.pba ? 10 : 1,
              }}
              onMouseEnter={() => setHoveredPba(block.pba)}
              onMouseLeave={() => setHoveredPba(null)}
              onClick={() => {
                setSelectedPba(block.pba);
                onBlockClick?.(block.pba);
              }}
              title={`Block #${block.pba} R=${risk.toFixed(2)} State=${ampeState}`}
            />
          );
        })}
      </div>

      {hoveredBlock && (
        <div className="mt-3 p-3 bg-gray-800 rounded text-xs font-mono space-y-1">
          <div className="text-blue-300 font-bold">
            Block #{hoveredBlock.pba} R={riskFromBlock(hoveredBlock, hoveredPred).toFixed(2)} State={stateFromRisk(hoveredBlock, riskFromBlock(hoveredBlock, hoveredPred))}
          </div>
          <div>Pattern: {(hoveredPred?.shap_top3?.[0]?.signal ?? 'N/A')}</div>
          <div>CTF: {Math.max(0, hoveredBlock.pe_max - hoveredBlock.pe_count)} cycles</div>
          <div>Top risk signal: {hoveredPred?.shap_top3?.[0]?.signal ?? 'unavailable'}</div>
          {hoveredPred && (
            <div className="text-purple-400">
              ML: fail_prob={hoveredPred.failure_probability.toFixed(3)} | vref={hoveredPred.optimal_vref_shift.toFixed(1)}mV
            </div>
          )}
        </div>
      )}

      <div className="mt-3 flex flex-wrap gap-3 text-[10px] text-gray-400">
        {[
          { color: '#10B981', label: 'Normal' },
          { color: '#3B82F6', label: 'Elevated' },
          { color: '#EAB308', label: 'Active' },
          { color: '#F97316', label: 'Aggressive' },
          { color: '#EF4444', label: 'Retired' },
          { color: '#8B5CF6', label: 'PRB Staged' },
        ].map(({ color, label }) => (
          <div key={label} className="flex items-center gap-1">
            <div className="w-3 h-3 rounded-[2px]" style={{ backgroundColor: color }} />
            {label}
          </div>
        ))}
      </div>
    </div>
  );
}
