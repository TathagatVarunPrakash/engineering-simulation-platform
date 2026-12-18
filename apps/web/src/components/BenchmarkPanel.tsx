import { useState } from 'react';
import { api, errorMessage, type BenchmarkResult, type Id } from '../api';
import { fmt } from '../format';

interface Props {
  projectId: Id | null;
  onStatus: (msg: string, kind?: 'info' | 'error') => void;
}

function analyticalValue(result: BenchmarkResult): number | undefined {
  if (typeof result.analytical_tip_displacement_mm === 'number') {
    return result.analytical_tip_displacement_mm;
  }
  if (typeof result.analytical === 'number') return result.analytical;
  if (result.analytical && typeof result.analytical === 'object') {
    return result.analytical.tip_displacement_mm ?? result.analytical.displacement_mm;
  }
  return undefined;
}

export default function BenchmarkPanel({ projectId, onStatus }: Props) {
  const [length, setLength] = useState('100');
  const [area, setArea] = useState('50');
  const [areaEnd, setAreaEnd] = useState('25');
  const [modulus, setModulus] = useState('3000');
  const [force, setForce] = useState('500');
  const [elements, setElements] = useState('1, 2, 4, 8, 16, 64');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<BenchmarkResult | null>(null);

  const run = async () => {
    const nums = {
      length_mm: Number(length),
      area_mm2: Number(area),
      youngs_modulus_mpa: Number(modulus),
      force_n: Number(force),
    };
    if (Object.values(nums).some((v) => !Number.isFinite(v) || v === 0)) {
      return onStatus('Benchmark inputs must be non-zero numbers.', 'error');
    }
    const end = areaEnd.trim() === '' ? undefined : Number(areaEnd);
    if (end !== undefined && (!Number.isFinite(end) || end <= 0)) {
      return onStatus('End area must be a positive number, or left blank for a prismatic bar.', 'error');
    }
    const counts = elements
      .split(/[,\s]+/)
      .filter(Boolean)
      .map(Number)
      .filter((n) => Number.isInteger(n) && n > 0);
    if (counts.length === 0) {
      return onStatus('Give at least one element count, e.g. 1, 2, 4, 8.', 'error');
    }
    setBusy(true);
    try {
      const res = await api.runBenchmarkBar({
        ...nums,
        ...(end !== undefined ? { area_end_mm2: end } : {}),
        element_counts: counts,
        ...(projectId !== null ? { project_id: projectId } : {}),
      });
      setResult(res);
      onStatus('Benchmark complete — FEM tip displacement vs analytical solution below.');
    } catch (err) {
      onStatus(`Benchmark failed: ${errorMessage(err)}`, 'error');
    } finally {
      setBusy(false);
    }
  };

  const analytical = result ? analyticalValue(result) : undefined;

  return (
    <section className="panel-section">
      <h3>Benchmark — 1D bar in tension</h3>
      <p className="muted">
        Axial bar (optionally tapered) under end load. Compares the FEM tip displacement against
        the analytical solution as the mesh is refined. Defaults: polymer bar, E = 3000 MPa.
      </p>
      <div className="row-2">
        <label>
          Length (mm)
          <input inputMode="decimal" value={length} onChange={(e) => setLength(e.target.value)} />
        </label>
        <label>
          Force (N)
          <input inputMode="decimal" value={force} onChange={(e) => setForce(e.target.value)} />
        </label>
        <label>
          Area, start (mm²)
          <input inputMode="decimal" value={area} onChange={(e) => setArea(e.target.value)} />
        </label>
        <label>
          Area, end (mm², optional)
          <input inputMode="decimal" value={areaEnd} onChange={(e) => setAreaEnd(e.target.value)} />
        </label>
        <label>
          Young&apos;s modulus (MPa)
          <input inputMode="decimal" value={modulus} onChange={(e) => setModulus(e.target.value)} />
        </label>
        <label>
          Element counts
          <input value={elements} onChange={(e) => setElements(e.target.value)} />
        </label>
      </div>
      <button type="button" className="primary" onClick={run} disabled={busy}>
        {busy ? 'Running…' : 'Run benchmark'}
      </button>

      {result && (
        <div className="results">
          <h4>Convergence</h4>
          <p>
            Analytical tip displacement:{' '}
            <strong>{analytical !== undefined ? `${fmt(analytical, 6)} mm` : '—'}</strong>
          </p>
          {(result.results ?? []).length > 0 ? (
            <table className="data">
              <thead>
                <tr>
                  <th>Elements</th>
                  <th>FEM tip disp. (mm)</th>
                  <th>Relative error</th>
                </tr>
              </thead>
              <tbody>
                {(result.results ?? []).map((r, i) => {
                  const rel =
                    r.relative_error ??
                    (analytical
                      ? Math.abs(r.tip_displacement_mm - analytical) / Math.abs(analytical)
                      : undefined);
                  return (
                    <tr key={i}>
                      <td>{fmt(r.n_elements)}</td>
                      <td>{fmt(r.tip_displacement_mm, 6)}</td>
                      <td>{rel !== undefined ? `${fmt(rel * 100, 4)} %` : '—'}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          ) : (
            <p className="muted">No FEM rows returned.</p>
          )}
        </div>
      )}
    </section>
  );
}
