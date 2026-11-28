import {
  forwardRef,
  useEffect,
  useImperativeHandle,
  useRef,
  useState,
} from 'react';
import { DetectionBox, Language, SafetyZone, VideoSourceMode } from '../types';
import { ASSETS } from '../data/initialData';
import { captureCanvasDataUrl, drawFrameToCanvas } from '../utils/mediaCapture';

export interface CameraFeedHandle {
  captureSnapshot: () => string | null;
  startRecording: (fps?: number) => boolean;
  stopRecording: () => Promise<string | null>;
}

interface CameraFeedPanelProps {
  lang: Language;
  sourceMode: VideoSourceMode;
  uploadedVideoUrl: string | null;
  zones: SafetyZone[];
  detections: DetectionBox[];
  showOverlays: boolean;
  confidenceThreshold: number;
  isRecording?: boolean;
  recordingSeconds?: number;
  containerRef?: React.RefObject<HTMLDivElement | null>;
  onWebcamError?: (message: string) => void;
}

export const CameraFeedPanel = forwardRef<CameraFeedHandle, CameraFeedPanelProps>(
  function CameraFeedPanel(
    {
      lang,
      sourceMode,
      uploadedVideoUrl,
      zones,
      detections,
      showOverlays,
      confidenceThreshold,
      isRecording = false,
      recordingSeconds = 0,
      containerRef,
      onWebcamError,
    },
    ref
  ) {
    const internalRef = useRef<HTMLDivElement | null>(null);
    const activeRef = containerRef || internalRef;
    const videoElRef = useRef<HTMLVideoElement | null>(null);
    const imgElRef = useRef<HTMLImageElement | null>(null);
    const mediaRecorderRef = useRef<MediaRecorder | null>(null);
    const recordRafRef = useRef<number | null>(null);
    const recordedChunksRef = useRef<Blob[]>([]);

    const [nowStr, setNowStr] = useState('2026-11-25 11:41:12');
    const [webcamErrorMsg, setWebcamErrorMsg] = useState<string | null>(null);

    const visibleDetections = detections.filter(
      (box) => box.confidence >= confidenceThreshold
    );

    useEffect(() => {
      const updateClock = () => {
        const d = new Date();
        const pad = (n: number) => String(n).padStart(2, '0');
        setNowStr(
          `2026-11-25 ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
        );
      };
      updateClock();
      const id = window.setInterval(updateClock, 1000);
      return () => window.clearInterval(id);
    }, []);

    // Manage getUserMedia webcam lifecycle
    useEffect(() => {
      if (sourceMode !== 'webcam') {
        setWebcamErrorMsg(null);
        return;
      }

      let stream: MediaStream | null = null;
      let cancelled = false;

      async function startWebcam() {
        if (!navigator.mediaDevices?.getUserMedia) {
          const msg =
            lang === 'ar'
              ? 'متصفحك لا يدعم الوصول المباشر للكاميرا.'
              : 'Camera access (getUserMedia) is unavailable in this browser.';
          setWebcamErrorMsg(msg);
          onWebcamError?.(msg);
          return;
        }

        try {
          stream = await navigator.mediaDevices.getUserMedia({
            video: { width: { ideal: 1280 }, height: { ideal: 720 } },
            audio: false,
          });
          if (cancelled) {
            stream.getTracks().forEach((tr) => tr.stop());
            return;
          }
          setWebcamErrorMsg(null);
          if (videoElRef.current) {
            videoElRef.current.srcObject = stream;
            videoElRef.current.play().catch(() => {});
          }
        } catch {
          const msg =
            lang === 'ar'
              ? 'تعذر الوصول إلى كاميرا الويب. تحقق من الصلاحيات.'
              : 'Unable to access webcam. Check browser permissions or device availability.';
          if (!cancelled) {
            setWebcamErrorMsg(msg);
            onWebcamError?.(msg);
          }
        }
      }

      startWebcam();

      return () => {
        cancelled = true;
        if (stream) {
          stream.getTracks().forEach((tr) => tr.stop());
        }
        if (videoElRef.current) {
          videoElRef.current.srcObject = null;
        }
      };
    }, [sourceMode, lang, onWebcamError]);

    const getActiveMediaEl = (): HTMLVideoElement | HTMLImageElement | null => {
      if (sourceMode === 'webcam' || (sourceMode === 'upload' && uploadedVideoUrl)) {
        return videoElRef.current;
      }
      return imgElRef.current;
    };

    useImperativeHandle(ref, () => ({
      captureSnapshot: () =>
        captureCanvasDataUrl({
          mediaEl: getActiveMediaEl(),
          zones,
          detections: visibleDetections,
          showOverlays,
          timestamp: nowStr,
        }),
      startRecording: (fps = 25) => {
        if (typeof MediaRecorder === 'undefined') return false;
        try {
          const canvas = document.createElement('canvas');
          canvas.width = 1280;
          canvas.height = 720;

          const renderLoop = () => {
            drawFrameToCanvas(canvas, {
              mediaEl: getActiveMediaEl(),
              zones,
              detections: visibleDetections,
              showOverlays,
              timestamp: nowStr,
            });
            recordRafRef.current = window.requestAnimationFrame(renderLoop);
          };
          renderLoop();

          const stream = canvas.captureStream(fps);
          const mimeType = MediaRecorder.isTypeSupported('video/webm;codecs=vp9')
            ? 'video/webm;codecs=vp9'
            : MediaRecorder.isTypeSupported('video/webm')
              ? 'video/webm'
              : '';
          const recorder = mimeType
            ? new MediaRecorder(stream, { mimeType })
            : new MediaRecorder(stream);

          recordedChunksRef.current = [];
          recorder.ondataavailable = (ev) => {
            if (ev.data && ev.data.size > 0) {
              recordedChunksRef.current.push(ev.data);
            }
          };
          recorder.start(250);
          mediaRecorderRef.current = recorder;
          return true;
        } catch {
          return false;
        }
      },
      stopRecording: () =>
        new Promise((resolve) => {
          if (recordRafRef.current !== null) {
            window.cancelAnimationFrame(recordRafRef.current);
            recordRafRef.current = null;
          }
          const recorder = mediaRecorderRef.current;
          if (!recorder || recorder.state === 'inactive') {
            resolve(null);
            return;
          }
          recorder.onstop = () => {
            mediaRecorderRef.current = null;
            if (recordedChunksRef.current.length === 0) {
              resolve(null);
              return;
            }
            const blob = new Blob(recordedChunksRef.current, { type: 'video/webm' });
            resolve(URL.createObjectURL(blob));
          };
          recorder.stop();
        }),
    }));

    useEffect(() => {
      return () => {
        if (recordRafRef.current !== null) {
          window.cancelAnimationFrame(recordRafRef.current);
        }
        if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
          mediaRecorderRef.current.stop();
        }
      };
    }, []);

    const formatRecTime = (secs: number) => {
      const m = Math.floor(secs / 60);
      const s = secs % 60;
      return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
    };

    return (
      <div
        ref={activeRef}
        className="relative aspect-video w-full bg-light-inverse-surface overflow-hidden select-none"
      >
        {sourceMode === 'webcam' ? (
          webcamErrorMsg ? (
            <div className="w-full h-full flex flex-col items-center justify-center p-6 text-center bg-navy text-on-navy gap-2">
              <span className="font-title text-[16px] font-semibold">Webcam Unavailable</span>
              <span className="text-[13px] text-on-navy/80 max-w-md">{webcamErrorMsg}</span>
            </div>
          ) : (
            <video
              ref={videoElRef}
              autoPlay
              playsInline
              muted
              className="w-full h-full object-cover"
            />
          )
        ) : sourceMode === 'upload' && uploadedVideoUrl ? (
          <video
            ref={videoElRef}
            src={uploadedVideoUrl}
            controls
            autoPlay
            loop
            muted
            className="w-full h-full object-cover"
          />
        ) : (
          <img
            ref={imgElRef}
            src={ASSETS.liveWarehouseFeed}
            alt="Live warehouse camera feed showing workers with AI safety detection overlays"
            referrerPolicy="no-referrer"
            className="w-full h-full object-cover"
          />
        )}

        {/* AI Overlays Wrapper */}
        {showOverlays && (
          <div className="absolute inset-0 pointer-events-none">
            {/* Translucent Red Restricted Zone Polygons */}
            <svg
              viewBox="0 0 1000 562"
              preserveAspectRatio="none"
              className="absolute inset-0 w-full h-full"
              aria-hidden="true"
            >
              {zones
                .filter((z) => z.active)
                .map((zone) => {
                  const pts = zone.points.map((p) => `${p.x},${p.y}`).join(' ');
                  return (
                    <polygon
                      key={zone.id}
                      points={pts}
                      fill="rgba(220, 38, 38, 0.20)"
                      stroke={zone.color}
                      strokeWidth="3"
                      strokeDasharray="10 6"
                    />
                  );
                })}
            </svg>

            {zones.some((z) => z.active) && (
              <div className="absolute bottom-[10%] end-[6%] px-2.5 py-1 rounded-sm bg-severity-critical text-on-severity-critical font-label text-[12px] font-medium shadow-sm">
                {lang === 'ar' ? zones[0].nameAr : zones[0].name}
              </div>
            )}

            {/* Detection Bounding Boxes */}
            {visibleDetections.map((box) => {
              const isCompliant = box.status === 'compliant';
              const borderCls = isCompliant ? 'border-compliant' : 'border-severity-critical';
              const badgeCls = isCompliant
                ? 'bg-compliant text-on-compliant'
                : 'bg-severity-critical text-on-severity-critical';
              return (
                <div
                  key={box.id}
                  style={{
                    top: `${box.topPct}%`,
                    insetInlineStart: `${box.startPct}%`,
                    width: `${box.widthPct}%`,
                    height: `${box.heightPct}%`,
                  }}
                  className={`absolute border-2 ${borderCls} rounded-sm`}
                >
                  <div
                    className={`inline-flex items-center gap-1 px-2 py-0.5 ${badgeCls} font-mono text-[11px] sm:text-[12px] font-medium tabular-nums -translate-y-full rounded-t-sm whitespace-nowrap`}
                  >
                    <span>
                      {lang === 'ar' ? box.labelAr : box.label} {box.confidence}%
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {/* Timestamp & Recording Badge */}
        <div className="absolute bottom-3 start-3 flex items-center gap-2 pointer-events-none">
          <span className="px-2.5 py-1 rounded-sm bg-light-inverse-surface/85 text-light-inverse-on-surface font-mono text-[12px] sm:text-[13px] font-medium tabular-nums">
            {nowStr}
          </span>
          {isRecording && (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-sm bg-severity-critical text-on-severity-critical font-label text-[12px] font-semibold tabular-nums">
              <span className="w-2 h-2 rounded-full bg-on-severity-critical animate-pulse" />
              <span>REC {formatRecTime(recordingSeconds)}</span>
            </span>
          )}
        </div>
      </div>
    );
  }
);
