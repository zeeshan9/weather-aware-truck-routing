export interface Checkpoint {
  lat: number;
  lon: number;
  mile: number;
  eta: string;
  level: number;
  reasons: string[];
  windMph: number;
  gustMph: number;
  rainInHr: number;
  snowInHr: number;
}

export interface Route {
  id: string;
  rank: number;
  distanceMiles: number;
  travelSeconds: number;
  trafficDelaySeconds: number;
  arrival: string;
  averageRisk: number;
  worstLevel: number;
  milesByLevel: number[];
  checkpoints: Checkpoint[];
  geometry: [number, number][];
}

export interface Heatmap {
  start: string;
  spacingMiles: number;
  points: { lat: number; lon: number; levels: number[] }[];
}

export interface Plan {
  origin: { label: string; lat: number; lon: number };
  destination: { label: string; lat: number; lon: number };
  departAt: string;
  loadLbs: number;
  intervalMiles: number;
  routes: Route[];
  recommendation: { routeId: string; reason: string; doNotTravel: boolean };
  heatmap: Heatmap;
  warnings: string[];
}

export interface PlanRequest {
  origin: string;
  destination: string;
  departAt: string;
  loadLbs: number;
  intervalMiles: number;
}
