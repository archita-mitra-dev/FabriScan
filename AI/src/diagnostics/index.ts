import { BenchmarkMetrics, DefectClassName, PerClassMetrics } from "../types/index.js";

export class DiagnosticsModule {
  private latencyHistory: number[] = [];
  private frameTimestamps: number[] = [];
  private maxHistoryLength = 300;

  public recordLatency(latencyMs: number): void {
    this.latencyHistory.push(latencyMs);
    if (this.latencyHistory.length > this.maxHistoryLength) {
      this.latencyHistory.shift();
    }
  }

  public recordFrame(): void {
    const now = performance.now();
    this.frameTimestamps.push(now);
    // Keep last 5 seconds of frame timestamps
    const fiveSecAgo = now - 5000;
    while (this.frameTimestamps.length > 0 && this.frameTimestamps[0] < fiveSecAgo) {
      this.frameTimestamps.shift();
    }
  }

  public getFPS(): number {
    if (this.frameTimestamps.length < 2) return 0;
    const durationSec = (this.frameTimestamps[this.frameTimestamps.length - 1] - this.frameTimestamps[0]) / 1000;
    if (durationSec <= 0) return 0;
    return Math.round((this.frameTimestamps.length / durationSec) * 10) / 10;
  }

  public getMemoryUsageMb(): number {
    if (typeof performance !== "undefined" && (performance as any).memory) {
      const bytes = (performance as any).memory.usedJSHeapSize;
      return Math.round((bytes / (1024 * 1024)) * 10) / 10;
    }
    if (typeof process !== "undefined" && process.memoryUsage) {
      const bytes = process.memoryUsage().heapUsed;
      return Math.round((bytes / (1024 * 1024)) * 10) / 10;
    }
    return 0;
  }

  /**
   * Calculates comprehensive latency benchmark statistics (Mean, Median, P50, P95, P99, Max)
   */
  public getBenchmarkMetrics(): BenchmarkMetrics {
    if (this.latencyHistory.length === 0) {
      return {
        meanLatencyMs: 0,
        medianLatencyMs: 0,
        p50LatencyMs: 0,
        p95LatencyMs: 0,
        p99LatencyMs: 0,
        maxLatencyMs: 0,
        fps: this.getFPS(),
        memoryMb: this.getMemoryUsageMb(),
        totalFrames: 0
      };
    }

    const sorted = [...this.latencyHistory].sort((a, b) => a - b);
    const sum = sorted.reduce((acc, val) => acc + val, 0);
    const mean = sum / sorted.length;

    const getPercentile = (p: number) => {
      const index = Math.min(sorted.length - 1, Math.floor((p / 100) * sorted.length));
      return sorted[index];
    };

    return {
      meanLatencyMs: Math.round(mean * 10) / 10,
      medianLatencyMs: Math.round(getPercentile(50) * 10) / 10,
      p50LatencyMs: Math.round(getPercentile(50) * 10) / 10,
      p95LatencyMs: Math.round(getPercentile(95) * 10) / 10,
      p99LatencyMs: Math.round(getPercentile(99) * 10) / 10,
      maxLatencyMs: Math.round(sorted[sorted.length - 1] * 10) / 10,
      fps: this.getFPS(),
      memoryMb: this.getMemoryUsageMb(),
      totalFrames: this.latencyHistory.length
    };
  }

  public reset(): void {
    this.latencyHistory = [];
    this.frameTimestamps = [];
  }
}
