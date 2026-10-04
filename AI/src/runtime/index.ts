import { RuntimeCapabilities } from "../types/index.js";

export class RuntimeModule {
  private capabilities: RuntimeCapabilities | null = null;

  /**
   * Detects available runtime backends in the browser / edge client
   */
  public async detectCapabilities(): Promise<RuntimeCapabilities> {
    if (this.capabilities) return this.capabilities;

    const hasWasm = typeof WebAssembly !== "undefined" && typeof WebAssembly.validate === "function";

    // Detect WASM SIMD support (test minimal SIMD bytecode)
    let hasSimd = false;
    if (hasWasm) {
      try {
        const simdTestBytes = new Uint8Array([
          0, 97, 115, 109, 1, 0, 0, 0, 1, 5, 1, 96, 0, 1, 123, 3, 2, 1, 0, 10,
          10, 1, 8, 0, 125, 0, 0, 0, 0, 11
        ]);
        hasSimd = WebAssembly.validate(simdTestBytes);
      } catch {
        hasSimd = false;
      }
    }

    const hasSharedArrayBuffer = typeof SharedArrayBuffer !== "undefined";
    const hasThreads = typeof Worker !== "undefined" && hasSharedArrayBuffer;

    // Detect WebGPU support
    let hasWebGPU = false;
    if (typeof navigator !== "undefined" && (navigator as any).gpu) {
      try {
        const adapter = await (navigator as any).gpu.requestAdapter();
        hasWebGPU = !!adapter;
      } catch {
        hasWebGPU = false;
      }
    }

    const hasCameraApi =
      typeof navigator !== "undefined" &&
      !!navigator.mediaDevices &&
      typeof navigator.mediaDevices.getUserMedia === "function";

    this.capabilities = {
      wasm: hasWasm,
      simd: hasSimd,
      threads: hasThreads,
      webgpu: hasWebGPU,
      sharedArrayBuffer: hasSharedArrayBuffer,
      cameraApi: hasCameraApi
    };

    return this.capabilities;
  }

  /**
   * Selects optimal execution backend based on hardware & browser capabilities
   */
  public async selectBackend(preferWebGPU = false): Promise<"webgpu" | "wasm-simd" | "wasm"> {
    const caps = await this.detectCapabilities();

    if (preferWebGPU && caps.webgpu) {
      return "webgpu";
    }

    if (caps.wasm && caps.simd) {
      return "wasm-simd";
    }

    return "wasm";
  }
}
