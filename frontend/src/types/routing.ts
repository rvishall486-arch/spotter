export type RiskLevel =
  | 'LOW'
  | 'MODERATE'
  | 'HIGH'
  | 'SEVERE'
  | 'NO_TRAVEL'
  | 'UNAVAILABLE';

export type RecommendationStatus = 'RECOMMENDED' | 'ALTERNATIVE' | 'UNSAFE';

export interface GeocodeCandidate {
  name: string;
  display_name: string;
  lat: number;
  lng: number;
}

export interface WeatherCheckpoint {
  id: number;
  checkpoint_number: number;
  location_name: string;
  latitude: number;
  longitude: number;
  distance_from_origin: number;
  segment_miles: number;
  estimated_arrival_time: string;
  wind_speed: number | null;
  rain_intensity: number | null;
  snow_intensity: number | null;
  temperature_f: number | null;
  weather_condition: string;
  forecast_available: boolean;
  forecast_source: string;
  forecast_note: string;
  risk_level: RiskLevel;
  risk_score: number;
  risk_explanation: string;
}

export interface RouteOption {
  id: number;
  route_index: number;
  route_name: string;
  distance: number;
  duration: number;
  eta: string;
  geometry: [number, number][];
  overall_risk: RiskLevel;
  average_risk_score: number;
  low_risk_miles: number;
  moderate_risk_miles: number;
  high_risk_miles: number;
  severe_risk_miles: number;
  no_travel_miles: number;
  unavailable_miles: number;
  no_travel_checkpoints: number;
  unavailable_checkpoints: number;
  recommendation_status: RecommendationStatus;
  recommendation_reason: string;
  is_recommended: boolean;
  checkpoint_count: number;
  checkpoints: WeatherCheckpoint[];
}

export interface RouteSearchDetail {
  id: number;
  origin: string;
  origin_lat: number;
  origin_lng: number;
  destination: string;
  destination_lat: number;
  destination_lng: number;
  departure_datetime: string;
  load_weight: number;
  checkpoint_interval: 10 | 25 | 50;
  routing_provider: string;
  weather_provider: string;
  is_demo: boolean;
  no_safe_route: boolean;
  recommendation_summary: string;
  recommendation_warning: string;
  created_at: string;
  route_options: RouteOption[];
}

export interface RouteOptionBrief {
  id: number;
  route_index: number;
  route_name: string;
  distance: number;
  duration: number;
  eta: string;
  overall_risk: RiskLevel;
  average_risk_score: number;
  severe_risk_miles: number;
  high_risk_miles: number;
  no_travel_checkpoints: number;
  recommendation_status: RecommendationStatus;
  is_recommended: boolean;
}

export interface RouteSearchSummary {
  id: number;
  origin: string;
  destination: string;
  departure_datetime: string;
  load_weight: number;
  checkpoint_interval: number;
  routing_provider: string;
  weather_provider: string;
  is_demo: boolean;
  no_safe_route: boolean;
  recommendation_summary: string;
  recommendation_warning: string;
  created_at: string;
  recommended_route: RouteOptionBrief | null;
  route_options: RouteOptionBrief[];
}

export interface AnalyzeRoutePayload {
  origin: string;
  origin_lat?: number | null;
  origin_lng?: number | null;
  destination: string;
  destination_lat?: number | null;
  destination_lng?: number | null;
  departure_datetime: string;
  load_weight: number;
  checkpoint_interval: 10 | 25 | 50;
  demo_mode?: boolean;
}

export interface CorridorHeatmapPoint {
  index: number;
  latitude: number;
  longitude: number;
  distance_from_origin: number;
  wind_speed: number | null;
  rain_intensity: number | null;
  snow_intensity: number | null;
  temperature_f: number | null;
  weather_condition: string;
  forecast_available: boolean;
  forecast_note: string;
  risk_level: RiskLevel;
  risk_score: number;
  risk_explanation: string;
}

export interface CorridorForecastFrame {
  offset_hours: number;
  forecast_time: string;
  forecast_available: boolean;
  available_points: number;
  total_points: number;
  overall_risk: RiskLevel;
  max_wind_speed: number | null;
  avg_wind_speed: number | null;
  max_rain_intensity: number | null;
  max_snow_intensity: number | null;
  points: CorridorHeatmapPoint[];
}

export interface CorridorWeatherResponse {
  route_option_id: number | null;
  departure_datetime: string;
  load_weight: number;
  weather_provider: string;
  is_demo: boolean;
  frames: CorridorForecastFrame[];
}

export interface DashboardStats {
  total_routes_analyzed: number;
  recommended_routes: number;
  routes_with_severe_weather: number;
  no_travel_alerts: number;
  average_trip_duration_minutes: number;
  risk_distribution: Record<RiskLevel, number>;
  weather_condition_summary: {
    avg_wind_speed_mph: number;
    avg_rain_in_hr: number;
    avg_snow_in_hr: number;
    top_conditions: { weather_condition: string; count: number }[];
  };
  recent_searches: RouteSearchSummary[];
}

export interface HealthResponse {
  status: string;
  database: string;
  routing_provider: string;
  weather_provider: string;
  demo_mode_forced: boolean;
  ors_configured: boolean;
  openweather_configured: boolean;
}
