import { useEffect, useState } from 'react';
import { LogOut, Moon, RotateCcw, Sun } from 'lucide-react';
import { Language, PortalSettings, ThemeMode, UserProfile } from '../types';
import { useT } from '../i18n';

interface SettingsViewProps {
  lang: Language;
  onChangeLang: (lang: Language) => void;
  theme: ThemeMode;
  onToggleTheme: () => void;
  user: UserProfile;
  onSignOut: () => void;
  settings: PortalSettings;
  onSaveSettings: (next: PortalSettings) => void;
  onResetWorkspace: () => void;
}

export function SettingsView({
  lang,
  onChangeLang,
  theme,
  onToggleTheme,
  user,
  onSignOut,
  settings,
  onSaveSettings,
  onResetWorkspace,
}: SettingsViewProps) {
  const t = useT(lang);
  const [rtspUrl, setRtspUrl] = useState(settings.rtspUrl);
  const [fps, setFps] = useState<PortalSettings['fps']>(settings.fps);
  const [soundAlerts, setSoundAlerts] = useState(settings.soundAlerts);
  const [autoSnapshot, setAutoSnapshot] = useState(settings.autoSnapshot);
  const [savedNotice, setSavedNotice] = useState(false);

  useEffect(() => {
    setRtspUrl(settings.rtspUrl);
    setFps(settings.fps);
    setSoundAlerts(settings.soundAlerts);
    setAutoSnapshot(settings.autoSnapshot);
  }, [settings]);

  const handleSave = () => {
    onSaveSettings({
      rtspUrl: rtspUrl.trim() || settings.rtspUrl,
      fps,
      soundAlerts,
      autoSnapshot,
    });
    setSavedNotice(true);
    window.setTimeout(() => setSavedNotice(false), 2000);
  };

  return (
    <div className="flex flex-col gap-5 max-w-4xl">
      <div>
        <h1 className="font-headline text-[22px] font-semibold leading-7 text-light-on-surface dark:text-dark-on-surface">
          {t.navSettings}
        </h1>
        <p className="font-body text-[12px] text-light-on-surface-variant dark:text-dark-on-surface-variant">
          {t.settingsSub}
        </p>
      </div>

      {/* Camera Configuration */}
      <section className="rounded bg-light-surface-container-lowest dark:bg-dark-surface-container-low border border-light-outline-variant dark:border-dark-outline-variant shadow-sm p-5 flex flex-col gap-4">
        <h2 className="font-title text-[16px] font-semibold">{t.singleCameraStream}</h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <label className="md:col-span-2 flex flex-col gap-1.5 text-[13px]">
            <span className="font-medium">{t.rtspEndpoint}</span>
            <input
              type="text"
              value={rtspUrl}
              onChange={(e) => setRtspUrl(e.target.value)}
              className="rounded border border-light-outline-variant dark:border-dark-outline-variant bg-light-surface dark:bg-dark-surface px-3 py-2 font-mono text-[12px]"
            />
          </label>

          <label className="flex flex-col gap-1.5 text-[13px]">
            <span className="font-medium">{t.inferenceFps}</span>
            <select
              value={fps}
              onChange={(e) => setFps(e.target.value as PortalSettings['fps'])}
              className="rounded border border-light-outline-variant dark:border-dark-outline-variant bg-light-surface dark:bg-dark-surface px-3 py-2"
            >
              <option value="15">{t.fps15}</option>
              <option value="25">{t.fps25}</option>
              <option value="30">{t.fps30}</option>
            </select>
          </label>
        </div>

        <div className="flex flex-wrap gap-6 pt-1">
          <label className="inline-flex items-center gap-2 text-[13px] cursor-pointer">
            <input
              type="checkbox"
              checked={soundAlerts}
              onChange={(e) => setSoundAlerts(e.target.checked)}
              className="rounded-sm text-light-primary"
            />
            <span>{t.soundAlertOpt}</span>
          </label>

          <label className="inline-flex items-center gap-2 text-[13px] cursor-pointer">
            <input
              type="checkbox"
              checked={autoSnapshot}
              onChange={(e) => setAutoSnapshot(e.target.checked)}
              className="rounded-sm text-light-primary"
            />
            <span>{t.autoSnapOpt}</span>
          </label>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={handleSave}
              className="px-4 py-2 rounded bg-light-primary text-light-on-primary font-label text-[13px] font-semibold hover:bg-navy/90"
            >
              {t.saveConfig}
            </button>
            {savedNotice && (
              <span className="text-[13px] font-medium text-compliant">{t.settingsSaved}</span>
            )}
          </div>

          <button
            type="button"
            onClick={onResetWorkspace}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded border border-light-outline-variant dark:border-dark-outline-variant text-[12px] font-semibold text-light-on-surface-variant dark:text-dark-on-surface-variant hover:text-light-on-surface dark:hover:text-dark-on-surface hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            <span>{t.resetPersisted}</span>
          </button>
        </div>
      </section>

      {/* Appearance & Account */}
      <section className="rounded bg-light-surface-container-lowest dark:bg-dark-surface-container-low border border-light-outline-variant dark:border-dark-outline-variant shadow-sm p-5 flex flex-col gap-4">
        <h2 className="font-title text-[16px] font-semibold">{t.portalPrefsAccount}</h2>
        <div className="flex flex-wrap items-center justify-between gap-4 py-2 border-b border-light-outline-variant dark:border-dark-outline-variant">
          <div>
            <div className="text-[14px] font-semibold">{t.appearanceTheme}</div>
            <div className="text-[12px] text-light-on-surface-variant dark:text-dark-on-surface-variant">
              {t.appearanceThemeSub}
            </div>
          </div>
          <button
            type="button"
            onClick={onToggleTheme}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded border border-light-outline-variant dark:border-dark-outline-variant bg-light-surface dark:bg-dark-surface text-[13px] font-semibold"
          >
            {theme === 'light' ? <Moon className="w-4 h-4" /> : <Sun className="w-4 h-4" />}
            <span>{theme === 'light' ? t.switchToDark : t.switchToLight}</span>
          </button>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-4 py-2 border-b border-light-outline-variant dark:border-dark-outline-variant">
          <div>
            <div className="text-[14px] font-semibold">{t.interfaceLang}</div>
            <div className="text-[12px] text-light-on-surface-variant dark:text-dark-on-surface-variant">
              {t.interfaceLangSub}
            </div>
          </div>
          <div className="inline-flex items-center p-0.5 rounded bg-light-surface dark:bg-dark-surface border border-light-outline-variant dark:border-dark-outline-variant">
            <button
              type="button"
              onClick={() => onChangeLang('en')}
              className={`px-3 py-1.5 rounded-sm text-[12px] font-semibold ${
                lang === 'en' ? 'bg-light-primary text-light-on-primary' : ''
              }`}
            >
              English (LTR)
            </button>
            <button
              type="button"
              onClick={() => onChangeLang('ar')}
              className={`px-3 py-1.5 rounded-sm text-[12px] font-semibold ${
                lang === 'ar' ? 'bg-light-primary text-light-on-primary' : ''
              }`}
            >
              العربية (RTL)
            </button>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-4 pt-1">
          <div>
            <div className="text-[14px] font-semibold">
              {t.signedInAs} {lang === 'ar' ? user.nameAr : user.name} ({lang === 'ar' ? user.roleAr : user.role})
            </div>
            <div className="text-[12px] font-mono text-light-on-surface-variant dark:text-dark-on-surface-variant">
              {user.email}
            </div>
          </div>
          <button
            type="button"
            onClick={onSignOut}
            className="inline-flex items-center gap-2 px-4 py-2 rounded bg-severity-critical-container text-on-severity-critical-container text-[13px] font-semibold hover:opacity-90"
          >
            <LogOut className="w-4 h-4" />
            <span>{t.signOut}</span>
          </button>
        </div>
      </section>
    </div>
  );
}
