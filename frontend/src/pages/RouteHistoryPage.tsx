import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  Clock,
  Compass,
  Map as MapIcon,
  Trash2,
} from 'lucide-react';
import { RiskBadge } from '../components/RiskBadge';
import {
  deleteRouteSearch,
  extractApiError,
  fetchRouteHistory,
} from '../services/api';
import type { RouteSearchSummary } from '../types/routing';
import { formatDateTime, formatDuration, formatWeight } from '../utils/risk';

export const RouteHistoryPage: React.FC = () => {
  const [items, setItems] = useState<RouteSearchSummary[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [hasNext, setHasNext] = useState(false);
  const [hasPrev, setHasPrev] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadPage = (targetPage: number) => {
    setLoading(true);
    setError(null);
    fetchRouteHistory(targetPage)
      .then((res) => {
        setItems(res.results);
        setCount(res.count);
        setHasNext(Boolean(res.next));
        setHasPrev(Boolean(res.previous));
        setPage(targetPage);
      })
      .catch((err) => setError(extractApiError(err)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadPage(1);
  }, []);

  const handleDelete = async (id: number) => {
    try {
      await deleteRouteSearch(id);
      loadPage(page);
    } catch (err) {
      setError(extractApiError(err));
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-navy tracking-tight">Route Analysis History</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            {count} saved route comparison{count === 1 ? '' : 's'} stored in database.
          </p>
        </div>
        <Link
          to="/planner"
          className="inline-flex items-center gap-2 rounded-xl bg-tealbrand hover:bg-tealbrand-dark text-white px-4 py-2 text-sm font-semibold shadow-sm transition"
        >
          <Compass className="w-4 h-4" /> New Route Search
        </Link>
      </div>

      {error && (
        <div className="rounded-xl bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="space-y-3 animate-pulse">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="bg-white rounded-2xl border border-slate-200 h-24" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <div className="bg-white rounded-2xl border border-dashed border-slate-300 p-12 text-center">
          <Clock className="w-10 h-10 text-slate-400 mx-auto mb-3" />
          <h2 className="text-base font-bold text-navy">No Saved Route Searches</h2>
          <p className="text-sm text-slate-500 mt-1 mb-4">
            Your analyzed freight corridors and weather evaluations will appear here.
          </p>
          <Link
            to="/planner"
            className="inline-flex items-center gap-2 rounded-xl bg-navy text-white px-4 py-2 text-xs font-semibold"
          >
            Go to Route Planner
          </Link>
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <div
              key={item.id}
              className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 flex flex-wrap items-center justify-between gap-4 hover:border-slate-300 transition"
            >
              <div className="space-y-1 min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-bold text-navy text-base">
                    {item.origin} → {item.destination}
                  </span>
                  {item.is_demo && (
                    <span className="rounded-full bg-amber-100 border border-amber-300 px-2 py-0.5 text-[10px] font-bold text-amber-800">
                      DEMO DATA
                    </span>
                  )}
                  {item.no_safe_route ? (
                    <RiskBadge level="NO_TRAVEL" size="sm" />
                  ) : item.recommended_route ? (
                    <RiskBadge level={item.recommended_route.overall_risk} size="sm" />
                  ) : null}
                </div>
                <div className="text-xs text-slate-500 flex flex-wrap items-center gap-3">
                  <span>Departure: {formatDateTime(item.departure_datetime)}</span>
                  <span>·</span>
                  <span>Load: {formatWeight(item.load_weight)}</span>
                  <span>·</span>
                  <span>Interval: {item.checkpoint_interval} mi</span>
                  {item.recommended_route && (
                    <>
                      <span>·</span>
                      <span className="text-tealbrand-dark font-semibold">
                        {item.recommended_route.route_name} ({item.recommended_route.distance.toFixed(1)} mi,{' '}
                        {formatDuration(item.recommended_route.duration)})
                      </span>
                    </>
                  )}
                </div>
              </div>

              <div className="flex items-center gap-2 shrink-0">
                <Link
                  to={`/planner?searchId=${item.id}`}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  <MapIcon className="w-3.5 h-3.5" /> Open Map
                </Link>
                <Link
                  to={`/routes/${item.id}`}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-navy text-white px-3 py-1.5 text-xs font-semibold hover:bg-navy-700"
                >
                  Analytics <ArrowRight className="w-3.5 h-3.5" />
                </Link>
                <button
                  type="button"
                  onClick={() => handleDelete(item.id)}
                  title="Delete search"
                  className="p-2 rounded-xl text-slate-400 hover:text-red-600 hover:bg-red-50 transition"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}

          {(hasNext || hasPrev) && (
            <div className="flex items-center justify-between pt-2">
              <button
                type="button"
                disabled={!hasPrev}
                onClick={() => loadPage(page - 1)}
                className="inline-flex items-center gap-1 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 disabled:opacity-40"
              >
                <ChevronLeft className="w-4 h-4" /> Previous
              </button>
              <span className="text-xs text-slate-500 font-medium">Page {page}</span>
              <button
                type="button"
                disabled={!hasNext}
                onClick={() => loadPage(page + 1)}
                className="inline-flex items-center gap-1 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 disabled:opacity-40"
              >
                Next <ChevronRight className="w-4 h-4" />
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
