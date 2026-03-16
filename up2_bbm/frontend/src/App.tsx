import React, { useState } from 'react';
import { useSimulation } from './hooks/useSimulation';
import { usePrism } from './hooks/usePrism';
import ControlPanel from './components/ControlPanel';
import NANDBlockGrid from './components/NANDBlockGrid';
import MemoryComparisonBar from './components/MemoryComparisonBar';
import LatencyCDFChart from './components/LatencyCDFChart';
import TailLatencyTimeline from './components/TailLatencyTimeline';
import WearCounterChart from './components/WearCounterChart';
import MLPredictionPanel from './components/MLPredictionPanel';
import OOBTelemetryStream from './components/OOBTelemetryStream';
import RiskHeatmap from './components/prism/RiskHeatmap';
import DegradationChart from './components/prism/DegradationChart';
import SignalAttribution from './components/prism/SignalAttribution';
import AMPEActionFeed from './components/prism/AMPEActionFeed';
import LDPCHealthPanel from './components/prism/LDPCHealthPanel';
import QMPolicyPanel from './components/prism/QMPolicyPanel';
import HeraldV2Tab from './components/prism/HeraldV2Tab';
import CompetitiveAdvantagePanel from './components/CompetitiveAdvantagePanel';
import RiskTimeline from './components/RiskTimeline';
import SHAPExplainer from './components/SHAPExplainer';
import MaintenanceCalendar from './components/MaintenanceCalendar';
import AMPEStateVisualizer from './components/AMPEStateVisualizer';
import FleetOverview from './components/FleetOverview';
import ValidationPanel from './components/ValidationPanel';

type Tab = 'memory' | 'latency' | 'ml' | 'wear' | 'oob' | 'prism' | 'herald' | 'ldpc' | 'fleet';

const defaultUp2Stats = {
  total_bad_blocks: 0, csbf_memory_kb: 0, rhb_memory_kb: 0,
  total_memory_kb: 0, query_count: 0, false_positive_rate: 0,
  p50_latency_ns: 0, p99_latency_ns: 0, p999_latency_ns: 0,
  zsl_append_count: 0, zsl_vs_bbt_wear_ratio: 1, wlhm_recovered_mb: 0,
};

const defaultBaselineStats = {
  bad_count: 0, memory_kb: 0, p50_latency_ns: 50, p99_latency_ns: 55, erase_count: 0,
};

export default function App() {
  const {
    snapshot, history, running, speed, totalBlocks, connectionState,
    start, stop, step, reset, changeSpeed, apiBase,
  } = useSimulation();

  const { snapshot: prismSnapshot, allRisks, connected: prismConnected } = usePrism();

  const [activeTab, setActiveTab] = useState<Tab>('memory');
  const [selectedPrismBlock, setSelectedPrismBlock] = useState<number | null>(null);
  const [fleetStatus, setFleetStatus] = useState<any>(null);
  const [validationReport, setValidationReport] = useState<any>(null);
  const [mlFallbackPredictions, setMlFallbackPredictions] = useState<any[]>([]);

  const up2Stats = snapshot?.up2_stats ?? defaultUp2Stats;
  const baselineStats = snapshot?.baseline_stats ?? defaultBaselineStats;
  const blocks = snapshot?.blocks ?? [];
  const snapshotMlPredictions = Array.isArray(snapshot?.ml_predictions) ? snapshot.ml_predictions : [];
  const useMlFallback = activeTab === 'ml' && mlFallbackPredictions.length > 0;
  const mlPredictions = useMlFallback
    ? mlFallbackPredictions
    : snapshotMlPredictions;
  const predictiveCatches = useMlFallback
    ? mlPredictions.filter((p: any) => p?.will_fail).length
    : (snapshot?.predictive_catches ?? mlPredictions.filter((p: any) => p?.will_fail).length);

  const tabs: { key: Tab; label: string }[] = [
    { key: 'memory', label: 'Memory' },
    { key: 'latency', label: 'Latency' },
    { key: 'ml', label: 'ML' },
    { key: 'wear', label: 'Wear' },
    { key: 'oob', label: 'OOB' },
    { key: 'prism', label: 'PRISM' },
    { key: 'ldpc', label: 'LDPC' },
    { key: 'herald', label: 'HERALD' },
    { key: 'fleet', label: 'Fleet' },
  ];

  const allBlocks = prismSnapshot?.blocks ?? [];
  const heraldAlerts = prismSnapshot?.ampe_actions ?? [];
  const selectedBlockData = allBlocks.find((b) => b.block_id === selectedPrismBlock) ?? null;
  const selectedHistory = history.map((h) => {
    const b = h.ml_predictions.find((p) => p.pba === (selectedPrismBlock ?? -1));
    return {
      step: h.step,
      R: b?.failure_probability ?? 0,
      state: b?.will_fail ? 'ACTIVE' : 'NORMAL',
      failure_pattern: selectedBlockData?.failure_pattern,
      cycles_to_failure: selectedBlockData?.cycles_to_failure,
    };
  });

  React.useEffect(() => {
    const fetchAux = async () => {
      try {
        const [fleetRes, valRes] = await Promise.allSettled([
          fetch(`${apiBase}/api/fleet/status`),
          fetch(`${apiBase}/api/validation/physics-report`),
        ]);

        if (fleetRes.status === 'fulfilled' && fleetRes.value.ok) {
          setFleetStatus(await fleetRes.value.json());
        }
        if (valRes.status === 'fulfilled' && valRes.value.ok) {
          setValidationReport(await valRes.value.json());
        }

        // Top-risk predictions are only needed by the ML tab; avoid heavy stats calls during initial load.
        if (activeTab === 'ml') {
          const statsRes = await fetch(`${apiBase}/api/stats?include_predictions=true`);
          if (statsRes.ok) {
            const stats = await statsRes.json();
            const top = Array.isArray(stats?.top_risk_blocks) ? stats.top_risk_blocks : [];
            if (top.length > 0) {
              setMlFallbackPredictions(top);
            }
          }
        }
      } catch {
        // Ignore transient fetch errors when backend is unavailable.
      }
    };
    fetchAux();
    const id = window.setInterval(fetchAux, activeTab === 'ml' ? 3000 : 10000);
    return () => clearInterval(id);
  }, [apiBase, activeTab]);

  return (
    <div className="min-h-screen bg-gray-950 text-white p-4 flex flex-col gap-4">
      {/* Header */}
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-bold tracking-tight">
          <span className="text-blue-400">AETHER</span>{' '}
          <span className="text-gray-400 font-normal text-sm">Live Simulation Dashboard</span>
        </h1>
        <div className="text-[10px] text-gray-600 font-mono">
          Adaptive Engine for Telemetry, Health, and Error Resilience
        </div>
      </div>

      <CompetitiveAdvantagePanel />

      {/* Controls */}
      <ControlPanel
        running={running}
        speed={speed}
        totalBlocks={totalBlocks}
        connectionState={connectionState}
        onStart={start}
        onStop={stop}
        onStep={step}
        onReset={reset}
        onSpeedChange={changeSpeed}
      />

      {/* Main content: two columns */}
      <div className="flex-1 grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Left: Block Grid */}
        <NANDBlockGrid
          blocks={blocks}
          mlPredictions={mlPredictions}
          onBlockClick={(pba) => setSelectedPrismBlock(pba)}
        />

        {/* Right: Tabbed panels */}
        <div className="flex flex-col gap-2">
          {/* Tab buttons */}
          <div className="flex gap-1">
            {tabs.map((tab) => (
              <button
                key={tab.key}
                onClick={() => setActiveTab(tab.key)}
                className={`px-3 py-1.5 rounded-t text-xs font-medium transition-colors ${
                  activeTab === tab.key
                    ? 'bg-gray-900 text-white'
                    : 'bg-gray-800 text-gray-500 hover:text-gray-300'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {/* Tab content */}
          <div className="flex-1">
            {activeTab === 'memory' && (
              <MemoryComparisonBar up2Stats={up2Stats} baselineStats={baselineStats} />
            )}
            {activeTab === 'latency' && (
              <div className="space-y-4">
                <LatencyCDFChart up2Stats={up2Stats} baselineStats={baselineStats} />
                <TailLatencyTimeline history={history} />
              </div>
            )}
            {activeTab === 'ml' && (
              <div className="space-y-3">
                <MLPredictionPanel predictions={mlPredictions} predictiveCatches={predictiveCatches} />
                <ValidationPanel report={validationReport} />
              </div>
            )}
            {activeTab === 'wear' && (
              <WearCounterChart history={history} />
            )}
            {activeTab === 'oob' && (
              <OOBTelemetryStream snapshot={snapshot} history={history} />
            )}
            {activeTab === 'prism' && (
              <div className="space-y-3">
                <div className="flex items-center gap-2 text-[10px] text-gray-500">
                  <span className={`w-2 h-2 rounded-full ${prismConnected ? 'bg-green-500' : 'bg-red-500'}`} />
                  PRISM-FW {prismConnected ? 'connected' : 'disconnected'}
                  {prismSnapshot && (
                    <span className="ml-2">
                      Step {prismSnapshot.step} · R̄={prismSnapshot.health.R_mean.toFixed(3)} · Max={prismSnapshot.health.R_max.toFixed(3)}
                    </span>
                  )}
                </div>
                <RiskHeatmap allRisks={allRisks} onBlockClick={setSelectedPrismBlock} />
                <div className="grid grid-cols-1 xl:grid-cols-2 gap-3">
                  <DegradationChart selectedBlockId={selectedPrismBlock} />
                  <SignalAttribution selectedBlockId={selectedPrismBlock} />
                </div>
                <AMPEActionFeed actions={prismSnapshot?.ampe_actions ?? []} />
                <AMPEStateVisualizer
                  stateCounts={prismSnapshot?.health?.ampe_states ?? {}}
                  selectedBlockState={selectedBlockData?.state}
                  selectedBlockRisk={selectedBlockData?.R}
                  actions={prismSnapshot?.ampe_actions ?? []}
                />
                <div className="grid grid-cols-1 xl:grid-cols-3 gap-3">
                  <div className="xl:col-span-2">
                    <LDPCHealthPanel blocks={allBlocks} />
                  </div>
                  <QMPolicyPanel />
                </div>
                <div className="grid grid-cols-1 xl:grid-cols-2 gap-3">
                  <RiskTimeline history={selectedHistory} selectedBlock={selectedPrismBlock} />
                  <SHAPExplainer
                    blockId={selectedPrismBlock}
                    blockData={{
                      shap_top3: selectedBlockData?.shap_top3,
                      explanation: selectedBlockData?.explanation,
                      failure_pattern: selectedBlockData?.failure_pattern,
                    }}
                  />
                </div>
                <MaintenanceCalendar
                  maintenanceWindows={selectedBlockData?.maintenance_windows}
                  blockId={selectedPrismBlock}
                />
              </div>
            )}
            {activeTab === 'ldpc' && (
              <LDPCHealthPanel blocks={allBlocks} />
            )}
            {activeTab === 'herald' && (
              <HeraldV2Tab alerts={heraldAlerts} />
            )}
            {activeTab === 'fleet' && (
              <FleetOverview fleet={fleetStatus} />
            )}
          </div>
        </div>
      </div>

      {/* Bottom stats bar */}
      <div className="flex flex-wrap gap-4 bg-gray-900 rounded-lg p-3 text-[11px] font-mono">
        <div>
          <span className="text-gray-500">Step:</span>{' '}
          <span className="text-white">{snapshot?.step ?? 0}</span>
        </div>
        <div>
          <span className="text-gray-500">AETHER Bad:</span>{' '}
          <span className="text-blue-400">{up2Stats.total_bad_blocks}</span>
        </div>
        <div>
          <span className="text-gray-500">Baseline Bad:</span>{' '}
          <span className="text-red-400">{baselineStats.bad_count}</span>
        </div>
        <div>
          <span className="text-gray-500">AETHER Mem:</span>{' '}
          <span className="text-blue-400">{up2Stats.total_memory_kb.toFixed(3)} KB</span>
        </div>
        <div>
          <span className="text-gray-500">BBT Mem:</span>{' '}
          <span className="text-red-400">{baselineStats.memory_kb.toFixed(3)} KB</span>
        </div>
        <div>
          <span className="text-gray-500">FPR:</span>{' '}
          <span className="text-yellow-400">{(up2Stats.false_positive_rate * 100).toFixed(3)}%</span>
        </div>
        <div>
          <span className="text-gray-500">Predictive:</span>{' '}
          <span className="text-purple-400">{predictiveCatches}</span>
        </div>
        <div>
          <span className="text-gray-500">WLHM Recovered:</span>{' '}
          <span className="text-green-400">{up2Stats.wlhm_recovered_mb.toFixed(2)} MB</span>
        </div>
      </div>
    </div>
  );
}
