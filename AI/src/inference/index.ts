import * as ort from "onnxruntime-web";
import { RuntimeCapabilities, AIErrorCode } from "../types/index.js";

export interface InferenceOutputs {
  output0: Float32Array; // [1, 42, 8400]
  output1: Float32Array; // [1, 32, 160, 160] (Prototype masks)
  inferenceTimeMs: number;
}

export interface IInferenceDriver {
  loadModel(
    modelPathOrBuffer: string | ArrayBuffer | Uint8Array,
    backend?: "wasm-simd" | "webgpu" | "wasm",
    expectedChecksum?: string
  ): Promise<void>;
  warmup(iterations?: number): Promise<number[]>;
  infer(planarTensor: Float32Array, timeoutMs?: number): Promise<InferenceOutputs>;
  getModelChecksum(): string | undefined;
  isReady(): boolean;
  dispose(): Promise<void>;
  setSession?(session: any): void;
  reinitialize?(): Promise<void>;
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

/**
 * Direct In-Thread Inference Driver (used in Node.js and testing environments)
 */
export class DirectInferenceDriver implements IInferenceDriver {
  private session: ort.InferenceSession | any = null;
  private isLoaded = false;
  private isWarmedUp = false;
  private modelChecksum?: string;
  private numThreads = 1;

  public setNumThreads(numThreads: number) {
    this.numThreads = Math.max(1, numThreads);
    if (ort.env && ort.env.wasm) {
      ort.env.wasm.numThreads = this.numThreads;
    }
  }

  public setSession(mockSession: any) {
    this.session = mockSession;
    this.isLoaded = true;
    this.isWarmedUp = true;
    if (!this.modelChecksum) {
      this.modelChecksum = "mock-model-hash";
    }
  }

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

      // Compute cryptographic hash
      const actualHash = await computeSHA256(modelBytes);
      this.modelChecksum = actualHash;

      // Fail-closed verification (MSIL-FS-SRS-2026-V1.0 Section 96)
      if (!expectedChecksum) {
        throw new Error(
          "MODEL_LOAD_ERROR: Cryptographic model checksum missing. Fail-closed verification requires expected checksum."
        );
      }

      const cleanExpected = expectedChecksum.trim().toLowerCase();
      const cleanActual = actualHash.trim().toLowerCase();
      if (cleanExpected !== cleanActual) {
        throw new Error(
          `MODEL_LOAD_ERROR: Checksum mismatch! Expected ${cleanExpected}, got ${cleanActual}`
        );
      }

      if (typeof window !== "undefined" && ort.env && ort.env.wasm) {
        // Vite emits these package assets alongside the frontend build. This
        // avoids ONNX Runtime's default CDN fallback in air-gapped installs.
        const [{ default: wasmModuleUrl }, { default: wasmBinaryUrl }] = await Promise.all([
          import("onnxruntime-web/ort-wasm-simd-threaded.jsep.mjs?url"),
          import("onnxruntime-web/ort-wasm-simd-threaded.jsep.wasm?url"),
        ]);
        ort.env.wasm.wasmPaths = {
          mjs: wasmModuleUrl,
          wasm: wasmBinaryUrl,
        };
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

  public async warmup(iterations = 3): Promise<number[]> {
    if (!this.session) {
      throw new Error("MODEL_LOAD_ERROR: Cannot warmup without loaded ONNX session.");
    }

    const dummyInput = new Float32Array(1 * 3 * 640 * 640);
    const tensor = new ort.Tensor("float32", dummyInput, [1, 3, 640, 640]);
    const latencies: number[] = [];

    for (let i = 0; i < iterations; i++) {
      const t0 = performance.now();
      const inputName = (this.session.inputNames && this.session.inputNames[0]) || "images";
      const feeds: Record<string, any> = { [inputName]: tensor };

      await this.session.run(feeds);
      latencies.push(performance.now() - t0);
    }

    this.isWarmedUp = true;
    return latencies;
  }

  public async infer(
    planarTensor: Float32Array,
    timeoutMs = 10000
  ): Promise<InferenceOutputs> {
    if (!this.session) {
      throw new Error("MODEL_LOAD_ERROR: ONNX model session is not loaded.");
    }

    const t0 = performance.now();
    const inputName = (this.session.inputNames && this.session.inputNames[0]) || "images";
    const tensor = new ort.Tensor("float32", planarTensor, [1, 3, 640, 640]);
    const feeds: Record<string, any> = { [inputName]: tensor };

    // TASK E — TIMEOUT LIMITATION NOTE:
    // In Node.js, DirectInferenceDriver runs ONNX Runtime synchronously on the main thread.
    // Promise.race() below cannot pre-empt a blocking session.run() call: if session.run()
    // blocks the event loop (as the WASM executor does), the timeout timer callback is
    // deferred until session.run() yields. The race will appear to be won by inference.
    //
    // Mitigation strategy (documented in README):
    //   1. The Promise.race below handles the async/mock-session case (used in tests).
    //   2. After session.run() resolves, we measure elapsed time. If elapsed > timeoutMs,
    //      we throw INFERENCE_TIMEOUT post-hoc so the engine can flag the frame.
    //   3. For true pre-emptive isolation, use WorkerInferenceDriver (browser Web Worker)
    //      or run the engine in a worker_threads Worker (Node.js production deployments).
    const inferencePromise = this.session.run(feeds);
    let timerId: any;
    // TASK E — TIMEOUT LIMITATION (documented in README §6):
    // Promise.race works for async sessions (mock sessions in tests, WebGPU async inference).
    // For blocking ONNX WASM on Node.js main thread, session.run() holds the event loop so
    // the timer callback is queued but cannot fire until after run() returns. By then, the
    // race is already settled. The timerFired callback runs after clearTimeout (too late).
    // Post-hoc elapsed checks cause false positives on slow CPU: a 2600ms run with a 150ms
    // budget would always be flagged, even though the engine is otherwise healthy.
    //
    // Accepted design: Promise.race provides real pre-emption for async inference paths.
    // For blocking WASM paths, inference timeout is advisory. To get true pre-emption in
    // Node.js production, run the engine in a worker_threads Worker (see README §6).
    const timeoutPromise = new Promise<never>((_, reject) => {
      timerId = setTimeout(
        () => reject(new Error("INFERENCE_TIMEOUT: Model execution exceeded deadline")),
        timeoutMs
      );
    });

    let results: any;
    try {
      results = await Promise.race([inferencePromise, timeoutPromise]);
    } finally {
      clearTimeout(timerId);
    }
    const elapsed = performance.now() - t0;

    const outName0 = (this.session.outputNames && this.session.outputNames[0]) || "output0";
    const outName1 = (this.session.outputNames && this.session.outputNames[1]) || "output1";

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
    if (this.session && typeof this.session.release === "function") {
      await this.session.release();
      this.session = null;
    }
    this.isLoaded = false;
    this.isWarmedUp = false;
  }
}

/**
 * Web Worker Inference Driver for dedicated thread isolation in browsers (Spec Section 58)
 */
export class WorkerInferenceDriver implements IInferenceDriver {
  private worker: Worker | null = null;
  private isLoaded = false;
  private isWarmedUp = false;
  private modelChecksum?: string;
  private numThreads = 1;

  private savedModelTarget: string | ArrayBuffer | Uint8Array | null = null;
  private savedBackend: "wasm-simd" | "webgpu" | "wasm" = "wasm-simd";
  private savedExpectedChecksum?: string;
  private workerFactory?: () => Worker;

  constructor(workerFactory?: () => Worker) {
    this.workerFactory = workerFactory;
  }

  private createWorker(): Worker {
    if (this.workerFactory) {
      return this.workerFactory();
    }
    if (typeof Worker !== "undefined") {
      return new Worker(new URL("../workers/inference.worker.ts", import.meta.url), {
        type: "module"
      });
    }
    throw new Error("UNSUPPORTED_RUNTIME: Web Worker API not available in current environment");
  }

  public setNumThreads(numThreads: number) {
    this.numThreads = Math.max(1, numThreads);
  }

  public async loadModel(
    modelPathOrBuffer: string | ArrayBuffer | Uint8Array,
    backend: "wasm-simd" | "webgpu" | "wasm" = "wasm-simd",
    expectedChecksum?: string
  ): Promise<void> {
    this.savedModelTarget = modelPathOrBuffer;
    this.savedBackend = backend;
    this.savedExpectedChecksum = expectedChecksum;

    let modelBytes: Uint8Array | null = null;
    if (typeof modelPathOrBuffer === "string") {
      const response = await fetch(modelPathOrBuffer);
      if (!response.ok) {
        throw new Error(`HTTP error ${response.status} fetching ${modelPathOrBuffer}`);
      }
      modelBytes = new Uint8Array(await response.arrayBuffer());
    } else {
      modelBytes = modelPathOrBuffer instanceof Uint8Array
        ? modelPathOrBuffer
        : new Uint8Array(modelPathOrBuffer);
    }

    const actualHash = await computeSHA256(modelBytes);
    this.modelChecksum = actualHash;

    if (!expectedChecksum) {
      throw new Error(
        "MODEL_LOAD_ERROR: Cryptographic model checksum missing. Fail-closed verification requires expected checksum."
      );
    }

    const cleanExpected = expectedChecksum.trim().toLowerCase();
    const cleanActual = actualHash.trim().toLowerCase();
    if (cleanExpected !== cleanActual) {
      throw new Error(
        `MODEL_LOAD_ERROR: Checksum mismatch! Expected ${cleanExpected}, got ${cleanActual}`
      );
    }

    if (this.worker) {
      this.worker.terminate();
      this.worker = null;
    }

    this.worker = this.createWorker();

    return new Promise<void>((resolve, reject) => {
      if (!this.worker) return reject(new Error("Worker initialization failed"));

      const timeoutId = setTimeout(() => {
        reject(new Error("MODEL_LOAD_ERROR: Worker initialization timed out"));
      }, 10000);

      this.worker.onmessage = (event: MessageEvent) => {
        const msg = event.data;
        if (msg.type === "INIT_SUCCESS") {
          clearTimeout(timeoutId);
          this.isLoaded = true;
          this.modelChecksum = msg.modelHash || this.modelChecksum;
          resolve();
        } else if (msg.type === "INIT_ERROR") {
          clearTimeout(timeoutId);
          this.isLoaded = false;
          reject(new Error(`MODEL_LOAD_ERROR: ${msg.error}`));
        }
      };

      this.worker.onerror = (err) => {
        clearTimeout(timeoutId);
        this.isLoaded = false;
        const msg = err.message || (err as any).error?.message || "Worker initialization or script loading failed";
        reject(new Error(`MODEL_LOAD_ERROR: Worker error: ${msg}`));
      };

      const transferBuffer = modelBytes!.slice(0).buffer;
      this.worker.postMessage({
        type: "INIT",
        modelBytes: transferBuffer,
        backend,
        numThreads: this.numThreads,
        expectedChecksum
      }, [transferBuffer]);
    });
  }

  public async warmup(iterations = 3): Promise<number[]> {
    if (!this.worker || !this.isLoaded) {
      throw new Error("MODEL_LOAD_ERROR: Cannot warmup without loaded worker ONNX session.");
    }

    return new Promise<number[]>((resolve, reject) => {
      const timeoutId = setTimeout(() => {
        reject(new Error("INFERENCE_TIMEOUT: Worker warmup timed out"));
      }, 10000);

      this.worker!.onmessage = (event: MessageEvent) => {
        const msg = event.data;
        if (msg.type === "WARMUP_SUCCESS") {
          clearTimeout(timeoutId);
          this.isWarmedUp = true;
          resolve(msg.latencies);
        } else {
          clearTimeout(timeoutId);
          reject(new Error("MODEL_RUNTIME_ERROR: Warmup failed in worker"));
        }
      };

      this.worker!.onerror = (err) => {
        clearTimeout(timeoutId);
        const msg = err.message || (err as any).error?.message || "Worker error during warmup";
        reject(new Error(`MODEL_RUNTIME_ERROR: Worker error during warmup: ${msg}`));
      };

      this.worker!.postMessage({ type: "WARMUP", iterations });
    });
  }

  public async infer(
    planarTensor: Float32Array,
    timeoutMs = 10000
  ): Promise<InferenceOutputs> {
    if (!this.worker || !this.isLoaded) {
      throw new Error("MODEL_LOAD_ERROR: ONNX model worker is not loaded.");
    }

    return new Promise<InferenceOutputs>((resolve, reject) => {
      let isSettled = false;

      const timeoutId = setTimeout(() => {
        if (isSettled) return;
        isSettled = true;

        // On timeout, terminate and recreate worker (Spec Section 58)
        if (this.worker) {
          try {
            this.worker.terminate();
          } catch {}
          this.worker = null;
        }
        this.isLoaded = false;
        this.isWarmedUp = false;

        reject(new Error("INFERENCE_TIMEOUT: Model execution exceeded deadline"));
      }, timeoutMs);

      this.worker!.onmessage = (event: MessageEvent) => {
        if (isSettled) return;
        isSettled = true;
        clearTimeout(timeoutId);

        const msg = event.data;
        if (msg.type === "INFER_SUCCESS") {
          resolve({
            output0: msg.output0,
            output1: msg.output1,
            inferenceTimeMs: msg.inferenceTimeMs
          });
        } else if (msg.type === "INFER_ERROR") {
          const errCode = msg.errorCode || "MODEL_RUNTIME_ERROR";
          reject(new Error(`${errCode}: ${msg.error}`));
        } else {
          reject(new Error("MODEL_RUNTIME_ERROR: Unexpected response from inference worker"));
        }
      };

      this.worker!.onerror = (err) => {
        if (isSettled) return;
        isSettled = true;
        clearTimeout(timeoutId);
        const msg = err.message || (err as any).error?.message || "Worker execution error";
        reject(new Error(`MODEL_RUNTIME_ERROR: Worker execution error: ${msg}`));
      };

      // Send inference payload to dedicated worker thread
      this.worker!.postMessage({
        type: "INFER",
        frameId: Date.now(),
        planarTensor,
        timeoutMs
      });
    });
  }

  public async reinitialize(): Promise<void> {
    if (this.savedModelTarget) {
      await this.loadModel(this.savedModelTarget, this.savedBackend, this.savedExpectedChecksum);
      await this.warmup(1);
    }
  }

  public getModelChecksum(): string | undefined {
    return this.modelChecksum;
  }

  public isReady(): boolean {
    return this.isLoaded && this.isWarmedUp;
  }

  public async dispose(): Promise<void> {
    if (this.worker) {
      this.worker.terminate();
      this.worker = null;
    }
    this.isLoaded = false;
    this.isWarmedUp = false;
  }
}

/**
 * Unified Inference Module with Driver Abstraction (Spec Section 58)
 */
export class InferenceModule {
  private driver: IInferenceDriver;

  constructor(customDriver?: IInferenceDriver) {
    if (customDriver) {
      this.driver = customDriver;
    } else if (typeof window !== "undefined" && typeof Worker !== "undefined") {
      this.driver = new WorkerInferenceDriver();
    } else {
      this.driver = new DirectInferenceDriver();
    }
  }

  public setDriver(driver: IInferenceDriver) {
    this.driver = driver;
  }

  public getDriver(): IInferenceDriver {
    return this.driver;
  }

  public setSession(mockSession: any) {
    if (typeof this.driver.setSession === "function") {
      this.driver.setSession(mockSession);
    } else {
      const direct = new DirectInferenceDriver();
      direct.setSession(mockSession);
      this.driver = direct;
    }
  }

  private numThreads = 1;

  public setNumThreads(numThreads: number) {
    this.numThreads = Math.max(1, numThreads);
    if ("setNumThreads" in this.driver) {
      (this.driver as any).setNumThreads(this.numThreads);
    }
  }

  public async loadModel(
    modelPathOrBuffer: string | ArrayBuffer | Uint8Array,
    backend: "wasm-simd" | "webgpu" | "wasm" = "wasm-simd",
    expectedChecksum?: string
  ): Promise<void> {
    const backupTarget =
      modelPathOrBuffer instanceof Uint8Array
        ? modelPathOrBuffer.slice(0)
        : modelPathOrBuffer instanceof ArrayBuffer
          ? modelPathOrBuffer.slice(0)
          : modelPathOrBuffer;

    try {
      return await this.driver.loadModel(modelPathOrBuffer, backend, expectedChecksum);
    } catch (err: any) {
      if (this.driver instanceof WorkerInferenceDriver) {
        console.warn("Worker inference driver failed to load model, falling back to DirectInferenceDriver:", err);
        const direct = new DirectInferenceDriver();
        direct.setNumThreads(this.numThreads);
        await direct.loadModel(backupTarget, backend, expectedChecksum);
        this.driver = direct;
        return;
      }
      throw err;
    }
  }

  public getModelChecksum(): string | undefined {
    return this.driver.getModelChecksum();
  }

  public async warmup(iterations = 3): Promise<number[]> {
    return this.driver.warmup(iterations);
  }

  public async infer(
    planarTensor: Float32Array,
    timeoutMs = 10000
  ): Promise<InferenceOutputs> {
    return this.driver.infer(planarTensor, timeoutMs);
  }

  public isReady(): boolean {
    return this.driver.isReady();
  }

  public async reinitialize(): Promise<void> {
    if (typeof this.driver.reinitialize === "function") {
      await this.driver.reinitialize();
    }
  }

  public async dispose(): Promise<void> {
    return this.driver.dispose();
  }
}
