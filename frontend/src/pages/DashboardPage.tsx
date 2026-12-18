import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertOctagon,
  ArrowRight,
  CheckCircle2,
  Clock,
  CloudRain,
  CloudSnow,
  Compass,
  RefreshCw,
  Route as RouteIcon,
  ShieldAlert,
  Wind,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { DashboardSkeleton } from '../components/SkeletonCard';
import { RiskBadge } from '../components/RiskBadge';
import { extractApiError, fetchDashboardStats } from '../services/api';
import type { DashboardStats, RiskLevel } from '../types/routing';
import { RISK_COLORS, RISK_LABELS, formatDateTime, formatDuration, formatWeight } from '../utils/risk';

export const DashboardPage: React.FC = () => {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadStats = () => {
    setLoading(true);
    setError(null);
    fetchDashboardStats()
      .then((res) => setStats(res))
      .catch((err) => setError(extractApiError(err)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadStats();
  }, []);

  if (loading) {
    return (
      <div>
        <div className="mb-6">
          <h1 className="text-2xl font-extrabold text-navy">Fleet Weather Risk Dashboard</h1>
          <p className="text-sm text-slate-500">Loading telemetry and route analytics...</p>
        </div>
        <DashboardSkeleton />
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-white rounded-2xl border border-red-200 p-8 text-center max-w-xl mx-auto mt-10">
        <AlertOctagon className="w-10 h-10 text-red-600 mx-auto mb-3" />
        <h2 className="text-lg font-bold text-slate-900">Unable to load dashboard analytics</h2>
        <p className="text-sm text-slate-600 mt-1 mb-4">{error}</p>
        <button
          type="button"
          onClick={loadStats}
          className="inline-flex items-center gap-2 rounded-xl bg-navy text-white px-4 py-2 text-sm font-semibold hover:bg-navy-700"
        >
          <RefreshCw className="w-4 h-4" /> Retry
        </button>
      </div>
    );
  }

  const riskChartData = (['LOW', 'MODERATE', 'HIGH', 'SEVERE', 'NO_TRAVEL', 'UNAVAILABLE'] as RiskLevel[])
    .map((lvl) => ({
      name: RISK_LABELS[lvl],
      level: lvl,
      value: stats?.risk_distribution[lvl] ?? 0,
      color: RISK_COLORS[lvl],
    }))
    .filter((d) => d.value > 0);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-navy tracking-tight">
            Fleet Weather Risk Dashboard
          </h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Real-time overview of analyzed freight corridors, hazard checkpoints, and safe dispatch recommendations.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={loadStats}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
          <Link
            to="/planner"
            className="inline-flex items-center gap-2 rounded-xl bg-tealbrand hover:bg-tealbrand-dark text-white px-4 py-2 text-sm font-semibold shadow-sm transition"
          >
            <Compass className="w-4 h-4" /> Plan New Route
          </Link>
        </div>
      </div>

      {/* 5 KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-4">
        <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-slate-500">
            <span>Routes Analyzed</span>
            <RouteIcon className="w-4 h-4 text-navy" />
          </div>
          <div className="text-3xl font-extrabold text-navy mt-2">
            {stats?.total_routes_analyzed ?? 0}
          </div>
          <div className="text-xs text-slate-500 mt-1">3 corridor options per query</div>
        </div>

        <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-slate-500">
            <span>Recommended Routes</span>
            <CheckCircle2 className="w-4 h-4 text-risk-low" />
          </div>
          <div className="text-3xl font-extrabold text-green-700 mt-2">
            {stats?.recommended_routes ?? 0}
          </div>
          <div className="text-xs text-slate-500 mt-1">Cleared for dispatch</div>
        </div>

        <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-slate-500">
            <span>Severe Weather Routes</span>
            <ShieldAlert className="w-4 h-4 text-risk-severe" />
          </div>
          <div className="text-3xl font-extrabold text-red-600 mt-2">
            {stats?.routes_with_severe_weather ?? 0}
          </div>
          <div className="text-xs text-slate-500 mt-1">High wind or heavy precip</div>
        </div>

        <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-slate-500">
            <span>No-Travel Alerts</span>
            <AlertOctagon className="w-4 h-4 text-risk-notravel" />
          </div>
          <div className="text-3xl font-extrabold text-red-900 mt-2">
            {stats?.no_travel_alerts ?? 0}
          </div>
          <div className="text-xs text-slate-500 mt-1">Unsafe route corridors flagged</div>
        </div>

        <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-slate-500">
            <span>Avg Trip Duration</span>
            <Clock className="w-4 h-4 text-tealbrand" />
          </div>
          <div className="text-3xl font-extrabold text-navy mt-2">
            {formatDuration(stats?.average_trip_duration_minutes ?? 0)}
          </div>
          <div className="text-xs text-slate-500 mt-1">Across recommended routes</div>
        </div>
      </div>

      {/* Charts + Weather Summary */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Weather Risk Overview Pie */}
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 lg:col-span-2">
          <h2 className="text-base font-bold text-navy mb-1">
            Weather Risk Overview Across Sampled Checkpoints
          </h2>
          <p className="text-xs text-slate-500 mb-4">
            Distribution of checkpoint risk classifications including truck load-weight rules.
          </p>

          {riskChartData.length === 0 ? (
            <div className="h-64 flex flex-col items-center justify-center text-center bg-slate-50 rounded-xl border border-dashed border-slate-300 p-6">
              <Compass className="w-8 h-8 text-slate-400 mb-2" />
              <p className="text-sm font-semibold text-slate-700">No route analyses recorded yet</p>
              <p className="text-xs text-slate-500 mt-1 mb-3">
                Run your first weather-aware route comparison to populate analytics.
              </p>
              <Link
                to="/planner"
                className="rounded-lg bg-navy text-white px-3.5 py-1.5 text-xs font-semibold"
              >
                Open Route Planner
              </Link>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 items-center">
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={riskChartData}
                      dataKey="value"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      innerRadius={52}
                      outerRadius={88}
                      paddingAngle={3}
                    >
                      {riskChartData.map((entry) => (
                        <Cell key={entry.level} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={riskChartData} layout="vertical" margin={{ left: 10, right: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis type="number" tick={{ fontSize: 11 }} />
                    <YAxis type="category" dataKey="name" width={92} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="value" name="Checkpoints" radius={[0, 6, 6, 0]}>
                      {riskChartData.map((entry) => (
                        <Cell key={entry.level} fill={entry.color} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
        </div>

        {/* Weather Condition Summary */}
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 flex flex-col justify-between">
          <div>
            <h2 className="text-base font-bold text-navy mb-1">Weather Condition Summary</h2>
            <p className="text-xs text-slate-500 mb-4">
              Average forecast telemetry across analyzed freight checkpoints.
            </p>

            <div className="space-y-3">
              <div className="flex items-center justify-between rounded-xl bg-slate-50 border border-slate-100 p-3">
                <div className="flex items-center gap-2.5">
                  <Wind className="w-4 h-4 text-sky-600" />
                  <span className="text-xs font-semibold text-slate-700">Avg Wind Speed</span>
                </div>
                <span className="font-mono text-sm font-bold text-navy">
                  {stats?.weather_condition_summary.avg_wind_speed_mph.toFixed(1) ?? '0.0'} mph
                </span>
              </div>

              <div className="flex items-center justify-between rounded-xl bg-slate-50 border border-slate-100 p-3">
                <div className="flex items-center gap-2.5">
                  <CloudRain className="w-4 h-4 text-blue-600" />
                  <span className="text-xs font-semibold text-slate-700">Avg Rainfall</span>
                </div>
                <span className="font-mono text-sm font-bold text-navy">
                  {stats?.weather_condition_summary.avg_rain_in_hr.toFixed(2) ?? '0.00'} in/hr
                </span>
              </div>

              <div className="flex items-center justify-between rounded-xl bg-slate-50 border border-slate-100 p-3">
                <div className="flex items-center gap-2.5">
                  <CloudSnow className="w-4 h-4 text-indigo-500" />
                  <span className="text-xs font-semibold text-slate-700">Avg Snowfall</span>
                </div>
                <span className="font-mono text-sm font-bold text-navy">
                  {stats?.weather_condition_summary.avg_snow_in_hr.toFixed(2) ?? '0.00'} in/hr
                </span>
              </div>
            </div>

            {stats && stats.weather_condition_summary.top_conditions.length > 0 && (
              <div className="mt-4 pt-4 border-t border-slate-100">
                <div className="text-xs font-semibold text-slate-600 mb-2">
                  Most Frequent Conditions
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {stats.weather_condition_summary.top_conditions.map((c) => (
                    <span
                      key={c.weather_condition}
                      className="rounded-full bg-navy-50 border border-navy-100 px-2.5 py-1 text-[11px] font-medium text-navy"
                    >
                      {c.weather_condition} ({c.count})
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Recent Route Searches */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
          <div>
            <h2 className="text-base font-bold text-navy">Recent Route Searches</h2>
            <p className="text-xs text-slate-500">Click any route search to view full comparison & charts.</p>
          </div>
          <Link
            to="/history"
            className="text-xs font-semibold text-tealbrand-dark hover:text-tealbrand inline-flex items-center gap-1"
          >
            View All History <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        {!stats || stats.recent_searches.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">
            No recent searches yet. Start by planning a route in the Route Planner.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase tracking-wider text-[11px]">
                  <th className="py-3 px-4 font-semibold">Corridor</th>
                  <th className="py-3 px-4 font-semibold">Departure</th>
                  <th className="py-3 px-4 font-semibold">Load Weight</th>
                  <th className="py-3 px-4 font-semibold">Recommended Route</th>
                  <th className="py-3 px-4 font-semibold">Risk</th>
                  <th className="py-3 px-4 font-semibold text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {stats.recent_searches.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50/70 transition">
                    <td className="py-3 px-4 font-semibold text-slate-900">
                      {item.origin} → {item.destination}
                      {item.is_demo && (
                        <span className="ml-2 rounded bg-amber-100 text-amber-800 px-1.5 py-0.5 text-[10px] font-bold">
                          DEMO
                        </span>
                      )}
                    </td>
                    <td className="py-3 px-4 text-slate-600 whitespace-nowrap">
                      {formatDateTime(item.departure_datetime)}
                    </td>
                    <td className="py-3 px-4 font-mono text-slate-800">
                      {formatWeight(item.load_weight)}
                    </td>
                    <td className="py-3 px-4 text-slate-700">
                      {item.no_safe_route ? (
                        <span className="font-semibold text-red-800">No Safe Route</span>
                      ) : (
                        item.recommended_route?.route_name ?? '—'
                      )}
                    </td>
                    <td className="py-3 px-4">
                      {item.no_safe_route ? (
                        <RiskBadge level="NO_TRAVEL" size="sm" />
                      ) : item.recommended_route ? (
                        <RiskBadge level={item.recommended_route.overall_risk} size="sm" />
                      ) : (
                        '—'
                      )}
                    </td>
                    <td className="py-3 px-4 text-right">
                      <Link
                        to={`/routes/${item.id}`}
                        className="inline-flex items-center gap-1 font-semibold text-tealbrand-dark hover:text-tealbrand"
                      >
                        Details <ArrowRight className="w-3.5 h-3.5" />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
