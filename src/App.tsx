import { useCallback, useEffect, useRef, useState } from 'react';
import { Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom';
import {
  AlertItem,
  ChatMessage,
  IncidentItem,
  IncidentStatus,
  Language,
  PortalSettings,
  SafetyRule,
  SafetyZone,
  Severity,
  SnapshotItem,
  ThemeMode,
  UserProfile,
  VideoClip,
  VideoSourceMode,
} from './types';
import {
  ASSETS,
  DEMO_USERS,
  INITIAL_ALERTS,
  INITIAL_CLIPS,
  INITIAL_CONFERENCE_CHAT,
  INITIAL_INCIDENTS,
  INITIAL_RULES,
  INITIAL_SETTINGS,
  INITIAL_SNAPSHOTS,
  INITIAL_ZONES,
  LIVE_DETECTIONS,
} from './data/initialData';
import { usePersistentState } from './hooks/usePersistentState';
import { playCriticalAlertChime } from './utils/soundAlert';
import {
  API_ENABLED,
  AnalyticsDay,
  clearTokens,
  endpoints,
  getAccessToken,
  getRefreshToken,
  setTokens,
} from './lib/api';
import {
  alertToItem,
  backendUserToProfile,
  incidentStatusToBackend,
  incidentToItem,
  ruleToItem,
  uploadFileUrl,
  zonePointsToBackend,
  zoneToItem,
} from './lib/mappers';
import { alertsSocket } from './lib/ws';
import type { LoginCredentials } from './components/LoginView';
import { ErrorBoundary } from './components/ErrorBoundary';
import { LoginView } from './components/LoginView';
import { AppShell } from './components/AppShell';
import { DashboardView } from './components/DashboardView';
import { LiveView } from './components/LiveView';
import { AlertsView } from './components/AlertsView';
import { IncidentsView } from './components/IncidentsView';
import { VideoAnalysisView } from './components/VideoAnalysisView';
import { ConferenceView } from './components/ConferenceView';
import { ZonesRulesView } from './components/ZonesRulesView';
import { AnalyticsView } from './components/AnalyticsView';
import { SettingsView } from './components/SettingsView';

const STORAGE_KEYS = {
  user: 'hazardsense_user',
  lang: 'hazardsense_lang',
  theme: 'hazardsense_theme',
  alerts: 'hazardsense_alerts',
  incidents: 'hazardsense_incidents',
  rules: 'hazardsense_rules',
  zones: 'hazardsense_zones',
  clips: 'hazardsense_clips',
  snapshots: 'hazardsense_snapshots',
  chat: 'hazardsense_chat',
  settings: 'hazardsense_settings',
};

export default function App() {
  const navigate = useNavigate();
  const location = useLocation();

  const [user, setUser] = useState<UserProfile | null>(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEYS.user);
      return saved ? (JSON.parse(saved) as UserProfile) : null;
    } catch {
      return null;
    }
  });

  const [lang, setLang] = usePersistentState<Language>(STORAGE_KEYS.lang, 'en');
  const [theme, setTheme] = usePersistentState<ThemeMode>(STORAGE_KEYS.theme, 'light');
  const [alerts, setAlerts] = usePersistentState<AlertItem[]>(STORAGE_KEYS.alerts, INITIAL_ALERTS);
  const [incidents, setIncidents] = usePersistentState<IncidentItem[]>(
    STORAGE_KEYS.incidents,
    INITIAL_INCIDENTS
  );
  const [rules, setRules] = usePersistentState<SafetyRule[]>(STORAGE_KEYS.rules, INITIAL_RULES);
  const [zones, setZones] = usePersistentState<SafetyZone[]>(STORAGE_KEYS.zones, INITIAL_ZONES);

  const serializeClips = useCallback(
    (items: VideoClip[]) =>
      items.map((c) =>
        c.videoUrl?.startsWith('blob:') ? { ...c, videoUrl: undefined } : c
      ),
    []
  );
  const [clips, setClips] = usePersistentState<VideoClip[]>(
    STORAGE_KEYS.clips,
    INITIAL_CLIPS,
    serializeClips
  );

  const serializeSnapshots = useCallback(
    (items: SnapshotItem[]) => items.slice(0, 12),
    []
  );
  const [snapshots, setSnapshots] = usePersistentState<SnapshotItem[]>(
    STORAGE_KEYS.snapshots,
    INITIAL_SNAPSHOTS,
    serializeSnapshots
  );
  const [chatMessages, setChatMessages] = usePersistentState<ChatMessage[]>(
    STORAGE_KEYS.chat,
    INITIAL_CONFERENCE_CHAT
  );
  const [settings, setSettings] = usePersistentState<PortalSettings>(
    STORAGE_KEYS.settings,
    INITIAL_SETTINGS
  );

  const [sourceMode, setSourceMode] = useState<VideoSourceMode>('live');
  const [uploadedVideoUrl, setUploadedVideoUrl] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [toast, setToast] = useState<string | null>(null);
  const [liveTrends, setLiveTrends] = useState<AnalyticsDay[] | null>(null);
  const [conferenceId, setConferenceId] = useState<string | null>(null);
  const conferenceCreating = useRef(false);
  const apiMode = API_ENABLED;

  useEffect(() => {
    document.documentElement.setAttribute('lang', lang);
    document.documentElement.setAttribute('dir', lang === 'ar' ? 'rtl' : 'ltr');
  }, [lang]);

  useEffect(() => {
    if (theme === 'dark') {
      document.documentElement.classList.add('dark');
    } else {
      document.documentElement.classList.remove('dark');
    }
  }, [theme]);

  const showToast = (msg: string) => {
    setToast(msg);
    window.setTimeout(() => {
      setToast((curr) => (curr === msg ? null : curr));
    }, 2800);
  };

  // ---------- Backend integration ----------

  const refreshAlerts = useCallback(async () => {
    if (!apiMode) return;
    try {
      const res = await endpoints.listAlerts('?page_size=200');
      setAlerts(res.items.map(alertToItem));
    } catch {
      showToast('Failed to refresh alerts');
    }
  }, [apiMode]);

  const refreshIncidents = useCallback(async () => {
    if (!apiMode) return;
    try {
      const res = await endpoints.listIncidents('?page_size=200');
      setIncidents(res.items.map(incidentToItem));
    } catch {
      showToast('Failed to refresh incidents');
    }
  }, [apiMode]);

  const hydrateFromApi = useCallback(async () => {
    if (!apiMode) return;
    try {
      const [alertsRes, incRes, rulesRes, zonesRes, uploadsRes, trendsRes] = await Promise.all([
        endpoints.listAlerts('?page_size=200'),
        endpoints.listIncidents('?page_size=200'),
        endpoints.listRules(),
        endpoints.listZones(),
        endpoints.listUploads().catch(() => null),
        endpoints.analyticsTrends(30).catch(() => null),
      ]);
      setAlerts(alertsRes.items.map(alertToItem));
      setIncidents(incRes.items.map(incidentToItem));
      setRules(rulesRes.items.map(ruleToItem));
      setZones(zonesRes.items.map(zoneToItem));
      if (uploadsRes) {
        setClips(
          uploadsRes.items.map((u) => ({
            id: u.id,
            name: u.original_filename,
            duration: u.duration_sec
              ? `${String(Math.floor(u.duration_sec / 60)).padStart(2, '0')}:${String(Math.floor(u.duration_sec % 60)).padStart(2, '0')}`
              : '00:00',
            recordedAt: u.created_at.slice(0, 16).replace('T', ' '),
            sourceType: 'uploaded' as const,
            videoUrl: uploadFileUrl(u.id) || undefined,
            previewImage: ASSETS.liveWarehouseFeed,
            findings: [],
          }))
        );
      }
      setLiveTrends(trendsRes ? trendsRes.series : []);
    } catch {
      showToast('Backend sync failed — showing cached data');
    }
  }, [apiMode]);

  // Restore session from stored tokens on mount.
  useEffect(() => {
    if (!apiMode || !getAccessToken()) return;
    let cancelled = false;
    (async () => {
      try {
        const me = await endpoints.me();
        if (cancelled) return;
        setUser(backendUserToProfile(me));
        await hydrateFromApi();
      } catch {
        clearTokens();
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [apiMode, hydrateFromApi]);

  // Real-time events -> refresh affected collections.
  useEffect(() => {
    if (!user || !apiMode) return;
    alertsSocket.start();
    const unsubscribe = alertsSocket.subscribe((evt) => {
      if (evt.type === 'alert.created' || evt.type === 'alert.updated') {
        void refreshAlerts();
        if (settings.soundAlerts && evt.type === 'alert.created') {
          playCriticalAlertChime();
        }
      }
      if (evt.type === 'incident.created' || evt.type === 'incident.updated') {
        void refreshIncidents();
      }
    });
    return unsubscribe;
  }, [user, apiMode, refreshAlerts, refreshIncidents, settings.soundAlerts]);

  // Conference lifecycle: create/join on entering /conference, persist chat via API.
  useEffect(() => {
    if (!apiMode || !user || location.pathname !== '/conference') return;
    if (conferenceId || conferenceCreating.current) return;
    conferenceCreating.current = true;
    (async () => {
      try {
        const conf = await endpoints.createConference({ provider: 'builtin' });
        setConferenceId(conf.id);
        const msgs = await endpoints.conferenceMessages(conf.id).catch(() => []);
        setChatMessages(
          msgs.map((m) => ({
            id: m.id,
            sender: m.author_name || 'Unknown',
            role: '',
            time: m.created_at.slice(11, 16),
            text: m.text,
          }))
        );
      } catch {
        showToast('Failed to start conference session');
      } finally {
        conferenceCreating.current = false;
      }
    })();
  }, [apiMode, user, location.pathname, conferenceId]);

  const handleSendConferenceMessage = (text: string) => {
    if (apiMode && conferenceId) {
      void endpoints
        .sendConferenceMessage(conferenceId, text)
        .then((m) => {
          setChatMessages((prev) => [
            ...prev,
            {
              id: m.id,
              sender: m.author_name || user?.name || 'You',
              role: user?.role || '',
              time: m.created_at.slice(11, 16),
              text: m.text,
            },
          ]);
        })
        .catch(() => showToast('Failed to send message'));
      return;
    }
    const now = new Date();
    const pad = (n: number) => String(n).padStart(2, '0');
    setChatMessages((prev) => [
      ...prev,
      {
        id: `MSG-${Date.now()}`,
        sender: user?.name || 'You',
        role: user?.role || '',
        time: `${pad(now.getHours())}:${pad(now.getMinutes())}`,
        text,
      },
    ]);
  };

  const handleLeaveConference = () => {
    if (apiMode && conferenceId) {
      void endpoints.endConference(conferenceId).catch(() => undefined);
      setConferenceId(null);
    }
    navigate('/dashboard');
  };

  const handleLogin = async (
    loggedInUser: UserProfile,
    remember: boolean,
    credentials?: LoginCredentials
  ): Promise<string | null> => {
    const fromState = (location.state as { from?: string } | null)?.from;
    const target = fromState && fromState !== '/login' ? fromState : '/dashboard';

    if (apiMode) {
      if (!credentials) {
        return 'Missing credentials';
      }
      try {
        const res = await endpoints.login(credentials.email, credentials.password);
        setTokens(res.access_token, res.refresh_token);
        setUser(backendUserToProfile(res.user));
        void hydrateFromApi();
        navigate(target, { replace: true });
        return null;
      } catch (err) {
        return err instanceof Error ? err.message : 'Sign-in failed';
      }
    }

    setUser(loggedInUser);
    if (remember) {
      try {
        localStorage.setItem(STORAGE_KEYS.user, JSON.stringify(loggedInUser));
      } catch {
        // ignore storage quota errors
      }
    } else {
      try {
        localStorage.removeItem(STORAGE_KEYS.user);
      } catch {
        // ignore
      }
    }
    navigate(target, { replace: true });
    return null;
  };

  const handleSignOut = () => {
    if (apiMode) {
      const rt = getRefreshToken();
      if (rt) void endpoints.logout(rt).catch(() => undefined);
      clearTokens();
      alertsSocket.stop();
      setLiveTrends(null);
    }
    setUser(null);
    try {
      localStorage.removeItem(STORAGE_KEYS.user);
    } catch {
      // ignore
    }
    navigate('/login', { replace: true });
  };

  const handleAcknowledgeAlert = async (id: string) => {
    if (apiMode) {
      try {
        await endpoints.acknowledgeAlert(id);
        await refreshAlerts();
      } catch {
        showToast('Failed to acknowledge alert');
      }
      return;
    }
    setAlerts((prev) =>
      prev.map((a) => (a.id === id ? { ...a, status: 'acknowledged' } : a))
    );
    showToast(lang === 'ar' ? `تم تأكيد التنبيه ${id}` : `Alert ${id} acknowledged`);
  };

  const handleResolveAlert = async (id: string) => {
    if (apiMode) {
      try {
        await endpoints.resolveAlert(id);
        await refreshAlerts();
      } catch {
        showToast('Failed to resolve alert');
      }
      return;
    }
    setAlerts((prev) =>
      prev.map((a) => (a.id === id ? { ...a, status: 'resolved' } : a))
    );
    showToast(lang === 'ar' ? `تم إغلاق التنبيه ${id}` : `Alert ${id} resolved`);
  };

  const handleEscalateToIncident = async (alert: AlertItem) => {
    if (apiMode) {
      try {
        await endpoints.escalateAlert(alert.id);
        await refreshIncidents();
        await refreshAlerts();
        navigate('/incidents');
        showToast(`Escalated ${alert.id} to an incident`);
      } catch {
        showToast('Failed to escalate alert');
      }
      return;
    }
    const nextNum = 90 + incidents.length;
    const newIncident: IncidentItem = {
      id: `INC-2026-0${nextNum}`,
      alertId: alert.id,
      title: `${alert.title} detected in ${alert.location}`,
      titleAr: `${alert.titleAr} في ${alert.locationAr}`,
      category: alert.category,
      severity: alert.severity,
      location: alert.location,
      locationAr: alert.locationAr,
      reportedAt: alert.timestamp.slice(0, 16),
      assignee: (user || DEMO_USERS.manager).name,
      status: 'open',
      notes: `Escalated from alert ${alert.id} (${alert.confidence}% confidence).`,
      snapshotUrl: alert.snapshotUrl,
    };
    setIncidents((prev) => [newIncident, ...prev]);
    handleAcknowledgeAlert(alert.id);
    navigate('/incidents');
    showToast(`Created ${newIncident.id} from ${alert.id}`);
  };

  const handleUploadVideo = async (file: File) => {
    if (apiMode) {
      try {
        const rec = await endpoints.uploadVideo(file, { runAnalysis: true });
        const url = uploadFileUrl(rec.id);
        setUploadedVideoUrl(url);
        setSourceMode('upload');
        const durationSec = rec.duration_sec ?? 0;
        const newClip: VideoClip = {
          id: rec.id,
          name: rec.original_filename,
          duration: `${String(Math.floor(durationSec / 60)).padStart(2, '0')}:${String(Math.floor(durationSec % 60)).padStart(2, '0')}`,
          recordedAt: rec.created_at.slice(0, 16).replace('T', ' '),
          sourceType: 'uploaded',
          videoUrl: url || undefined,
          previewImage: ASSETS.liveWarehouseFeed,
          findings: [],
        };
        setClips((prev) => [newClip, ...prev]);
        showToast(
          rec.status === 'model_not_configured'
            ? `Uploaded ${file.name} — AI model not configured, stored for review`
            : `Uploaded ${file.name}`
        );
      } catch (err) {
        showToast(err instanceof Error ? err.message : 'Upload failed');
      }
      return;
    }
    const objectUrl = URL.createObjectURL(file);
    setUploadedVideoUrl(objectUrl);
    setSourceMode('upload');
    const newClip: VideoClip = {
      id: `CLIP-${Date.now().toString().slice(-4)}`,
      name: file.name,
      duration: '01:00',
      recordedAt: '2026-11-25 11:42',
      sourceType: 'uploaded',
      videoUrl: objectUrl,
      previewImage: ASSETS.liveWarehouseFeed,
      findings: [
        {
          id: `F-${Date.now()}`,
          timestampSec: 4,
          timeLabel: '00:04',
          label: 'No Helmet · Uploaded Footage',
          severity: 'critical',
          confidence: 92,
        },
      ],
    };
    setClips((prev) => [newClip, ...prev]);
    showToast(`Loaded video: ${file.name}`);
  };

  const handleCaptureSnapshot = (imageDataUrl?: string | null) => {
    if (apiMode && imageDataUrl) {
      void endpoints.uploadSnapshot(imageDataUrl);
    }
    const now = new Date();
    const pad = (n: number) => String(n).padStart(2, '0');
    const ts = `2026-11-25 ${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`;
    const snap: SnapshotItem = {
      id: `SNP-${Date.now().toString().slice(-4)}`,
      capturedAt: ts,
      camera: 'CAM-01 · Main Warehouse Bay',
      detectionsSummary: '2 Workers · 1 Compliant (97%) · 1 No Helmet (94%)',
      imageUrl: imageDataUrl || ASSETS.liveWarehouseFeed,
    };
    setSnapshots((prev) => [snap, ...prev]);
    showToast(lang === 'ar' ? 'تم حفظ اللقطة في تحليل الفيديو' : 'Snapshot saved to Video Analysis');
  };

  const handleSaveRecordedClip = async (durationSec: number, recordedVideoUrl?: string | null) => {
    let backendClipId: string | null = null;
    if (apiMode && recordedVideoUrl) {
      try {
        const blob = await (await fetch(recordedVideoUrl)).blob();
        const file = new File([blob], `recording_${Date.now()}.webm`, { type: blob.type || 'video/webm' });
        const rec = await endpoints.uploadVideo(file, { runAnalysis: false });
        backendClipId = rec.id;
      } catch {
        // best-effort persistence; local blob playback still works
      }
    }
    const mins = Math.floor(durationSec / 60);
    const secs = durationSec % 60;
    const durationLabel = `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
    const clip: VideoClip = {
      id: backendClipId || `CLIP-${Date.now().toString().slice(-4)}`,
      name: `CAM01_Recording_${Date.now().toString().slice(-4)}.webm`,
      duration: durationLabel,
      recordedAt: '2026-11-25 11:43',
      sourceType: 'recorded',
      videoUrl: recordedVideoUrl || undefined,
      previewImage: ASSETS.liveWarehouseFeed,
      findings: [
        {
          id: `F-${Date.now()}`,
          timestampSec: 1,
          timeLabel: '00:01',
          label: 'No Helmet · 94%',
          severity: 'critical',
          confidence: 94,
        },
      ],
    };
    setClips((prev) => [clip, ...prev]);
    showToast(`Recorded clip (${durationLabel}) saved to Video Analysis`);
  };

  const handleSimulateViolation = async (capturedSnapshotDataUrl?: string | null) => {
    if (apiMode) {
      // Manual operator-reported alert — stored as a real record, not AI output.
      try {
        let snapshotPath: string | null = null;
        if (capturedSnapshotDataUrl) {
          snapshotPath = await endpoints.uploadSnapshot(capturedSnapshotDataUrl);
        }
        await endpoints.createAlert({
          title: 'Zone Intrusion',
          title_ar: 'اختراق منطقة محظورة',
          category: 'zone_intrusion',
          severity: 'critical',
          confidence: 95,
          location: 'Restricted Zone A',
          location_ar: 'المنطقة المحظورة أ',
          message: 'Manually reported by operator',
          snapshot_path: snapshotPath,
        });
        await refreshAlerts();
      } catch {
        showToast('Failed to create alert');
      }
      if (settings.soundAlerts) playCriticalAlertChime();
      showToast(lang === 'ar' ? 'تم تسجيل بلاغ يدوي' : 'Manual violation report logged');
      return;
    }
    const now = new Date();
    const pad = (n: number) => String(n).padStart(2, '0');
    const ts = `2026-11-25 ${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`;
    const newAlert: AlertItem = {
      id: `ALT-${1043 + alerts.length}`,
      title: 'Zone Intrusion',
      titleAr: 'اختراق منطقة محظورة',
      category: 'Zone Intrusion',
      severity: 'critical',
      confidence: 95,
      location: 'Restricted Zone A',
      locationAr: 'المنطقة المحظورة أ',
      timeAgo: 'Just now',
      timeAgoAr: 'الآن',
      timestamp: ts,
      snapshotUrl: capturedSnapshotDataUrl || ASSETS.snapshotZoneIntrusion,
      status: 'active',
    };
    setAlerts((prev) => [newAlert, ...prev]);

    if (settings.soundAlerts) {
      playCriticalAlertChime();
    }
    if (settings.autoSnapshot) {
      setSnapshots((prev) => [
        {
          id: `SNP-${Date.now().toString().slice(-4)}`,
          capturedAt: ts,
          camera: 'CAM-01 · Restricted Zone A (Auto)',
          detectionsSummary: 'Critical · Zone Intrusion (95%)',
          imageUrl: capturedSnapshotDataUrl || ASSETS.snapshotZoneIntrusion,
        },
        ...prev,
      ]);
    }
    showToast(
      lang === 'ar'
        ? `تنبيه حرج جديد: ${newAlert.id}`
        : `Critical violation detected (${newAlert.id})`
    );
  };

  const handleReRunScan = async (clipId: string) => {
    try {
      const rec = await endpoints.processUpload(clipId);
      const dets = await endpoints.listDetections(clipId).catch(() => null);
      const pad2 = (n: number) => String(Math.floor(n)).padStart(2, '0');
      const findings =
        dets?.items.map((d) => {
          const ts = d.bounding_box?.video_timestamp_sec ?? 0;
          return {
            id: d.id,
            timestampSec: ts,
            timeLabel: `${pad2(ts / 60)}:${pad2(ts % 60)}`,
            label: `${d.class_name || d.detection_type}`,
            severity: 'high' as Severity,
            confidence: Math.round(d.confidence * 100),
          };
        }) ?? [];
      setClips((prev) =>
        prev.map((c) => (c.id === clipId ? { ...c, findings } : c))
      );
      showToast(
        rec.status === 'model_not_configured'
          ? 'AI model not configured — upload stored, no detections produced'
          : rec.status === 'completed'
            ? `Scan complete: ${rec.detections_count} detection(s)`
            : `Scan finished with status: ${rec.status}`
      );
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Scan failed');
    }
  };

  const handleResetWorkspace = () => {
    if (apiMode) {
      void hydrateFromApi();
      showToast(lang === 'ar' ? 'تمت مزامنة البيانات من الخادم' : 'Workspace resynced from server');
      return;
    }
    setAlerts(INITIAL_ALERTS);
    setIncidents(INITIAL_INCIDENTS);
    setRules(INITIAL_RULES);
    setZones(INITIAL_ZONES);
    setClips(INITIAL_CLIPS);
    setSnapshots(INITIAL_SNAPSHOTS);
    setChatMessages(INITIAL_CONFERENCE_CHAT);
    setSettings(INITIAL_SETTINGS);
    showToast(lang === 'ar' ? 'تمت استعادة البيانات الافتراضية' : 'Workspace data reset to defaults');
  };

  // ---------- Incident / zone / rule mutations ----------

  const handleIncidentStatus = async (id: string, status: IncidentStatus) => {
    if (apiMode) {
      try {
        const updated = await endpoints.updateIncidentStatus(id, incidentStatusToBackend[status]);
        setIncidents((prev) => prev.map((inc) => (inc.id === id ? incidentToItem(updated) : inc)));
      } catch (err) {
        showToast(err instanceof Error ? err.message : 'Status update failed');
        void refreshIncidents();
      }
      return;
    }
    setIncidents((prev) =>
      prev.map((inc) => (inc.id === id ? { ...inc, status } : inc))
    );
  };

  const handleIncidentNotes = async (id: string, notes: string) => {
    if (apiMode) {
      try {
        const updated = await endpoints.updateIncident(id, { description: notes });
        setIncidents((prev) => prev.map((inc) => (inc.id === id ? incidentToItem(updated) : inc)));
      } catch {
        showToast('Failed to save notes');
      }
      return;
    }
    setIncidents((prev) =>
      prev.map((inc) => (inc.id === id ? { ...inc, notes } : inc))
    );
  };

  const handleCreateIncident = async (
    payload: Omit<IncidentItem, 'id' | 'reportedAt'>
  ) => {
    if (apiMode) {
      try {
        let assigneeId: string | null = null;
        if (payload.assignee) {
          const users = await endpoints.listUsers('?page_size=200').catch(() => null);
          const match = users?.items.find(
            (u) => u.full_name === payload.assignee || u.email === payload.assignee
          );
          assigneeId = match?.id ?? null;
        }
        const created = await endpoints.createIncident({
          incident_type: payload.category,
          severity: payload.severity,
          description: payload.notes || payload.title,
          location: payload.location,
          location_ar: payload.locationAr,
          assigned_to: assigneeId,
        });
        setIncidents((prev) => [incidentToItem(created), ...prev]);
        showToast('New incident logged');
      } catch (err) {
        showToast(err instanceof Error ? err.message : 'Failed to create incident');
      }
      return;
    }
    const nextNum = 90 + incidents.length;
    setIncidents((prev) => [
      {
        ...payload,
        id: `INC-2026-0${nextNum}`,
        reportedAt: '2026-11-25 11:44',
      },
      ...prev,
    ]);
    showToast('New incident logged');
  };

  const handleZonePoints = (zoneId: string, points: { x: number; y: number }[]) => {
    setZones((prev) => prev.map((z) => (z.id === zoneId ? { ...z, points } : z)));
    if (apiMode) {
      void endpoints.updateZone(zoneId, { polygon_coordinates: zonePointsToBackend(points) }).catch(() => undefined);
    }
  };

  const handleToggleZoneActive = (zoneId: string) => {
    const zone = zones.find((z) => z.id === zoneId);
    if (!zone) return;
    setZones((prev) =>
      prev.map((z) => (z.id === zoneId ? { ...z, active: !z.active } : z))
    );
    if (apiMode) {
      void endpoints.updateZone(zoneId, { is_active: !zone.active }).catch(() => undefined);
    }
  };

  const handleResetZones = () => {
    if (apiMode) {
      void endpoints
        .listZones()
        .then((res) => setZones(res.items.map(zoneToItem)))
        .catch(() => undefined);
      return;
    }
    setZones(INITIAL_ZONES);
  };

  const handleToggleRule = (ruleId: string) => {
    const rule = rules.find((r) => r.id === ruleId);
    if (!rule) return;
    setRules((prev) =>
      prev.map((r) => (r.id === ruleId ? { ...r, enabled: !r.enabled } : r))
    );
    if (apiMode) {
      void endpoints.updateRule(ruleId, { is_active: !rule.enabled }).catch(() => undefined);
    }
  };

  const handleUpdateRuleThreshold = (ruleId: string, confidenceThreshold: number) => {
    setRules((prev) =>
      prev.map((r) => (r.id === ruleId ? { ...r, confidenceThreshold } : r))
    );
    if (apiMode) {
      void endpoints
        .updateRule(ruleId, { confidence_threshold: confidenceThreshold / 100 })
        .catch(() => undefined);
    }
  };

  const handleUpdateRuleSeverity = (ruleId: string, severity: Severity) => {
    setRules((prev) =>
      prev.map((r) => (r.id === ruleId ? { ...r, severity } : r))
    );
    if (apiMode) {
      void endpoints.updateRule(ruleId, { severity }).catch(() => undefined);
    }
  };

  if (!user) {
    return (
      <Routes>
        <Route
          path="/login"
          element={
            <LoginView
              lang={lang}
              onChangeLang={setLang}
              onLogin={handleLogin}
            />
          }
        />
        <Route
          path="*"
          element={
            <Navigate
              to="/login"
              replace
              state={{ from: location.pathname }}
            />
          }
        />
      </Routes>
    );
  }

  const activeAlertCount = alerts.filter((a) => a.status === 'active').length;

  return (
    <>
      <AppShell
        lang={lang}
        onChangeLang={setLang}
        theme={theme}
        onToggleTheme={() => setTheme((prev) => (prev === 'light' ? 'dark' : 'light'))}
        user={user}
        onSignOut={handleSignOut}
        activeAlertCount={activeAlertCount}
        alerts={alerts}
        onAcknowledgeAlert={handleAcknowledgeAlert}
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        sourceMode={sourceMode}
      >
        <ErrorBoundary fallbackTitle="Workspace view encountered an error">
          <Routes>
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="/login" element={<Navigate to="/dashboard" replace />} />
            <Route
              path="/dashboard"
              element={
                <DashboardView
                  lang={lang}
                  sourceMode={sourceMode}
                  onChangeSource={setSourceMode}
                  uploadedVideoUrl={uploadedVideoUrl}
                  onUploadVideo={handleUploadVideo}
                  zones={zones}
                  detections={apiMode ? [] : LIVE_DETECTIONS}
                  alerts={alerts}
                  incidents={incidents}
                  rules={rules}
                  settings={settings}
                  onAcknowledgeAlert={handleAcknowledgeAlert}
                  onStartConference={() => navigate('/conference')}
                  onSimulateViolation={handleSimulateViolation}
                  searchQuery={searchQuery}
                  liveCounts={apiMode}
                />
              }
            />
            <Route
              path="/live-view"
              element={
                <LiveView
                  lang={lang}
                  sourceMode={sourceMode}
                  onChangeSource={setSourceMode}
                  uploadedVideoUrl={uploadedVideoUrl}
                  onUploadVideo={handleUploadVideo}
                  zones={zones}
                  detections={apiMode ? [] : LIVE_DETECTIONS}
                  rules={rules}
                  alerts={alerts}
                  settings={settings}
                  onStartConference={() => navigate('/conference')}
                  onViewAllAlerts={() => navigate('/alerts')}
                  onCaptureSnapshot={handleCaptureSnapshot}
                  onSaveRecordedClip={handleSaveRecordedClip}
                />
              }
            />
            <Route
              path="/alerts"
              element={
                <AlertsView
                  lang={lang}
                  alerts={alerts}
                  onAcknowledge={handleAcknowledgeAlert}
                  onResolve={handleResolveAlert}
                  onEscalateToIncident={handleEscalateToIncident}
                  onStartConference={() => navigate('/conference')}
                  searchQuery={searchQuery}
                />
              }
            />
            <Route
              path="/incidents"
              element={
                <IncidentsView
                  lang={lang}
                  incidents={incidents}
                  onUpdateStatus={handleIncidentStatus}
                  onUpdateNotes={handleIncidentNotes}
                  onCreateIncident={handleCreateIncident}
                  searchQuery={searchQuery}
                />
              }
            />
            <Route
              path="/video-analysis"
              element={
                <VideoAnalysisView
                  lang={lang}
                  clips={clips}
                  snapshots={snapshots}
                  onUploadClip={handleUploadVideo}
                  onReRunScan={apiMode ? handleReRunScan : undefined}
                />
              }
            />
            <Route
              path="/conference"
              element={
                <ConferenceView
                  lang={lang}
                  user={user}
                  sourceMode={sourceMode}
                  uploadedVideoUrl={uploadedVideoUrl}
                  zones={zones}
                  detections={apiMode ? [] : LIVE_DETECTIONS}
                  messages={chatMessages}
                  onSendMessage={handleSendConferenceMessage}
                  onLeaveConference={handleLeaveConference}
                />
              }
            />
            <Route
              path="/zones-rules"
              element={
                <ZonesRulesView
                  lang={lang}
                  zones={zones}
                  rules={rules}
                  onUpdateZonePoints={handleZonePoints}
                  onToggleZoneActive={handleToggleZoneActive}
                  onResetZones={handleResetZones}
                  onToggleRule={handleToggleRule}
                  onUpdateRuleThreshold={handleUpdateRuleThreshold}
                  onUpdateRuleSeverity={handleUpdateRuleSeverity}
                />
              }
            />
            <Route
              path="/analytics"
              element={
                <AnalyticsView lang={lang} liveTrends={apiMode ? liveTrends ?? [] : undefined} />
              }
            />
            <Route
              path="/settings"
              element={
                <SettingsView
                  lang={lang}
                  onChangeLang={setLang}
                  theme={theme}
                  onToggleTheme={() => setTheme((prev) => (prev === 'light' ? 'dark' : 'light'))}
                  user={user}
                  onSignOut={handleSignOut}
                  settings={settings}
                  onSaveSettings={(next) => {
                    setSettings(next);
                    showToast(lang === 'ar' ? 'تم حفظ الإعدادات' : 'Settings saved');
                  }}
                  onResetWorkspace={handleResetWorkspace}
                />
              }
            />
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Routes>
        </ErrorBoundary>
      </AppShell>

      {toast && (
        <div
          role="status"
          aria-live="polite"
          className="fixed bottom-5 end-5 z-50 px-4 py-2.5 rounded bg-navy text-on-navy text-[13px] font-medium shadow-lg border border-on-navy/20"
        >
          {toast}
        </div>
      )}
    </>
  );
}
