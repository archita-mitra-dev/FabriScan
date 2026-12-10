# FP32 vs INT8 Model Comparison Report
**Evaluated At:** 2026-10-06T18:20:26Z  
**Samples Evaluated:** 100

## 1. Latency & Throughput Comparison
| Metric | FP32 | INT8 | Speedup / Delta |
|---|---|---|---|
| **Mean Latency** | 234.77 ms | 432.74 ms | **0.54x** |
| **P50 Latency** | 103.37 ms | 276.28 ms | - |
| **P95 Latency** | 635.55 ms | 911.38 ms | - |
| **P99 Latency** | 785.47 ms | 1413.83 ms | - |
| **Max Latency** | 986.24 ms | 1961.02 ms | - |
| **Throughput** | 4.3 FPS | 2.3 FPS | - |

## 2. Accuracy & Detection Comparison
| Class / Metric | FP32 Recall | INT8 Recall | Delta |
|---|---|---|---|
| **crazing** | 0.0000 | 0.0000 | +0.0000 |
| **inclusion** | 0.6111 | 0.5111 | -0.1000 |
| **patches** | 0.0000 | 0.0000 | +0.0000 |
| **pitted_surface** | 0.0000 | 0.0000 | +0.0000 |
| **rolled_in_scale** | 0.0000 | 0.0000 | +0.0000 |
| **scratches** | 0.0000 | 0.0000 | +0.0000 |
| **mAP@50** | **0.0862** | **0.0726** | **-0.0136** |
| **Crazing Recall** | **0.0000** | **0.0000** | **+0.0000** |

## 3. Quantification Area Error
- **Matched Detections:** 51
- **Mean Absolute Area Error:** 458.07 px²
- **Max Absolute Area Error:** 1930.19 px²
