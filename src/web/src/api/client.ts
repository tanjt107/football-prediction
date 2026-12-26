import type {
  MetaResponse,
  ResultMatch,
  ScheduleMatch,
  SimulationDetailResponse,
  SimulationSummary,
  TeamRatingRow,
} from '../types/api';

const API_BASE = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '');

async function getJson<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`);
  if (!res.ok) throw new Error(`API ${res.status}: ${res.statusText}`);
  return res.json() as Promise<T>;
}

export const api = {
  getMeta: () => getJson<MetaResponse>('/api/meta'),
  getSchedule: () => getJson<ScheduleMatch[]>('/api/schedule'),
  getResults: (startDate: string, endDate: string) =>
    getJson<ResultMatch[]>(`/api/results?start_date=${startDate}&end_date=${endDate}&limit=200`),
  getRatings: (type: 'Club' | 'International') =>
    getJson<TeamRatingRow[]>(`/api/ratings?type=${type}`),
  listSimulations: () => getJson<SimulationSummary[]>('/api/simulations'),
  getSimulation: (leagueKey: string) =>
    getJson<SimulationDetailResponse>(`/api/simulations/${encodeURIComponent(leagueKey)}`),
};
