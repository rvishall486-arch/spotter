import React from 'react';
import { Link } from 'react-router-dom';
import {
  AlertOctagon,
  ArrowRight,
  CheckCircle2,
  Clock,
  MapPin,
  Navigation,
  ShieldAlert,
} from 'lucide-react';
import type { RouteOption } from '../types/routing';
import { ROUTE_COLORS, formatDateTime, formatDuration } from '../utils/risk';
import { RiskBadge } from './RiskBadge';

interface RouteComparisonCardsProps {
  searchId: number;
  routes: RouteOption[];
  selectedRouteId: number | null;
  onSelectRoute: (routeId: number) => void;
}

export const RouteComparisonCards: React.FC<RouteComparisonCardsProps> = ({
  searchId,
  routes,
  selectedRouteId,
  onSelectRoute,
}) => {
  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
      {routes.map((route) => {
        const isSelected = route.id === selectedRouteId;
        const routeColor = ROUTE_COLORS[route.route_index] || '#0D9488';
        const isUnsafe = route.recommendation_status === 'UNSAFE';

        return (
          <div
            key={route.id}
            onClick={() => onSelectRoute(route.id)}
            role="button"
            tabIndex={0}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') onSelectRoute(route.id);
            }}
            className={`group rounded-2xl bg-white p-5 transition-all cursor-pointer border-2 flex flex-col justify-between ${
              route.is_recommended
                ? isSelected
                  ? 'border-tealbrand shadow-lg ring-2 ring-tealbrand/20'
                  : 'border-tealbrand/70 shadow-md hover:shadow-lg'
                : isUnsafe
                ? isSelected
                  ? 'border-red-800 shadow-lg ring-2 ring-red-900/20'
                  : 'border-red-300 shadow-sm hover:border-red-500'
                : isSelected
                ? 'border-navy shadow-lg ring-2 ring-navy/15'
                : 'border-slate-200 shadow-sm hover:border-slate-300'
            }`}
          >
            <div>
              {/* Top status strip */}
              <div className="flex items-center justify-between gap-2 mb-3">
                <div className="flex items-center gap-2 min-w-0">
                  <span
                    className="h-3.5 w-3.5 rounded-full shrink-0"
                    style={{ backgroundColor: routeColor }}
                  />
                  <h3 className="font-bold text-slate-900 text-sm truncate">
                    {route.route_name}
                  </h3>
                </div>

                {route.is_recommended ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-teal-600 px-2.5 py-0.5 text-[11px] font-bold text-white shrink-0">
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    SAFEST PICK
                  </span>
                ) : isUnsafe ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-red-900 px-2.5 py-0.5 text-[11px] font-bold text-white shrink-0">
                    <AlertOctagon className="w-3.5 h-3.5" />
                    UNSAFE
                  </span>
                ) : (
                  <span className="inline-flex items-center rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-600 shrink-0">
                    ALTERNATIVE
                  </span>
                )}
              </div>

              {/* Primary metrics */}
              <div className="grid grid-cols-3 gap-2 rounded-xl bg-slate-50 p-3 border border-slate-100 mb-3">
                <div>
                  <div className="text-[11px] text-slate-500 flex items-center gap-1">
                    <Navigation className="w-3 h-3" /> Distance
                  </div>
                  <div className="font-bold text-slate-900 text-sm mt-0.5">
                    {route.distance.toFixed(1)} mi
                  </div>
                </div>
                <div>
                  <div className="text-[11px] text-slate-500 flex items-center gap-1">
                    <Clock className="w-3 h-3" /> Travel Time
                  </div>
                  <div className="font-bold text-slate-900 text-sm mt-0.5">
                    {formatDuration(route.duration)}
                  </div>
                </div>
                <div>
                  <div className="text-[11px] text-slate-500 flex items-center gap-1">
                    <MapPin className="w-3 h-3" /> Checkpoints
                  </div>
                  <div className="font-bold text-slate-900 text-sm mt-0.5">
                    {route.checkpoints.length}
                  </div>
                </div>
              </div>

              {/* ETA + Overall Risk + Avg Score */}
              <div className="flex items-center justify-between text-xs mb-3">
                <div>
                  <span className="text-slate-500">ETA: </span>
                  <span className="font-semibold text-slate-800">{formatDateTime(route.eta)}</span>
                </div>
                <RiskBadge level={route.overall_risk} size="sm" />
              </div>

              {/* Risk mileage breakdown */}
              <div className="space-y-1.5 text-xs mb-3">
                <div className="flex justify-between items-center text-slate-600">
                  <span>Avg Risk Score</span>
                  <span className="font-mono font-semibold text-slate-900">
                    {route.average_risk_score.toFixed(2)} / 5.00
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-x-3 gap-y-1 pt-1 border-t border-slate-100">
                  <div className="flex justify-between">
                    <span className="text-green-700 font-medium">Low Risk</span>
                    <span className="font-mono text-slate-800">{route.low_risk_miles.toFixed(1)} mi</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-yellow-700 font-medium">Moderate</span>
                    <span className="font-mono text-slate-800">{route.moderate_risk_miles.toFixed(1)} mi</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-orange-700 font-medium">High Risk</span>
                    <span className="font-mono text-slate-800">{route.high_risk_miles.toFixed(1)} mi</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-red-700 font-medium">Severe</span>
                    <span className="font-mono text-slate-800">{route.severe_risk_miles.toFixed(1)} mi</span>
                  </div>
                </div>
                {route.no_travel_checkpoints > 0 && (
                  <div className="flex items-center justify-between rounded-lg bg-red-950/10 px-2.5 py-1.5 text-red-900 font-semibold mt-1">
                    <span className="flex items-center gap-1">
                      <ShieldAlert className="w-3.5 h-3.5" /> No-Travel Checkpoints
                    </span>
                    <span className="font-mono">{route.no_travel_checkpoints}</span>
                  </div>
                )}
              </div>

              <p className="text-xs text-slate-600 leading-relaxed bg-slate-50 rounded-lg p-2.5 border border-slate-100">
                {route.recommendation_reason}
              </p>
            </div>

            <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between gap-2">
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  onSelectRoute(route.id);
                }}
                className={`text-xs font-semibold px-3 py-1.5 rounded-lg transition ${
                  isSelected
                    ? 'bg-navy text-white'
                    : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                }`}
              >
                {isSelected ? 'Selected on Map' : 'Inspect on Map'}
              </button>
              <Link
                to={`/routes/${searchId}?route=${route.route_index}`}
                onClick={(e) => e.stopPropagation()}
                className="inline-flex items-center gap-1 text-xs font-semibold text-tealbrand-dark hover:text-tealbrand"
              >
                Full Details <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
          </div>
        );
      })}
    </div>
  );
};
