import React, { useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  AlertOctagon,
  AlertTriangle,
  Calendar,
  CheckCircle2,
  Clock,
  FlaskConical,
  Loader2,
  RotateCcw,
  Search,
  Weight,
} from 'lucide-react';
import { CheckpointTable } from '../components/CheckpointTable';
import { ForecastHeatmapSlider } from '../components/ForecastHeatmapSlider';
import { InteractiveRouteMap } from '../components/InteractiveRouteMap';
import { LocationAutocomplete } from '../components/LocationAutocomplete';
import { RouteComparisonCards } from '../components/RouteComparisonCards';
import { PlannerResultsSkeleton } from '../components/SkeletonCard';
import {
  analyzeRoutes,
  extractApiError,
  fetchCorridorWeather,
  fetchRouteDetail,
} from '../services/api';
import type {
  CorridorWeatherResponse,
  GeocodeCandidate,
  RouteSearchDetail,
} from '../types/routing';

function defaultDepartureDateTime(): { date: string; time: string } {
  const d = new Date(Date.now() + 60 * 60 * 1000);
  const pad = (n: number) => String(n).padStart(2, '0');
  return {
    date: `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`,
    time: `${pad(d.getHours())}:00`,
  };
}

export const RoutePlannerPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const initialSearchId = searchParams.get('searchId');

  const defDt = useMemo(() => defaultDepartureDateTime(), []);
  const [origin, setOrigin] = useState('');
  const [originCoords, setOriginCoords] = useState<{ lat: number; lng: number } | null>(null);
  const [destination, setDestination] = useState('');
  const [destCoords, setDestCoords] = useState<{ lat: number; lng: number } | null>(null);
  const [departureDate, setDepartureDate] = useState(defDt.date);
  const [departureTime, setDepartureTime] = useState(defDt.time);
  const [loadWeight, setLoadWeight] = useState('38000');
  const [interval, setInterval] = useState<10 | 25 | 50>(25);
  const [demoMode, setDemoMode] = useState(false);

  const [formErrors, setFormErrors] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState(false);
  const [apiError, setApiError] = useState<string | null>(null);

  const [analysis, setAnalysis] = useState<RouteSearchDetail | null>(null);
  const [selectedRouteId, setSelectedRouteId] = useState<number | null>(null);

  // Weather heatmap + 0-48h slider state
  const [corridorWeather, setCorridorWeather] = useState<CorridorWeatherResponse | null>(null);
  const [heatmapLoading, setHeatmapLoading] = useState(false);
  const [heatmapError, setHeatmapError] = useState<string | null>(null);
  const [offsetHours, setOffsetHours] = useState(0);
  const [showHeatmap, setShowHeatmap] = useState(true);

  // Optionally load existing route search if ?searchId=... is passed
  useEffect(() => {
    if (!initialSearchId) return;
    const idNum = Number(initialSearchId);
    if (!Number.isFinite(idNum)) return;
    setSubmitting(true);
    fetchRouteDetail(idNum)
      .then((res) => {
        setAnalysis(res);
        setOrigin(res.origin);
        setDestination(res.destination);
        setLoadWeight(String(res.load_weight));
        setInterval(res.checkpoint_interval);
        const rec = res.route_options.find((r) => r.is_recommended) || res.route_options[0];
        if (rec) setSelectedRouteId(rec.id);
      })
      .catch((err) => setApiError(extractApiError(err)))
      .finally(() => setSubmitting(false));
  }, [initialSearchId]);

  const selectedRoute = useMemo(() => {
    if (!analysis) return null;
    return (
      analysis.route_options.find((r) => r.id === selectedRouteId) ||
      analysis.route_options[0] ||
      null
    );
  }, [analysis, selectedRouteId]);

  // Synchronize 0-48h corridor weather heatmap whenever selectedRoute changes
  useEffect(() => {
    if (!selectedRoute) {
      setCorridorWeather(null);
      return;
    }
    let active = true;
    setCorridorWeather(null);
    setHeatmapLoading(true);
    setHeatmapError(null);
    fetchCorridorWeather({
      route_option_id: selectedRoute.id,
      demo_mode: analysis?.is_demo ?? demoMode,
    })
      .then((res) => {
        if (!active) return;
        setCorridorWeather(res);
      })
      .catch((err) => {
        if (active) setHeatmapError(extractApiError(err));
      })
      .finally(() => {
        if (active) setHeatmapLoading(false);
      });

    return () => {
      active = false;
    };
  }, [selectedRoute?.id]);

  const originMapCoords = useMemo<[number, number]>(
    () => (analysis ? [analysis.origin_lat, analysis.origin_lng] : [0, 0]),
    [analysis?.origin_lat, analysis?.origin_lng]
  );

  const destMapCoords = useMemo<[number, number]>(
    () => (analysis ? [analysis.destination_lat, analysis.destination_lng] : [0, 0]),
    [analysis?.destination_lat, analysis?.destination_lng]
  );

  const activeHeatmapFrame = useMemo(() => {
    if (!corridorWeather) return null;
    return (
      corridorWeather.frames.find((f) => f.offset_hours === offsetHours) ||
      corridorWeather.frames[0] ||
      null
    );
  }, [corridorWeather, offsetHours]);

  const validateForm = (): boolean => {
    const errors: Record<string, string> = {};
    if (!origin.trim()) errors.origin = 'Origin location is required.';
    if (!destination.trim()) errors.destination = 'Destination location is required.';
    if (
      origin.trim() &&
      destination.trim() &&
      origin.trim().toLowerCase() === destination.trim().toLowerCase()
    ) {
      errors.destination = 'Destination must differ from origin.';
    }
    if (!departureDate) errors.departureDate = 'Departure date is required.';
    if (!departureTime) errors.departureTime = 'Departure time is required.';

    const weightNum = Number(loadWeight);
    if (!Number.isFinite(weightNum) || weightNum < 1000 || weightNum > 200000) {
      errors.loadWeight = 'Enter a valid load weight between 1,000 and 200,000 lb.';
    }

    setFormErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setApiError(null);
    if (!validateForm()) return;

    const localDt = new Date(`${departureDate}T${departureTime}`);
    if (Number.isNaN(localDt.getTime())) {
      setFormErrors({ departureDate: 'Invalid departure date or time.' });
      return;
    }

    setSubmitting(true);
    setAnalysis(null);
    setSelectedRouteId(null);
    setCorridorWeather(null);
    setOffsetHours(0);

    try {
      const result = await analyzeRoutes({
        origin: origin.trim(),
        origin_lat: originCoords?.lat ?? null,
        origin_lng: originCoords?.lng ?? null,
        destination: destination.trim(),
        destination_lat: destCoords?.lat ?? null,
        destination_lng: destCoords?.lng ?? null,
        departure_datetime: localDt.toISOString(),
        load_weight: Math.round(Number(loadWeight)),
        checkpoint_interval: interval,
        demo_mode: demoMode,
      });

      setAnalysis(result);
      const preferred =
        result.route_options.find((r) => r.is_recommended) || result.route_options[0];
      setSelectedRouteId(preferred ? preferred.id : null);
    } catch (err) {
      setApiError(extractApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  const handleClear = () => {
    const fresh = defaultDepartureDateTime();
    setOrigin('');
    setOriginCoords(null);
    setDestination('');
    setDestCoords(null);
    setDepartureDate(fresh.date);
    setDepartureTime(fresh.time);
    setLoadWeight('38000');
    setInterval(25);
    setFormErrors({});
    setApiError(null);
    setAnalysis(null);
    setSelectedRouteId(null);
    setCorridorWeather(null);
    setOffsetHours(0);
  };

  const handleOriginSelect = (c: GeocodeCandidate) => {
    setOrigin(c.name);
    setOriginCoords({ lat: c.lat, lng: c.lng });
    setFormErrors((prev) => ({ ...prev, origin: '' }));
  };

  const handleDestSelect = (c: GeocodeCandidate) => {
    setDestination(c.name);
    setDestCoords({ lat: c.lat, lng: c.lng });
    setFormErrors((prev) => ({ ...prev, destination: '' }));
  };

  return (
    <div className="space-y-6">
      {/* Page Title */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold text-navy tracking-tight">
            Route Planner & Weather Corridor Map
          </h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Compare 3 alternative corridors with ETA-synchronized weather forecasts and heavy-load wind rules.
          </p>
        </div>

        {/* Clear Demo Mode Toggle */}
        <label className="inline-flex items-center gap-2.5 rounded-xl bg-white border border-slate-200 px-3.5 py-2 shadow-xs cursor-pointer select-none">
          <input
            type="checkbox"
            checked={demoMode}
            onChange={(e) => setDemoMode(e.target.checked)}
            className="h-4 w-4 accent-amber-600 rounded"
          />
          <FlaskConical className="w-4 h-4 text-amber-600" />
          <span className="text-xs font-semibold text-slate-700">
            Demo Mode (Sample Data)
          </span>
        </label>
      </div>

      {/* Input Form Card */}
      <form
        onSubmit={handleSubmit}
        className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 sm:p-6"
      >
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-6 gap-4">
          <div className="xl:col-span-2">
            <LocationAutocomplete
              id="origin-input"
              label="Origin Location"
              placeholder={demoMode ? 'e.g. Chicago, IL' : 'City, state, or freight hub...'}
              value={origin}
              selectedCoords={originCoords}
              demoMode={demoMode}
              onChangeText={(val) => {
                setOrigin(val);
                setOriginCoords(null);
              }}
              onSelectCandidate={handleOriginSelect}
              error={formErrors.origin}
            />
          </div>

          <div className="xl:col-span-2">
            <LocationAutocomplete
              id="destination-input"
              label="Destination Location"
              placeholder={demoMode ? 'e.g. Denver, CO' : 'City, state, or terminal...'}
              value={destination}
              selectedCoords={destCoords}
              demoMode={demoMode}
              onChangeText={(val) => {
                setDestination(val);
                setDestCoords(null);
              }}
              onSelectCandidate={handleDestSelect}
              error={formErrors.destination}
            />
          </div>

          <div>
            <label
              htmlFor="departure-date"
              className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5"
            >
              Departure Date
            </label>
            <div className="relative">
              <Calendar className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                id="departure-date"
                type="date"
                value={departureDate}
                onChange={(e) => setDepartureDate(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white pl-9 pr-3 py-2.5 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:border-tealbrand focus:ring-tealbrand/20"
              />
            </div>
            {formErrors.departureDate && (
              <p className="mt-1 text-xs text-red-600">{formErrors.departureDate}</p>
            )}
          </div>

          <div>
            <label
              htmlFor="departure-time"
              className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5"
            >
              Departure Time
            </label>
            <div className="relative">
              <Clock className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                id="departure-time"
                type="time"
                value={departureTime}
                onChange={(e) => setDepartureTime(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white pl-9 pr-3 py-2.5 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:border-tealbrand focus:ring-tealbrand/20"
              />
            </div>
            {formErrors.departureTime && (
              <p className="mt-1 text-xs text-red-600">{formErrors.departureTime}</p>
            )}
          </div>
        </div>

        {/* Row 2: Weight, Interval, Actions */}
        <div className="mt-4 pt-4 border-t border-slate-100 flex flex-wrap items-end justify-between gap-4">
          <div className="flex flex-wrap items-start gap-4">
            <div className="w-48">
              <label
                htmlFor="load-weight"
                className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5"
              >
                Truck Load Weight (lb)
              </label>
              <div className="relative">
                <Weight className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  id="load-weight"
                  type="number"
                  min={1000}
                  max={200000}
                  step={500}
                  value={loadWeight}
                  onChange={(e) => setLoadWeight(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 bg-white pl-9 pr-3 py-2 text-sm font-mono text-slate-900 focus:outline-none focus:ring-2 focus:border-tealbrand focus:ring-tealbrand/20"
                />
              </div>
              {formErrors.loadWeight && (
                <p className="mt-1 text-xs text-red-600">{formErrors.loadWeight}</p>
              )}
            </div>

            <div>
              <span className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                Weather Checkpoint Interval
              </span>
              <div className="inline-flex rounded-xl bg-slate-100 p-1 border border-slate-200">
                {([10, 25, 50] as const).map((val) => (
                  <button
                    key={val}
                    type="button"
                    onClick={() => setInterval(val)}
                    className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition ${
                      interval === val
                        ? 'bg-navy text-white shadow-xs'
                        : 'text-slate-600 hover:text-slate-900'
                    }`}
                  >
                    {val} miles
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={handleClear}
              disabled={submitting}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 transition disabled:opacity-50"
            >
              <RotateCcw className="w-4 h-4" /> Clear
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 rounded-xl bg-tealbrand hover:bg-tealbrand-dark text-white px-5 py-2.5 text-sm font-semibold shadow-sm transition disabled:opacity-60"
            >
              {submitting ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" /> Analyzing Routes...
                </>
              ) : (
                <>
                  <Search className="w-4 h-4" /> Analyze 3 Routes
                </>
              )}
            </button>
          </div>
        </div>
      </form>

      {/* Error Alert */}
      {apiError && (
        <div className="rounded-2xl bg-red-50 border border-red-200 p-4 text-sm text-red-800 flex items-start gap-3">
          <AlertOctagon className="w-5 h-5 text-red-600 shrink-0 mt-0.5" />
          <div>
            <div className="font-bold">Route Analysis Error</div>
            <div className="mt-0.5">{apiError}</div>
          </div>
        </div>
      )}

      {/* Loading Skeleton */}
      {submitting && <PlannerResultsSkeleton />}

      {/* Empty State */}
      {!submitting && !analysis && !apiError && (
        <div className="bg-white rounded-2xl border border-dashed border-slate-300 p-10 text-center">
          <div className="mx-auto h-12 w-12 rounded-2xl bg-navy-50 text-navy flex items-center justify-center mb-3">
            <Search className="w-6 h-6" />
          </div>
          <h2 className="text-lg font-bold text-navy">Ready to Analyze a Freight Corridor</h2>
          <p className="text-sm text-slate-500 max-w-xl mx-auto mt-1">
            Enter your origin, destination, departure date/time, load weight, and checkpoint interval above.
            We will generate 3 alternative routes, match hourly weather forecasts to checkpoint ETAs, and recommend the safest corridor.
          </p>
        </div>
      )}

      {/* Analysis Results */}
      {!submitting && analysis && (
        <div className="space-y-6">
          {/* Demo Mode Disclosure Banner */}
          {analysis.is_demo && (
            <div className="rounded-2xl bg-amber-50 border-2 border-amber-300 px-5 py-3.5 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2.5 text-amber-900 text-sm">
                <FlaskConical className="w-5 h-5 text-amber-700 shrink-0" />
                <span>
                  <strong>DEMO MODE ACTIVE:</strong> Displaying clearly labelled sample route and forecast data. Not live meteorological conditions.
                </span>
              </div>
              <span className="font-mono text-xs font-bold text-amber-800 uppercase">
                {analysis.routing_provider} / {analysis.weather_provider}
              </span>
            </div>
          )}

          {/* Recommendation / Unsafe Banner */}
          {analysis.no_safe_route ? (
            <div className="rounded-2xl bg-red-950 text-white p-5 shadow-md flex items-start gap-3">
              <AlertOctagon className="w-6 h-6 text-red-300 shrink-0 mt-0.5" />
              <div>
                <h2 className="font-bold text-base">Unsafe Weather Warning</h2>
                <p className="text-sm text-red-100 mt-1">{analysis.recommendation_warning}</p>
              </div>
            </div>
          ) : (
            <div className="rounded-2xl bg-teal-50 border border-teal-200 p-4 flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-start gap-3">
                <CheckCircle2 className="w-5 h-5 text-tealbrand-dark shrink-0 mt-0.5" />
                <div>
                  <div className="text-sm font-bold text-navy">Safest Route Recommendation</div>
                  <p className="text-xs text-slate-700 mt-0.5">{analysis.recommendation_summary}</p>
                  {analysis.recommendation_warning && (
                    <p className="text-xs text-amber-800 font-medium mt-1 flex items-center gap-1">
                      <AlertTriangle className="w-3.5 h-3.5" />
                      {analysis.recommendation_warning}
                    </p>
                  )}
                </div>
              </div>
              <Link
                to={`/routes/${analysis.id}`}
                className="rounded-xl bg-navy text-white px-3.5 py-2 text-xs font-semibold hover:bg-navy-700 transition shrink-0"
              >
                Open Analytics Report
              </Link>
            </div>
          )}

          {/* 3-Route Comparison Cards */}
          <RouteComparisonCards
            searchId={analysis.id}
            routes={analysis.route_options}
            selectedRouteId={selectedRoute?.id ?? null}
            onSelectRoute={setSelectedRouteId}
          />

          {/* Interactive Map */}
          <InteractiveRouteMap
            originName={analysis.origin}
            originCoords={originMapCoords}
            destinationName={analysis.destination}
            destinationCoords={destMapCoords}
            routes={analysis.route_options}
            selectedRouteId={selectedRoute?.id ?? null}
            onSelectRoute={setSelectedRouteId}
            activeHeatmapFrame={activeHeatmapFrame}
            heatmapLoading={heatmapLoading}
            showHeatmap={showHeatmap}
            onToggleHeatmap={() => setShowHeatmap((s) => !s)}
          />

          {/* 0-48 Hour Forecast Heatmap Slider */}
          <ForecastHeatmapSlider
            frames={corridorWeather?.frames ?? []}
            offsetHours={offsetHours}
            onChangeOffset={setOffsetHours}
            loading={heatmapLoading}
            error={heatmapError}
            weatherProvider={corridorWeather?.weather_provider ?? analysis.weather_provider}
            isDemo={corridorWeather?.is_demo ?? analysis.is_demo}
            routeName={selectedRoute?.route_name}
          />

          {/* Checkpoint Analysis Table */}
          {selectedRoute && (
            <CheckpointTable
              checkpoints={selectedRoute.checkpoints}
              routeName={selectedRoute.route_name}
            />
          )}
        </div>
      )}
    </div>
  );
};
