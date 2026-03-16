import React, { useMemo, useState } from 'react';

interface Props {
  allRisks: Record<number, number>;
  gridSize?: number;
  onBlockClick?: (blockId: number) => void;
}

/**
 * Continuous green→yellow→red color scale using HSL.
 * rawR: actual 0..1 risk value
 * displayR: after optional normalisation
 */
function riskColor(rawR: number, displayR: number): string {
  if (rawR < 0) return '#7f1d1d';   // dark crimson — bad/retired block
  // hue: 120 (green) → 60 (yellow) → 0 (red)
  const hue = Math.round(120 * (1 - Math.min(1, Math.max(0, displayR))));
  // boost saturation slightly as risk rises
  const sat = 65 + Math.round(displayR * 20);
  const lig = 32 + Math.round((1 - displayR) * 10);
  return `hsl(${hue}, ${sat}%, ${lig}%)`;
}

export default function RiskHeatmap({ allRisks, gridSize = 16, onBlockClick }: Props) {
  const totalCells = gridSize * gridSize;
  const [normalize, setNormalize] = useState(true);

  // Compute current max R across all analysed blocks (sentinel -1 excluded)
  const maxR = useMemo(() => {
    const vals = Object.values(allRisks).filter(v => v >= 0);
    return vals.length > 0 ? Math.max(...vals) : 1;
  }, [allRisks]);

  const effectiveMax = normalize && maxR > 0.001 ? maxR : 1;

  const cells = useMemo(() => {
    const arr: { id: number; R: number; displayR: number; color: string }[] = [];
    for (let i = 0; i < totalCells; i++) {
      const R = allRisks[i] ?? -2;    // -2 = not yet analysed
      if (R === -2) {
        arr.push({ id: i, R, displayR: 0, color: '#1e293b' }); // unanalysed
      } else if (R < 0) {
        arr.push({ id: i, R, displayR: 1, color: riskColor(R, 1) }); // bad block
      } else {
        const displayR = R / effectiveMax;
        arr.push({ id: i, R, displayR, color: riskColor(R, displayR) });
      }
    }
    return arr;
  }, [allRisks, totalCells, effectiveMax]);

  // Gradient stops for legend
  const gradientStops = useMemo(() => {
    const stops = [0, 0.25, 0.5, 0.75, 1].map(t => riskColor(t, t)).join(', ');
    return `linear-gradient(to right, ${stops})`;
  }, []);

  return (
    <div className="bg-gray-900 rounded-lg p-3">
      <div className="flex items-center justify-between mb-2">
        <h3 className="text-xs font-semibold text-gray-400">PRISM Risk Heatmap</h3>
        <label className="flex items-center gap-1 text-[9px] text-gray-500 cursor-pointer select-none">
          <input
            type="checkbox"
            checked={normalize}
            onChange={e => setNormalize(e.target.checked)}
            className="w-3 h-3 accent-blue-500"
          />
          Normalize (max&nbsp;=&nbsp;{maxR.toFixed(3)})
        </label>
      </div>
      <div
        className="grid gap-[2px]"
        style={{ gridTemplateColumns: `repeat(${gridSize}, 1fr)` }}
      >
        {cells.map((cell) => (
          <div
            key={cell.id}
            title={
              cell.R === -2
                ? `Block ${cell.id}: not yet analysed`
                : cell.R < 0
                ? `Block ${cell.id}: BAD`
                : `Block ${cell.id}: R=${cell.R.toFixed(4)} (display ${(cell.displayR * 100).toFixed(1)}%)`
            }
            onClick={() => cell.R !== -2 && onBlockClick?.(cell.id)}
            className="aspect-square rounded-sm cursor-pointer hover:brightness-125 transition-[filter]"
            style={{ backgroundColor: cell.color }}
          />
        ))}
      </div>
      {/* Continuous gradient legend */}
      <div className="mt-2 space-y-1">
        <div className="h-2 rounded" style={{ background: gradientStops }} />
        <div className="flex justify-between text-[8px] text-gray-600">
          <span>0 {normalize ? '(best)' : ''}</span>
          <span className="text-gray-500">Risk R</span>
          <span>{normalize ? maxR.toFixed(3) : '1.0'} {normalize ? '(worst)' : ''}</span>
        </div>
        <div className="flex items-center gap-3 text-[9px] text-gray-500">
          <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-sm bg-[#7f1d1d]"/> Bad block</span>
          <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-sm bg-[#1e293b]"/> Unanalysed</span>
        </div>
      </div>
    </div>
  );
}
