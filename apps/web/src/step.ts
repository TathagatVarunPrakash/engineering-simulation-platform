import * as THREE from 'three';
import occtimportjs, { type Occt } from 'occt-import-js';
// Vite emits the WASM as a hashed asset in dist/ and rewrites this to its
// same-origin URL, so the packaged app stays fully offline (no CDN).
import wasmUrl from 'occt-import-js/dist/occt-import-js.wasm?url';

// The OpenCascade WASM module (~7.6 MB) is initialised once, on first use.
// Viewer3D dynamic-imports this module only when a STEP file is selected,
// so STL-only sessions never download or compile it.
let occtPromise: Promise<Occt> | null = null;

function loadOcct(): Promise<Occt> {
  if (!occtPromise) {
    occtPromise = occtimportjs({
      locateFile: (path) => (path.endsWith('.wasm') ? wasmUrl : path),
    }).catch((err) => {
      occtPromise = null; // allow a retry on the next selection
      throw err;
    });
  }
  return occtPromise;
}

/**
 * Tessellate STEP bytes into a merged, indexed BufferGeometry.
 *
 * occt-import-js returns one mesh per solid/face group with positions
 * already in model space (no per-mesh transforms), so merging is a plain
 * concatenation with index offsets. Output coordinates are millimetres:
 * OpenCascade converts from whatever unit the STEP file declares, so the
 * viewer must not rescale by the user-declared file unit.
 */
export async function parseStep(
  bytes: ArrayBuffer | Uint8Array,
): Promise<THREE.BufferGeometry> {
  const occt = await loadOcct();
  const content = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);

  let result;
  try {
    result = occt.ReadStepFile(content, { linearUnit: 'millimeter' });
  } catch {
    throw new Error('STEP tessellation failed — the file could not be parsed.');
  }
  const meshes = (result.meshes ?? []).filter(
    (m) => m.attributes.position.array.length > 0 && m.index.array.length > 0,
  );
  if (!result.success || meshes.length === 0) {
    throw new Error(
      'STEP tessellation produced no mesh — the file may be corrupt or contain no solid/surface geometry.',
    );
  }

  let vertexCount = 0;
  let indexCount = 0;
  for (const mesh of meshes) {
    vertexCount += mesh.attributes.position.array.length / 3;
    indexCount += mesh.index.array.length;
  }

  const positions = new Float32Array(vertexCount * 3);
  const indices = new Uint32Array(indexCount);
  let vertexOffset = 0;
  let indexOffset = 0;
  for (const mesh of meshes) {
    positions.set(mesh.attributes.position.array, vertexOffset * 3);
    const index = mesh.index.array;
    for (let i = 0; i < index.length; i++) {
      indices[indexOffset + i] = index[i] + vertexOffset;
    }
    vertexOffset += mesh.attributes.position.array.length / 3;
    indexOffset += index.length;
  }

  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geometry.setIndex(new THREE.BufferAttribute(indices, 1));
  geometry.computeVertexNormals();
  geometry.computeBoundingBox();
  geometry.computeBoundingSphere();
  return geometry;
}
