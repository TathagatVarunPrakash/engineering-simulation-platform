import { useState } from 'react';
import {
  api,
  errorMessage,
  type Assignment,
  type Geometry,
  type Id,
  type Material,
  type MaterialProperty,
} from '../api';
import { fmt } from '../format';

interface Props {
  projectId: Id | null;
  geometry: Geometry | null;
  materials: Material[];
  assignments: Assignment[];
  onMaterialsChanged: () => Promise<void>;
  onAssigned: (a: Assignment) => void;
  onStatus: (msg: string, kind?: 'info' | 'error') => void;
}

interface PropertyRow {
  name: string;
  value: string;
  unit: string;
  source: string;
}

const emptyRow = (): PropertyRow => ({ name: '', value: '', unit: '', source: '' });

export default function MaterialsPanel({
  projectId,
  geometry,
  materials,
  assignments,
  onMaterialsChanged,
  onAssigned,
  onStatus,
}: Props) {
  const [name, setName] = useState('');
  const [category, setCategory] = useState('polymer');
  const [description, setDescription] = useState('');
  const [source, setSource] = useState('');
  const [rows, setRows] = useState<PropertyRow[]>([
    { name: "Young's modulus", value: '3000', unit: 'MPa', source: '' },
  ]);
  const [selectedMaterial, setSelectedMaterial] = useState<string>('');
  const [busy, setBusy] = useState(false);

  const setRow = (i: number, patch: Partial<PropertyRow>) =>
    setRows((rs) => rs.map((r, j) => (j === i ? { ...r, ...patch } : r)));

  const create = async () => {
    if (!name.trim()) return onStatus('Material name is required.', 'error');
    const properties: MaterialProperty[] = [];
    for (const r of rows) {
      if (!r.name.trim()) continue;
      const value = Number(r.value);
      if (!Number.isFinite(value)) {
        return onStatus(`Property "${r.name}" needs a numeric value.`, 'error');
      }
      properties.push({
        name: r.name.trim(),
        value,
        unit: r.unit.trim(),
        ...(r.source.trim() ? { source: r.source.trim() } : {}),
      });
    }
    setBusy(true);
    try {
      const created = await api.createMaterial({
        name: name.trim(),
        category: category.trim(),
        description: description.trim(),
        source: source.trim(),
        properties,
      });
      onStatus(`Material "${created.name}" created.`);
      setSelectedMaterial(String(created.id));
      await onMaterialsChanged();
    } catch (err) {
      onStatus(`Create material failed: ${errorMessage(err)}`, 'error');
    } finally {
      setBusy(false);
    }
  };

  const assign = async () => {
    if (projectId === null) return onStatus('Select a project first.', 'error');
    if (!geometry) return onStatus('Select a geometry to assign a material to.', 'error');
    const material = materials.find((m) => String(m.id) === selectedMaterial);
    if (!material) return onStatus('Select a material to assign.', 'error');
    setBusy(true);
    try {
      const assignment = await api.assignMaterial(projectId, geometry.id, material.id);
      onAssigned({
        ...assignment,
        geometry_id: assignment.geometry_id ?? geometry.id,
        material_id: assignment.material_id ?? material.id,
      });
      onStatus(`Assigned "${material.name}" to ${geometry.filename}.`);
    } catch (err) {
      onStatus(`Assign failed: ${errorMessage(err)}`, 'error');
    } finally {
      setBusy(false);
    }
  };

  const materialName = (id: Id) =>
    materials.find((m) => String(m.id) === String(id))?.name ?? `#${id}`;

  return (
    <section className="panel-section">
      <h3>Material</h3>
      <label>
        Name
        <input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. PLA (generic)" />
      </label>
      <div className="row-2">
        <label>
          Category
          <input value={category} onChange={(e) => setCategory(e.target.value)} />
        </label>
        <label>
          Source
          <input value={source} onChange={(e) => setSource(e.target.value)} placeholder="datasheet / handbook" />
        </label>
      </div>
      <label>
        Description
        <input value={description} onChange={(e) => setDescription(e.target.value)} />
      </label>

      <h4>Properties</h4>
      {rows.map((r, i) => (
        <div className="prop-row" key={i}>
          <input aria-label="Property name" placeholder="name" value={r.name}
            onChange={(e) => setRow(i, { name: e.target.value })} />
          <input aria-label="Property value" placeholder="value" inputMode="decimal" value={r.value}
            onChange={(e) => setRow(i, { value: e.target.value })} />
          <input aria-label="Property unit" placeholder="unit" value={r.unit}
            onChange={(e) => setRow(i, { unit: e.target.value })} />
          <input aria-label="Property source" placeholder="source (opt.)" value={r.source}
            onChange={(e) => setRow(i, { source: e.target.value })} />
          <button type="button" className="ghost" aria-label="Remove property"
            onClick={() => setRows((rs) => rs.filter((_, j) => j !== i))}>
            ×
          </button>
        </div>
      ))}
      <div className="button-row">
        <button type="button" onClick={() => setRows((rs) => [...rs, emptyRow()])}>
          + Property
        </button>
        <button type="button" className="primary" onClick={create} disabled={busy}>
          Create material
        </button>
      </div>

      <h4>Assign to selected geometry</h4>
      <div className="button-row">
        <select
          aria-label="Material to assign"
          value={selectedMaterial}
          onChange={(e) => setSelectedMaterial(e.target.value)}
        >
          <option value="">Select material…</option>
          {materials.map((m) => (
            <option key={String(m.id)} value={String(m.id)}>
              {m.name}{m.category ? ` (${m.category})` : ''}
            </option>
          ))}
        </select>
        <button type="button" className="primary" onClick={assign} disabled={busy || !geometry}>
          Assign
        </button>
      </div>
      {!geometry && <p className="muted">Select a geometry on the left to enable assignment.</p>}

      {materials.length > 0 && (
        <>
          <h4>Materials ({materials.length})</h4>
          <ul className="compact-list">
            {materials.map((m) => (
              <li key={String(m.id)}>
                <strong>{m.name}</strong>
                {m.category ? <span className="muted"> · {m.category}</span> : null}
                {(m.properties ?? []).map((p, i) => (
                  <div className="muted" key={i}>
                    {p.name}: {fmt(p.value)} {p.unit}
                    {p.source ? ` (${p.source})` : ''}
                    {p.notes ? <div>{p.notes}</div> : null}
                  </div>
                ))}
              </li>
            ))}
          </ul>
        </>
      )}

      <h4>Assignments{assignments.length ? ` (${assignments.length})` : ''}</h4>
      {assignments.length === 0 ? (
        <p className="muted">No assignments yet for this project.</p>
      ) : (
        <ul className="compact-list">
          {assignments.map((a, i) => (
            <li key={String(a.id ?? i)}>
              geometry #{String(a.geometry_id)} → {materialName(a.material_id)}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
