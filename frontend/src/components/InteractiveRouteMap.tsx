import React, { useEffect, useMemo, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import {
  CheckCircle2,
  Eye,
  EyeOff,
  Flame,
  Layers,
  Maximize2,
  Minimize2,
  RotateCcw,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import type {
  CorridorForecastFrame,
  RiskLevel,
  RouteOption,
} from '../types/routing';
import {
  RISK_COLORS,
  RISK_LABELS,
  ROUTE_COLORS,
  formatDateTime,
  formatDuration,
} from '../utils/risk';
import { CorridorWeatherHeatmapLayer } from '../utils/corridorHeatmapLayer';

interface InteractiveRouteMapProps {
  originName: string;
  originCoords: [number, number];
  destinationName: string;
  destinationCoords: [number, number];
  routes: RouteOption[];
  selectedRouteId: number | null;
  onSelectRoute: (routeId: number) => void;
  activeHeatmapFrame: CorridorForecastFrame | null;
  heatmapLoading?: boolean;
  showHeatmap: boolean;
  onToggleHeatmap: () => void;
}

function heatGradientColor(level: RiskLevel): string {
  switch (level) {
    case 'NO_TRAVEL':
      return '#7F1D1D';
    case 'SEVERE':
      return '#DC2626';
    case 'HIGH':
      return '#F97316';
    case 'MODERATE':
      return '#EAB308';
    case 'LOW':
      return '#16A34A';
    default:
      return '#94A3B8';
  }
}

export const InteractiveRouteMap: React.FC<InteractiveRouteMapProps> = ({
  originName,
  originCoords,
  destinationName,
  destinationCoords,
  routes,
  selectedRouteId,
  onSelectRoute,
  activeHeatmapFrame,
  heatmapLoading = false,
  showHeatmap,
  onToggleHeatmap,
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<L.Map | null>(null);
  const routeLayersRef = useRef<Record<number, L.LayerGroup>>({});
  const checkpointLayerRef = useRef<L.LayerGroup | null>(null);
  const heatmapCanvasRef = useRef<CorridorWeatherHeatmapLayer | null>(null);
  const heatmapNodesLayerRef = useRef<L.LayerGroup | null>(null);
  const endpointLayerRef = useRef<L.LayerGroup | null>(null);
  const lastFittedKeyRef = useRef<string>('');

  const [visibleRoutes, setVisibleRoutes] = useState<Record<number, boolean>>({});
  const [showCheckpoints, setShowCheckpoints] = useState(true);
  const [isFullscreen, setIsFullscreen] = useState(false);

  const originLat = originCoords[0];
  const originLng = originCoords[1];
  const destLat = destinationCoords[0];
  const destLng = destinationCoords[1];
  const routeIdsKey = useMemo(() => routes.map((r) => r.id).join(','), [routes]);

  // Sync visibleRoutes when routes array changes
  useEffect(() => {
    const init: Record<number, boolean> = {};
    routes.forEach((r) => {
      init[r.id] = true;
    });
    setVisibleRoutes(init);
  }, [routes]);

  const selectedRoute = useMemo(
    () => routes.find((r) => r.id === selectedRouteId) || routes[0] || null,
    [routes, selectedRouteId]
  );

  const recommendedRoute = useMemo(
    () => routes.find((r) => r.is_recommended) || null,
    [routes]
  );

  // Initialize Leaflet map once
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      zoomControl: false,
      preferCanvas: true,
    }).setView([originLat, originLng], 6);

    // Custom panes: heatmap canvas (350) < interactive heat nodes (380) < routes (400) < checkpoints (450)
    const heatPane = map.createPane('weatherHeatmapPane');
    heatPane.style.zIndex = '350';
    heatPane.style.pointerEvents = 'none';
    heatPane.style.opacity = '0.92';

    const heatNodesPane = map.createPane('heatmapNodesPane');
    heatNodesPane.style.zIndex = '380';

    const cpPane = map.createPane('checkpointPane');
    cpPane.style.zIndex = '450';

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 18,
    }).addTo(map);

    heatmapCanvasRef.current = new CorridorWeatherHeatmapLayer([], [], 'weatherHeatmapPane').addTo(map);
    heatmapNodesLayerRef.current = L.layerGroup().addTo(map);
    checkpointLayerRef.current = L.layerGroup().addTo(map);
    endpointLayerRef.current = L.layerGroup().addTo(map);

    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
      heatmapCanvasRef.current = null;
    };
  }, []);

  // Recalculate size when fullscreen toggles
  useEffect(() => {
    if (mapRef.current) {
      window.setTimeout(() => {
        mapRef.current?.invalidateSize();
        heatmapCanvasRef.current?.redraw();
      }, 150);
    }
  }, [isFullscreen]);

  // Draw origin & destination pins; fit bounds only when coordinates or route set actually changes
  useEffect(() => {
    const map = mapRef.current;
    const epLayer = endpointLayerRef.current;
    if (!map || !epLayer) return;

    epLayer.clearLayers();

    const makePin = (color: string, label: string) =>
      L.divIcon({
        className: 'custom-endpoint-pin',
        html: `<div style="display:flex;align-items:center;gap:4px;transform:translate(-50%,-100%);">
          <div style="background:${color};color:#fff;font-weight:700;font-size:11px;padding:4px 9px;border-radius:9999px;border:2px solid #fff;box-shadow:0 3px 10px rgba(0,0,0,0.3);white-space:nowrap;">${label}</div>
        </div>`,
        iconSize: [0, 0],
      });

    L.marker([originLat, originLng], { icon: makePin('#102A43', `Origin: ${originName}`) })
      .bindPopup(`<strong>Origin</strong><br/>${originName}`)
      .addTo(epLayer);

    L.marker([destLat, destLng], { icon: makePin('#0D9488', `Dest: ${destinationName}`) })
      .bindPopup(`<strong>Destination</strong><br/>${destinationName}`)
      .addTo(epLayer);

    const viewportKey = `${originLat},${originLng}|${destLat},${destLng}|${routeIdsKey}`;
    if (lastFittedKeyRef.current !== viewportKey) {
      lastFittedKeyRef.current = viewportKey;
      fitAllRoutes();
    }
  }, [originLat, originLng, destLat, destLng, originName, destinationName, routeIdsKey]);

  const fitAllRoutes = () => {
    const map = mapRef.current;
    if (!map) return;
    const allCoords: [number, number][] = [
      [originLat, originLng],
      [destLat, destLng],
    ];
    routes.forEach((r) => {
      r.geometry.forEach((pt) => allCoords.push(pt));
    });
    if (allCoords.length > 1) {
      const bounds = L.latLngBounds(allCoords);
      map.fitBounds(bounds, { padding: [45, 45], maxZoom: 12 });
    }
  };

  // Draw 3 route polylines
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    Object.values(routeLayersRef.current).forEach((grp) => {
      map.removeLayer(grp);
    });
    routeLayersRef.current = {};

    // Draw unselected routes first so the selected route always renders on top
    const orderedRoutes = [...routes].sort((a, b) => {
      if (a.id === selectedRoute?.id) return 1;
      if (b.id === selectedRoute?.id) return -1;
      return a.route_index - b.route_index;
    });

    orderedRoutes.forEach((route) => {
      const grp = L.layerGroup();
      const color = ROUTE_COLORS[route.route_index] || '#0D9488';
      const isSelected = route.id === selectedRoute?.id;
      const isVisible = visibleRoutes[route.id] !== false;

      if (isVisible && route.geometry.length > 1) {
        // White halo casing for selected route
        if (isSelected) {
          L.polyline(route.geometry, {
            color: '#FFFFFF',
            weight: 9.5,
            opacity: 0.92,
          }).addTo(grp);
        }

        const line = L.polyline(route.geometry, {
          color,
          weight: isSelected ? 5.5 : 4,
          opacity: isSelected ? 0.96 : 0.78,
          dashArray: route.recommendation_status === 'UNSAFE' ? '8 6' : undefined,
        });

        line.bindPopup(
          `<div style="min-width:200px;font-size:12px;">
            <div style="font-weight:700;color:#102A43;margin-bottom:4px;">${route.route_name}</div>
            <div>Distance: <b>${route.distance.toFixed(1)} mi</b></div>
            <div>Est. Duration: <b>${formatDuration(route.duration)}</b></div>
            <div>ETA: <b>${formatDateTime(route.eta)}</b></div>
            <div>Overall Risk: <b>${RISK_LABELS[route.overall_risk]}</b></div>
          </div>`
        );

        line.on('click', () => onSelectRoute(route.id));
        line.addTo(grp);
      }

      grp.addTo(map);
      routeLayersRef.current[route.id] = grp;
    });
  }, [routes, selectedRoute, visibleRoutes]);

  // Draw weather checkpoint markers for the selected route
  useEffect(() => {
    const cpLayer = checkpointLayerRef.current;
    if (!cpLayer) return;
    cpLayer.clearLayers();

    if (!showCheckpoints || !selectedRoute || visibleRoutes[selectedRoute.id] === false) {
      return;
    }

    selectedRoute.checkpoints.forEach((cp) => {
      const color = RISK_COLORS[cp.risk_level];
      const marker = L.circleMarker([cp.latitude, cp.longitude], {
        pane: 'checkpointPane',
        radius: cp.risk_level === 'NO_TRAVEL' || cp.risk_level === 'SEVERE' ? 8.5 : 7,
        fillColor: color,
        color: '#FFFFFF',
        weight: 2,
        opacity: 1,
        fillOpacity: 0.95,
      });

      const weatherBlock = cp.forecast_available
        ? `<div style="display:grid;grid-template-columns:1fr 1fr;gap:4px 10px;margin:6px 0;">
             <div>Wind: <b>${cp.wind_speed?.toFixed(1)} mph</b></div>
             <div>Rain: <b>${cp.rain_intensity?.toFixed(2)} in/hr</b></div>
             <div>Snow: <b>${cp.snow_intensity?.toFixed(2)} in/hr</b></div>
             <div>Temp: <b>${cp.temperature_f !== null ? `${cp.temperature_f.toFixed(0)}°F` : 'N/A'}</b></div>
           </div>`
        : `<div style="margin:6px 0;padding:4px 6px;background:#F1F5F9;border-radius:6px;color:#475569;">
             <b>Forecast Unavailable</b>: ${cp.forecast_note || 'No forecast data for ETA.'}
           </div>`;

      marker.bindPopup(
        `<div style="min-width:235px;font-size:12px;line-height:1.45;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
            <span style="font-weight:700;color:#102A43;">CP #${cp.checkpoint_number} · ${cp.location_name}</span>
          </div>
          <div style="color:#475569;margin-bottom:4px;">
            Distance: <b>${cp.distance_from_origin.toFixed(1)} mi</b> · ETA: <b>${formatDateTime(cp.estimated_arrival_time)}</b>
          </div>
          ${weatherBlock}
          <div style="margin-top:4px;padding:5px 7px;border-radius:6px;background:${color}18;border-left:3px solid ${color};">
            <div style="font-weight:700;color:${color};">${RISK_LABELS[cp.risk_level]}</div>
            <div style="color:#1E293B;margin-top:2px;">${cp.risk_explanation}</div>
          </div>
        </div>`
      );

      marker.addTo(cpLayer);
    });
  }, [selectedRoute, showCheckpoints, visibleRoutes]);

  // Draw synchronized smooth canvas corridor weather heatmap + interactive forecast nodes
  useEffect(() => {
    const heatCanvas = heatmapCanvasRef.current;
    const nodesLayer = heatmapNodesLayerRef.current;
    if (!heatCanvas || !nodesLayer) return;

    nodesLayer.clearLayers();

    if (
      !showHeatmap ||
      !activeHeatmapFrame ||
      !selectedRoute ||
      visibleRoutes[selectedRoute.id] === false ||
      activeHeatmapFrame.points.length === 0
    ) {
      heatCanvas.setData([], []);
      return;
    }

    const heatPoints = activeHeatmapFrame.points;
    heatCanvas.setData(selectedRoute.geometry, heatPoints);

    // Interactive forecast node rings (distinct from solid ETA checkpoints)
    heatPoints.forEach((pt) => {
      const color = heatGradientColor(pt.risk_level);
      const node = L.circleMarker([pt.latitude, pt.longitude], {
        pane: 'heatmapNodesPane',
        radius: 5,
        color,
        weight: 1.5,
        opacity: 0.75,
        fillColor: color,
        fillOpacity: pt.forecast_available ? 0.35 : 0.18,
      });

      const windText =
        pt.forecast_available && pt.wind_speed !== null ? `${pt.wind_speed.toFixed(1)} mph` : 'N/A';
      const rainText =
        pt.forecast_available && pt.rain_intensity !== null ? `${pt.rain_intensity.toFixed(2)} in/hr` : 'N/A';
      const snowText =
        pt.forecast_available && pt.snow_intensity !== null ? `${pt.snow_intensity.toFixed(2)} in/hr` : 'N/A';

      node.bindTooltip(
        `+${activeHeatmapFrame.offset_hours}h · ${pt.distance_from_origin.toFixed(0)} mi · Wind ${windText} · ${RISK_LABELS[pt.risk_level]}`,
        { direction: 'top', opacity: 0.95 }
      );

      node.bindPopup(
        `<div style="min-width:225px;font-size:12px;line-height:1.45;">
          <div style="font-weight:700;color:#102A43;margin-bottom:3px;">
            Heatmap Node #${pt.index} (+${activeHeatmapFrame.offset_hours}h Forecast)
          </div>
          <div style="color:#475569;margin-bottom:5px;">
            ${pt.distance_from_origin.toFixed(1)} mi · ${formatDateTime(activeHeatmapFrame.forecast_time)}
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:4px 10px;margin:4px 0;">
            <div>Wind: <b>${windText}</b></div>
            <div>Rain: <b>${rainText}</b></div>
            <div>Snow: <b>${snowText}</b></div>
            <div>Temp: <b>${pt.temperature_f !== null ? `${pt.temperature_f.toFixed(0)}°F` : 'N/A'}</b></div>
          </div>
          <div style="margin-top:4px;padding:5px 7px;border-radius:6px;background:${color}18;border-left:3px solid ${color};">
            <div style="font-weight:700;color:${color};">${RISK_LABELS[pt.risk_level]}</div>
            <div style="color:#1E293B;margin-top:2px;">${pt.risk_explanation}</div>
          </div>
        </div>`
      );

      node.on('mouseover', () => {
        node.setStyle({ radius: 7.5, fillOpacity: 0.75, weight: 2 });
      });
      node.on('mouseout', () => {
        node.setStyle({ radius: 5, fillOpacity: pt.forecast_available ? 0.35 : 0.18, weight: 1.5 });
      });

      node.addTo(nodesLayer);
    });
  }, [activeHeatmapFrame, showHeatmap, selectedRoute, visibleRoutes]);

  const toggleRouteVisibility = (routeId: number) => {
    setVisibleRoutes((prev) => ({ ...prev, [routeId]: !(prev[routeId] !== false) }));
  };

  return (
    <div
      className={`bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden flex flex-col ${
        isFullscreen ? 'fixed inset-3 z-50 shadow-2xl' : 'relative'
      }`}
    >
      {/* Map Header & Controls */}
      <div className="px-4 py-3 border-b border-slate-200 bg-slate-50/80 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5 flex-wrap">
          <span className="text-xs font-bold uppercase tracking-wider text-navy flex items-center gap-1.5">
            <Layers className="w-4 h-4 text-tealbrand" /> Interactive Corridor Map
          </span>

          {/* Route visibility toggles */}
          <div className="flex items-center gap-1.5 flex-wrap">
            {routes.map((r) => {
              const color = ROUTE_COLORS[r.route_index] || '#0D9488';
              const active = visibleRoutes[r.id] !== false;
              return (
                <button
                  key={r.id}
                  type="button"
                  onClick={() => toggleRouteVisibility(r.id)}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-medium border transition ${
                    active
                      ? 'bg-white border-slate-300 text-slate-800 shadow-xs'
                      : 'bg-slate-100 border-slate-200 text-slate-400 line-through'
                  }`}
                >
                  <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: color }} />
                  Route {r.route_index}
                  {active ? <Eye className="w-3 h-3" /> : <EyeOff className="w-3 h-3" />}
                </button>
              );
            })}
          </div>
        </div>

        {/* Map action controls */}
        <div className="flex items-center gap-1.5 flex-wrap">
          {recommendedRoute && (
            <button
              type="button"
              onClick={() => {
                setVisibleRoutes((prev) => ({ ...prev, [recommendedRoute.id]: true }));
                onSelectRoute(recommendedRoute.id);
              }}
              className="inline-flex items-center gap-1 rounded-lg bg-tealbrand/10 hover:bg-tealbrand/20 text-tealbrand-dark px-2.5 py-1.5 text-xs font-semibold transition"
            >
              <CheckCircle2 className="w-3.5 h-3.5" /> Select Recommended
            </button>
          )}

          <button
            type="button"
            onClick={() => setShowCheckpoints((s) => !s)}
            className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-semibold border transition ${
              showCheckpoints
                ? 'bg-navy text-white border-navy'
                : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-100'
            }`}
          >
            {showCheckpoints ? 'Checkpoints On' : 'Checkpoints Off'}
          </button>

          <button
            type="button"
            onClick={onToggleHeatmap}
            className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-semibold border transition ${
              showHeatmap
                ? 'bg-orange-600 text-white border-orange-600'
                : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-100'
            }`}
          >
            <Flame className="w-3.5 h-3.5" /> {showHeatmap ? 'Heatmap On' : 'Heatmap Off'}
          </button>

          <div className="flex items-center border border-slate-300 rounded-lg bg-white overflow-hidden">
            <button
              type="button"
              title="Zoom In"
              onClick={() => mapRef.current?.zoomIn()}
              className="p-1.5 hover:bg-slate-100 text-slate-700 border-r border-slate-200"
            >
              <ZoomIn className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              title="Zoom Out"
              onClick={() => mapRef.current?.zoomOut()}
              className="p-1.5 hover:bg-slate-100 text-slate-700 border-r border-slate-200"
            >
              <ZoomOut className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              title="Reset Map View"
              onClick={fitAllRoutes}
              className="p-1.5 hover:bg-slate-100 text-slate-700 border-r border-slate-200"
            >
              <RotateCcw className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              title={isFullscreen ? 'Exit Fullscreen' : 'Fullscreen Map'}
              onClick={() => setIsFullscreen((f) => !f)}
              className="p-1.5 hover:bg-slate-100 text-slate-700"
            >
              {isFullscreen ? (
                <Minimize2 className="w-3.5 h-3.5" />
              ) : (
                <Maximize2 className="w-3.5 h-3.5" />
              )}
            </button>
          </div>
        </div>
      </div>

        {/* Map Viewport */}
      <div className={`relative w-full ${isFullscreen ? 'flex-1' : 'h-[540px]'}`}>
        <div ref={containerRef} className="h-full w-full" />

        {/* Heatmap Active Frame HUD */}
        {showHeatmap && (
          <div className="absolute top-3 left-3 z-[400] bg-white/95 backdrop-blur-sm rounded-xl border border-slate-200 shadow-lg px-3 py-2 text-[11px] max-w-xs">
            <div className="flex items-center gap-1.5 font-bold text-orange-700">
              <Flame className="w-3.5 h-3.5" />
              {heatmapLoading
                ? 'Loading Corridor Heatmap...'
                : activeHeatmapFrame
                ? `Weather Heatmap · +${activeHeatmapFrame.offset_hours}h`
                : 'Weather Heatmap Active'}
            </div>
            {!heatmapLoading && activeHeatmapFrame && (
              <div className="text-slate-600 mt-0.5">
                {formatDateTime(activeHeatmapFrame.forecast_time)} · Peak{' '}
                <b>{activeHeatmapFrame.max_wind_speed?.toFixed(1) ?? '0.0'} mph</b> ·{' '}
                <b>{RISK_LABELS[activeHeatmapFrame.overall_risk]}</b>
              </div>
            )}
          </div>
        )}

        {/* Legend Overlay */}
        <div className="absolute bottom-3 left-3 z-[400] bg-white/95 backdrop-blur-sm rounded-xl border border-slate-200 shadow-lg px-3 py-2 text-[11px]">
          <div className="font-bold text-slate-700 mb-1">Risk & Heatmap Legend</div>
          <div className="flex flex-wrap items-center gap-2.5">
            {(['LOW', 'MODERATE', 'HIGH', 'SEVERE', 'NO_TRAVEL'] as RiskLevel[]).map((lvl) => (
              <span key={lvl} className="inline-flex items-center gap-1 text-slate-700">
                <span
                  className="h-2.5 w-2.5 rounded-full border border-white shadow-xs"
                  style={{ backgroundColor: RISK_COLORS[lvl] }}
                />
                {RISK_LABELS[lvl].replace(' Risk', '')}
              </span>
            ))}
          </div>
        </div>

        {/* Selected Route HUD */}
        {selectedRoute && (
          <div className="hidden sm:block absolute top-3 right-3 z-[400] bg-navy/95 border border-white/15 text-white backdrop-blur-sm rounded-xl shadow-lg px-3.5 py-2.5 text-xs max-w-xs">
            <div className="font-bold text-teal-300">{selectedRoute.route_name}</div>
            <div className="mt-1 flex items-center gap-3 text-slate-200">
              <span>{selectedRoute.distance.toFixed(1)} mi</span>
              <span>·</span>
              <span>{formatDuration(selectedRoute.duration)}</span>
              <span>·</span>
              <span>ETA {formatDateTime(selectedRoute.eta)}</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
