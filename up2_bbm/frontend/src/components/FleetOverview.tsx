import React from 'react';

type Drive = {
  id: number;
  serial: string;
  model: string;
  risk: number;
  ampe: string;
  days_to_failure: number;
};

type Props = {
  fleet?: any;
};

export default function FleetOverview({ fleet }: Props) {
  const isTier5 = !!fleet?.fleet_metrics;

  const drives: Drive[] = isTier5
    ? Object.entries(fleet?.fleet_metrics?.drives ?? {}).map(([driveId, v]: [string, any]) => ({
        id: Number(driveId),
        serial: `SSD-${1000 + Number(driveId)}`,
        model: 'PRISM-Fleet',
        risk: Number(v?.latest?.failure_risk_score ?? v?.rolling_risk_mean ?? 0),
        ampe: String(v?.latest?.risk_state ?? 'NORMAL'),
        days_to_failure: Number(fleet?.spread?.forecast_horizon_days ?? 0),
      }))
    : (fleet?.drives ?? []);

  const avgRisk = isTier5
    ? Number(fleet?.fleet_metrics?.fleet_risk_mean ?? fleet?.fleet_risk ?? 0)
    : Number(fleet?.average_risk ?? 0);

  const fleetAlert = isTier5
    ? String(fleet?.recommendations?.recommended_actions?.[0] ?? 'Fleet healthy')
    : String(fleet?.fleet_alert ?? 'No fleet data yet.');

  return (
    <div className="bg-gray-900 rounded-lg p-4">
      <div className="text-sm font-semibold text-gray-300 mb-2">Fleet Overview</div>
      <div className="text-xs text-gray-400 mb-3">{fleetAlert} | avg risk {avgRisk.toFixed(3)}</div>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
        {drives.map((d) => (
          <div key={d.id} className="bg-gray-800 rounded p-2 text-xs">
            <div className="flex justify-between">
              <span className="text-gray-200">{d.serial}</span>
              <span className="text-gray-400">{d.model}</span>
            </div>
            <div className="mt-1 h-2 bg-gray-700 rounded overflow-hidden">
              <div className="h-full bg-cyan-400" style={{ width: `${Math.min(100, d.risk * 100)}%` }} />
            </div>
            <div className="mt-1 text-gray-400">AMPE {d.ampe} | DTF {d.days_to_failure}d</div>
          </div>
        ))}
      </div>
    </div>
  );
}
