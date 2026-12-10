import * as ort from "onnxruntime-web";
import wasmModuleUrl from "onnxruntime-web/ort-wasm-simd-threaded.jsep.mjs?url";
import wasmBinaryUrl from "onnxruntime-web/ort-wasm-simd-threaded.jsep.wasm?url";

async function computeSHA256(data: ArrayBuffer | Uint8Array): Promise<string> {
  const bytes = data instanceof Uint8Array ? data : new Uint8Array(data);
  if (typeof crypto !== "undefined" && crypto.subtle) {
    const hashBuffer = await crypto.subtle.digest("SHA-256", bytes as unknown as BufferSource);
    const hashArray = Array.from(new Uint8Array(hashBuffer));
    return hashArray.map(b => b.toString(16).padStart(2, "0")).join("");
  }
  return "";
}

export type WorkerRequest =
  | {
      type: "INIT";
      modelBytes: ArrayBuffer | Uint8Array;
      backend?: "wasm-simd" | "webgpu" | "wasm";
      numThreads?: number;
      expectedChecksum?: string;
    }
  | {
      type: "WARMUP";
      iterations?: number;
    }
  | {
      type: "INFER";
      frameId: number;
      planarTensor: Float32Array;
      timeoutMs?: number;
    }
  | {
      type: "DISPOSE";
    };

export type WorkerResponse =
  | {
      type: "INIT_SUCCESS";
      modelHash: string;
    }
  | {
      type: "INIT_ERROR";
      error: string;
      errorCode: "MODEL_LOAD_ERROR" | "UNSUPPORTED_RUNTIME";
    }
  | {
      type: "WARMUP_SUCCESS";
      latencies: number[];
    }
  | {
      type: "INFER_SUCCESS";
      frameId: number;
      output0: Float32Array;
      output1: Float32Array;
      inferenceTimeMs: number;
    }
  | {
      type: "INFER_ERROR";
      frameId: number;
      error: string;
      errorCode: "INFERENCE_TIMEOUT" | "MODEL_RUNTIME_ERROR";
    };

let session: ort.InferenceSession | null = null;
let isLoaded = false;
let modelChecksum = "";

if (typeof self !== "undefined" && typeof self.postMessage === "function") {
  self.onmessage = async (event: MessageEvent<WorkerRequest>) => {
    const msg = event.data;

    try {
      if (msg.type === "INIT") {
        try {
          if (ort.env && ort.env.wasm) {
            ort.env.wasm.wasmPaths = {
              mjs: wasmModuleUrl,
              wasm: wasmBinaryUrl
            };
            ort.env.wasm.simd = true;
            if (msg.numThreads) {
              ort.env.wasm.numThreads = msg.numThreads;
            }
          }

          const bytes = msg.modelBytes instanceof Uint8Array
            ? msg.modelBytes
            : new Uint8Array(msg.modelBytes);

          const hash = await computeSHA256(bytes);
          modelChecksum = hash;

          if (msg.expectedChecksum) {
            if (hash.trim().toLowerCase() !== msg.expectedChecksum.trim().toLowerCase()) {
              self.postMessage({
                type: "INIT_ERROR",
                error: `Checksum mismatch: expected ${msg.expectedChecksum}, got ${hash}`,
                errorCode: "MODEL_LOAD_ERROR"
              } satisfies WorkerResponse);
              return;
            }
          }

          const sessionOptions: ort.InferenceSession.SessionOptions = {
            executionProviders: msg.backend === "webgpu" ? ["webgpu", "wasm"] : ["wasm"],
            graphOptimizationLevel: "all"
          };

          session = await ort.InferenceSession.create(bytes, sessionOptions);
          isLoaded = true;

          self.postMessage({
            type: "INIT_SUCCESS",
            modelHash: modelChecksum
          } satisfies WorkerResponse);
        } catch (err: any) {
          self.postMessage({
            type: "INIT_ERROR",
            error: err.message || "Failed to initialize worker model",
            errorCode: "MODEL_LOAD_ERROR"
          } satisfies WorkerResponse);
        }
      } else if (msg.type === "WARMUP") {
        if (!session) {
          throw new Error("Worker model not initialized");
        }
        const iterations = msg.iterations || 3;
        const dummyInput = new Float32Array(1 * 3 * 640 * 640);
        const tensor = new ort.Tensor("float32", dummyInput, [1, 3, 640, 640]);
        const latencies: number[] = [];
        const inputName = session.inputNames[0] || "images";

        for (let i = 0; i < iterations; i++) {
          const t0 = performance.now();
          await session.run({ [inputName]: tensor });
          latencies.push(performance.now() - t0);
        }

        self.postMessage({
          type: "WARMUP_SUCCESS",
          latencies
        } satisfies WorkerResponse);
      } else if (msg.type === "INFER") {
        if (!session) {
          self.postMessage({
            type: "INFER_ERROR",
            frameId: msg.frameId,
            error: "Worker model not loaded",
            errorCode: "MODEL_RUNTIME_ERROR"
          } satisfies WorkerResponse);
          return;
        }

        const t0 = performance.now();
        const inputName = session.inputNames[0] || "images";
        const tensor = new ort.Tensor("float32", msg.planarTensor, [1, 3, 640, 640]);

        const results = await session.run({ [inputName]: tensor });
        const inferenceTime = performance.now() - t0;

        const outName0 = session.outputNames[0];
        const outName1 = session.outputNames[1];

        const tensor0 = results[outName0];
        const tensor1 = results[outName1];

        const output0 = tensor0.data as Float32Array;
        const output1 = tensor1 ? (tensor1.data as Float32Array) : new Float32Array(32 * 160 * 160);

        (self as any).postMessage(
          {
            type: "INFER_SUCCESS",
            frameId: msg.frameId,
            output0,
            output1,
            inferenceTimeMs: inferenceTime
          } satisfies WorkerResponse,
          [output0.buffer, output1.buffer] // Transfer buffers for zero-copy high performance
        );
      } else if (msg.type === "DISPOSE") {
        if (session) {
          await session.release();
          session = null;
        }
        isLoaded = false;
      }
    } catch (err: any) {
      if (msg.type === "INFER") {
        (self as any).postMessage({
          type: "INFER_ERROR",
          frameId: msg.frameId,
          error: err.message,
          errorCode: "MODEL_RUNTIME_ERROR"
        } satisfies WorkerResponse);
      }
    }
  };
}
