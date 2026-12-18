# Engineering Simulation Platform — Web Frontend

React 18 + TypeScript + Vite + Three.js (plain three, no react-three-fiber).

## Run

```bash
npm install
npm run dev        # http://127.0.0.1:5173
npm run build      # typecheck + production build into dist/
npm run preview    # serve the production build
```

The backend base URL defaults to `http://127.0.0.1:8000`; override with
`VITE_API_BASE` (see `.env.example`).

## Layout

- `src/api.ts` — central fetch-based API client and shared types.
- `src/stl.ts` — client-side binary/ASCII STL parser.
- `src/components/Viewer3D.tsx` — Three.js viewer (orbit/zoom/pan, grid, axes,
  fit-to-bbox, reset camera, wireframe). STEP files show metadata only in v0.1.
- `src/components/` — Materials, Environment, Uncertainty (SVG histogram),
  and 1D-bar Benchmark panels.
- `src/App.tsx` — workspace shell: top bar with backend health, project /
  geometry panel (left), viewer (centre), inspector tabs (right), status log
  (bottom).
