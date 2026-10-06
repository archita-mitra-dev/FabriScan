import * as ort from "onnxruntime-web";
import { RuntimeCapabilities } from "../types/index.js";

export class RuntimeModule {
  private capabilities: RuntimeCapabilities | null = null;

  /**
   * Detects available runtime backends in the browser / edge client
   */
  public async detectCapabilities(): Promise<RuntimeCapabilities> {
    if (this.capabilities) return this.capabilities;

    const hasWasm = typeof WebAssembly !== "undefined" && typeof WebAssembly.validate === "function";

    // Standard WebAssembly SIMD feature probe (Fixed per MSIL-FS-SRS-2026-V1.0)
    let hasSimd = false;
    if (hasWasm) {
      try {
        const simdTestBytes = new Uint8Array([
          0, 97, 115, 109, 1, 0, 0, 0, 1, 5, 1, 96, 0, 1, 123, 3, 2, 1, 0, 10,
          10, 1, 8, 0, 65, 0, 253, 15, 253, 98, 11
        ]);
        hasSimd = WebAssembly.validate(simdTestBytes);
      } catch {
        hasSimd = false;
      }
    }

    const hasSharedArrayBuffer = typeof SharedArrayBuffer !== "undefined";
    const isCrossOriginIsolated = typeof crossOriginIsolated !== "undefined" ? crossOriginIsolated : true;
    const canUseThreads = typeof Worker !== "undefined" && hasSharedArrayBuffer && isCrossOriginIsolated;

    let numThreads = 1;
    if (canUseThreads) {
      let hardwareThreads = 4;
      if (typeof navigator !== "undefined" && navigator.hardwareConcurrency) {
        hardwareThreads = navigator.hardwareConcurrency;
      } else {
        try {
          const os = await import("node:os");
          hardwareThreads = os.cpus()?.length || 4;
        } catch {
          hardwareThreads = 4;
        }
      }
      numThreads = Math.max(1, Math.min(4, hardwareThreads));
    } else {
      // Fall back to 1 thread when SharedArrayBuffer or cross-origin isolation is missing
      numThreads = 1;
    }

    // Configure ONNX Runtime Web environment from detected capabilities
    try {
      if (ort.env && ort.env.wasm) {
        ort.env.wasm.simd = hasSimd;
        ort.env.wasm.numThreads = numThreads;
      }
    } catch {
      // Ignored if ort.env is unconfigurable
    }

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
      threads: canUseThreads,
      webgpu: hasWebGPU,
      sharedArrayBuffer: hasSharedArrayBuffer && isCrossOriginIsolated,
      cameraApi: hasCameraApi,
      numThreads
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
