import { AIErrorCode } from "../types/index.js";

export interface RegistryModelEntry {
  version: string;
  architecture: string;
  quantization: string;
  packagePath: string;
  modelFile: string;
  createdAt: string;
  inputSize: [number, number];
  classes: number;
  status: "ACTIVE" | "INACTIVE" | "SHADOW" | "CANDIDATE";
  checksumSha256?: string;
}

export interface ModelRegistryData {
  active: string;
  previous: string | null;
  shadow?: string | null;
  models: Record<string, RegistryModelEntry>;
}

export class ModelRegistry {
  private registry: ModelRegistryData;
  private registryFilePath?: string;

  constructor(initialData?: Partial<ModelRegistryData>, registryFilePath?: string) {
    this.registryFilePath = registryFilePath;
    this.registry = {
      active: initialData?.active || "FS-SEG-1.0.0",
      previous: initialData?.previous || null,
      shadow: initialData?.shadow || null,
      models: initialData?.models || {
        "FS-SEG-1.0.0": {
          version: "FS-SEG-1.0.0",
          architecture: "YOLOv8-Seg",
          quantization: "INT8",
          packagePath: "models/FS-SEG-1.0.0",
          modelFile: "model.onnx",
          createdAt: new Date().toISOString(),
          inputSize: [640, 640],
          classes: 6,
          status: "ACTIVE"
        }
      }
    };
  }

  public async loadFromDisk(registryPath = "models/registry.json"): Promise<void> {
    this.registryFilePath = registryPath;
    if (typeof window === "undefined") {
      try {
        const fs = await import("node:fs/promises");
        const content = await fs.readFile(registryPath, "utf8");
        this.registry = JSON.parse(content);
      } catch {
        // Fallback to in-memory defaults
      }
    }
  }

  public async saveToDisk(): Promise<void> {
    if (typeof window === "undefined" && this.registryFilePath) {
      try {
        const fs = await import("node:fs/promises");
        await fs.writeFile(this.registryFilePath, JSON.stringify(this.registry, null, 2), "utf8");
      } catch (err) {
        console.warn("Could not persist model registry to disk:", err);
      }
    }
  }

  public getActiveVersion(): string {
    return this.registry.active;
  }

  public getPreviousVersion(): string | null {
    return this.registry.previous;
  }

  public getShadowVersion(): string | null {
    return this.registry.shadow || null;
  }

  public getModelEntry(version: string): RegistryModelEntry | undefined {
    return this.registry.models[version];
  }

  public registerModel(entry: RegistryModelEntry): void {
    this.registry.models[entry.version] = entry;
  }

  /**
   * Activates a new model version, moving currently active to previous (Section 80)
   */
  public activate(version: string): void {
    if (!this.registry.models[version]) {
      throw new Error(`MODEL_LOAD_ERROR: Cannot activate unknown model version: ${version}`);
    }

    if (this.registry.active !== version) {
      this.registry.previous = this.registry.active;
      if (this.registry.models[this.registry.previous]) {
        this.registry.models[this.registry.previous].status = "INACTIVE";
      }
      this.registry.active = version;
      this.registry.models[version].status = "ACTIVE";
    }
  }

  /**
   * Rolls back to previous model version if available (Section 80)
   */
  public rollback(): string {
    if (!this.registry.previous) {
      throw new Error("MODEL_LOAD_ERROR: Cannot rollback; no previous model version exists in registry");
    }

    const targetVersion = this.registry.previous;
    this.activate(targetVersion);
    return targetVersion;
  }

  /**
   * Sets shadow model version for side-by-side verification (Section 80, 118, 120)
   */
  public setShadow(version: string | null): void {
    if (version && !this.registry.models[version]) {
      throw new Error(`MODEL_LOAD_ERROR: Cannot set unknown model as shadow: ${version}`);
    }
    this.registry.shadow = version;
    if (version && this.registry.models[version]) {
      this.registry.models[version].status = "SHADOW";
    }
  }
}
