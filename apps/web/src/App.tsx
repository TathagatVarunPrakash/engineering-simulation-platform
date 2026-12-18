import { useCallback, useEffect, useRef, useState } from 'react';
import {
  api,
  API_BASE,
  errorMessage,
  type Assignment,
  type EnvironmentDataset,
  type Geometry,
  type Health,
  type Id,
  type Material,
  type Project,
} from './api';
import Viewer3D from './components/Viewer3D';
import MaterialsPanel from './components/MaterialsPanel';
import EnvironmentPanel from './components/EnvironmentPanel';
import UncertaintyPanel from './components/UncertaintyPanel';
import BenchmarkPanel from './components/BenchmarkPanel';
import PropellantPanel from './components/PropellantPanel';
import { fmt, vec } from './format';
import { isStep } from './stl';

type Tab = 'inspector' | 'environment' | 'uncertainty' | 'benchmark' | 'propellant';
type StatusKind = 'info' | 'error';

interface LogEntry {
  time: string;
  msg: string;
  kind: StatusKind;
}

export default function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState<Id | null>(null);
  const [geometries, setGeometries] = useState<Geometry[]>([]);
  const [geometryId, setGeometryId] = useState<Id | null>(null);
  const [materials, setMaterials] = useState<Material[]>([]);
  const [assignments, setAssignments] = useState<Assignment[]>([]);
  const [datasets, setDatasets] = useState<EnvironmentDataset[]>([]);
  const [tab, setTab] = useState<Tab>('inspector');
  const [log, setLog] = useState<LogEntry[]>([]);
  const [busy, setBusy] = useState(false);

  const [newProjectName, setNewProjectName] = useState('');
  const [newProjectDesc, setNewProjectDesc] = useState('');
  const [unit, setUnit] = useState('mm');
  const geometryFileRef = useRef<HTMLInputElement>(null);

  const project = projects.find((p) => String(p.id) === String(projectId)) ?? null;
  const geometry = geometries.find((g) => String(g.id) === String(geometryId)) ?? null;

  const onStatus = useCallback((msg: string, kind: StatusKind = 'info') => {
    setLog((entries) =>
      [{ time: new Date().toLocaleTimeString(), msg, kind }, ...entries].slice(0, 30),
    );
  }, []);

  const refreshHealth = useCallback(async () => {
    try {
      const h = await api.health();
      setHealth(h);
      setHealthError(null);
    } catch (err) {
      setHealth(null);
      setHealthError(errorMessage(err));
    }
  }, []);

  const refreshProjects = useCallback(async () => {
    const list = await api.listProjects();
    setProjects(list);
    return list;
  }, []);

  const refreshMaterials = useCallback(async () => {
    setMaterials(await api.listMaterials());
  }, []);

  const refreshProjectData = useCallback(
    async (id: Id) => {
      const [geo, env] = await Promise.all([
        api.listGeometry(id).catch((err) => {
          onStatus(`Geometry list failed: ${errorMessage(err)}`, 'error');
          return [] as Geometry[];
        }),
        api.listEnvironment(id).catch(() => [] as EnvironmentDataset[]),
      ]);
      setGeometries(geo);
      setDatasets(env);
      // Assignments list endpoint is not in the documented contract; try it
      // quietly and keep locally recorded assignments if it is absent.
      try {
        setAssignments(await api.listAssignments(id));
      } catch {
        setAssignments((prev) =>
          prev.filter((a) => String(a.project_id ?? id) === String(id)),
        );
      }
    },
    [onStatus],
  );

  // Initial load.
  useEffect(() => {
    void refreshHealth();
    refreshProjects()
      .then((list) => {
        if (list.length > 0) setProjectId(list[0].id);
        onStatus(
          list.length
            ? `Loaded ${list.length} project(s).`
            : 'No projects yet — create one on the left.',
        );
      })
      .catch((err) => onStatus(`Could not load projects: ${errorMessage(err)}`, 'error'));
    refreshMaterials().catch(() => {
      /* materials list is non-fatal at startup */
    });
  }, [refreshHealth, refreshProjects, refreshMaterials, onStatus]);

  useEffect(() => {
    setGeometryId(null);
    setGeometries([]);
    setDatasets([]);
    setAssignments([]);
    if (projectId !== null) void refreshProjectData(projectId);
  }, [projectId, refreshProjectData]);

  const createProject = async () => {
    if (!newProjectName.trim()) return onStatus('Project name is required.', 'error');
    setBusy(true);
    try {
      const created = await api.createProject(
        newProjectName.trim(),
        newProjectDesc.trim() || undefined,
      );
      setNewProjectName('');
      setNewProjectDesc('');
      await refreshProjects();
      setProjectId(created.id);
      onStatus(`Project "${created.name}" created.`);
    } catch (err) {
      onStatus(`Create project failed: ${errorMessage(err)}`, 'error');
    } finally {
      setBusy(false);
    }
  };

  const duplicateProject = async (p: Project) => {
    setBusy(true);
    try {
      const copy = await api.duplicateProject(p.id);
      await refreshProjects();
      setProjectId(copy.id);
      onStatus(`Duplicated "${p.name}" as "${copy.name}".`);
    } catch (err) {
      onStatus(`Duplicate failed: ${errorMessage(err)}`, 'error');
    } finally {
      setBusy(false);
    }
  };

  const deleteProject = async (p: Project) => {
    if (!window.confirm(`Delete project "${p.name}"?`)) return;
    setBusy(true);
    try {
      await api.deleteProject(p.id);
      const list = await refreshProjects();
      if (String(projectId) === String(p.id)) {
        setProjectId(list[0]?.id ?? null);
      }
      onStatus(`Project "${p.name}" deleted.`);
    } catch (err) {
      onStatus(`Delete failed: ${errorMessage(err)}`, 'error');
    } finally {
      setBusy(false);
    }
  };

  const exportProject = async (p: Project) => {
    setBusy(true);
    try {
      const data = await api.exportProject(p.id);
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${p.name.replace(/[^\w.-]+/g, '_') || 'project'}-export.json`;
      a.click();
      URL.revokeObjectURL(url);
      onStatus(`Exported "${p.name}" as JSON.`);
    } catch (err) {
      onStatus(`Export failed: ${errorMessage(err)}`, 'error');
    } finally {
      setBusy(false);
    }
  };

  const uploadGeometry = async (file: File) => {
    if (projectId === null) return onStatus('Select a project before uploading geometry.', 'error');
    setBusy(true);
    onStatus(`Uploading ${file.name} (${unit})…`);
    try {
      const created = await api.uploadGeometry(projectId, file, unit);
      await refreshProjectData(projectId);
      setGeometryId(created.id);
      onStatus(
        `Geometry "${created.filename}" uploaded` +
          (created.triangle_count != null
            ? ` — ${created.triangle_count.toLocaleString()} triangles.`
            : '.'),
      );
    } catch (err) {
      onStatus(`Geometry upload failed: ${errorMessage(err)}`, 'error');
    } finally {
      setBusy(false);
      if (geometryFileRef.current) geometryFileRef.current.value = '';
    }
  };

  const metadata = geometry?.metadata ?? null;
  const metaValue = (key: string): unknown =>
    geometry && key in geometry ? geometry[key] : metadata?.[key];

  return (
    <div className="app">
      <header className="topbar">
        <h1>Engineering Simulation Platform</h1>
        <span className="muted">v0.1 workspace</span>
        <div className="health" title={healthError ?? API_BASE}>
          <span className={`dot ${health ? 'dot-ok' : 'dot-bad'}`} />
          {health
            ? `${health.service ?? 'backend'} · ${health.status}${health.version ? ` · v${health.version}` : ''}`
            : 'backend unreachable'}
          <button type="button" className="ghost" onClick={() => void refreshHealth()}>
            ↻
          </button>
        </div>
      </header>

      <div className="workspace">
        {/* Left: projects + geometry */}
        <aside className="left">
          <section className="panel-section">
            <h3>Projects</h3>
            {projects.length === 0 ? (
              <p className="muted">No projects yet.</p>
            ) : (
              <ul className="select-list">
                {projects.map((p) => (
                  <li key={String(p.id)} className={String(p.id) === String(projectId) ? 'selected' : ''}>
                    <button type="button" className="select-main" onClick={() => setProjectId(p.id)}>
                      <strong>{p.name}</strong>
                      {p.description ? <span className="muted"> — {p.description}</span> : null}
                    </button>
                    <span className="item-actions">
                      <button type="button" className="ghost" title="Duplicate"
                        onClick={() => void duplicateProject(p)} disabled={busy}>⧉</button>
                      <button type="button" className="ghost" title="Export JSON"
                        onClick={() => void exportProject(p)} disabled={busy}>⇩</button>
                      <button type="button" className="ghost" title="Delete"
                        onClick={() => void deleteProject(p)} disabled={busy}>×</button>
                    </span>
                  </li>
                ))}
              </ul>
            )}
            <label>
              New project name
              <input value={newProjectName} onChange={(e) => setNewProjectName(e.target.value)}
                placeholder="e.g. Bracket study" />
            </label>
            <label>
              Description (optional)
              <input value={newProjectDesc} onChange={(e) => setNewProjectDesc(e.target.value)} />
            </label>
            <button type="button" className="primary" onClick={createProject} disabled={busy}>
              Create project
            </button>
          </section>

          <section className="panel-section">
            <h3>Geometry{project ? ` — ${project.name}` : ''}</h3>
            {projectId === null ? (
              <p className="muted">Select a project to see its geometry.</p>
            ) : geometries.length === 0 ? (
              <p className="muted">No geometry uploaded yet. STL and STEP files are previewed in 3D.</p>
            ) : (
              <ul className="select-list">
                {geometries.map((g) => (
                  <li key={String(g.id)} className={String(g.id) === String(geometryId) ? 'selected' : ''}>
                    <button type="button" className="select-main" onClick={() => setGeometryId(g.id)}>
                      <strong>{g.filename}</strong>
                      <span className="muted">
                        {' '}
                        {(g.format ?? '').toUpperCase()}
                        {g.triangle_count != null ? ` · ${g.triangle_count.toLocaleString()} tris` : ''}
                        {g.unit ? ` · ${g.unit}` : ''}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
            <label>
              File unit
              <select value={unit} onChange={(e) => setUnit(e.target.value)}>
                <option value="mm">mm</option>
                <option value="cm">cm</option>
                <option value="m">m</option>
                <option value="in">in</option>
              </select>
            </label>
            <input
              ref={geometryFileRef}
              type="file"
              accept=".stl,.step,.stp"
              disabled={busy || projectId === null}
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) void uploadGeometry(f);
              }}
            />
          </section>
        </aside>

        {/* Centre: viewer */}
        <main className="centre">
          <Viewer3D geometry={geometry} onStatus={onStatus} />
        </main>

        {/* Right: inspector + analysis tabs */}
        <aside className="right">
          <nav className="tabs" aria-label="Inspector panels">
            {(
              [
                ['inspector', 'Inspector'],
                ['environment', 'Environment'],
                ['uncertainty', 'Uncertainty'],
                ['benchmark', 'Benchmark'],
                ['propellant', 'Propellant'],
              ] as Array<[Tab, string]>
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                className={tab === key ? 'tab active' : 'tab'}
                onClick={() => setTab(key)}
              >
                {label}
              </button>
            ))}
          </nav>

          {tab === 'inspector' && (
            <>
              <section className="panel-section">
                <h3>Geometry inspector</h3>
                {!geometry ? (
                  <p className="muted">Select a geometry to inspect its metadata.</p>
                ) : (
                  <>
                    <table className="kv">
                      <tbody>
                        <tr><th>File</th><td>{geometry.filename}</td></tr>
                        <tr><th>Format</th><td>{fmt(geometry.format)}</td></tr>
                        <tr><th>Unit</th><td>{fmt(geometry.unit)}</td></tr>
                        <tr><th>Triangles</th><td>{fmt(geometry.triangle_count)}</td></tr>
                        <tr><th>Watertight</th><td>{fmt(geometry.watertight)}</td></tr>
                        <tr><th>Degenerate tris</th><td>{fmt(geometry.degenerate_count)}</td></tr>
                        <tr><th>BBox size</th><td>{vec(geometry.bbox?.size)}</td></tr>
                        <tr><th>BBox size (mm)</th><td>{vec(geometry.bbox?.size_mm)}</td></tr>
                        <tr><th>BBox min</th><td>{vec(geometry.bbox?.min)}</td></tr>
                        <tr><th>BBox max</th><td>{vec(geometry.bbox?.max)}</td></tr>
                        <tr><th>Preview</th><td>{fmt(geometry.preview_status)}</td></tr>
                        {metaValue('entity_count') !== undefined && (
                          <tr><th>STEP entities</th><td>{fmt(metaValue('entity_count'))}</td></tr>
                        )}
                        {geometry.sha256 && (
                          <tr>
                            <th>SHA-256</th>
                            <td className="mono" title={geometry.sha256}>
                              {geometry.sha256.slice(0, 16)}…
                            </td>
                          </tr>
                        )}
                      </tbody>
                    </table>
                    {isStep(geometry.filename, geometry.format) && (
                      <p className="muted">STEP geometry is tessellated in the browser for the 3D preview (millimetres, converted from the units declared in the file).</p>
                    )}
                    {(geometry.warnings ?? []).length > 0 && (
                      <div className="warnings">
                        <h4>Warnings</h4>
                        <ul>
                          {(geometry.warnings ?? []).map((w, i) => (
                            <li key={i}>{w}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                    {metadata && Object.keys(metadata).length > 0 && (
                      <details>
                        <summary>Raw metadata</summary>
                        <pre className="raw">{JSON.stringify(metadata, null, 2)}</pre>
                      </details>
                    )}
                  </>
                )}
              </section>
              <MaterialsPanel
                projectId={projectId}
                geometry={geometry}
                materials={materials}
                assignments={assignments}
                onMaterialsChanged={refreshMaterials}
                onAssigned={(a) =>
                  setAssignments((prev) => [
                    ...prev.filter(
                      (x) =>
                        !(
                          String(x.geometry_id) === String(a.geometry_id) &&
                          String(x.material_id) === String(a.material_id)
                        ),
                    ),
                    { ...a, project_id: a.project_id ?? projectId ?? undefined },
                  ])
                }
                onStatus={onStatus}
              />
            </>
          )}

          {tab === 'environment' && (
            <EnvironmentPanel
              projectId={projectId}
              datasets={datasets}
              onChanged={async () => {
                if (projectId !== null) await refreshProjectData(projectId);
              }}
              onStatus={onStatus}
            />
          )}
          {tab === 'uncertainty' && (
            <UncertaintyPanel projectId={projectId} onStatus={onStatus} />
          )}
          {tab === 'benchmark' && <BenchmarkPanel projectId={projectId} onStatus={onStatus} />}
          {tab === 'propellant' && (
            <PropellantPanel projectId={projectId} materials={materials} onStatus={onStatus} />
          )}
        </aside>
      </div>

      <footer className="statusbar" aria-live="polite">
        {busy && <span className="muted">Working… </span>}
        {log.length === 0 ? (
          <span className="muted">Ready. API base: {API_BASE}</span>
        ) : (
          <>
            <span className={log[0].kind === 'error' ? 'status-error' : ''}>
              {log[0].time} — {log[0].msg}
            </span>
            {log.length > 1 && (
              <details className="log-details">
                <summary>log ({log.length})</summary>
                <ul>
                  {log.map((entry, i) => (
                    <li key={i} className={entry.kind === 'error' ? 'status-error' : ''}>
                      {entry.time} — {entry.msg}
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </>
        )}
      </footer>
    </div>
  );
}
