import * as THREE from 'three';

/** Parse binary or ASCII STL bytes into a non-indexed BufferGeometry. */
export function parseStl(buffer: ArrayBuffer): THREE.BufferGeometry {
  const view = new DataView(buffer);
  const isBinary = (): boolean => {
    if (buffer.byteLength < 84) return false;
    const triangles = view.getUint32(80, true);
    return 84 + triangles * 50 === buffer.byteLength;
  };

  let positions: Float32Array;
  if (isBinary()) {
    const triangles = view.getUint32(80, true);
    positions = new Float32Array(triangles * 9);
    let offset = 84;
    for (let i = 0; i < triangles; i++) {
      offset += 12; // face normal — recomputed below
      for (let v = 0; v < 9; v++) {
        positions[i * 9 + v] = view.getFloat32(offset, true);
        offset += 4;
      }
      offset += 2; // attribute byte count
    }
  } else {
    const text = new TextDecoder().decode(buffer);
    const verts: number[] = [];
    const re = /vertex\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)/g;
    let m: RegExpExecArray | null;
    while ((m = re.exec(text)) !== null) {
      verts.push(parseFloat(m[1]), parseFloat(m[2]), parseFloat(m[3]));
    }
    if (verts.length === 0) throw new Error('No triangles found — not a valid STL file.');
    positions = new Float32Array(verts);
  }

  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geometry.computeVertexNormals();
  geometry.computeBoundingBox();
  geometry.computeBoundingSphere();
  return geometry;
}

export function isStl(filename?: string, format?: string): boolean {
  const f = (format ?? '').toLowerCase();
  return f === 'stl' || (filename ?? '').toLowerCase().endsWith('.stl');
}

export function isStep(filename?: string, format?: string): boolean {
  const f = (format ?? '').toLowerCase();
  const name = (filename ?? '').toLowerCase();
  return f === 'step' || f === 'stp' || name.endsWith('.step') || name.endsWith('.stp');
}
