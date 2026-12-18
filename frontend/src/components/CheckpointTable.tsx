import React, { useMemo, useState } from 'react';
import { Filter } from 'lucide-react';
import type { RiskLevel, WeatherCheckpoint } from '../types/routing';
import { formatDateTime } from '../utils/risk';
import { RiskBadge } from './RiskBadge';

interface CheckpointTableProps {
  checkpoints: WeatherCheckpoint[];
  routeName: string;
}

export const CheckpointTable: React.FC<CheckpointTableProps> = ({
  checkpoints,
  routeName,
}) => {
  const [riskFilter, setRiskFilter] = useState<'ALL' | RiskLevel>('ALL');

  const filtered = useMemo(() => {
    if (riskFilter === 'ALL') return checkpoints;
    return checkpoints.filter((cp) => cp.risk_level === riskFilter);
  }, [checkpoints, riskFilter]);

  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
      <div className="px-5 py-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-bold text-navy">
            Weather Checkpoint Analysis — {routeName}
          </h3>
          <p className="text-xs text-slate-500">
            Forecasts matched to estimated truck arrival time at each sampled checkpoint.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Filter className="w-4 h-4 text-slate-400" />
          <select
            value={riskFilter}
            onChange={(e) => setRiskFilter(e.target.value as 'ALL' | RiskLevel)}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 focus:outline-none focus:ring-2 focus:ring-tealbrand/30"
          >
            <option value="ALL">All Risk Levels ({checkpoints.length})</option>
            <option value="LOW">Low Risk</option>
            <option value="MODERATE">Moderate Risk</option>
            <option value="HIGH">High Risk</option>
            <option value="SEVERE">Severe Risk</option>
            <option value="NO_TRAVEL">No Travel</option>
            <option value="UNAVAILABLE">Forecast Unavailable</option>
          </select>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse text-xs">
          <thead>
            <tr className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase tracking-wider text-[11px]">
              <th className="py-3 px-4 font-semibold">CP #</th>
              <th className="py-3 px-4 font-semibold">Distance</th>
              <th className="py-3 px-4 font-semibold">Est. Arrival (ETA)</th>
              <th className="py-3 px-4 font-semibold">Wind</th>
              <th className="py-3 px-4 font-semibold">Rain</th>
              <th className="py-3 px-4 font-semibold">Snow</th>
              <th className="py-3 px-4 font-semibold">Risk</th>
              <th className="py-3 px-4 font-semibold min-w-[260px]">Risk Explanation</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {filtered.length === 0 ? (
              <tr>
                <td colSpan={8} className="py-8 text-center text-slate-500">
                  No checkpoints match the selected risk filter.
                </td>
              </tr>
            ) : (
              filtered.map((cp) => (
                <tr key={cp.id} className="hover:bg-slate-50/70 transition">
                  <td className="py-3 px-4 font-mono font-bold text-navy">
                    #{cp.checkpoint_number}
                  </td>
                  <td className="py-3 px-4 font-mono text-slate-800">
                    {cp.distance_from_origin.toFixed(1)} mi
                  </td>
                  <td className="py-3 px-4 text-slate-700 whitespace-nowrap">
                    {formatDateTime(cp.estimated_arrival_time)}
                  </td>
                  <td className="py-3 px-4 font-mono text-slate-800">
                    {cp.forecast_available && cp.wind_speed !== null
                      ? `${cp.wind_speed.toFixed(1)} mph`
                      : '—'}
                  </td>
                  <td className="py-3 px-4 font-mono text-slate-800">
                    {cp.forecast_available && cp.rain_intensity !== null
                      ? `${cp.rain_intensity.toFixed(2)} in/hr`
                      : '—'}
                  </td>
                  <td className="py-3 px-4 font-mono text-slate-800">
                    {cp.forecast_available && cp.snow_intensity !== null
                      ? `${cp.snow_intensity.toFixed(2)} in/hr`
                      : '—'}
                  </td>
                  <td className="py-3 px-4 whitespace-nowrap">
                    <RiskBadge level={cp.risk_level} size="sm" />
                  </td>
                  <td className="py-3 px-4 text-slate-600 leading-relaxed">
                    {cp.risk_explanation}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
