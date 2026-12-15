import { UserProfile, UserRole } from '@/types/user';

// Empty by default so a same-origin local deployment works on localhost or a
// factory LAN host without embedding a machine-specific address in the build.
const DEFAULT_API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '');
const ACCESS_TOKEN_KEY = 'fabriscan_access_token';
const API_REQUEST_TIMEOUT_MS = 15_000;

export type BackendHealthResponse = {
  status: 'healthy' | 'degraded' | 'unhealthy';
  api?: string;
  database?: { status?: string };
  actuator?: { status?: string };
  storage?: { status?: string };
};

export type BackendModelRow = {
  model_version?: string;
  model_name?: string;
  status?: string;
  architecture?: string;
  quantization?: string;
  checksum_sha256?: string;
  confidence_threshold?: number | string;
  iou_threshold?: number | string;
  mask_threshold?: number | string;
};

export type BackendInspectionRequest = {
  station_id: string;
  batch_id: string;
  conveyor_speed_mps: number;
  defects_detected: {
    defect_class: string;
    confidence: number;
    surface_area_mm2: number;
    severity: 'MINOR' | 'MAJOR' | 'CRITICAL';
    bbox_normalized: [number, number, number, number];
  }[];
  rejection_actuated: boolean;
  frame_timestamp: string;
  inspection_id: string;
  panel_serial_id: string;
  frame_jpeg_base64: string;
  mask_png_base64: string;
};

export type BackendInspectionResponse = {
  status: string;
  audit_uuid: string;
  batch_current_ftr: number;
  line_action: string;
};

export type BackendLineState = {
  line_id: string;
  status: 'RUNNING' | 'LINE_INTERRUPT_WARNING';
  reason: string;
};

export type BackendBatchIdentity = {
  batch_id: string;
  line_id: string;
};

export type CreateBackendBatchRequest = {
  batch_id: string;
  line_id: string;
  supplier_code: string;
  material_grade: string;
};

export type BackendBatch = BackendBatchIdentity & {
  supplier_code: string;
  material_grade: string;
  status: string;
};

export type BackendCalibration = {
  calibration_id?: string;
  camera_id: string;
  station_id: string;
  pixels_per_mm: number | string;
  version: number;
  status: string;
  change_reason?: string | null;
  effective_from?: string;
  created_at?: string;
};

export type BackendAuthResponse = {
  access_token: string;
  token_type: string;
  user: {
    user_id: string;
    username: string;
    email: string;
    full_name: string;
    role: string;
    station_scope?: string | null;
    supplier_code?: string | null;
    is_active: boolean;
    created_at?: string;
  };
};

function resolveApiBase(): string {
  if (import.meta.env.VITE_API_BASE_URL) {
    return import.meta.env.VITE_API_BASE_URL.replace(/\/$/, '');
  }
  if (typeof window !== 'undefined' && (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1')) {
    return '/api/v1';
  }
  return DEFAULT_API_BASE.replace(/\/$/, '');
}

export function getStoredAccessToken(): string | null {
  try {
    return localStorage.getItem(ACCESS_TOKEN_KEY);
  } catch {
    return null;
  }
}

export function storeAccessToken(token: string): void {
  try {
    localStorage.setItem(ACCESS_TOKEN_KEY, token);
  } catch {
    // ignored when storage is unavailable
  }
}

export function clearAccessToken(): void {
  try {
    localStorage.removeItem(ACCESS_TOKEN_KEY);
  } catch {
    // ignored when storage is unavailable
  }
}

async function withRequestTimeout<T>(
  request: (signal: AbortSignal) => Promise<T>,
  requestPath: string,
  upstreamSignal?: AbortSignal | null,
): Promise<T> {
  const controller = new AbortController();
  let timedOut = false;
  const abortFromCaller = () => controller.abort(upstreamSignal?.reason);
  if (upstreamSignal?.aborted) {
    abortFromCaller();
  } else {
    upstreamSignal?.addEventListener('abort', abortFromCaller, { once: true });
  }
  const timeoutId = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, API_REQUEST_TIMEOUT_MS);

  try {
    return await request(controller.signal);
  } catch (error: unknown) {
    if (timedOut) {
      throw new Error(`Request timed out after ${API_REQUEST_TIMEOUT_MS / 1000} seconds: ${requestPath}`);
    }
    throw error;
  } finally {
    clearTimeout(timeoutId);
    upstreamSignal?.removeEventListener('abort', abortFromCaller);
  }
}

async function apiRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers || {});
  const token = getStoredAccessToken();

  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  if (!(options.body instanceof FormData) && options.body !== undefined && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const { response, rawText } = await withRequestTimeout(
    async (signal) => {
      const response = await fetch(`${resolveApiBase()}${path}`, {
        ...options,
        headers,
        signal,
      });
      return { response, rawText: await response.text() };
    },
    path,
    options.signal,
  );
  let data: unknown = null;
  if (rawText) {
    try {
      data = JSON.parse(rawText);
    } catch {
      data = rawText;
    }
  }

  if (!response.ok) {
    const message =
      typeof data === 'object' && data !== null && 'error' in data && data.error && typeof data.error === 'object' && 'message' in data.error
        ? String((data as { error: { message?: string } }).error.message)
        : typeof data === 'string'
          ? data
          : 'Request failed';

    const error = new Error(message || 'Request failed') as Error & { status?: number; payload?: unknown };
    error.status = response.status;
    error.payload = data;
    throw error;
  }

  return data as T;
}

function mapBackendRole(role: string): UserRole {
  switch (role) {
    case 'LINE_QC_INSPECTOR':
      return 'QC_INSPECTOR';
    case 'PLANT_QA_SUPERVISOR':
      return 'QA_SUPERVISOR';
    case 'SUPPLIER_QA':
      return 'SUPPLIER_QA';
    case 'SYSTEM_ADMINISTRATOR':
      return 'ADMIN';
    default:
      return 'QC_INSPECTOR';
  }
}

function mapBackendUser(user: BackendAuthResponse['user']): UserProfile {
  const fullName = user.full_name?.trim() || user.username || 'Operator';
  const initials = fullName
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((segment) => segment[0]?.toUpperCase() || '')
    .join('') || 'OP';

  return {
    id: user.user_id || user.username,
    userId: user.username || user.user_id,
    username: user.username,
    name: fullName,
    fullName,
    email: user.email || `${user.username}@maruti-fabriscan.internal`,
    role: mapBackendRole(user.role),
    roleTitle:
      mapBackendRole(user.role) === 'QC_INSPECTOR'
        ? 'QC Line Inspector'
        : mapBackendRole(user.role) === 'QA_SUPERVISOR'
          ? 'QA Supervisor'
          : mapBackendRole(user.role) === 'SUPPLIER_QA'
            ? 'Supplier QA Auditor'
            : 'System Administrator',
    station: user.station_scope || 'Connected station',
    stationAssignment: user.station_scope || 'Connected station',
    shift: 'Connected edge shift',
    avatarInitials: initials,
    employeeId: user.user_id.slice(0, 8).toUpperCase(),
    lastLoginAt: new Date().toISOString(),
  };
}

export async function loginWithBackend(username: string, password: string): Promise<UserProfile> {
  const response = await apiRequest<BackendAuthResponse>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  });

  storeAccessToken(response.access_token);
  return mapBackendUser(response.user);
}

export async function getSystemHealth(): Promise<BackendHealthResponse> {
  return apiRequest<BackendHealthResponse>('/health');
}

export async function getSystemModels(): Promise<BackendModelRow[]> {
  return apiRequest<BackendModelRow[]>('/system/models');
}

export async function getSystemModelArtifact(modelVersion: string): Promise<Uint8Array> {
  const path = `/system/models/${encodeURIComponent(modelVersion)}/artifact`;
  const { response, bytes } = await withRequestTimeout(
    async (signal) => {
      const response = await fetch(`${resolveApiBase()}${path}`, { signal });
      return {
        response,
        bytes: await response.arrayBuffer(),
      };
    },
    path,
  );

  if (!response.ok) {
    const message = new TextDecoder().decode(bytes);
    throw new Error(`Unable to download AI model (${response.status}): ${message || response.statusText}`);
  }

  return new Uint8Array(bytes);
}

export async function getActiveCalibration(cameraId: string): Promise<BackendCalibration> {
  return apiRequest<BackendCalibration>(`/calibration/${encodeURIComponent(cameraId)}`);
}

export async function getCalibrationHistory(cameraId: string): Promise<BackendCalibration[]> {
  return apiRequest<BackendCalibration[]>(`/calibration?camera_id=${encodeURIComponent(cameraId)}`);
}

export async function updateCalibration(
  cameraId: string,
  payload: {
    camera_id: string;
    station_id: string;
    pixels_per_mm: number;
    change_reason: string;
  },
): Promise<BackendCalibration> {
  return apiRequest<BackendCalibration>(`/calibration/${encodeURIComponent(cameraId)}`, {
    method: 'PUT',
    body: JSON.stringify(payload),
  });
}

export async function updateLineState(payload: BackendLineState): Promise<void> {
  await apiRequest<{ line_id: string; status: string; acknowledged: boolean }>('/system/line-state', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function getBatchLineId(batchId: string): Promise<string> {
  const batch = await apiRequest<BackendBatchIdentity>(`/batches/${encodeURIComponent(batchId)}`);
  return batch.line_id;
}

export async function createBackendBatch(payload: CreateBackendBatchRequest): Promise<BackendBatch> {
  return apiRequest<BackendBatch>('/batches', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function recordInspectionWithBackend(
  payload: BackendInspectionRequest
): Promise<BackendInspectionResponse> {
  return apiRequest<BackendInspectionResponse>('/inspections/record', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

/** Idempotent archive replay; the server must never dispatch a late actuator pulse. */
export async function archiveInspectionWithBackend(
  payload: BackendInspectionRequest
): Promise<BackendInspectionResponse> {
  return apiRequest<BackendInspectionResponse>('/inspections/archive', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function downloadBatchEvidencePdf(batchId: string): Promise<void> {
  const headers = new Headers();
  const token = getStoredAccessToken();
  if (token) headers.set('Authorization', `Bearer ${token}`);
  const response = await fetch(`${resolveApiBase()}/reports/non-conformance/${encodeURIComponent(batchId)}`, { headers });
  if (!response.ok) throw new Error(`Evidence PDF download failed (${response.status}).`);
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  try {
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = `MSIL_NCR_${batchId.replace(/[^a-zA-Z0-9_-]/g, '_')}.pdf`;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
  } finally {
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
}
