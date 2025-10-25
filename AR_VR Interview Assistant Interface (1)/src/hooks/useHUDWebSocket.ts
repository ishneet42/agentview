import { useEffect, useState, useRef } from 'react';

export interface HUDData {
  pace_wpm: number;
  tension: number;
  trigger_rate_per_min: number;
  pause_ratio: number;
  suggestions?: string[];
  next_questions?: string[];
  cue?: string;
}

interface UseHUDWebSocketReturn {
  data: HUDData | null;
  isConnected: boolean;
  error: string | null;
}

export function useHUDWebSocket(url: string): UseHUDWebSocketReturn {
  const [data, setData] = useState<HUDData | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimeoutRef = useRef<number | null>(null);

  useEffect(() => {
    let isMounted = true;

    function connect() {
      try {
        console.log(`🔌 Connecting to HUD WebSocket: ${url}`);
        const ws = new WebSocket(url);
        wsRef.current = ws;

        ws.onopen = () => {
          if (!isMounted) return;
          console.log('✅ HUD WebSocket CONNECTED - Ready to receive data!');
          setIsConnected(true);
          setError(null);
        };

        ws.onmessage = (event) => {
          if (!isMounted) return;
          try {
            console.log('📨 RAW MESSAGE RECEIVED:', event.data.substring(0, 200));
            const parsedData = JSON.parse(event.data) as HUDData;
            console.log('📊 HUD Update parsed:', parsedData);
            setData(parsedData);
          } catch (err) {
            console.error('❌ Failed to parse HUD message:', err);
            setError('Failed to parse data');
          }
        };

        ws.onerror = (err) => {
          if (!isMounted) return;
          console.error('❌ HUD WebSocket ERROR:', err);
          setError('WebSocket connection error');
          setIsConnected(false);
        };

        ws.onclose = (event) => {
          if (!isMounted) return;
          console.log(`⚠️ HUD WebSocket CLOSED - Code: ${event.code}, Reason: ${event.reason}`);
          setIsConnected(false);

          // Attempt to reconnect after 3 seconds
          if (event.code !== 1000) { // 1000 = normal closure
            console.log('🔄 Reconnecting in 3 seconds...');
            reconnectTimeoutRef.current = window.setTimeout(() => {
              if (isMounted) connect();
            }, 3000);
          }
        };

      } catch (err) {
        console.error('❌ Failed to create WebSocket:', err);
        setError('Failed to create WebSocket connection');
      }
    }

    connect();

    // Cleanup function
    return () => {
      isMounted = false;
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current);
      }
      if (wsRef.current) {
        wsRef.current.close(1000, 'Component unmounting');
        wsRef.current = null;
      }
    };
  }, [url]);

  return { data, isConnected, error };
}
