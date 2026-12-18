// Minimal typings for occt-import-js (the package ships no TypeScript
// declarations). Only the STEP entry point used by src/step.ts is typed.
declare module 'occt-import-js' {
  export interface OcctMesh {
    name: string;
    attributes: {
      position: { array: number[] };
      normal?: { array: number[] };
    };
    index: { array: number[] };
  }

  export interface OcctResult {
    success: boolean;
    meshes?: OcctMesh[];
  }

  export interface Occt {
    ReadStepFile(
      content: Uint8Array,
      params: { linearUnit?: string } | null,
    ): OcctResult;
  }

  export default function occtimportjs(moduleArg?: {
    locateFile?: (path: string, prefix: string) => string;
  }): Promise<Occt>;
}
