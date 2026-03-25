import React, { useEffect, useRef, useState } from 'react';

interface Particle {
  id: number;
  x: number;
  y: number;
  targetX: number;
  targetY: number;
  color: string;
  speed: number;
  done: boolean;
}

const NODES = [
  { id: 'input',  label: 'Input',     x: 10,  y: 50,  color: '#64748b', tier: 0 },
  { id: 't1',     label: 'T1:XOR',    x: 22,  y: 20,  color: '#2dd4bf', tier: 1 },
  { id: 't2',     label: 'T2:RHB',    x: 35,  y: 50,  color: '#fbbf24', tier: 2 },
  { id: 't3',     label: 'T3:Cuckoo', x: 22,  y: 80,  color: '#22d3ee', tier: 3 },
  { id: 't4',     label: 'T4:ZSL',    x: 50,  y: 50,  color: '#60a5fa', tier: 4 },
  { id: 't5',     label: 'T5:WLHM',  x: 65,  y: 20,  color: '#4ade80', tier: 5 },
  { id: 't6',     label: 'T6:PRB',   x: 65,  y: 80,  color: '#fb923c', tier: 6 },
  { id: 'ai',     label: 'AI Engine', x: 80,  y: 50,  color: '#a78bfa', tier: 0 },
  { id: 'herald', label: 'HERALD',    x: 92,  y: 70,  color: '#34d399', tier: 0 },
  { id: 't7',     label: 'T7:SMT',   x: 92,  y: 30,  color: '#c084fc', tier: 7 },
];

const EDGES = [
  ['input', 't1'], ['input', 't2'],
  ['t1', 't2'],
  ['t2', 't3'], ['t2', 't4'],
  ['t3', 'herald'],
  ['t4', 't5'], ['t4', 't6'],
  ['t5', 'ai'], ['t6', 'ai'],
  ['ai', 't2'], ['ai', 't6'],
  ['t7', 'herald'],
  ['t4', 't7'],
];

let nextPid = 0;

const BASE_PARTICLE_SPEED = 0.04;
const PARTICLE_SPEED_VARIANCE = 0.04;

export default function SystemFlowDiagram({ running = true }: { running?: boolean }) {
  const [particles, setParticles] = useState<Particle[]>([]);
  const [activeNode, setActiveNode] = useState<string | null>(null);
  const frameRef = useRef<number | null>(null);
  const lastEmit = useRef(0);

  const nodeMap = Object.fromEntries(NODES.map((n) => [n.id, n]));

  useEffect(() => {
    if (!running) return;

    const animate = (ts: number) => {
      if (ts - lastEmit.current > 500) {
        lastEmit.current = ts;
        const edge = EDGES[Math.floor(Math.random() * EDGES.length)];
        const from = nodeMap[edge[0]];
        const to = nodeMap[edge[1]];
        if (from && to) {
          const p: Particle = {
            id: nextPid++,
            x: from.x,
            y: from.y,
            targetX: to.x,
            targetY: to.y,
            color: from.color,
            speed: BASE_PARTICLE_SPEED + Math.random() * PARTICLE_SPEED_VARIANCE,
            done: false,
          };
          setParticles((prev) => [...prev.slice(-30), p]);
        }
      }

      setParticles((prev) =>
        prev
          .map((p) => {
            if (p.done) return p;
            const dx = p.targetX - p.x;
            const dy = p.targetY - p.y;
            const dist = Math.sqrt(dx * dx + dy * dy);
            if (dist < 0.5) return { ...p, done: true };
            const nx = p.x + (dx / dist) * p.speed * dist;
            const ny = p.y + (dy / dist) * p.speed * dist;
            return { ...p, x: nx, y: ny };
          })
          .filter((p) => !p.done || Math.random() > 0.05)
      );

      frameRef.current = requestAnimationFrame(animate);
    };

    frameRef.current = requestAnimationFrame(animate);
    return () => { if (frameRef.current) cancelAnimationFrame(frameRef.current); };
  }, [running]);

  return (
    <div className="bg-gray-900 rounded-xl border border-gray-800 p-3">
      <div className="text-xs font-semibold text-gray-400 mb-2">System Flow — Live Data Pipeline</div>
      <div className="relative w-full" style={{ paddingBottom: '56%' }}>
        <svg
          className="absolute inset-0 w-full h-full"
          viewBox="0 0 100 100"
          preserveAspectRatio="xMidYMid meet"
        >
          {/* Background grid */}
          <defs>
            <pattern id="grid" width="10" height="10" patternUnits="userSpaceOnUse">
              <path d="M 10 0 L 0 0 0 10" fill="none" stroke="#1f2937" strokeWidth="0.3" />
            </pattern>
          </defs>
          <rect width="100" height="100" fill="url(#grid)" />

          {/* Edges */}
          {EDGES.map(([from, to]) => {
            const f = nodeMap[from];
            const t = nodeMap[to];
            if (!f || !t) return null;
            return (
              <line
                key={`${from}-${to}`}
                x1={f.x} y1={f.y} x2={t.x} y2={t.y}
                stroke="#1e293b"
                strokeWidth={0.8}
              />
            );
          })}

          {/* Particles */}
          {particles.map((p) => (
            <circle
              key={p.id}
              cx={p.x}
              cy={p.y}
              r={0.8}
              fill={p.color}
              opacity={0.85}
            />
          ))}

          {/* Nodes */}
          {NODES.map((node) => {
            const isActive = activeNode === node.id;
            return (
              <g
                key={node.id}
                transform={`translate(${node.x}, ${node.y})`}
                onClick={() => setActiveNode(node.id === activeNode ? null : node.id)}
                style={{ cursor: 'pointer' }}
              >
                <circle
                  r={isActive ? 5.5 : 4.5}
                  fill="#111827"
                  stroke={node.color}
                  strokeWidth={isActive ? 1.2 : 0.8}
                  opacity={0.95}
                />
                <text
                  fill={node.color}
                  fontSize={2.8}
                  textAnchor="middle"
                  dy={0.9}
                  fontWeight="bold"
                >
                  {node.label}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      {/* Active node description */}
      {activeNode && (() => {
        const n = nodeMap[activeNode];
        return n ? (
          <div className="mt-2 text-[10px] font-mono bg-gray-950 rounded px-2 py-1" style={{ color: n.color }}>
            {n.label}
          </div>
        ) : null;
      })()}

      <div className="mt-1 text-[9px] text-gray-600">Animated particles show data flow between tiers in real-time</div>
    </div>
  );
}
