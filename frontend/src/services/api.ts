import axios from 'axios';
import type {
  AnalyzeRoutePayload,
  CorridorWeatherResponse,
  DashboardStats,
  GeocodeCandidate,
  HealthResponse,
  RouteSearchDetail,
  RouteSearchSummary,
} from '../types/routing';

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api';

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 45000,
  headers: {
    'Content-Type': 'application/json',
  },
});

export function extractApiError(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const data = err.response?.data as
      | { error?: string; detail?: string; details?: Record<string, string[]> }
      | undefined;
    if (data?.error) {
      if (data.details) {
        const firstField = Object.entries(data.details)[0];
        if (firstField) {
          const [key, msgs] = firstField;
          return `${data.error} (${key}: ${Array.isArray(msgs) ? msgs.join(', ') : msgs})`;
        }
      }
      return data.error;
    }
    if (data?.detail) return data.detail;
    if (err.code === 'ECONNABORTED') {
      return 'Request timed out while contacting routing or weather providers. Please try again.';
    }
    if (!err.response) {
      return `Unable to connect to the backend API (${API_BASE_URL}). Verify the backend server is running and CORS allows this origin.`;
    }
    return `Server error (${err.response.status}).`;
  }
  if (err instanceof Error) return err.message;
  return 'An unexpected error occurred.';
}

export async function fetchHealth(): Promise<HealthResponse> {
  const { data } = await api.get<HealthResponse>('/health/');
  return data;
}

export async function autocompleteLocation(
  query: string,
  demoMode = false
): Promise<{ results: GeocodeCandidate[]; is_demo: boolean; provider: string }> {
  const { data } = await api.get('/geocode/', {
    params: { q: query, demo_mode: demoMode },
  });
  return data;
}

export async function analyzeRoutes(
  payload: AnalyzeRoutePayload
): Promise<RouteSearchDetail> {
  const { data } = await api.post<RouteSearchDetail>('/routes/analyze/', payload, {
    timeout: 120000,
  });
  return data;
}

export async function fetchCorridorWeather(params: {
  route_option_id: number;
  offset_hours?: number;
  demo_mode?: boolean;
}): Promise<CorridorWeatherResponse> {
  const { data } = await api.post<CorridorWeatherResponse>('/routes/weather/', params, {
    timeout: 120000,
  });
  return data;
}

export async function fetchRouteHistory(page = 1): Promise<{
  count: number;
  next: string | null;
  previous: string | null;
  results: RouteSearchSummary[];
}> {
  const { data } = await api.get('/routes/history/', { params: { page } });
  return data;
}

export async function fetchRouteDetail(id: number): Promise<RouteSearchDetail> {
  const { data } = await api.get<RouteSearchDetail>(`/routes/${id}/`);
  return data;
}

export async function deleteRouteSearch(id: number): Promise<void> {
  await api.delete(`/routes/${id}/`);
}

export async function fetchDashboardStats(): Promise<DashboardStats> {
  const { data } = await api.get<DashboardStats>('/routes/stats/');
  return data;
}
