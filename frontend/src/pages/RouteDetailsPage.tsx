import React, { useEffect, useMemo, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import {
  AlertOctagon,
  ArrowLeft,
  CheckCircle2,
  Clock,
  FlaskConical,
  Map as MapIcon,
  Navigation,
  ShieldAlert,
  Weight,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { CheckpointTable } from '../components/CheckpointTable';
import { RiskBadge } from '../components/RiskBadge';
import { PlannerResultsSkeleton } from '../components/SkeletonCard';
import { extractApiError, fetchRouteDetail } from '../services/api';
import type { RiskLevel, RouteSearchDetail } from '../types/routing';
import {
  RISK_COLORS,
  RISK_LABELS,
  ROUTE_COLORS,
  formatDateTime,
  formatDuration,
  formatWeight,
} from '../utils/risk';

export const RouteDetailsPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const [searchParams] = useSearchParams();
  const requestedIndex = Number(searchParams.get('route') || '0');

  const [detail, setDetail] = useState<RouteSearchDetail | null>(null);
  const [selectedRouteId, setSelectedRouteId] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const numId = Number(id);
    if (!Number.isFinite(numId)) {
      setError('Invalid route ID.');
      setLoading(false);
      return;
    }
    setLoading(true);
    fetchRouteDetail(numId)
      .then((res) => {
        setDetail(res);
        const byIndex = res.route_options.find((r) => r.route_index === requestedIndex);
        const rec = res.route_options.find((r) => r.is_recommended);
        const chosen = byIndex || rec || res.route_options[0];
        if (chosen) setSelectedRouteId(chosen.id);
      })
      .catch((err) => setError(extractApiError(err)))
      .finally(() => setLoading(false));
  }, [id, requestedIndex]);

  const activeRoute = useMemo(() => {
    if (!detail) return null;
    return (
      detail.route_options.find((r) => r.id === selectedRouteId) ||
      detail.route_options[0] ||
      null
    );
  }, [detail, selectedRouteId]);

  if (loading) {
    return (
      <div>
        <div className="mb-4 text-sm text-slate-500">Loading route analytics...</div>
        <PlannerResultsSkeleton />
      </div>
    );
  }

  if (error || !detail || !activeRoute) {
    return (
      <div className="bg-white rounded-2xl border border-red-200 p-8 text-center max-w-xl mx-auto mt-10">
        <AlertOctagon className="w-10 h-10 text-red-600 mx-auto mb-3" />
        <h2 className="text-lg font-bold text-slate-900">Route Analysis Not Found</h2>
        <p className="text-sm text-slate-600 mt-1 mb-4">{error || 'Unable to load route details.'}</p>
        <Link
          to="/planner"
          className="inline-flex items-center gap-2 rounded-xl bg-navy text-white px-4 py-2 text-sm font-semibold"
        >
          <ArrowLeft className="w-4 h-4" /> Back to Route Planner
        </Link>
      </div>
    );
  }

  // Risk distribution pie data for active route
  const riskCounts: Record<RiskLevel, number> = {
    LOW: 0,
    MODERATE: 0,
    HIGH: 0,
    SEVERE: 0,
    NO_TRAVEL: 0,
    UNAVAILABLE: 0,
  };
  activeRoute.checkpoints.forEach((cp) => {
    riskCounts[cp.risk_level] = (riskCounts[cp.risk_level] || 0) + 1;
  });
  const pieData = (Object.keys(riskCounts) as RiskLevel[])
    .filter((lvl) => riskCounts[lvl] > 0)
    .map((lvl) => ({
      name: RISK_LABELS[lvl],
      level: lvl,
      value: riskCounts[lvl],
      color: RISK_COLORS[lvl],
    }));

  // Weather intensity line chart data
  const weatherSeries = activeRoute.checkpoints.map((cp) => ({
    mile: `${cp.distance_from_origin.toFixed(0)} mi`,
    wind: cp.forecast_available ? cp.wind_speed : null,
    rainScaled: cp.forecast_available && cp.rain_intensity !== null ? Number((cp.rain_intensity * 20).toFixed(2)) : null,
    rainActual: cp.rain_intensity,
    snowActual: cp.snow_intensity,
  }));

  // Distance & Travel Time comparison data
  const routeComparisonData = detail.route_options.map((r) => ({
    name: `Route ${r.route_index}`,
    distance: Number(r.distance.toFixed(1)),
    duration: Number(r.duration.toFixed(0)),
    avgRisk: Number(r.average_risk_score.toFixed(2)),
    fill: ROUTE_COLORS[r.route_index] || '#0D9488',
  }));

  return (
    <div className="space-y-6">
      {/* Top Breadcrumb & Actions */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link
            to="/history"
            className="inline-flex items-center gap-1 text-xs font-semibold text-slate-500 hover:text-navy mb-1"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Back to History
          </Link>
          <h1 className="text-2xl font-extrabold text-navy tracking-tight">
            {detail.origin} → {detail.destination}
          </h1>
          <p className="text-xs text-slate-500 mt-0.5 flex flex-wrap items-center gap-3">
            <span>Departure: {formatDateTime(detail.departure_datetime)}</span>
            <span>·</span>
            <span className="inline-flex items-center gap-1">
              <Weight className="w-3.5 h-3.5" /> {formatWeight(detail.load_weight)}
            </span>
            <span>·</span>
            <span>Interval: {detail.checkpoint_interval} mi</span>
          </p>
        </div>

        <div className="flex items-center gap-2">
          {detail.is_demo && (
            <span className="inline-flex items-center gap-1 rounded-xl bg-amber-100 border border-amber-300 px-3 py-1.5 text-xs font-bold text-amber-800">
              <FlaskConical className="w-3.5 h-3.5" /> DEMO DATA
            </span>
          )}
          <Link
            to={`/planner?searchId=${detail.id}`}
            className="inline-flex items-center gap-1.5 rounded-xl bg-tealbrand hover:bg-tealbrand-dark text-white px-4 py-2 text-xs font-semibold shadow-sm transition"
          >
            <MapIcon className="w-4 h-4" /> Open on Interactive Map
          </Link>
        </div>
      </div>

      {/* Recommendation Explanation Banner */}
      {detail.no_safe_route ? (
        <div className="rounded-2xl bg-red-950 text-white p-4 flex items-start gap-3">
          <AlertOctagon className="w-5 h-5 text-red-300 shrink-0 mt-0.5" />
          <div>
            <div className="font-bold text-sm">All Routes Unsafe</div>
            <div className="text-xs text-red-100 mt-0.5">{detail.recommendation_warning}</div>
          </div>
        </div>
      ) : (
        <div className="rounded-2xl bg-teal-50 border border-teal-200 p-4 flex items-start gap-3">
          <CheckCircle2 className="w-5 h-5 text-tealbrand-dark shrink-0 mt-0.5" />
          <div>
            <div className="font-bold text-sm text-navy">Recommendation Explanation</div>
            <div className="text-xs text-slate-700 mt-0.5">{detail.recommendation_summary}</div>
          </div>
        </div>
      )}

      {/* Route Tabs */}
      <div className="flex flex-wrap gap-2">
        {detail.route_options.map((r) => {
          const active = r.id === activeRoute.id;
          return (
            <button
              key={r.id}
              type="button"
              onClick={() => setSelectedRouteId(r.id)}
              className={`rounded-xl px-4 py-2.5 text-xs font-semibold border transition flex items-center gap-2 ${
                active
                  ? 'bg-navy text-white border-navy shadow-sm'
                  : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
              }`}
            >
              <span
                className="h-2.5 w-2.5 rounded-full"
                style={{ backgroundColor: ROUTE_COLORS[r.route_index] || '#0D9488' }}
              />
              <span>{r.route_name}</span>
              {r.is_recommended && (
                <span className="rounded bg-tealbrand px-1.5 py-0.5 text-[10px] text-white">
                  RECOMMENDED
                </span>
              )}
              {r.recommendation_status === 'UNSAFE' && (
                <span className="rounded bg-red-700 px-1.5 py-0.5 text-[10px] text-white">
                  UNSAFE
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* Selected Route Overview KPIs */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500 flex items-center gap-1">
            <Navigation className="w-3.5 h-3.5" /> Total Distance
          </div>
          <div className="text-2xl font-extrabold text-navy mt-1">
            {activeRoute.distance.toFixed(1)} mi
          </div>
        </div>
        <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500 flex items-center gap-1">
            <Clock className="w-3.5 h-3.5" /> Driving Duration
          </div>
          <div className="text-2xl font-extrabold text-navy mt-1">
            {formatDuration(activeRoute.duration)}
          </div>
        </div>
        <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500">Estimated Arrival (ETA)</div>
          <div className="text-base font-bold text-slate-900 mt-1.5">
            {formatDateTime(activeRoute.eta)}
          </div>
        </div>
        <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500 flex items-center gap-1">
            <ShieldAlert className="w-3.5 h-3.5" /> Overall Risk & Score
          </div>
          <div className="mt-1.5 flex items-center justify-between">
            <RiskBadge level={activeRoute.overall_risk} size="sm" />
            <span className="font-mono text-sm font-bold text-navy">
              {activeRoute.average_risk_score.toFixed(2)}
            </span>
          </div>
        </div>
      </div>

      {/* 4 Analytics Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* 1. Risk Distribution Pie Chart */}
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5">
          <h3 className="text-sm font-bold text-navy mb-1">Checkpoint Risk Distribution</h3>
          <p className="text-xs text-slate-500 mb-3">
            Share of checkpoints by evaluated weather + load risk level
          </p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={pieData}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={50}
                  outerRadius={86}
                  paddingAngle={3}
                >
                  {pieData.map((entry) => (
                    <Cell key={entry.level} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* 2. Weather Intensity Line Chart */}
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5">
          <h3 className="text-sm font-bold text-navy mb-1">
            Weather Intensity Along Route Corridor
          </h3>
          <p className="text-xs text-slate-500 mb-3">
            Wind speed (mph) and precipitation rates at each checkpoint ETA
          </p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={weatherSeries}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="mile" tick={{ fontSize: 11 }} />
                <YAxis yAxisId="wind" tick={{ fontSize: 11 }} label={{ value: 'mph', angle: -90, position: 'insideLeft', fontSize: 11 }} />
                <YAxis yAxisId="precip" orientation="right" tick={{ fontSize: 11 }} label={{ value: 'in/hr', angle: 90, position: 'insideRight', fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
                <Line
                  yAxisId="wind"
                  type="monotone"
                  dataKey="wind"
                  name="Wind (mph)"
                  stroke="#102A43"
                  strokeWidth={2.5}
                  dot={{ r: 3 }}
                  connectNulls={false}
                />
                <Line
                  yAxisId="precip"
                  type="monotone"
                  dataKey="rainActual"
                  name="Rain (in/hr)"
                  stroke="#0D9488"
                  strokeWidth={2}
                  dot={{ r: 3 }}
                  connectNulls={false}
                />
                <Line
                  yAxisId="precip"
                  type="monotone"
                  dataKey="snowActual"
                  name="Snow (in/hr)"
                  stroke="#6366F1"
                  strokeWidth={2}
                  dot={{ r: 3 }}
                  connectNulls={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* 3. Route Distance Comparison Bar Chart */}
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5">
          <h3 className="text-sm font-bold text-navy mb-1">Route Distance Comparison</h3>
          <p className="text-xs text-slate-500 mb-3">Total miles across all 3 alternative corridors</p>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={routeComparisonData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 11 }} unit=" mi" />
                <Tooltip />
                <Bar dataKey="distance" name="Distance (miles)" radius={[8, 8, 0, 0]}>
                  {routeComparisonData.map((entry) => (
                    <Cell key={entry.name} fill={entry.fill} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* 4. Travel Time Comparison Chart */}
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5">
          <h3 className="text-sm font-bold text-navy mb-1">Travel Time Comparison</h3>
          <p className="text-xs text-slate-500 mb-3">Estimated driving duration in minutes</p>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={routeComparisonData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 11 }} unit="m" />
                <Tooltip />
                <Bar dataKey="duration" name="Duration (minutes)" radius={[8, 8, 0, 0]}>
                  {routeComparisonData.map((entry) => (
                    <Cell key={entry.name} fill={entry.fill} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Checkpoint Timeline & Table */}
      <CheckpointTable
        checkpoints={activeRoute.checkpoints}
        routeName={activeRoute.route_name}
      />
    </div>
  );
};
