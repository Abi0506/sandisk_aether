import { useState, useEffect, useCallback, useRef } from 'react';
import { useWebSocket } from './useWebSocket';
import type { SimulationSnapshot } from '../types/simulation';
import { generateMockSnapshot } from '../demo/mockData';
import { getApiBase, getWsBase } from '../utils/backendBase';

const DEMO_MODE = typeof __DEMO_MODE__ !== 'undefined' && __DEMO_MODE__;
const API_BASE = DEMO_MODE ? '' : getApiBase();
const WS_BASE = DEMO_MODE ? '' : getWsBase();

export function useSimulation() {
  const wsUrl = `${WS_BASE}/ws/simulation`;
  const { lastMessage, sendMessage, connectionState } = useWebSocket(
    DEMO_MODE ? '' : wsUrl
  );

  const [snapshot, setSnapshot] = useState<SimulationSnapshot | null>(null);
  const [history, setHistory] = useState<SimulationSnapshot[]>([]);
  const [running, setRunning] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [totalBlocks, setTotalBlocks] = useState(256);
  const intervalRef = useRef<number | null>(null);
  const demoStepRef = useRef<number>(0);

  useEffect(() => {
    if (!DEMO_MODE) return;
    const initial = generateMockSnapshot(0);
    setSnapshot(initial);
    setHistory([initial]);
  }, []);

  useEffect(() => {
    if (DEMO_MODE) return;
    if (lastMessage && lastMessage.step !== undefined) {
      setSnapshot(lastMessage as SimulationSnapshot);
      setHistory((prev) => {
        const next = [...prev, lastMessage as SimulationSnapshot];
        return next.length > 500 ? next.slice(-500) : next;
      });
    }
  }, [lastMessage]);

  // Auto-step loop when running
  useEffect(() => {
    if (running) {
      intervalRef.current = window.setInterval(() => {
        if (DEMO_MODE) {
          demoStepRef.current += 1;
          const next = generateMockSnapshot(demoStepRef.current);
          setSnapshot(next);
          setHistory((prev) => {
            const merged = [...prev, next];
            return merged.length > 500 ? merged.slice(-500) : merged;
          });
        } else {
          sendMessage({ action: 'step' });
        }
      }, 1000 / speed);
    } else {
      if (intervalRef.current) clearInterval(intervalRef.current);
    }
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [running, speed, sendMessage]);

  const start = useCallback(() => {
    setRunning(true);
  }, []);

  const stop = useCallback(() => {
    setRunning(false);
    if (!DEMO_MODE) {
      sendMessage({ action: 'stop' });
    }
  }, [sendMessage]);

  const step = useCallback(() => {
    if (DEMO_MODE) {
      demoStepRef.current += 1;
      const next = generateMockSnapshot(demoStepRef.current);
      setSnapshot(next);
      setHistory((prev) => {
        const merged = [...prev, next];
        return merged.length > 500 ? merged.slice(-500) : merged;
      });
      return;
    }
    sendMessage({ action: 'step' });
  }, [sendMessage]);

  const reset = useCallback(
    (blocks?: number) => {
      const b = blocks ?? totalBlocks;
      setTotalBlocks(b);
      setRunning(false);
      setHistory([]);
      setSnapshot(null);
      if (DEMO_MODE) {
        demoStepRef.current = 0;
        const snap = generateMockSnapshot(0);
        setSnapshot(snap);
        setHistory([snap]);
      } else {
        sendMessage({ action: 'reset', blocks: b });
      }
    },
    [sendMessage, totalBlocks]
  );

  const changeSpeed = useCallback((s: number) => {
    setSpeed(Math.max(1, Math.min(20, s)));
  }, []);

  return {
    snapshot,
    history,
    running,
    speed,
    totalBlocks,
    connectionState: DEMO_MODE ? 'open' : connectionState,
    demoMode: DEMO_MODE,
    apiBase: API_BASE,
    start,
    stop,
    step,
    reset,
    changeSpeed,
  };
}
