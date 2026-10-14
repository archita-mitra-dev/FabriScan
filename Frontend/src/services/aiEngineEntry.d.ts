import type { AIConfig, InspectionResult } from '../../../AI/src/types/index.js';

export declare class FabriScanAIEngine {
  constructor(customConfig?: Partial<AIConfig>);
  initialize(modelPathOrBuffer?: string | ArrayBuffer | Uint8Array): Promise<void>;
  inspectFrame(
    imageData: Uint8ClampedArray | Uint8Array,
    width: number,
    height: number
  ): Promise<InspectionResult>;
}
