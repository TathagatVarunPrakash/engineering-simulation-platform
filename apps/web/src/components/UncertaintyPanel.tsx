import { useMemo, useState } from 'react';
import {
  api,
  errorMessage,
  type Distribution,
  type Id,
  type UncertaintyResult,
  type UncertaintyVariable,
} from '../api';
import { fmt } from '../format';

interface Props {
  projectId: Id | null;
  onStatus: (msg: string, kind?: 'info' | 'error') => void;
}

interface VarForm {
  name: string;
  unit: string;
  distribution: Distribution;
  a: string; // mean | low | mu
  b: string; // std  | high | sigma
}

const LABELS: Record<Distribution, [string, string]> = {
  normal: ['Mean', 'Std dev'],
  uniform: ['Low', 'High'],
  lognormal: ['Mu (log mean)', 'Sigma (log std)'],
};

function toVariable(v: VarForm): UncertaintyVariable {
  const a = Number(v.a);
  const b = Number(v.b);
  const params: Record<string, number> =
    v.distribution === 'normal'
      ? { mean: a, std: b }
      : v.distribution === 'uniform'
        ? { low: a, high: b }
        : { mu: a, sigma: b };
  return { name: v.name.trim(), unit: v.unit.trim(), distribution: v.distribution, params };
}

function Histogram({ edges, counts }: { edges: number[]; counts: number[] }) {
  const width = 320;
  const height = 140;
  const pad = 6;
  const max = Math.max(...counts, 1);
  const barW = (width - pad * 2) / Math.max(counts.length, 1);
  return (
    <figure className="histogram">
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Histogram of sampled values">
        {counts.map((c, i) => {
          const h = ((height - 24) * c) / max;
          return (
            <rect
              key={i}
              x={pad + i * barW + 0.5}
              y={height - 18 - h}
              width={Math.max(barW - 1, 1)}
              height={h}
              className="hist-bar"
            >
              <title>
                {fmt(edges[i])} – {fmt(edges[i + 1])}: {c}
              </title>
            </rect>
          );
        })}
        <line x1={pad} y1={height - 18} x2={width - pad} y2={height - 18} className="hist-axis" />
        <text x={pad} y={height - 4} className="hist-label">{fmt(edges[0])}</text>
        <text x={width - pad} y={height - 4} textAnchor="end" className="hist-label">
          {fmt(edges[edges.length - 1])}
        </text>
      </svg>
      <figcaption className="muted">Sample histogram ({counts.length} bins)</figcaption>
    </figure>
  );
}

export default function UncertaintyPanel({ projectId, onStatus }: Props) {
  const [vars, setVars] = useState<VarForm[]>([
    { name: "Young's modulus", unit: 'MPa', distribution: 'normal', a: '3000', b: '150' },
  ]);
  const [operation, setOperation] = useState('sum');
  const [nSamples, setNSamples] = useState('10000');
  const [seed, setSeed] = useState('42');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<UncertaintyResult | null>(null);

  const setVar = (i: number, patch: Partial<VarForm>) =>
    setVars((vs) => vs.map((v, j) => (j === i ? { ...v, ...patch } : v)));

  const run = async () => {
    const variables = vars.map(toVariable);
    if (variables.some((v) => !v.name)) return onStatus('Every variable needs a name.', 'error');
    if (variables.some((v) => Object.values(v.params).some((p) => !Number.isFinite(p)))) {
      return onStatus('Distribution parameters must be numbers.', 'error');
    }
    const n = Number(nSamples);
    const s = Number(seed);
    if (!Number.isInteger(n) || n <= 0) return onStatus('Sample count must be a positive integer.', 'error');
    if (!Number.isInteger(s)) return onStatus('Seed must be an integer.', 'error');
    setBusy(true);
    try {
      const res = await api.runUncertainty({
        variables,
        operation,
        n_samples: n,
        seed: s,
        ...(projectId !== null ? { project_id: projectId } : {}),
      });
      setResult(res);
      onStatus(`Uncertainty run complete: mean ${fmt(res.mean)}, std ${fmt(res.std)}.`);
    } catch (err) {
      onStatus(`Uncertainty run failed: ${errorMessage(err)}`, 'error');
    } finally {
      setBusy(false);
    }
  };

  const ci = useMemo((): [number, number] | null => {
    const c = result?.ci95;
    if (!c) return null;
    if (Array.isArray(c) && c.length >= 2) return [c[0], c[1]];
    if (!Array.isArray(c)) {
      const lo = c.lower ?? c.low;
      const hi = c.upper ?? c.high;
      if (lo !== undefined && hi !== undefined) return [lo, hi];
    }
    return null;
  }, [result]);

  const quantileEntries = useMemo((): Array<[string, number]> => {
    const q = result?.quantiles;
    if (!q) return [];
    if (Array.isArray(q)) return q.map((v, i) => [`q${i}`, v]);
    return Object.entries(q);
  }, [result]);

  return (
    <section className="panel-section">
      <h3>Uncertainty (Monte Carlo)</h3>
      {vars.map((v, i) => (
        <div className="card" key={i}>
          <div className="row-2">
            <label>
              Name
              <input value={v.name} onChange={(e) => setVar(i, { name: e.target.value })} />
            </label>
            <label>
              Unit
              <input value={v.unit} onChange={(e) => setVar(i, { unit: e.target.value })} />
            </label>
          </div>
          <label>
            Distribution
            <select
              value={v.distribution}
              onChange={(e) => setVar(i, { distribution: e.target.value as Distribution })}
            >
              <option value="normal">Normal</option>
              <option value="uniform">Uniform</option>
              <option value="lognormal">Lognormal</option>
            </select>
          </label>
          <div className="row-2">
            <label>
              {LABELS[v.distribution][0]}
              <input inputMode="decimal" value={v.a} onChange={(e) => setVar(i, { a: e.target.value })} />
            </label>
            <label>
              {LABELS[v.distribution][1]}
              <input inputMode="decimal" value={v.b} onChange={(e) => setVar(i, { b: e.target.value })} />
            </label>
          </div>
          {vars.length > 1 && (
            <button type="button" className="ghost"
              onClick={() => setVars((vs) => vs.filter((_, j) => j !== i))}>
              Remove variable
            </button>
          )}
        </div>
      ))}
      <button
        type="button"
        onClick={() =>
          setVars((vs) => [...vs, { name: '', unit: '', distribution: 'normal', a: '0', b: '1' }])
        }
      >
        + Variable
      </button>

      <div className="row-3">
        <label>
          Operation
          <select value={operation} onChange={(e) => setOperation(e.target.value)}>
            <option value="sum">sum</option>
            <option value="product">product</option>
            <option value="identity">identity (single variable)</option>
          </select>
        </label>
        <label>
          Samples
          <input inputMode="numeric" value={nSamples} onChange={(e) => setNSamples(e.target.value)} />
        </label>
        <label>
          Seed
          <input inputMode="numeric" value={seed} onChange={(e) => setSeed(e.target.value)} />
        </label>
      </div>
      <button type="button" className="primary" onClick={run} disabled={busy}>
        {busy ? 'Running…' : 'Run Monte Carlo'}
      </button>

      {result && (
        <div className="results">
          <h4>Results</h4>
          <table className="kv">
            <tbody>
              <tr><th>Mean</th><td>{fmt(result.mean)}</td></tr>
              <tr><th>Median</th><td>{fmt(result.median)}</td></tr>
              <tr><th>Std dev</th><td>{fmt(result.std)}</td></tr>
              {ci && (
                <tr>
                  <th>95% CI</th>
                  <td>{fmt(ci[0])} – {fmt(ci[1])}</td>
                </tr>
              )}
              {quantileEntries.map(([k, v]) => (
                <tr key={k}><th>{k}</th><td>{fmt(v)}</td></tr>
              ))}
            </tbody>
          </table>

          {result.histogram && result.histogram.counts.length > 0 && (
            <Histogram edges={result.histogram.edges} counts={result.histogram.counts} />
          )}

          {result.convergence && result.convergence.length > 0 && (
            <>
              <h4>Convergence</h4>
              <table className="data">
                <thead>
                  <tr><th>n</th><th>running mean</th></tr>
                </thead>
                <tbody>
                  {result.convergence.map((c, i) => (
                    <tr key={i}>
                      <td>{fmt(c.n)}</td>
                      <td>{fmt(c.mean, 6)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
        </div>
      )}
    </section>
  );
}
