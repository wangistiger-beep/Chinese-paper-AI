import { useEffect, useRef, useCallback, useState } from 'react';
import type { AutopilotStatus } from '../types';

interface UseSSEOptions {
  projectId: string;
  onStatusUpdate?: (status: AutopilotStatus) => void;
  onComplete?: () => void;
  onError?: (error: Event) => void;
}

export function useSSE({ projectId, onStatusUpdate, onComplete, onError }: UseSSEOptions) {
  const [status, setStatus] = useState<AutopilotStatus | null>(null);
  const [connected, setConnected] = useState(false);
  const eventSourceRef = useRef<EventSource | null>(null);

  const connect = useCallback(() => {
    if (!projectId) return;

    const url = `/api/autopilot/${projectId}/stream`;
    const es = new EventSource(url);
    eventSourceRef.current = es;

    es.onopen = () => {
      setConnected(true);
    };

    es.addEventListener('status', (event: MessageEvent) => {
      try {
        const data: AutopilotStatus = JSON.parse(event.data);
        setStatus(data);
        onStatusUpdate?.(data);

        if (data.is_completed) {
          es.close();
          setConnected(false);
          onComplete?.();
        }
      } catch {
        // ignore parse errors
      }
    });

    es.addEventListener('complete', () => {
      es.close();
      setConnected(false);
      onComplete?.();
    });

    es.onerror = (event) => {
      setConnected(false);
      onError?.(event);
      es.close();
    };
  }, [projectId, onStatusUpdate, onComplete, onError]);

  const disconnect = useCallback(() => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
      setConnected(false);
    }
  }, []);

  useEffect(() => {
    connect();
    return () => {
      disconnect();
    };
  }, [connect, disconnect]);

  return { status, connected, disconnect };
}