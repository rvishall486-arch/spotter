import React, { useEffect } from 'react';
import {
  AlertTriangle,
  CloudRain,
  CloudSnow,
  Loader2,
  Pause,
  Play,
  Wind,
} from 'lucide-react';
import type { CorridorForecastFrame } from '../types/routing';
import { formatDateTime } from '../utils/risk';
import { RiskBadge } from './RiskBadge';

interface ForecastHeatmapSliderProps {
  frames: CorridorForecastFrame[];
  offsetHours: number;
  onChangeOffset: (hours: number) => void;
  loading: boolean;
  error: string | null;
  weatherProvider?: string;
  isDemo?: boolean;
  routeName?: string;
}

export const ForecastHeatmapSlider: React.FC<ForecastHeatmapSliderProps> = ({
  frames,
  offsetHours,
  onChangeOffset,
  loading,
  error,
  weatherProvider,
  isDemo,
  routeName,
}) => {
  const [playing, setPlaying] = React.useState(false);

  useEffect(() => {
    if (!playing || frames.length === 0) return;
    const timer = window.setInterval(() => {
      onChangeOffset(offsetHours >= 48 ? 0 : offsetHours + 1);
    }, 550);
    return () => window.clearInterval(timer);
  }, [playing, offsetHours, frames.length, onChangeOffset]);

  const activeFrame =
    frames.find((f) => f.offset_hours === offsetHours) || frames[0] || null;

  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="text-base font-bold text-navy">
              Corridor Weather Heatmap & 0–48 Hour Forecast Slider
            </h3>
            {isDemo && (
              <span className="rounded-full bg-amber-100 border border-amber-300 px-2.5 py-0.5 text-[11px] font-bold text-amber-800">
                DEMO SAMPLE FORECAST
              </span>
            )}
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            Synchronized with {routeName || 'selected route'} · Source:{' '}
            <span className="font-mono font-medium text-slate-700">
              {weatherProvider || 'loading...'}
            </span>
          </p>
        </div>

        <div className="flex items-center gap-2">
          {loading && (
            <span className="inline-flex items-center gap-1.5 text-xs text-tealbrand-dark font-medium">
              <Loader2 className="w-3.5 h-3.5 animate-spin" /> Updating corridor forecast...
            </span>
          )}
          <button
            type="button"
            disabled={frames.length === 0 || loading}
            onClick={() => setPlaying((p) => !p)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-navy text-white px-3 py-1.5 text-xs font-semibold hover:bg-navy-700 disabled:opacity-50 transition"
          >
            {playing ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
            {playing ? 'Pause Sweep' : 'Animate 48h'}
          </button>
        </div>
      </div>

      {error ? (
        <div className="rounded-xl bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-700 flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          {error}
        </div>
      ) : (
        <>
          {/* Slider bar */}
          <div className="bg-slate-50 rounded-xl p-4 border border-slate-200 mb-4">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
              <div className="text-xs font-semibold text-slate-700">
                Forecast Offset:{' '}
                <span className="font-mono text-sm text-navy font-bold">
                  +{offsetHours}h
                </span>{' '}
                from departure
              </div>
              {activeFrame && (
                <div className="text-xs font-medium text-slate-600">
                  Selected Forecast Time:{' '}
                  <span className="font-semibold text-slate-900">
                    {formatDateTime(activeFrame.forecast_time)}
                  </span>
                </div>
              )}
            </div>

            <input
              type="range"
              min={0}
              max={48}
              step={1}
              value={offsetHours}
              onChange={(e) => {
                setPlaying(false);
                onChangeOffset(Number(e.target.value));
              }}
              aria-label="0 to 48 hour weather forecast offset slider"
              className="w-full forecast-slider bg-gradient-to-r from-teal-200 via-amber-200 to-rose-200"
            />
            <div className="flex justify-between text-[11px] font-mono text-slate-500 mt-1.5">
              <span>0h (Departure)</span>
              <span>+12h</span>
              <span>+24h</span>
              <span>+36h</span>
              <span>+48h</span>
            </div>
          </div>

          {/* Active frame weather telemetry */}
          {activeFrame ? (
            activeFrame.forecast_available ? (
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                <div className="rounded-xl border border-slate-200 p-3 bg-slate-50/60">
                  <div className="text-[11px] font-semibold uppercase text-slate-500 flex items-center gap-1">
                    <Wind className="w-3.5 h-3.5 text-sky-600" /> Peak Corridor Wind
                  </div>
                  <div className="text-lg font-bold text-slate-900 mt-1">
                    {activeFrame.max_wind_speed?.toFixed(1) ?? '0.0'} mph
                  </div>
                  <div className="text-[11px] text-slate-500">
                    Avg {activeFrame.avg_wind_speed?.toFixed(1) ?? '0.0'} mph
                  </div>
                </div>

                <div className="rounded-xl border border-slate-200 p-3 bg-slate-50/60">
                  <div className="text-[11px] font-semibold uppercase text-slate-500 flex items-center gap-1">
                    <CloudRain className="w-3.5 h-3.5 text-blue-600" /> Peak Rainfall
                  </div>
                  <div className="text-lg font-bold text-slate-900 mt-1">
                    {activeFrame.max_rain_intensity?.toFixed(2) ?? '0.00'} in/hr
                  </div>
                  <div className="text-[11px] text-slate-500">Across corridor nodes</div>
                </div>

                <div className="rounded-xl border border-slate-200 p-3 bg-slate-50/60">
                  <div className="text-[11px] font-semibold uppercase text-slate-500 flex items-center gap-1">
                    <CloudSnow className="w-3.5 h-3.5 text-indigo-500" /> Peak Snowfall
                  </div>
                  <div className="text-lg font-bold text-slate-900 mt-1">
                    {activeFrame.max_snow_intensity?.toFixed(2) ?? '0.00'} in/hr
                  </div>
                  <div className="text-[11px] text-slate-500">Hourly rate</div>
                </div>

                <div className="rounded-xl border border-slate-200 p-3 bg-slate-50/60 flex flex-col justify-between">
                  <div className="text-[11px] font-semibold uppercase text-slate-500">
                    Overall Corridor Risk
                  </div>
                  <div className="mt-1">
                    <RiskBadge level={activeFrame.overall_risk} />
                  </div>
                  <div className="text-[11px] text-slate-500 mt-1">
                    {activeFrame.available_points}/{activeFrame.total_points} points covered
                  </div>
                </div>
              </div>
            ) : (
              <div className="rounded-xl bg-slate-100 border border-slate-300 px-4 py-3 text-sm text-slate-700 flex items-center gap-2.5">
                <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
                <span>
                  <strong>Forecast Unavailable at +{offsetHours}h:</strong> The weather provider
                  did not return hourly data for {formatDateTime(activeFrame.forecast_time)}. No
                  synthetic values were substituted.
                </span>
              </div>
            )
          ) : null}
        </>
      )}
    </div>
  );
};
