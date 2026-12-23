import { useCallback, useEffect, useState } from "react";
import { ApiClientError, apiClient } from "../services/api";
import type {
  CapabilitiesResponse,
  ReadinessResponse,
  SystemStatusResponse,
} from "../types/system";

export interface SystemSnapshot {
  status: SystemStatusResponse | null;
  readiness: ReadinessResponse | null;
  capabilities: CapabilitiesResponse | null;
  loading: boolean;
  error: ApiClientError | null;
  lastCheckedAt: string | null;
  refresh: () => Promise<void>;
}

export function useSystemData(): SystemSnapshot {
  const [status, setStatus] = useState<SystemStatusResponse | null>(null);
  const [readiness, setReadiness] = useState<ReadinessResponse | null>(null);
  const [capabilities, setCapabilities] = useState<CapabilitiesResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<ApiClientError | null>(null);
  const [lastCheckedAt, setLastCheckedAt] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [statusRes, readyRes, capRes] = await Promise.all([
        apiClient.getSystemStatus(),
        apiClient.getReadiness(),
        apiClient.getCapabilities(),
      ]);
      setStatus(statusRes.data);
      setReadiness(readyRes.data);
      setCapabilities(capRes.data);
      setLastCheckedAt(new Date().toLocaleTimeString());
    } catch (err) {
      setStatus(null);
      setReadiness(null);
      setCapabilities(null);
      setError(
        err instanceof ApiClientError
          ? err
          : new ApiClientError({ message: "Unexpected error contacting backend." }),
      );
      setLastCheckedAt(new Date().toLocaleTimeString());
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return { status, readiness, capabilities, loading, error, lastCheckedAt, refresh };
}
