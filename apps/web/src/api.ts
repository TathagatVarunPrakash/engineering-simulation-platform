// Central API client. All backend access goes through here (fetch only).
// Response shapes are coded defensively: list endpoints may return a bare
// array or an envelope ({items} / {projects} / ...), and several geometry /
// environment fields are optional in v0.1.

// Same-origin by default: the packaged app serves this UI and the API
// from one origin, and in development Vite proxies /api and /health to
// the backend on :8000 (see vite.config.ts). Set VITE_API_BASE only to
// point at a backend on another origin.
export const API_BASE: string =
  (import.meta.env.VITE_API_BASE as string | undefined)?.replace(/\/$/, '') ?? '';

export type Id = string | number;

export interface Health {
  status: string;
  service?: string;
  version?: string;
}

export interface Project {
  id: Id;
  name: string;
  description?: string | null;
  created_at?: string;
  updated_at?: string;
  [key: string]: unknown;
}

export interface BBox {
  min?: number[];
  max?: number[];
  size?: number[];
  size_mm?: number[];
}

export interface Geometry {
  id: Id;
  project_id?: Id;
  filename: string;
  format?: string;
  unit?: string;
  triangle_count?: number | null;
  bbox?: BBox | null;
  watertight?: boolean | null;
  degenerate_count?: number | null;
  preview_status?: string | null;
  warnings?: string[];
  sha256?: string;
  entity_count?: number | null;
  metadata?: Record<string, unknown> | null;
  created_at?: string;
  [key: string]: unknown;
}

export interface MaterialProperty {
  name: string;
  value: number;
  unit: string;
  source?: string;
  notes?: string;
  temperature_c?: number;
}

export interface Material {
  id: Id;
  name: string;
  category?: string;
  description?: string;
  source?: string;
  properties?: MaterialProperty[];
  version?: number | string;
  [key: string]: unknown;
}

export interface Assignment {
  id?: Id;
  project_id?: Id;
  geometry_id: Id;
  material_id: Id;
  [key: string]: unknown;
}

export interface EnvironmentDataset {
  id?: Id;
  project_id?: Id;
  filename?: string;
  name?: string;
  row_count?: number;
  column_count?: number;
  columns?: unknown;
  summary?: Record<string, unknown>;
  [key: string]: unknown;
}

export type Distribution = 'normal' | 'uniform' | 'lognormal';

export interface UncertaintyVariable {
  name: string;
  unit: string;
  distribution: Distribution;
  params: Record<string, number>;
}

export interface UncertaintyRequest {
  variables: UncertaintyVariable[];
  operation: string;
  n_samples: number;
  seed: number;
  project_id?: Id;
}

export interface UncertaintyResult {
  mean?: number;
  median?: number;
  std?: number;
  quantiles?: Record<string, number> | number[];
  ci95?: [number, number] | { lower?: number; upper?: number; low?: number; high?: number };
  histogram?: { edges: number[]; counts: number[] };
  convergence?: Array<{ n: number; mean: number }>;
  [key: string]: unknown;
}

export interface BenchmarkRequest {
  length_mm: number;
  area_mm2: number;
  area_end_mm2?: number;
  youngs_modulus_mpa: number;
  force_n: number;
  element_counts: number[];
  project_id?: Id;
}

export interface BenchmarkRow {
  n_elements: number;
  tip_displacement_mm: number;
  relative_error?: number;
  [key: string]: unknown;
}

export interface BenchmarkResult {
  analytical?:
    | number
    | { tip_displacement_mm?: number; displacement_mm?: number; [key: string]: unknown };
  analytical_tip_displacement_mm?: number;
  results?: BenchmarkRow[];
  [key: string]: unknown;
}

export interface BallisticsRequest {
  pressure_mpa?: number;
  grain_temperature_c?: number;
  burning_area_m2?: number;
  throat_area_m2?: number;
  thrust_coefficient?: number;
  web_thickness_mm?: number;
  material_id?: Id;
  project_id?: Id;
}

export interface BallisticsResult {
  operating_pressure_mpa: number;
  equilibrium_pressure_mpa: number | null;
  burn_rate_mm_s: number;
  mass_generation_rate_kg_s: number;
  burn_time_s: number;
  kn_ratio: number | null;
  thrust_n: number | null;
  formulas?: Record<string, string>;
  assumptions?: string[];
  [key: string]: unknown;
}

export interface PropellantDefaults {
  model: { filename: string; bbox_mm: number[] };
  burning_area_m2: number;
  web_thickness_mm: number;
  default_pressure_mpa: number;
  default_grain_temperature_c: number;
  default_thrust_coefficient: number;
  [key: string]: unknown;
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers:
        init?.body instanceof FormData
          ? init.headers
          : { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
    });
  } catch {
    throw new ApiError(0, `Cannot reach backend at ${API_BASE} — is it running?`);
  }
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = (await res.clone().json()) as Record<string, unknown>;
      const d = body.detail ?? body.message ?? body.error;
      if (typeof d === 'string') detail = d;
      else if (d !== undefined) detail = JSON.stringify(d);
    } catch {
      try {
        const text = await res.text();
        if (text) detail = text.slice(0, 300);
      } catch {
        /* keep statusText */
      }
    }
    throw new ApiError(res.status, `${res.status} ${detail}`);
  }
  if (res.status === 204) return undefined as T;
  const text = await res.text();
  if (!text) return undefined as T;
  try {
    return JSON.parse(text) as T;
  } catch {
    return text as T;
  }
}

/** Normalise bare-array vs envelope list responses. */
export function asList<T>(data: unknown, ...keys: string[]): T[] {
  if (Array.isArray(data)) return data as T[];
  if (data && typeof data === 'object') {
    const obj = data as Record<string, unknown>;
    for (const key of [...keys, 'items', 'results', 'data']) {
      if (Array.isArray(obj[key])) return obj[key] as T[];
    }
  }
  return [];
}

const enc = (id: Id) => encodeURIComponent(String(id));

export const api = {
  health: () => request<Health>('/health'),

  listProjects: async () => asList<Project>(await request('/api/projects'), 'projects'),
  createProject: (name: string, description?: string) =>
    request<Project>('/api/projects', {
      method: 'POST',
      body: JSON.stringify({ name, ...(description ? { description } : {}) }),
    }),
  updateProject: (id: Id, patch: Partial<Pick<Project, 'name' | 'description'>>) =>
    request<Project>(`/api/projects/${enc(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(patch),
    }),
  deleteProject: (id: Id) =>
    request<void>(`/api/projects/${enc(id)}`, { method: 'DELETE' }),
  duplicateProject: (id: Id) =>
    request<Project>(`/api/projects/${enc(id)}/duplicate`, { method: 'POST' }),
  exportProject: (id: Id) => request<unknown>(`/api/projects/${enc(id)}/export`),

  listGeometry: async (projectId: Id) =>
    asList<Geometry>(
      await request(`/api/projects/${enc(projectId)}/geometry`),
      'geometry',
      'geometries',
    ),
  uploadGeometry: (projectId: Id, file: File, unit: string) => {
    const form = new FormData();
    form.append('file', file);
    form.append('unit', unit);
    return request<Geometry>(`/api/projects/${enc(projectId)}/geometry`, {
      method: 'POST',
      body: form,
    });
  },
  geometryFile: async (geometryId: Id): Promise<ArrayBuffer> => {
    let res: Response;
    try {
      res = await fetch(`${API_BASE}/api/geometry/${enc(geometryId)}/file`);
    } catch {
      throw new ApiError(0, `Cannot reach backend at ${API_BASE}`);
    }
    if (!res.ok) throw new ApiError(res.status, `${res.status} ${res.statusText}`);
    return res.arrayBuffer();
  },

  listMaterials: async () => asList<Material>(await request('/api/materials'), 'materials'),
  createMaterial: (material: Omit<Material, 'id'>) =>
    request<Material>('/api/materials', { method: 'POST', body: JSON.stringify(material) }),
  createMaterialVersion: (id: Id, material: Omit<Material, 'id'>) =>
    request<Material>(`/api/materials/${enc(id)}/versions`, {
      method: 'POST',
      body: JSON.stringify(material),
    }),
  assignMaterial: (projectId: Id, geometryId: Id, materialId: Id) =>
    request<Assignment>(`/api/projects/${enc(projectId)}/assignments`, {
      method: 'POST',
      body: JSON.stringify({ geometry_id: geometryId, material_id: materialId }),
    }),
  /** Not in the documented contract — best-effort; callers swallow errors. */
  listAssignments: async (projectId: Id) =>
    asList<Assignment>(
      await request(`/api/projects/${enc(projectId)}/assignments`),
      'assignments',
    ),

  listEnvironment: async (projectId: Id) =>
    asList<EnvironmentDataset>(
      await request(`/api/projects/${enc(projectId)}/environment`),
      'environment',
      'datasets',
    ),
  uploadEnvironment: (projectId: Id, file: File) => {
    const form = new FormData();
    form.append('file', file);
    return request<EnvironmentDataset>(`/api/projects/${enc(projectId)}/environment`, {
      method: 'POST',
      body: form,
    });
  },

  runUncertainty: (body: UncertaintyRequest) =>
    request<UncertaintyResult>('/api/uncertainty/run', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  runBenchmarkBar: (body: BenchmarkRequest) =>
    request<BenchmarkResult>('/api/benchmark/bar', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  propellantDefaults: () =>
    request<PropellantDefaults>('/api/propellant/defaults'),
  runBallistics: (body: BallisticsRequest) =>
    request<BallisticsResult>('/api/propellant/ballistics', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
};

export function errorMessage(err: unknown): string {
  return err instanceof Error ? err.message : String(err);
}
