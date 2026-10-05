/**
 * WARNING: DEVELOPMENT / CI TESTING STUB ONLY.
 * DO NOT USE IN PRODUCTION OR PRODUCTION BENCHMARKING.
 * This stub generator creates a minimal placeholder model strictly in models/_stub/
 * and MUST NEVER overwrite models/FS-SEG-1.0.0.
 */
import fs from "fs";
import path from "path";
import crypto from "crypto";

const stubDir = path.resolve("models/_stub");
fs.mkdirSync(stubDir, { recursive: true });

const dummyBuffer = Buffer.alloc(1024 * 64, 0); // 64KB stub placeholder
const modelPath = path.join(stubDir, "model.onnx");
fs.writeFileSync(modelPath, dummyBuffer);

const hash = crypto.createHash("sha256").update(dummyBuffer).digest("hex");
fs.writeFileSync(path.join(stubDir, "checksum.sha256"), `${hash}  model.onnx\n`);

const metadata = {
  model_version: "FS-SEG-STUB-0.0.1",
  architecture: "YOLOv8-Seg-STUB",
  input_size: [640, 640],
  quantization: "STUB",
  classes: 6,
  confidence_threshold: 0.40,
  iou_threshold: 0.45,
  mask_threshold: 0.50,
  checksum_sha256: hash
};
fs.writeFileSync(path.join(stubDir, "metadata.json"), JSON.stringify(metadata, null, 2));

console.warn("⚠️  [DEV STUB] Initialized dummy test stub at models/_stub (models/FS-SEG-1.0.0 untouched)");
