import React from 'react';
import { Play, Pause, SkipForward, RotateCcw } from 'lucide-react';

interface Props {
  running: boolean;
  speed: number;
  totalBlocks: number;
  connectionState: string;
  onStart: () => void;
  onStop: () => void;
  onStep: () => void;
  onReset: (blocks?: number) => void;
  onSpeedChange: (speed: number) => void;
}

export default function ControlPanel({
  running, speed, totalBlocks, connectionState,
  onStart, onStop, onStep, onReset, onSpeedChange,
}: Props) {
  return (
    <div className="bg-gray-900 rounded-lg p-4 flex flex-wrap items-center gap-3">
      {/* Connection indicator */}
      <div className="flex items-center gap-1.5 mr-2">
        <div
          className={`w-2 h-2 rounded-full ${
            connectionState === 'connected'
              ? 'bg-green-500'
              : connectionState === 'connecting'
              ? 'bg-yellow-500 animate-pulse'
              : 'bg-red-500'
          }`}
        />
        <span className="text-[10px] text-gray-500 uppercase">{connectionState}</span>
      </div>

      {/* Playback controls */}
      <button
        onClick={running ? onStop : onStart}
        className={`px-3 py-1.5 rounded text-xs font-medium flex items-center gap-1 ${
          running
            ? 'bg-red-600 hover:bg-red-700'
            : 'bg-blue-600 hover:bg-blue-700'
        } transition-colors`}
      >
        {running ? <Pause size={14} /> : <Play size={14} />}
        {running ? 'Stop' : 'Start'}
      </button>

      <button
        onClick={onStep}
        disabled={running}
        className="px-3 py-1.5 rounded text-xs font-medium bg-gray-700 hover:bg-gray-600 disabled:opacity-40 flex items-center gap-1 transition-colors"
      >
        <SkipForward size={14} />
        Step
      </button>

      <button
        onClick={() => onReset()}
        className="px-3 py-1.5 rounded text-xs font-medium bg-gray-700 hover:bg-gray-600 flex items-center gap-1 transition-colors"
      >
        <RotateCcw size={14} />
        Reset
      </button>

      {/* Speed slider */}
      <div className="flex items-center gap-2 ml-2">
        <label className="text-[10px] text-gray-500">Speed</label>
        <input
          type="range"
          min={1}
          max={20}
          value={speed}
          onChange={(e) => onSpeedChange(Number(e.target.value))}
          className="w-20 h-1 appearance-none bg-gray-700 rounded cursor-pointer accent-blue-500"
        />
        <span className="text-xs text-gray-400 font-mono w-6">{speed}×</span>
      </div>

      {/* Block count selector */}
      <div className="flex items-center gap-1.5 ml-2">
        <label className="text-[10px] text-gray-500">Blocks</label>
        {[64, 256, 512].map((n) => (
          <button
            key={n}
            onClick={() => onReset(n)}
            className={`px-2 py-1 rounded text-[10px] font-mono ${
              totalBlocks === n
                ? 'bg-blue-600 text-white'
                : 'bg-gray-800 text-gray-400 hover:bg-gray-700'
            } transition-colors`}
          >
            {n}
          </button>
        ))}
      </div>
    </div>
  );
}
