/**
 * Centralized API client for the HazardSense FastAPI backend.
 *
 * Enabled only when VITE_API_URL is set (e.g. http://localhost:8000).
 * When disabled, the app runs in local demo mode using src/data/initialData.ts.
 */

export const API_BASE: string = (import.meta.env.VITE_API_URL || '').replace(/\/+$/, '');
export const API_ENABLED = API_BASE.length > 0;
export const API_PREFIX = `${API_BASE}/api/v1`;

const ACCESS_KEY = 'hs_access_token';
const REFRESH_KEY = 'hs_refresh_token';

export function getAccessToken(): string | null {
  try {
    return localStorage.getItem(ACCESS_KEY);
  } catch {
    return null;
  }
}

export function getRefreshToken(): string | null {
  try {
    return localStorage.getItem(REFRESH_KEY);
  } catch {
    return null;
  }
}

export function setTokens(access: string, refresh: string) {
  try {
    localStorage.setItem(ACCESS_KEY, access);
    localStorage.setItem(REFRESH_KEY, refresh);
  } catch {
    // storage unavailable
  }
}

export function clearTokens() {
  try {
    localStorage.removeItem(ACCESS_KEY);
    localStorage.removeItem(REFRESH_KEY);
  } catch {
    // ignore
  }
}

export class ApiError extends Error {
  status: number;
  code: string;
  constructor(status: number, message: string, code = 'error') {
    super(message);
    this.status = status;
    this.code = code;
  }
}

let refreshing: Promise<boolean> | null = null;

async function tryRefresh(): Promise<boolean> {
  const refresh = getRefreshToken();
  if (!refresh) return false;
  try {
    const res = await fetch(`${API_PREFIX}/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: refresh }),
    });
    if (!res.ok) return false;
    const data = await res.json();
    setTokens(data.access_token, data.refresh_token);
    return true;
  } catch {
    return false;
  }
}

async function rawRequest(path: string, options: RequestInit = {}, retry = true): Promise<Response> {
  const token = getAccessToken();
  const headers = new Headers(options.headers || {});
  if (token) headers.set('Authorization', `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  const res = await fetch(`${API_PREFIX}${path}`, { ...options, headers });
  if (res.status === 401 && retry && !path.startsWith('/auth/')) {
    if (!refreshing) refreshing = tryRefresh();
    const ok = await refreshing;
    refreshing = null;
    if (ok) return rawRequest(path, options, false);
    clearTokens();
  }
  return res;
}

export async function api<T = unknown>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const res = await rawRequest(path, options);
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    let code = 'error';
    try {
      const body = await res.json();
      detail = body.detail || detail;
      code = body.code || code;
    } catch {
      // non-JSON error body
    }
    throw new ApiError(res.status, detail, code);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export function fileUrl(storedPath: string | null | undefined): string | null {
  if (!storedPath) return null;
  const token = getAccessToken() || '';
  return `${API_PREFIX}/files/${storedPath}?token=${encodeURIComponent(token)}`;
}

// ---------- Typed endpoint helpers ----------

export interface BackendUser {
  id: string;
  full_name: string;
  name_ar: string | null;
  email: string;
  role: { id: string; name: string; description: string | null } | null;
  site_id: string | null;
  department: string | null;
  is_active: boolean;
  created_at: string;
}

export interface BackendAlert {
  id: string;
  incident_id: string | null;
  title: string;
  title_ar: string | null;
  message: string | null;
  category: string | null;
  severity: string;
  confidence: number | null;
  location: string | null;
  location_ar: string | null;
  snapshot_path: string | null;
  status: string;
  created_at: string;
  time_ago: string;
}

export interface BackendIncident {
  id: string;
  incident_type: string;
  severity: string;
  status: string;
  camera_id: string | null;
  site_id: string | null;
  alert_id: string | null;
  description: string | null;
  location: string | null;
  location_ar: string | null;
  confidence_score: number | null;
  assigned_to: string | null;
  assignee_name: string | null;
  snapshot_path: string | null;
  video_clip_path: string | null;
  detected_at: string | null;
  acknowledged_at: string | null;
  resolved_at: string | null;
  model_version: string | null;
  source: string;
  created_at: string;
  updated_at: string;
  camera_name: string | null;
  site_name: string | null;
}

export interface BackendRule {
  id: string;
  name: string;
  name_ar: string | null;
  description: string | null;
  detection_type: string;
  severity: string;
  confidence_threshold: number;
  confirmation_frames: number;
  cooldown_seconds: number;
  is_active: boolean;
  site_id: string | null;
  camera_id: string | null;
  created_at: string;
}

export interface BackendZone {
  id: string;
  name: string;
  name_ar: string | null;
  camera_id: string | null;
  site_id: string | null;
  polygon_coordinates: { x: number; y: number }[] | null;
  zone_type: string;
  color: string | null;
  description: string | null;
  is_active: boolean;
  created_at: string;
}

export interface BackendCamera {
  id: string;
  name: string;
  location: string | null;
  area: string | null;
  site_id: string | null;
  camera_type: string;
  assigned_zone: string | null;
  status: string;
  last_seen: string | null;
  is_active: boolean;
  created_at: string;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface AnalyticsDay {
  date: string;
  incidents: number;
  by_type: { helmet: number; vest: number; zone: number; fall: number; fire: number; other: number };
  ppe_compliance_pct: number | null;
}

export const endpoints = {
  login: (email: string, password: string) =>
    api<{ access_token: string; refresh_token: string; user: BackendUser }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),
  me: () => api<BackendUser>('/auth/me'),
  logout: (refreshToken: string) =>
    api('/auth/logout', { method: 'POST', body: JSON.stringify({ refresh_token: refreshToken }) }),

  listAlerts: (params = '') => api<Page<BackendAlert>>(`/alerts${params}`),
  acknowledgeAlert: (id: string) =>
    api<BackendAlert>(`/alerts/${id}/acknowledge`, { method: 'PATCH' }),
  resolveAlert: (id: string) => api<BackendAlert>(`/alerts/${id}/resolve`, { method: 'PATCH' }),
  escalateAlert: (id: string) =>
    api<{ incident_id: string; created: boolean }>(`/alerts/${id}/escalate`, { method: 'POST' }),
  createAlert: (payload: Record<string, unknown>) =>
    api<BackendAlert>('/alerts', { method: 'POST', body: JSON.stringify(payload) }),

  listIncidents: (params = '') => api<Page<BackendIncident>>(`/incidents${params}`),
  createIncident: (payload: Record<string, unknown>) =>
    api<BackendIncident>('/incidents', { method: 'POST', body: JSON.stringify(payload) }),
  updateIncident: (id: string, payload: Record<string, unknown>) =>
    api<BackendIncident>(`/incidents/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  updateIncidentStatus: (id: string, status: string) =>
    api<BackendIncident>(`/incidents/${id}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    }),
  assignIncident: (id: string, userId: string | null) =>
    api<BackendIncident>(`/incidents/${id}/assign`, {
      method: 'PATCH',
      body: JSON.stringify({ user_id: userId }),
    }),
  addIncidentComment: (id: string, comment: string) =>
    api(`/incidents/${id}/comments`, { method: 'POST', body: JSON.stringify({ comment }) }),
  incidentHistory: (id: string) => api<unknown[]>(`/incidents/${id}/history`),
  incidentEvidence: (id: string) => api<Record<string, unknown>>(`/incidents/${id}/evidence`),
  exportIncidentsCsv: async (params = ''): Promise<Blob> => {
    const res = await rawRequest(`/incidents/export${params}`);
    if (!res.ok) throw new ApiError(res.status, 'Export failed');
    return res.blob();
  },

  listRules: () => api<Page<BackendRule>>('/rules?page_size=200'),
  createRule: (payload: Record<string, unknown>) =>
    api<BackendRule>('/rules', { method: 'POST', body: JSON.stringify(payload) }),
  updateRule: (id: string, payload: Record<string, unknown>) =>
    api<BackendRule>(`/rules/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),
  deleteRule: (id: string) => api(`/rules/${id}`, { method: 'DELETE' }),

  listZones: () => api<Page<BackendZone>>('/zones?page_size=200'),
  createZone: (payload: Record<string, unknown>) =>
    api<BackendZone>('/zones', { method: 'POST', body: JSON.stringify(payload) }),
  updateZone: (id: string, payload: Record<string, unknown>) =>
    api<BackendZone>(`/zones/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),
  deleteZone: (id: string) => api(`/zones/${id}`, { method: 'DELETE' }),

  listCameras: (params = '') => api<Page<BackendCamera>>(`/cameras${params}`),
  cameraStatus: (id: string) =>
    api<{ status: string; last_seen: string | null; checked_at: string; detail: string | null }>(
      `/cameras/${id}/status`
    ),

  listNotifications: (params = '') =>
    api<Page<{ id: string; title: string; message: string | null; severity: string; incident_id: string | null; is_read: boolean; created_at: string }>>(
      `/notifications${params}`
    ),
  markNotificationRead: (id: string) =>
    api(`/notifications/${id}/read`, { method: 'PATCH' }),
  markAllNotificationsRead: () => api('/notifications/read-all', { method: 'PATCH' }),

  listUsers: (params = '') => api<Page<BackendUser>>(`/users${params}`),
  listRoles: () => api<{ id: string; name: string }[]>('/users/roles'),

  analyticsTrends: (days: number) =>
    api<{ days: number; series: AnalyticsDay[] }>(`/analytics/trends?days=${days}`),
  analyticsOverview: (days = 30) => api<Record<string, unknown>>(`/analytics/overview?days=${days}`),

  uploadVideo: (file: File, opts?: { cameraId?: string; runAnalysis?: boolean }) => {
    const form = new FormData();
    form.append('file', file);
    if (opts?.cameraId) form.append('camera_id', opts.cameraId);
    form.append('run_analysis', String(opts?.runAnalysis ?? true));
    return api<{
      id: string;
      original_filename: string;
      status: string;
      duration_sec: number | null;
      size_bytes: number;
      created_at: string;
    }>('/uploads/videos', { method: 'POST', body: form });
  },
  listUploads: () =>
    api<Page<{ id: string; original_filename: string; status: string; duration_sec: number | null; stored_path?: string; created_at: string }>>(
      '/uploads?page_size=100'
    ),
  uploadSnapshot: async (dataUrl: string): Promise<string | null> => {
    try {
      const blob = await (await fetch(dataUrl)).blob();
      const form = new FormData();
      form.append('file', blob, 'snapshot.jpg');
      const res = await rawRequest('/files/snapshots', { method: 'POST', body: form });
      if (!res.ok) return null;
      const data = await res.json();
      return data.path as string;
    } catch {
      return null;
    }
  },

  processUpload: (id: string) =>
    api<{
      id: string;
      status: string;
      detections_count: number;
      duration_sec: number | null;
      error: string | null;
    }>(`/uploads/${id}/process`, { method: 'POST' }),
  listDetections: (uploadId: string) =>
    api<Page<{
      id: string;
      detection_type: string;
      class_name: string | null;
      confidence: number;
      bounding_box: { video_timestamp_sec?: number } | null;
      timestamp: string;
    }>>(`/detections?upload_id=${encodeURIComponent(uploadId)}&page_size=200`),

  createConference: (payload: { incident_id?: string; participant_ids?: string[]; provider?: string }) =>
    api<{ id: string; status: string; external_room_id: string | null }>('/conferences', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  joinConference: (id: string) =>
    api(`/conferences/${id}/join`, { method: 'POST' }),
  endConference: (id: string) =>
    api(`/conferences/${id}/end`, { method: 'POST' }),
  conferenceMessages: (id: string) =>
    api<{ id: string; user_id: string; author_name: string | null; text: string; created_at: string }[]>(
      `/conferences/${id}/messages`
    ),
  sendConferenceMessage: (id: string, text: string) =>
    api<{ id: string; user_id: string; author_name: string | null; text: string; created_at: string }>(
      `/conferences/${id}/messages`,
      { method: 'POST', body: JSON.stringify({ text }) }
    ),
};
