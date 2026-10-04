import * as ort from "onnxruntime-web";
import { RuntimeCapabilities } from "../types/index.js";

export interface InferenceOutputs {
  output0: Float32Array; // [1, 42, 8400]
  output1: Float32Array; // [1, 32, 160, 160] (Prototype masks)
  inferenceTimeMs: number;
}

export class InferenceModule {
  private session: ort.InferenceSession | null = null;
  private isLoaded = false;
  private isWarmedUp = false;
  private modelChecksum?: string;

  /**
   * Load ONNX model with selected execution backend (WASM SIMD or WebGPU)
   */
  public async loadModel(
    modelPathOrBuffer: string | ArrayBuffer,
    backend: "wasm-simd" | "webgpu" | "wasm" = "wasm-simd",
    expectedChecksum?: string
  ): Promise<void> {
    try {
      const sessionOptions: ort.InferenceSession.SessionOptions = {
        executionProviders: backend === "webgpu" ? ["webgpu", "wasm"] : ["wasm"],
        graphOptimizationLevel: "all"
      };

      if (typeof modelPathOrBuffer === "string") {
        this.session = await ort.InferenceSession.create(modelPathOrBuffer, sessionOptions);
      } else {
        this.session = await ort.InferenceSession.create(new Uint8Array(modelPathOrBuffer), sessionOptions);
      }

      this.isLoaded = true;
      this.modelChecksum = expectedChecksum;
    } catch (err: any) {
      this.isLoaded = false;
      throw new Error(`MODEL_LOAD_ERROR: Failed to initialize ONNX session: ${err.message}`);
    }
  }

  /**
   * Warm-up the inference engine 3-5 times before production inspection
   */
  public async warmup(iterations = 3): Promise<number[]> {
    if (!this.session) {
      throw new Error("MODEL_NOT_INITIALIZED: Cannot warmup without loaded ONNX session.");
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
      throw new Error("MODEL_NOT_INITIALIZED: ONNX model session is not loaded.");
    }

    const t0 = performance.now();
    const inputName = this.session.inputNames[0] || "images";
    const tensor = new ort.Tensor("float32", planarTensor, [1, 3, 640, 640]);
    const feeds: Record<string, ort.Tensor> = { [inputName]: tensor };

    // Timeout guard to prevent line lockup (Section 95)
    const inferencePromise = this.session.run(feeds);
    const timeoutPromise = new Promise<never>((_, reject) => {
      setTimeout(() => reject(new Error("INFERENCE_TIMEOUT")), timeoutMs);
    });

    const results = await Promise.race([inferencePromise, timeoutPromise]);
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
