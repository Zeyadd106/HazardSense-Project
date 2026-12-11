import { API_BASE, API_ENABLED, getAccessToken } from './api';

export interface WsEvent {
  type: string;
  data: Record<string, unknown>;
  ts: string | null;
}

type Handler = (event: WsEvent) => void;

/**
 * Authenticated WebSocket client for /api/v1/ws/alerts.
 * Reconnects with exponential backoff while a handler is registered.
 */
export class AlertsSocket {
  private ws: WebSocket | null = null;
  private handlers = new Set<Handler>();
  private stopped = true;
  private retryMs = 1000;
  private retryTimer: number | null = null;

  get connected(): boolean {
    return this.ws?.readyState === WebSocket.OPEN;
  }

  start() {
    if (!API_ENABLED || !this.stopped) return;
    this.stopped = false;
    this.connect();
  }

  stop() {
    this.stopped = true;
    if (this.retryTimer !== null) {
      window.clearTimeout(this.retryTimer);
      this.retryTimer = null;
    }
    this.ws?.close();
    this.ws = null;
  }

  subscribe(handler: Handler): () => void {
    this.handlers.add(handler);
    return () => this.handlers.delete(handler);
  }

  private connect() {
    const token = getAccessToken();
    if (!token) {
      this.stopped = true;
      return;
    }
    const wsUrl = API_BASE.replace(/^http/, 'ws') + `/api/v1/ws/alerts?token=${encodeURIComponent(token)}`;
    try {
      this.ws = new WebSocket(wsUrl);
    } catch {
      this.scheduleRetry();
      return;
    }
    this.ws.onopen = () => {
      this.retryMs = 1000;
    };
    this.ws.onmessage = (ev) => {
      try {
        const parsed = JSON.parse(ev.data) as WsEvent;
        this.handlers.forEach((h) => h(parsed));
      } catch {
        // ignore malformed frames
      }
    };
    this.ws.onclose = () => {
      this.ws = null;
      if (!this.stopped) this.scheduleRetry();
    };
    this.ws.onerror = () => {
      this.ws?.close();
    };
  }

  private scheduleRetry() {
    if (this.stopped) return;
    const delay = this.retryMs;
    this.retryMs = Math.min(this.retryMs * 2, 30000);
    this.retryTimer = window.setTimeout(() => this.connect(), delay);
  }
}

export const alertsSocket = new AlertsSocket();
