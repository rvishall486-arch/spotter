import L from 'leaflet';
import type { CorridorHeatmapPoint, RiskLevel } from '../types/routing';

function riskBaseColor(pt: CorridorHeatmapPoint): string {
  if (!pt.forecast_available || pt.risk_level === 'UNAVAILABLE') {
    return '#94A3B8';
  }
  switch (pt.risk_level) {
    case 'NO_TRAVEL':
      return '#7F1D1D';
    case 'SEVERE':
      return '#DC2626';
    case 'HIGH':
      return '#F97316';
    case 'MODERATE':
      return '#EAB308';
    case 'LOW': {
      const wind = pt.wind_speed ?? 0;
      const rain = pt.rain_intensity ?? 0;
      const snow = pt.snow_intensity ?? 0;
      // Subtle intensity shift within LOW tier so breezy/damp zones stand out from calm clear sky
      if (wind >= 16 || rain >= 0.04 || snow >= 0.15) {
        return '#65A30D';
      }
      return '#16A34A';
    }
    default:
      return '#94A3B8';
  }
}

function riskRadiusMultiplier(level: RiskLevel): number {
  switch (level) {
    case 'NO_TRAVEL':
      return 1.6;
    case 'SEVERE':
      return 1.42;
    case 'HIGH':
      return 1.26;
    case 'MODERATE':
      return 1.12;
    case 'LOW':
      return 0.96;
    default:
      return 0.85;
  }
}

function hexToRgba(hex: string, alpha: number): string {
  const clean = hex.replace('#', '');
  const r = parseInt(clean.slice(0, 2), 16);
  const g = parseInt(clean.slice(2, 4), 16);
  const b = parseInt(clean.slice(4, 6), 16);
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

export class CorridorWeatherHeatmapLayer extends L.Layer {
  private canvas: HTMLCanvasElement | null = null;
  private offscreenOuter: HTMLCanvasElement | null = null;
  private offscreenInner: HTMLCanvasElement | null = null;
  private geometry: [number, number][] = [];
  private points: CorridorHeatmapPoint[] = [];
  private paneName: string;
  private rafId: number | null = null;

  constructor(
    geometry: [number, number][],
    points: CorridorHeatmapPoint[],
    paneName = 'weatherHeatmapPane'
  ) {
    super();
    this.geometry = geometry;
    this.points = points;
    this.paneName = paneName;
  }

  setData(geometry: [number, number][], points: CorridorHeatmapPoint[]): void {
    this.geometry = geometry;
    this.points = points;
    this.redraw();
  }

  private scheduleRedraw = (): void => {
    if (this.rafId !== null) return;
    this.rafId = window.requestAnimationFrame(() => {
      this.rafId = null;
      this.redraw();
    });
  };

  onAdd(map: L.Map): this {
    this._map = map;
    if (!this.canvas) {
      this.canvas = L.DomUtil.create('canvas', 'leaflet-layer') as HTMLCanvasElement;
      this.canvas.style.pointerEvents = 'none';
      this.canvas.style.position = 'absolute';
      this.canvas.style.top = '0';
      this.canvas.style.left = '0';
      this.offscreenOuter = document.createElement('canvas');
      this.offscreenInner = document.createElement('canvas');
    }

    const pane = map.getPane(this.paneName) || map.getPanes().overlayPane;
    pane.appendChild(this.canvas);

    map.on('move', this.scheduleRedraw, this);
    map.on('moveend zoomend viewreset resize', this.redraw, this);
    this.redraw();
    return this;
  }

  onRemove(map: L.Map): this {
    if (this.rafId !== null) {
      window.cancelAnimationFrame(this.rafId);
      this.rafId = null;
    }
    map.off('move', this.scheduleRedraw, this);
    map.off('moveend zoomend viewreset resize', this.redraw, this);
    if (this.canvas && this.canvas.parentNode) {
      this.canvas.parentNode.removeChild(this.canvas);
    }
    this._map = undefined as unknown as L.Map;
    return this;
  }

  redraw = (): void => {
    const map = this._map;
    const canvas = this.canvas;
    const outerCanvas = this.offscreenOuter;
    const innerCanvas = this.offscreenInner;
    if (!map || !canvas || !outerCanvas || !innerCanvas) return;

    const size = map.getSize();
    if (size.x <= 0 || size.y <= 0) return;

    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const width = Math.round(size.x * dpr);
    const height = Math.round(size.y * dpr);

    // Position canvas at current map top-left in layer coordinates
    const topLeft = map.containerPointToLayerPoint([0, 0]);
    L.DomUtil.setPosition(canvas, topLeft);

    canvas.width = width;
    canvas.height = height;
    canvas.style.width = `${size.x}px`;
    canvas.style.height = `${size.y}px`;

    outerCanvas.width = width;
    outerCanvas.height = height;
    innerCanvas.width = width;
    innerCanvas.height = height;

    const mainCtx = canvas.getContext('2d');
    const outerCtx = outerCanvas.getContext('2d');
    const innerCtx = innerCanvas.getContext('2d');
    if (!mainCtx || !outerCtx || !innerCtx) return;

    mainCtx.clearRect(0, 0, width, height);
    if (this.points.length === 0) return;

    outerCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
    innerCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
    mainCtx.setTransform(1, 0, 0, 1, 0, 0);

    const zoom = map.getZoom();
    const baseBandPx = Math.max(14, Math.min(34, (zoom - 2) * 4.2));

    // Project heat points
    const projectedHeat = this.points.map((pt) => {
      const p = map.latLngToContainerPoint([pt.latitude, pt.longitude]);
      return {
        x: p.x,
        y: p.y,
        color: riskBaseColor(pt),
        mult: riskRadiusMultiplier(pt.risk_level),
        available: pt.forecast_available,
      };
    });

    const findNearestColor = (lat: number, lng: number): { color: string; mult: number; available: boolean } => {
      let bestIdx = 0;
      let bestDistSq = Infinity;
      for (let i = 0; i < this.points.length; i += 1) {
        const dLat = lat - this.points[i].latitude;
        const dLng = lng - this.points[i].longitude;
        const distSq = dLat * dLat + dLng * dLng;
        if (distSq < bestDistSq) {
          bestDistSq = distSq;
          bestIdx = i;
        }
      }
      const pt = this.points[bestIdx];
      return {
        color: riskBaseColor(pt),
        mult: riskRadiusMultiplier(pt.risk_level),
        available: pt.forecast_available,
      };
    };

    // 1. Soft radial plumes onto outer buffer (no alpha stacking because buffer composites once)
    projectedHeat.forEach((hp) => {
      const radius = baseBandPx * 1.45 * hp.mult;
      const grad = outerCtx.createRadialGradient(hp.x, hp.y, radius * 0.12, hp.x, hp.y, radius);
      const edgeAlpha = hp.available ? 0.95 : 0.45;
      grad.addColorStop(0, hexToRgba(hp.color, edgeAlpha));
      grad.addColorStop(0.55, hexToRgba(hp.color, edgeAlpha * 0.55));
      grad.addColorStop(1, hexToRgba(hp.color, 0));

      outerCtx.fillStyle = grad;
      outerCtx.beginPath();
      outerCtx.arc(hp.x, hp.y, radius, 0, Math.PI * 2);
      outerCtx.fill();
    });

    // 2. Smooth gradient corridor ribbon along route geometry onto inner buffer
    if (this.geometry.length > 1) {
      const projectedRoute: { x: number; y: number; color: string; mult: number }[] = [];
      for (let i = 0; i < this.geometry.length; i += 1) {
        const [lat, lng] = this.geometry[i];
        const pt = map.latLngToContainerPoint([lat, lng]);
        const prev = projectedRoute[projectedRoute.length - 1];
        if (prev && i < this.geometry.length - 1) {
          const dx = pt.x - prev.x;
          const dy = pt.y - prev.y;
          if (dx * dx + dy * dy < 6.25) continue;
        }
        const meta = findNearestColor(lat, lng);
        projectedRoute.push({ x: pt.x, y: pt.y, color: meta.color, mult: meta.mult });
      }

      outerCtx.lineCap = 'round';
      outerCtx.lineJoin = 'round';
      innerCtx.lineCap = 'round';
      innerCtx.lineJoin = 'round';

      for (let i = 1; i < projectedRoute.length; i += 1) {
        const a = projectedRoute[i - 1];
        const b = projectedRoute[i];

        // Wide halo on outer buffer
        const outerGrad = outerCtx.createLinearGradient(a.x, a.y, b.x, b.y);
        outerGrad.addColorStop(0, hexToRgba(a.color, 0.72));
        outerGrad.addColorStop(1, hexToRgba(b.color, 0.72));
        outerCtx.strokeStyle = outerGrad;
        outerCtx.lineWidth = baseBandPx * 1.45 * ((a.mult + b.mult) * 0.5);
        outerCtx.beginPath();
        outerCtx.moveTo(a.x, a.y);
        outerCtx.lineTo(b.x, b.y);
        outerCtx.stroke();

        // Focused thermal ribbon on inner buffer
        const innerGrad = innerCtx.createLinearGradient(a.x, a.y, b.x, b.y);
        innerGrad.addColorStop(0, a.color);
        innerGrad.addColorStop(1, b.color);
        innerCtx.strokeStyle = innerGrad;
        innerCtx.lineWidth = baseBandPx * 0.82 * ((a.mult + b.mult) * 0.5);
        innerCtx.beginPath();
        innerCtx.moveTo(a.x, a.y);
        innerCtx.lineTo(b.x, b.y);
        innerCtx.stroke();
      }
    }

    // 3. Composite both buffers cleanly once so overlapping joints/circles never blotch
    mainCtx.save();
    mainCtx.globalAlpha = 0.28;
    mainCtx.drawImage(outerCanvas, 0, 0);
    mainCtx.globalAlpha = 0.42;
    mainCtx.drawImage(innerCanvas, 0, 0);
    mainCtx.restore();
  };
}
