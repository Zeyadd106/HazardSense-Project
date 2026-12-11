import {
  AlertItem,
  IncidentItem,
  SafetyRule,
  SafetyZone,
  Severity,
  UserProfile,
} from '../types';
import {
  API_PREFIX,
  BackendAlert,
  BackendCamera,
  BackendIncident,
  BackendRule,
  BackendUser,
  BackendZone,
  fileUrl,
  getAccessToken,
} from './api';
import { ASSETS } from '../data/initialData';

export function backendUserToProfile(u: BackendUser): UserProfile {
  return {
    name: u.full_name,
    nameAr: u.name_ar || u.full_name,
    email: u.email,
    role: (u.role?.name || 'User') as UserProfile['role'],
    roleAr: u.role?.name || 'User',
    avatarUrl: ASSETS.avatarSupervisor,
  };
}

const CATEGORY_MAP: Record<string, AlertItem['category']> = {
  helmet: 'No Helmet',
  no_helmet: 'No Helmet',
  'no helmet': 'No Helmet',
  ppe_violation_no_helmet: 'No Helmet',
  vest: 'No Vest',
  no_vest: 'No Vest',
  'no vest': 'No Vest',
  zone: 'Zone Intrusion',
  zone_intrusion: 'Zone Intrusion',
  intrusion: 'Zone Intrusion',
  restricted_zone: 'Zone Intrusion',
  fall: 'Fall',
  fire: 'Fire/Smoke',
  smoke: 'Fire/Smoke',
  fire_smoke: 'Fire/Smoke',
};

export function mapAlertCategory(raw: string | null | undefined): AlertItem['category'] {
  const key = (raw || '').toLowerCase().replace(/[·\-]/g, ' ').trim();
  for (const [k, v] of Object.entries(CATEGORY_MAP)) {
    if (key === k || key.includes(k)) return v;
  }
  return 'Zone Boundary Warning';
}

function formatTs(iso: string | null | undefined): string {
  if (!iso) return '';
  const d = new Date(iso);
  if (isNaN(d.getTime())) return iso;
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function timeAgo(iso: string | null | undefined): { en: string; ar: string } {
  if (!iso) return { en: '', ar: '' };
  const d = new Date(iso);
  const secs = Math.max(0, (Date.now() - d.getTime()) / 1000);
  const pick = (en: string, ar: string) => ({ en, ar });
  if (secs < 60) return pick('Just now', 'الآن');
  if (secs < 3600) {
    const m = Math.floor(secs / 60);
    return pick(`${m}m ago`, `منذ ${m} دقيقة`);
  }
  if (secs < 86400) {
    const h = Math.floor(secs / 3600);
    return pick(`${h}h ago`, `منذ ${h} ساعة`);
  }
  const days = Math.floor(secs / 86400);
  return pick(`${days}d ago`, `منذ ${days} يوم`);
}

export function alertToItem(a: BackendAlert): AlertItem {
  const ago = timeAgo(a.created_at);
  return {
    id: a.id,
    title: a.title,
    titleAr: a.title_ar || a.title,
    category: mapAlertCategory(a.category || a.title),
    severity: (a.severity || 'medium') as Severity,
    confidence: a.confidence ?? 0,
    location: a.location || '',
    locationAr: a.location_ar || a.location || '',
    timeAgo: ago.en,
    timeAgoAr: ago.ar,
    timestamp: formatTs(a.created_at),
    snapshotUrl: fileUrl(a.snapshot_path) || ASSETS.snapshotZoneIntrusion,
    status: (a.status === 'acknowledged' || a.status === 'resolved' ? a.status : 'active') as AlertItem['status'],
  };
}

const INCIDENT_STATUS_MAP: Record<string, IncidentItem['status']> = {
  new: 'open',
  acknowledged: 'open',
  under_review: 'investigating',
  resolved: 'resolved',
  false_positive: 'resolved',
};

export const incidentStatusToBackend: Record<IncidentItem['status'], string> = {
  open: 'new',
  investigating: 'under_review',
  resolved: 'resolved',
};

export function incidentToItem(i: BackendIncident): IncidentItem {
  const location = i.location || i.camera_name || i.site_name || '';
  return {
    id: i.id,
    alertId: i.alert_id || undefined,
    title: i.description || i.incident_type,
    titleAr: i.description || i.incident_type,
    category: i.incident_type,
    severity: (i.severity || 'medium') as Severity,
    location,
    locationAr: i.location_ar || location,
    reportedAt: formatTs(i.detected_at || i.created_at),
    assignee: i.assignee_name || '',
    status: INCIDENT_STATUS_MAP[i.status] || 'open',
    notes: i.description || '',
    snapshotUrl: fileUrl(i.snapshot_path) || ASSETS.snapshotNoHelmet,
  };
}

const RULE_KEY_MAP: Record<string, SafetyRule['key']> = {
  helmet: 'helmet',
  vest: 'vest',
  zone: 'zone',
  intrusion: 'zone',
  fall: 'fall',
  fire: 'fire',
  smoke: 'fire',
  person: 'helmet',
};

export function ruleToItem(r: BackendRule): SafetyRule {
  const dtype = (r.detection_type || '').toLowerCase();
  return {
    id: r.id,
    name: r.name,
    nameAr: r.name_ar || r.name,
    key: RULE_KEY_MAP[dtype] || 'zone',
    enabled: r.is_active,
    confidenceThreshold: Math.round((r.confidence_threshold || 0.75) * 100),
    severity: (r.severity || 'medium') as Severity,
    liveStatus: 'ok',
  };
}

export function zoneToItem(z: BackendZone): SafetyZone {
  return {
    id: z.id,
    name: z.name,
    nameAr: z.name_ar || z.name,
    active: z.is_active,
    points: (z.polygon_coordinates || []).map((p) => ({ x: p.x, y: p.y })),
    color: z.color || '#DC2626',
  };
}

export function zonePointsToBackend(points: { x: number; y: number }[]) {
  return points.map((p) => ({ x: Math.round(p.x), y: Math.round(p.y) }));
}

export function uploadFileUrl(uploadId: string): string {
  const token = getAccessToken() || '';
  return `${API_PREFIX}/uploads/${uploadId}/file?token=${encodeURIComponent(token)}`;
}

export function cameraDisplayName(c: BackendCamera): string {
  return c.name;
}
