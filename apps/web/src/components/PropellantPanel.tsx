import { useEffect, useState } from 'react';
import {
  api,
  errorMessage,
  type BallisticsResult,
  type Id,
  type Material,
} from '../api';
import { fmt } from '../format';

interface Props {
  projectId: Id | null;
  materials: Material[];
  onStatus: (msg: string, kind?: 'info' | 'error') => void;
}

/**
 * Internal ballistics for the HTPB/AP composite propellant preset:
 * Saint-Robert burn rate r = a(T)*P^n, mass generation, equilibrium
 * chamber pressure, thrust and burn-time estimates. Defaults (burning
 * area, web) come from /api/propellant/defaults as editable
 * placeholders - and properties from the seeded propellant material.
 */
export default function PropellantPanel({ projectId, materials, onStatus }: Props) {
  const [pressure, setPressure] = useState('7');
  const [temperature, setTemperature] = useState('20');
  const [burningArea, setBurningArea] = useState('');
  const [throatArea, setThroatArea] = useState('');
  const [thrustCoeff, setThrustCoeff] = useState('1.5');
  const [web, setWeb] = useState('');
  const [modelNote, setModelNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<BallisticsResult | null>(null);

  const propellant = materials.find((m) => m.category === 'propellant');

  useEffect(() => {
    api
      .propellantDefaults()
      .then((d) => {
        setBurningArea((v) => v || String(d.burning_area_m2));
        setWeb((v) => v || String(d.web_thickness_mm));
        setModelNote(
          `Default model: ${d.model.filename} (bbox ` +
            `${d.model.bbox_mm.join(' x ')} mm). Burning area and web ` +
            `thickness cannot be derived from this geometry - the ` +
            `pre-filled values are editable placeholders, set them ` +
            `from your grain design.`,
        );
      })
      .catch(() => {
        /* defaults are a convenience; manual entry still works */
      });
  }, []);

  const optional = (label: string, raw: string): number | undefined | null => {
    if (raw.trim() === '') return undefined;
    const v = Number(raw);
    if (!Number.isFinite(v) || v <= 0) {
      onStatus(`${label} must be a positive number, or left blank.`, 'error');
      return null;
    }
    return v;
  };

  const run = async () => {
    const pressureMpa = optional('Chamber pressure', pressure);
    const area = optional('Burning surface area', burningArea);
    const throat = optional('Throat area', throatArea);
    const webMm = optional('Web thickness', web);
    if (pressureMpa === null || area === null || throat === null || webMm === null) return;
    if (pressureMpa === undefined && throat === undefined) {
      return onStatus('Give a chamber pressure, a throat area, or both.', 'error');
    }
    const temp = Number(temperature);
    const cf = Number(thrustCoeff);
    if (!Number.isFinite(temp)) return onStatus('Grain temperature must be a number.', 'error');
    if (!Number.isFinite(cf) || cf <= 0) {
      return onStatus('Thrust coefficient Cf must be a positive number.', 'error');
    }
    setBusy(true);
    try {
      const res = await api.runBallistics({
        ...(pressureMpa !== undefined ? { pressure_mpa: pressureMpa } : {}),
        grain_temperature_c: temp,
        ...(area !== undefined ? { burning_area_m2: area } : {}),
        ...(throat !== undefined ? { throat_area_m2: throat } : {}),
        thrust_coefficient: cf,
        ...(webMm !== undefined ? { web_thickness_mm: webMm } : {}),
        ...(propellant ? { material_id: propellant.id } : {}),
        ...(projectId !== null ? { project_id: projectId } : {}),
      });
      setResult(res);
      onStatus(
        `Ballistics: burn rate ${fmt(res.burn_rate_mm_s, 3)} mm/s at ` +
          `${fmt(res.operating_pressure_mpa, 3)} MPa.`,
      );
    } catch (err) {
      onStatus(`Ballistics failed: ${errorMessage(err)}`, 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel-section">
      <h3>Propellant — internal ballistics</h3>
      <p className="muted">
        HTPB/AP composite propellant (representative literature values
        {propellant ? `, from material "${propellant.name}"` : ''}). Burn rate follows
        Saint-Robert r = a(T)·P<sup>n</sup> with a = 5.06 mm/s/MPa<sup>n</sup>, n = 0.35
        (≈10 mm/s at 7 MPa, 20 °C); the surface regresses normal to itself, so the bore
        opens as it burns.
      </p>
      {modelNote && <p className="muted">{modelNote}</p>}
      <div className="row-2">
        <label>
          Chamber pressure (MPa)
          <input inputMode="decimal" value={pressure}
            onChange={(e) => setPressure(e.target.value)} />
        </label>
        <label>
          Grain temperature (°C)
          <input inputMode="decimal" value={temperature}
            onChange={(e) => setTemperature(e.target.value)} />
        </label>
        <label>
          Burning surface area Ab (m²)
          <input inputMode="decimal" value={burningArea}
            onChange={(e) => setBurningArea(e.target.value)} />
        </label>
        <label>
          Throat area At (m², optional)
          <input inputMode="decimal" value={throatArea} placeholder="e.g. 0.000314"
            onChange={(e) => setThroatArea(e.target.value)} />
        </label>
        <label>
          Thrust coefficient Cf
          <input inputMode="decimal" value={thrustCoeff}
            onChange={(e) => setThrustCoeff(e.target.value)} />
        </label>
        <label>
          Web thickness (mm)
          <input inputMode="decimal" value={web}
            onChange={(e) => setWeb(e.target.value)} />
        </label>
      </div>
      <button type="button" className="primary" onClick={run} disabled={busy}>
        {busy ? 'Running…' : 'Run ballistics'}
      </button>
      <p className="muted">
        Leave pressure blank with a throat area given to solve for the equilibrium
        chamber pressure instead.
      </p>

      {result && (
        <div className="results">
          <h4>Results</h4>
          <table className="kv">
            <tbody>
              <tr><th>Operating pressure</th>
                <td>{fmt(result.operating_pressure_mpa, 4)} MPa</td></tr>
              {result.equilibrium_pressure_mpa !== null && (
                <tr><th>Equilibrium pressure</th>
                  <td>{fmt(result.equilibrium_pressure_mpa, 4)} MPa</td></tr>
              )}
              <tr><th>Burn rate</th><td>{fmt(result.burn_rate_mm_s, 4)} mm/s</td></tr>
              <tr><th>Mass generation rate</th>
                <td>{fmt(result.mass_generation_rate_kg_s, 4)} kg/s</td></tr>
              <tr><th>Burn time (web / r)</th>
                <td>{fmt(result.burn_time_s, 4)} s</td></tr>
              {result.kn_ratio !== null && (
                <tr><th>Kn = Ab / At</th><td>{fmt(result.kn_ratio, 2)}</td></tr>
              )}
              {result.thrust_n !== null && (
                <tr><th>Thrust estimate</th><td>{fmt(result.thrust_n, 2)} N</td></tr>
              )}
            </tbody>
          </table>
          {result.formulas && (
            <>
              <h4>Formulas</h4>
              <ul className="compact-list">
                {Object.values(result.formulas).map((f, i) => (
                  <li key={i} className="mono">{f}</li>
                ))}
              </ul>
            </>
          )}
          {result.assumptions && (
            <>
              <h4>Assumptions</h4>
              <ul className="compact-list">
                {result.assumptions.map((a, i) => (
                  <li key={i} className="muted">{a}</li>
                ))}
              </ul>
            </>
          )}
        </div>
      )}
    </section>
  );
}
