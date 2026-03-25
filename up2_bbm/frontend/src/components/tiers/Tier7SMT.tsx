import React, { useState, useEffect } from 'react';

interface MerkleNode {
  id: string;
  hash: string;
  corrupted: boolean;
  level: number;
  x: number;
}

function fakeHash(seed: string): string {
  let h = 0;
  for (let i = 0; i < seed.length; i++) {
    h = ((h << 5) - h + seed.charCodeAt(i)) | 0;
  }
  return Math.abs(h).toString(16).padStart(8, '0').toUpperCase();
}

function buildTree(corrupt: Set<string>): MerkleNode[] {
  const leaves = ['B3', 'B7', 'B11', 'B29'].map((id, i) => ({
    id,
    hash: fakeHash(corrupt.has(id) ? id + 'CORRUPT' : id + 'OK'),
    corrupted: corrupt.has(id),
    level: 0,
    x: i,
  }));

  const l1: MerkleNode[] = [
    {
      id: 'N01', level: 1, x: 0.5,
      hash: fakeHash(leaves[0].hash + leaves[1].hash),
      corrupted: leaves[0].corrupted || leaves[1].corrupted,
    },
    {
      id: 'N02', level: 1, x: 2.5,
      hash: fakeHash(leaves[2].hash + leaves[3].hash),
      corrupted: leaves[2].corrupted || leaves[3].corrupted,
    },
  ];

  const root: MerkleNode = {
    id: 'ROOT', level: 2, x: 1.5,
    hash: fakeHash(l1[0].hash + l1[1].hash),
    corrupted: l1[0].corrupted || l1[1].corrupted,
  };

  return [...leaves, ...l1, root];
}

export default function Tier7SMT() {
  const [corrupted, setCorrupted] = useState<Set<string>>(new Set());
  const [verifying, setVerifying] = useState(false);
  const [verifyResult, setVerifyResult] = useState<'pass' | 'fail' | null>(null);
  const [selectedNode, setSelectedNode] = useState<string | null>(null);
  const tree = buildTree(corrupted);

  const toggleCorrupt = (id: string) => {
    setCorrupted((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
    setVerifyResult(null);
  };

  const verify = () => {
    setVerifying(true);
    setVerifyResult(null);
    setTimeout(() => {
      const rootNode = tree.find((n) => n.id === 'ROOT')!;
      setVerifyResult(rootNode.corrupted ? 'fail' : 'pass');
      setVerifying(false);
    }, 1000);
  };

  const reset = () => {
    setCorrupted(new Set());
    setVerifyResult(null);
    setSelectedNode(null);
  };

  const LEVEL_Y = [0, 60, 120];
  const NODE_W = 80;
  const SVG_W = 380;
  const SVG_H = 180;
  const xs = [40, 120, 200, 280, 80, 240, 160];

  const nodeForId = (id: string) => tree.find((n) => n.id === id);

  const edges = [
    ['N01', 'B3'], ['N01', 'B7'],
    ['N02', 'B11'], ['N02', 'B29'],
    ['ROOT', 'N01'], ['ROOT', 'N02'],
  ];

  const nodeX = (n: MerkleNode) => {
    if (n.level === 0) return 40 + n.x * 80;
    if (n.level === 1) return 80 + n.x * 40;
    return 160;
  };

  const nodeY = (n: MerkleNode) => SVG_H - 30 - n.level * 65;

  return (
    <div className="space-y-4">
      {/* Description */}
      <div className="bg-gray-900 rounded-lg p-4 border border-purple-900/40">
        <div className="flex items-center gap-2 mb-2">
          <span className="text-purple-400 font-bold text-sm">Tier 7</span>
          <span className="text-gray-200 font-semibold">SMT — Secure Metadata Tree</span>
          <span className="ml-auto text-[10px] bg-purple-900/50 text-purple-300 px-2 py-0.5 rounded">HMAC-SHA256</span>
        </div>
        <p className="text-xs text-gray-400 leading-relaxed">
          A <strong className="text-purple-300">Merkle tree</strong> providing cryptographic integrity for all bad block metadata.
          Every entry is signed with <em>HMAC-SHA256</em>. Leaf hashes roll up to a single Root Hash.
          If any entry is corrupted — even 1 bit — the Root Hash fails verification,
          instantly exposing tampering or silent data corruption.
        </p>
        <div className="mt-2 flex gap-3 text-[10px] text-gray-500">
          <span className="text-purple-400">• HMAC-SHA256 signed</span>
          <span>• Detects 1-bit corruption</span>
          <span>• Protects HERALD OOB data</span>
        </div>
      </div>

      {/* Tree simulation */}
      <div className="bg-gray-900 rounded-lg p-4 border border-gray-800">
        <div className="flex items-center gap-2 mb-3">
          <div className="text-xs font-semibold text-gray-300">Merkle Tree Integrity</div>
          <div className="ml-auto flex gap-1.5">
            <button onClick={verify} disabled={verifying} className="px-2 py-1 text-[10px] bg-purple-700 hover:bg-purple-600 disabled:opacity-50 text-white rounded">
              {verifying ? 'Verifying…' : 'Verify Root'}
            </button>
            <button onClick={reset} className="px-2 py-1 text-[10px] bg-gray-700 hover:bg-gray-600 text-white rounded">Reset</button>
          </div>
        </div>

        {/* SVG Merkle tree */}
        <div className="bg-gray-950 rounded-lg p-2 mb-3">
          <svg width="100%" viewBox={`0 0 ${SVG_W} ${SVG_H}`} className="overflow-visible">
            {/* Draw edges */}
            {edges.map(([from, to]) => {
              const fn = tree.find((n) => n.id === from);
              const tn = tree.find((n) => n.id === to);
              if (!fn || !tn) return null;
              const corrupted2 = fn.corrupted || tn.corrupted;
              return (
                <line
                  key={`${from}-${to}`}
                  x1={nodeX(fn)} y1={nodeY(fn)}
                  x2={nodeX(tn)} y2={nodeY(tn)}
                  stroke={corrupted2 ? '#dc2626' : '#374151'}
                  strokeWidth={corrupted2 ? 2 : 1}
                  strokeDasharray={corrupted2 ? '4 2' : 'none'}
                />
              );
            })}

            {/* Draw nodes */}
            {tree.map((node) => {
              const x = nodeX(node);
              const y = nodeY(node);
              const isLeaf = node.level === 0;
              const isRoot = node.id === 'ROOT';
              const isSelected = selectedNode === node.id;
              const fill = node.corrupted
                ? '#7f1d1d'
                : isRoot
                ? '#1e1b4b'
                : isLeaf
                ? '#14532d'
                : '#1e3a5f';
              const stroke = node.corrupted
                ? '#ef4444'
                : isSelected
                ? '#a855f7'
                : isRoot
                ? '#818cf8'
                : '#374151';

              return (
                <g
                  key={node.id}
                  transform={`translate(${x}, ${y})`}
                  onClick={() => setSelectedNode(node.id === selectedNode ? null : node.id)}
                  style={{ cursor: 'pointer' }}
                >
                  <rect
                    x={-28} y={-14}
                    width={56} height={28}
                    rx={4}
                    fill={fill}
                    stroke={stroke}
                    strokeWidth={isSelected ? 2 : 1}
                  />
                  <text fill={node.corrupted ? '#fca5a5' : '#e5e7eb'} fontSize={8} textAnchor="middle" dy={-2}>
                    {node.id}
                  </text>
                  <text fill={node.corrupted ? '#f87171' : '#6b7280'} fontSize={7} textAnchor="middle" dy={8}>
                    {node.hash.slice(0, 8)}
                  </text>
                  {isLeaf && (
                    <text fill="#9ca3af" fontSize={6} textAnchor="middle" dy={-20}>
                      click inject
                    </text>
                  )}
                </g>
              );
            })}
          </svg>
        </div>

        {/* Inject corruption buttons */}
        <div className="flex gap-1.5 flex-wrap mb-3">
          {tree.filter((n) => n.level === 0).map((leaf) => (
            <button
              key={leaf.id}
              onClick={() => toggleCorrupt(leaf.id)}
              className={`px-2 py-1 text-[10px] rounded font-mono transition-colors ${
                corrupted.has(leaf.id)
                  ? 'bg-red-700 text-white'
                  : 'bg-gray-700 hover:bg-gray-600 text-gray-300'
              }`}
            >
              {corrupted.has(leaf.id) ? '🔴' : '💉'} {leaf.id}
            </button>
          ))}
          <span className="text-[10px] text-gray-500 self-center ml-1">Inject 1-bit corruption</span>
        </div>

        {/* Selected node details */}
        {selectedNode && (() => {
          const n = nodeForId(selectedNode);
          if (!n) return null;
          return (
            <div className="bg-gray-800 rounded p-2 text-xs font-mono space-y-0.5 mb-2">
              <div className="text-purple-300">Node: {n.id}</div>
              <div className="text-gray-400">Hash: {n.hash}</div>
              <div className={n.corrupted ? 'text-red-400' : 'text-green-400'}>
                Status: {n.corrupted ? 'CORRUPTED' : 'VALID'}
              </div>
            </div>
          );
        })()}

        {/* Verify result */}
        {verifyResult && (
          <div className={`rounded p-2 text-xs text-center font-bold transition-all ${
            verifyResult === 'pass'
              ? 'bg-green-900/40 border border-green-800 text-green-300'
              : 'bg-red-900/60 border border-red-700 text-red-300 animate-pulse'
          }`}>
            {verifyResult === 'pass'
              ? '✅ Root Hash VERIFIED — All metadata authentic'
              : '❌ Root Hash MISMATCH — Corruption detected! Tree turned red.'}
          </div>
        )}
      </div>

      {/* Module interaction */}
      <div className="bg-gray-900/50 rounded-lg p-3 border border-gray-800 text-xs text-gray-500">
        <span className="text-gray-300 font-semibold">Module Interaction: </span>
        Ensures that diagnostic data sent via <span className="text-green-400">HERALD OOB</span> is authentic.
        The Root Hash is included in every HERALD packet — the receiver can verify it hasn't been
        altered by hardware defects or external tampering.
      </div>
    </div>
  );
}
