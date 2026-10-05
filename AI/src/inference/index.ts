import * as ort from "onnxruntime-web";
import { RuntimeCapabilities, AIErrorCode } from "../types/index.js";

export interface InferenceOutputs {
  output0: Float32Array; // [1, 42, 8400]
  output1: Float32Array; // [1, 32, 160, 160] (Prototype masks)
  inferenceTimeMs: number;
}

/**
 * Computes SHA-256 hash in browser and Node environments
 */
export async function computeSHA256(data: ArrayBuffer | Uint8Array): Promise<string> {
  const bytes = data instanceof Uint8Array ? data : new Uint8Array(data);

  if (typeof globalThis !== "undefined" && globalThis.crypto && globalThis.crypto.subtle) {
    const hashBuffer = await globalThis.crypto.subtle.digest("SHA-256", bytes as BufferSource);
    const hashArray = Array.from(new Uint8Array(hashBuffer));
    return hashArray.map(b => b.toString(16).padStart(2, "0")).join("");
  }

  try {
    const cryptoModule = await import("node:crypto");
    const hasher = cryptoModule.createHash("sha256");
    hasher.update(Buffer.from(bytes.buffer, bytes.byteOffset, bytes.byteLength));
    return hasher.digest("hex");
  } catch (err) {
    throw new Error("MODEL_LOAD_ERROR: Unable to compute cryptographic checksum");
  }
}

export class InferenceModule {
  private session: ort.InferenceSession | null = null;
  private isLoaded = false;
  private isWarmedUp = false;
  private modelChecksum?: string;
  private numThreads = 1;

  constructor() {
    // Configure ONNX Runtime Web execution flags (Spec Section 58)
    // For multithreading with SharedArrayBuffer, the web server MUST supply headers:
    // Cross-Origin-Opener-Policy: same-origin
    // Cross-Origin-Embedder-Policy: require-corp
    try {
      if (ort.env && ort.env.wasm) {
        ort.env.wasm.simd = true;
      }
    } catch {
      // Ignored if in unsupported environment
    }
  }

  public setNumThreads(numThreads: number) {
    this.numThreads = Math.max(1, numThreads);
    if (ort.env && ort.env.wasm) {
      ort.env.wasm.numThreads = this.numThreads;
    }
  }

  /**
   * Load ONNX model with selected execution backend and verify SHA-256 checksum
   */
  public async loadModel(
    modelPathOrBuffer: string | ArrayBuffer | Uint8Array,
    backend: "wasm-simd" | "webgpu" | "wasm" = "wasm-simd",
    expectedChecksum?: string
  ): Promise<void> {
    try {
      let modelBytes: Uint8Array | null = null;

      if (typeof modelPathOrBuffer === "string") {
        if (typeof window !== "undefined" || typeof fetch !== "undefined") {
          try {
            const response = await fetch(modelPathOrBuffer);
            if (!response.ok) {
              throw new Error(`HTTP error ${response.status} fetching ${modelPathOrBuffer}`);
            }
            const buffer = await response.arrayBuffer();
            modelBytes = new Uint8Array(buffer);
          } catch {
            // Fallback for Node fs
            const fs = await import("node:fs/promises");
            modelBytes = new Uint8Array(await fs.readFile(modelPathOrBuffer));
          }
        } else {
          const fs = await import("node:fs/promises");
          modelBytes = new Uint8Array(await fs.readFile(modelPathOrBuffer));
        }
      } else {
        modelBytes = modelPathOrBuffer instanceof Uint8Array
          ? modelPathOrBuffer
          : new Uint8Array(modelPathOrBuffer);
      }

      // Compute and verify checksum if expectedChecksum provided
      const actualHash = await computeSHA256(modelBytes);
      this.modelChecksum = actualHash;

      if (expectedChecksum) {
        const cleanExpected = expectedChecksum.trim().toLowerCase();
        const cleanActual = actualHash.trim().toLowerCase();
        if (cleanExpected !== cleanActual) {
          throw new Error(
            `MODEL_LOAD_ERROR: Checksum mismatch! Expected ${cleanExpected}, got ${cleanActual}`
          );
        }
      }

      const sessionOptions: ort.InferenceSession.SessionOptions = {
        executionProviders: backend === "webgpu" ? ["webgpu", "wasm"] : ["wasm"],
        graphOptimizationLevel: "all"
      };

      this.session = await ort.InferenceSession.create(modelBytes, sessionOptions);
      this.isLoaded = true;
    } catch (err: any) {
      this.isLoaded = false;
      if (err.message && err.message.startsWith("MODEL_LOAD_ERROR")) {
        throw err;
      }
      throw new Error(`MODEL_LOAD_ERROR: Failed to initialize ONNX session: ${err.message}`);
    }
  }

  public getModelChecksum(): string | undefined {
    return this.modelChecksum;
  }

  /**
   * Warm-up the inference engine before production inspection
   */
  public async warmup(iterations = 3): Promise<number[]> {
    if (!this.session) {
      throw new Error("MODEL_LOAD_ERROR: Cannot warmup without loaded ONNX session.");
    }

    const dummyInput = new Float32Array(1 * 3 * 640 * 640);
    const tensor = new ort.Tensor("float32", dummyInput, [1, 3, 640, 640]);
    const latencies: number[] = [];

    for (let i = 0; i < iterations; i++) {
      const t0 = performance.now();
      const feeds: Record<string, ort.Tensor> = {};
      const inputName = this.session.inputNames[0] || "images";
      feeds[inputName] = tensor;

      await this.session.run(feeds);
      latencies.push(performance.now() - t0);
    }

    this.isWarmedUp = true;
    return latencies;
  }

  /**
   * Run inference on the 1x3x640x640 planar tensor
   */
  public async infer(
    planarTensor: Float32Array,
    timeoutMs = 100
  ): Promise<InferenceOutputs> {
    if (!this.session) {
      throw new Error("MODEL_LOAD_ERROR: ONNX model session is not loaded.");
    }

    const t0 = performance.now();
    const inputName = this.session.inputNames[0] || "images";
    const tensor = new ort.Tensor("float32", planarTensor, [1, 3, 640, 640]);
    const feeds: Record<string, ort.Tensor> = { [inputName]: tensor };

    // Timeout guard
    const inferencePromise = this.session.run(feeds);
    let timerId: any;
    const timeoutPromise = new Promise<never>((_, reject) => {
      timerId = setTimeout(() => reject(new Error("INFERENCE_TIMEOUT: Model execution exceeded deadline")), timeoutMs);
    });

    let results: ort.InferenceSession.OnnxValueMapType;
    try {
      results = await Promise.race([inferencePromise, timeoutPromise]);
    } finally {
      clearTimeout(timerId);
    }
    const elapsed = performance.now() - t0;

    // Detect output names dynamically from ONNX graph
    const outName0 = this.session.outputNames[0];
    const outName1 = this.session.outputNames[1];

    const tensor0 = results[outName0];
    const tensor1 = results[outName1];

    if (!tensor0 || !tensor0.data) {
      throw new Error("MODEL_RUNTIME_ERROR: Model did not produce detection output tensor.");
    }

    return {
      output0: tensor0.data as Float32Array,
      output1: tensor1 ? (tensor1.data as Float32Array) : new Float32Array(32 * 160 * 160),
      inferenceTimeMs: elapsed
    };
  }

  public isReady(): boolean {
    return this.isLoaded && this.isWarmedUp;
  }

  public async dispose(): Promise<void> {
    if (this.session) {
      await this.session.release();
      this.session = null;
    }
    this.isLoaded = false;
    this.isWarmedUp = false;
  }
}

