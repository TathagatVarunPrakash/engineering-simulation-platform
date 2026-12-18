import { useRef, useState } from 'react';
import { api, errorMessage, type EnvironmentDataset, type Id } from '../api';
import { fmt } from '../format';

interface Props {
  projectId: Id | null;
  datasets: EnvironmentDataset[];
  onChanged: () => Promise<void>;
  onStatus: (msg: string, kind?: 'info' | 'error') => void;
}

/** Render an unknown summary object as key/value rows (defensive). */
function Summary({ data }: { data: Record<string, unknown> }) {
  const entries = Object.entries(data).filter(
    ([, v]) => v === null || ['string', 'number', 'boolean'].includes(typeof v),
  );
  const nested = Object.entries(data).filter(
    ([, v]) => v !== null && typeof v === 'object',
  );
  return (
    <>
      {entries.length > 0 && (
        <table className="kv">
          <tbody>
            {entries.map(([k, v]) => (
              <tr key={k}>
                <th>{k}</th>
                <td>{fmt(v)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {nested.map(([k, v]) => (
        <details key={k}>
          <summary>{k}</summary>
          {Array.isArray(v) ? (
            <p className="muted">{v.map((item) => fmt(item)).join(', ')}</p>
          ) : (
            <Summary data={v as Record<string, unknown>} />
          )}
        </details>
      ))}
    </>
  );
}

export default function EnvironmentPanel({ projectId, datasets, onChanged, onStatus }: Props) {
  const fileRef = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);

  const upload = async (file: File) => {
    if (projectId === null) return onStatus('Select a project before uploading environment data.', 'error');
    setBusy(true);
    try {
      const ds = await api.uploadEnvironment(projectId, file);
      onStatus(`Environment data "${ds.filename ?? ds.name ?? file.name}" uploaded.`);
      await onChanged();
    } catch (err) {
      onStatus(`Environment upload failed: ${errorMessage(err)}`, 'error');
    } finally {
      setBusy(false);
      if (fileRef.current) fileRef.current.value = '';
    }
  };

  return (
    <section className="panel-section">
      <h3>Environment data</h3>
      <p className="muted">
        Upload a CSV time series (e.g. temperature / humidity over time) for the selected project.
      </p>
      <input
        ref={fileRef}
        type="file"
        accept=".csv,text/csv"
        disabled={busy || projectId === null}
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) void upload(f);
        }}
      />
      {projectId === null && <p className="muted">Select a project first.</p>}
      {busy && <p className="muted">Uploading…</p>}

      <h4>Datasets{datasets.length ? ` (${datasets.length})` : ''}</h4>
      {datasets.length === 0 ? (
        <p className="muted">No environment datasets for this project yet.</p>
      ) : (
        datasets.map((ds, i) => {
          const summary =
            ds.summary && typeof ds.summary === 'object' ? ds.summary : undefined;
          const rest: Record<string, unknown> = { ...ds };
          delete rest.summary;
          return (
            <div className="card" key={String(ds.id ?? i)}>
              <strong>{ds.filename ?? ds.name ?? `Dataset ${i + 1}`}</strong>
              <Summary data={summary ?? rest} />
            </div>
          );
        })
      )}
    </section>
  );
}
