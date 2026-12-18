import { useCallback, useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { api, errorMessage, type Geometry } from '../api';
import { isStep, isStl, parseStl } from '../stl';

interface Props {
  geometry: Geometry | null;
  onStatus: (msg: string, kind?: 'info' | 'error') => void;
}

interface SceneRefs {
  renderer: THREE.WebGLRenderer;
  scene: THREE.Scene;
  camera: THREE.PerspectiveCamera;
  controls: OrbitControls;
  mesh: THREE.Mesh | null;
  grid: THREE.GridHelper;
  axes: THREE.AxesHelper;
  home: { position: THREE.Vector3; target: THREE.Vector3 } | null;
}

export default function Viewer3D({ geometry, onStatus }: Props) {
  const mountRef = useRef<HTMLDivElement>(null);
  const refs = useRef<SceneRefs | null>(null);
  const [loadingText, setLoadingText] = useState<string | null>(null);
  const [viewerError, setViewerError] = useState<string | null>(null);
  const [wireframe, setWireframe] = useState(false);
  const [meshTriangles, setMeshTriangles] = useState<number | null>(null);

  // Scene setup (once).
  useEffect(() => {
    const mount = mountRef.current;
    if (!mount) return;
    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    mount.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x14181d);
    const camera = new THREE.PerspectiveCamera(45, 1, 0.01, 100000);
    camera.position.set(120, 90, 120);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;

    scene.add(new THREE.AmbientLight(0xffffff, 0.55));
    const key = new THREE.DirectionalLight(0xffffff, 1.6);
    key.position.set(1, 1.4, 0.8);
    scene.add(key);
    const fill = new THREE.DirectionalLight(0xbcd3ff, 0.5);
    fill.position.set(-1, -0.4, -0.8);
    scene.add(fill);

    const grid = new THREE.GridHelper(200, 20, 0x3a4656, 0x242c36);
    scene.add(grid);
    const axes = new THREE.AxesHelper(60);
    scene.add(axes);

    refs.current = { renderer, scene, camera, controls, mesh: null, grid, axes, home: null };

    const resize = () => {
      const w = mount.clientWidth || 1;
      const h = mount.clientHeight || 1;
      renderer.setSize(w, h);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    };
    resize();
    const observer = new ResizeObserver(resize);
    observer.observe(mount);

    let raf = 0;
    const loop = () => {
      raf = requestAnimationFrame(loop);
      controls.update();
      renderer.render(scene, camera);
    };
    loop();

    return () => {
      cancelAnimationFrame(raf);
      observer.disconnect();
      controls.dispose();
      renderer.dispose();
      mount.removeChild(renderer.domElement);
      refs.current = null;
    };
  }, []);

  const fitCamera = useCallback((object: THREE.Object3D) => {
    const r = refs.current;
    if (!r) return;
    const box = new THREE.Box3().setFromObject(object);
    const sphere = box.getBoundingSphere(new THREE.Sphere());
    const radius = Math.max(sphere.radius, 1e-6);
    const dist = radius / Math.sin((r.camera.fov * Math.PI) / 360) * 1.05;
    const dir = new THREE.Vector3(1, 0.65, 1).normalize();
    r.camera.position.copy(sphere.center).addScaledVector(dir, dist);
    r.camera.near = Math.max(dist / 1000, 0.001);
    r.camera.far = dist * 100;
    r.camera.updateProjectionMatrix();
    r.controls.target.copy(sphere.center);
    r.controls.update();
    r.home = { position: r.camera.position.clone(), target: sphere.center.clone() };
    // Scale helpers to the part.
    const size = box.getSize(new THREE.Vector3());
    const span = Math.max(size.x, size.y, size.z, 1);
    r.grid.scale.setScalar(span / 100);
    r.grid.position.set(sphere.center.x, box.min.y, sphere.center.z);
    r.axes.scale.setScalar(span / 60);
    r.axes.position.copy(box.min);
  }, []);

  // Load / clear mesh when selection changes.
  useEffect(() => {
    const r = refs.current;
    if (!r) return;
    if (r.mesh) {
      r.scene.remove(r.mesh);
      r.mesh.geometry.dispose();
      (r.mesh.material as THREE.Material).dispose();
      r.mesh = null;
    }
    setMeshTriangles(null);
    setViewerError(null);
    const stl = geometry ? isStl(geometry.filename, geometry.format) : false;
    const stepFile = geometry ? isStep(geometry.filename, geometry.format) : false;
    if (!geometry || (!stl && !stepFile)) return;

    let cancelled = false;
    setLoadingText('Loading geometry…');
    api
      .geometryFile(geometry.id)
      .then(async (bytes) => {
        if (cancelled) return null;
        if (stl) return parseStl(bytes);
        // Lazy-load the OpenCascade WASM tessellator only for STEP files.
        setLoadingText('Tessellating STEP…');
        const { parseStep } = await import('../step');
        return parseStep(bytes);
      })
      .then((geo) => {
        if (cancelled || !geo || !refs.current) return;
        const material = new THREE.MeshStandardMaterial({
          color: 0x7fb2e5,
          metalness: 0.05,
          roughness: 0.55,
          flatShading: true,
          side: THREE.DoubleSide,
        });
        const mesh = new THREE.Mesh(geo, material);
        refs.current.mesh = mesh;
        refs.current.scene.add(mesh);
        const index = geo.getIndex();
        setMeshTriangles(
          (index ? index.count : geo.getAttribute('position').count) / 3,
        );
        fitCamera(mesh);
        onStatus(`Loaded ${geometry.filename} in viewer.`);
      })
      .catch((err) => {
        if (cancelled) return;
        setViewerError(errorMessage(err));
        onStatus(`Viewer: ${errorMessage(err)}`, 'error');
      })
      .finally(() => {
        if (!cancelled) setLoadingText(null);
      });
    return () => {
      cancelled = true;
    };
    // onStatus is stable enough via useCallback in App; geometry id drives reload.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [geometry?.id, fitCamera]);

  useEffect(() => {
    const mesh = refs.current?.mesh;
    if (mesh) (mesh.material as THREE.MeshStandardMaterial).wireframe = wireframe;
  }, [wireframe, meshTriangles]);

  const resetCamera = () => {
    const r = refs.current;
    if (!r) return;
    if (r.mesh) fitCamera(r.mesh);
    else if (r.home) {
      r.camera.position.copy(r.home.position);
      r.controls.target.copy(r.home.target);
      r.controls.update();
    }
  };

  const unsupported =
    geometry &&
    !isStl(geometry.filename, geometry.format) &&
    !isStep(geometry.filename, geometry.format);

  return (
    <div className="viewer">
      <div className="viewer-canvas" ref={mountRef} />
      <div className="viewer-toolbar">
        <button type="button" onClick={resetCamera} disabled={!geometry}>
          Reset camera
        </button>
        <label className="check">
          <input
            type="checkbox"
            checked={wireframe}
            onChange={(e) => setWireframe(e.target.checked)}
          />
          Wireframe
        </label>
        {meshTriangles !== null && (
          <span className="muted">{meshTriangles.toLocaleString()} triangles</span>
        )}
      </div>
      {!geometry && (
        <div className="viewer-placeholder">
          <p>No geometry selected.</p>
          <p className="muted">
            Create or select a project, upload an STL or STEP file, then select it to view
            it here. Drag to orbit, scroll to zoom, right-drag to pan.
          </p>
        </div>
      )}
      {geometry && viewerError && (
        <div className="viewer-placeholder">
          <p>{geometry.filename}</p>
          <p className="muted">Preview failed: {viewerError}</p>
        </div>
      )}
      {unsupported && (
        <div className="viewer-placeholder">
          <p>{geometry.filename}</p>
          <p className="muted">Preview is available for STL and STEP geometry.</p>
        </div>
      )}
      {loadingText && <div className="viewer-loading">{loadingText}</div>}
    </div>
  );
}
