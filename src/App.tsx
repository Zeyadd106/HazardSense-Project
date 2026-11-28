import { useCallback, useEffect, useState } from 'react';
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

  const handleLogin = (loggedInUser: UserProfile, remember: boolean) => {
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
    const fromState = (location.state as { from?: string } | null)?.from;
    const target = fromState && fromState !== '/login' ? fromState : '/dashboard';
    navigate(target, { replace: true });
  };

  const handleSignOut = () => {
    setUser(null);
    try {
      localStorage.removeItem(STORAGE_KEYS.user);
    } catch {
      // ignore
    }
    navigate('/login', { replace: true });
  };

  const handleAcknowledgeAlert = (id: string) => {
    setAlerts((prev) =>
      prev.map((a) => (a.id === id ? { ...a, status: 'acknowledged' } : a))
    );
    showToast(lang === 'ar' ? `تم تأكيد التنبيه ${id}` : `Alert ${id} acknowledged`);
  };

  const handleResolveAlert = (id: string) => {
    setAlerts((prev) =>
      prev.map((a) => (a.id === id ? { ...a, status: 'resolved' } : a))
    );
    showToast(lang === 'ar' ? `تم إغلاق التنبيه ${id}` : `Alert ${id} resolved`);
  };

  const handleEscalateToIncident = (alert: AlertItem) => {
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

  const handleUploadVideo = (file: File) => {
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

  const handleSaveRecordedClip = (durationSec: number, recordedVideoUrl?: string | null) => {
    const mins = Math.floor(durationSec / 60);
    const secs = durationSec % 60;
    const durationLabel = `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
    const clip: VideoClip = {
      id: `CLIP-${Date.now().toString().slice(-4)}`,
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

  const handleSimulateViolation = (capturedSnapshotDataUrl?: string | null) => {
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

  const handleResetWorkspace = () => {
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
                  detections={LIVE_DETECTIONS}
                  alerts={alerts}
                  incidents={incidents}
                  rules={rules}
                  settings={settings}
                  onAcknowledgeAlert={handleAcknowledgeAlert}
                  onStartConference={() => navigate('/conference')}
                  onSimulateViolation={handleSimulateViolation}
                  searchQuery={searchQuery}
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
                  detections={LIVE_DETECTIONS}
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
                  onUpdateStatus={(id: string, status: IncidentStatus) =>
                    setIncidents((prev) =>
                      prev.map((inc) => (inc.id === id ? { ...inc, status } : inc))
                    )
                  }
                  onUpdateNotes={(id: string, notes: string) =>
                    setIncidents((prev) =>
                      prev.map((inc) => (inc.id === id ? { ...inc, notes } : inc))
                    )
                  }
                  onCreateIncident={(payload) => {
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
                  }}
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
                  detections={LIVE_DETECTIONS}
                  messages={chatMessages}
                  onSendMessage={(text) => {
                    const now = new Date();
                    const pad = (n: number) => String(n).padStart(2, '0');
                    setChatMessages((prev) => [
                      ...prev,
                      {
                        id: `MSG-${Date.now()}`,
                        sender: user.name,
                        role: user.role,
                        time: `${pad(now.getHours())}:${pad(now.getMinutes())}`,
                        text,
                      },
                    ]);
                  }}
                  onLeaveConference={() => navigate('/dashboard')}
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
                  onUpdateZonePoints={(zoneId, points) =>
                    setZones((prev) =>
                      prev.map((z) => (z.id === zoneId ? { ...z, points } : z))
                    )
                  }
                  onToggleZoneActive={(zoneId) =>
                    setZones((prev) =>
                      prev.map((z) => (z.id === zoneId ? { ...z, active: !z.active } : z))
                    )
                  }
                  onResetZones={() => setZones(INITIAL_ZONES)}
                  onToggleRule={(ruleId) =>
                    setRules((prev) =>
                      prev.map((r) => (r.id === ruleId ? { ...r, enabled: !r.enabled } : r))
                    )
                  }
                  onUpdateRuleThreshold={(ruleId, confidenceThreshold) =>
                    setRules((prev) =>
                      prev.map((r) => (r.id === ruleId ? { ...r, confidenceThreshold } : r))
                    )
                  }
                  onUpdateRuleSeverity={(ruleId, severity: Severity) =>
                    setRules((prev) =>
                      prev.map((r) => (r.id === ruleId ? { ...r, severity } : r))
                    )
                  }
                />
              }
            />
            <Route path="/analytics" element={<AnalyticsView lang={lang} />} />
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
