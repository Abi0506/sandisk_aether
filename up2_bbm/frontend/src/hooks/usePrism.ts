import { useEffect, useState, useRef, useCallback } from 'react';
import { getApiBase } from '../utils/backendBase';
import { getWsBase } from '../utils/backendBase';

export interface PrismBlock {
  block_id: number;
  R: number;
  R_lo: number;
  R_hi: number;
  phase: string;
  state: string;
  top_signal: string;
  f_fused: number;
  failure_pattern?: {
    pattern: string;
    description?: string;
    recommended_action?: string;
    severity?: string;
  };
  maintenance_windows?: Array<{
    label: string;
    date: string;
    days_from_now: number;
    risk_at_date: number;
    recommendation: string;
  }>;
  shap_top3?: Array<{
    signal: string;
    contribution: number;
    direction: 'increasing_risk' | 'decreasing_risk';
  }>;
  explanation?: string;
  cycles_to_failure?: number;
}

export interface PrismSnapshot {
  type: string;
  step: number;
  blocks: PrismBlock[];
  all_risks?: Record<string, number>;   // block_id (string) → R
  bad_block_ids?: number[];             // factory/runtime bad blocks
  health: {
    status: string;
    blocks_total: number;
    blocks_analyzed: number;
    R_mean: number;
    R_max: number;
    ampe_states: Record<string, number>;
    migration_queue: Record<string, number>;
    step: number;
  };
  ampe_actions: any[];
}

export function usePrism() {
  const [snapshot, setSnapshot] = useState<PrismSnapshot | null>(null);
  const [allRisks, setAllRisks] = useState<Record<number, number>>({});
  const [connected, setConnected] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectRef = useRef<number | null>(null);
  const retryCount = useRef(0);

  const connect = useCallback(() => {
    const url = `${getWsBase()}/prism/ws/live-stream`;

    const ws = new WebSocket(url);
    wsRef.current = ws;

    ws.onopen = () => {
      setConnected(true);
      retryCount.current = 0;
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data) as PrismSnapshot;
        setSnapshot(data);
        setAllRisks((prev) => {
          const next = { ...prev };
          // Apply full risk map first (most efficient)
          if (data.all_risks) {
            for (const [k, v] of Object.entries(data.all_risks)) {
              next[parseInt(k)] = v;
            }
          } else {
            for (const b of data.blocks) {
              next[b.block_id] = b.R;
            }
          }
          // Mark bad blocks with sentinel -1
          for (const id of data.bad_block_ids ?? []) {
            next[id] = -1;
          }
          return next;
        });
      } catch { /* ignore parse errors */ }
    };

    ws.onclose = () => {
      setConnected(false);
      const delay = Math.min(1000 * 2 ** retryCount.current, 5000);
      retryCount.current++;
      reconnectRef.current = window.setTimeout(connect, delay);
    };

    ws.onerror = () => ws.close();
  }, []);

  const pollSnapshot = useCallback(async () => {
    const base = getApiBase();
    try {
      const [healthRes, risksRes, actionsRes] = await Promise.all([
        fetch(`${base}/prism/health`),
        fetch(`${base}/prism/blocks/all-risks`),
        fetch(`${base}/prism/ampe/actions?limit=5`),
      ]);

      if (!healthRes.ok || !risksRes.ok || !actionsRes.ok) {
        return;
      }

      const health = await healthRes.json();
      const risks = await risksRes.json();
      const actions = await actionsRes.json();

      const blocks = (risks || []).map((r: any) => ({
        block_id: r.block_id,
        R: r.R ?? 0,
        R_lo: r.R_lo ?? 0,
        R_hi: r.R_hi ?? 0,
        phase: r.phase ?? 'STABLE',
        state: r.state ?? 'NORMAL',
        top_signal: r.top_signal ?? 'S1_ECR',
        f_fused: r.f_fused ?? 0,
        failure_pattern: r.failure_pattern,
        maintenance_windows: r.maintenance_windows,
        feature_count: r.feature_count,
        trust: r.trust,
        shap_top3: r.shap_top3,
        explanation: r.explanation,
        cycles_to_failure: r.cycles_to_failure,
        ldpc_rate_code: r.ldpc_rate_code ?? 0,
        s10_lid: r.s10_lid ?? 0,
        s10_syn: r.s10_syn ?? 0,
        s10_sat: r.s10_sat ?? 0,
        ldpc_mode: r.ldpc_mode ?? 'nominal',
      }));

      const all_risks: Record<string, number> = {};
      for (const b of blocks) {
        all_risks[String(b.block_id)] = b.R;
      }

      setSnapshot({
        type: 'prism_snapshot',
        step: health?.step ?? 0,
        blocks,
        all_risks,
        bad_block_ids: [],
        health,
        ampe_actions: Array.isArray(actions) ? actions : [],
      } as PrismSnapshot);

      setAllRisks((prev) => {
        const next = { ...prev };
        for (const b of blocks) {
          next[b.block_id] = b.R;
        }
        return next;
      });
      setConnected(true);
    } catch {
      // Keep trying in interval; websocket may still recover later.
    }
  }, []);

  useEffect(() => {
    connect();
    return () => {
      if (reconnectRef.current) clearTimeout(reconnectRef.current);
      wsRef.current?.close();
    };
  }, [connect]);

  useEffect(() => {
    const id = window.setInterval(() => {
      if (!connected) {
        pollSnapshot();
      }
    }, 2000);
    pollSnapshot();
    return () => clearInterval(id);
  }, [connected, pollSnapshot]);

  return { snapshot, allRisks, connected };
}
