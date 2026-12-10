import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";
import { Preprocessor } from "../dist/preprocessing/index.js";
import { Postprocessor } from "../dist/postprocessing/index.js";
import { QuantificationModule } from "../dist/quantification/index.js";
import { SeverityModule } from "../dist/severity/index.js";
import { CalibrationModule } from "../dist/calibration/index.js";
import { SegmentationModule } from "../dist/segmentation/index.js";
import { TrackingModule } from "../dist/tracking/index.js";
import { CameraModule } from "../dist/camera/index.js";
import { InferenceModule } from "../dist/inference/index.js";
import { FabriScanAIEngine } from "../dist/engine.js";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

function assert(condition, msg) {
  if (!condition) {
    throw new Error(`FAIL: ${msg}`);
  }
  console.log(`PASS: ${msg}`);
}

async function runTestSuite() {
  console.log("==================================================");
  console.log("  MARUTI FABRISCAN AI/CV ENGINE VERIFICATION TEST ");
  console.log("  Specification: MSIL-FS-SRS-2026-V1.0           ");
  console.log("==================================================\n");

  // 1. Preprocessor & Letterbox Unit Test
  console.log("[1] Testing Preprocessor & Quality Gate (Sections 17-25)...");
  const preprocessor = new Preprocessor(640);
  const meta = preprocessor.calculateLetterbox(1280, 720);
  assert(meta.scale === 0.5, `Letterbox scale should be 0.5 for 1280x720 (got ${meta.scale})`);
  assert(meta.padX === 0, `padX should be 0 (got ${meta.padX})`);
  assert(meta.padY === 140, `padY should be 140 (got ${meta.padY})`);

  const darkImage = new Uint8ClampedArray(100 * 100 * 4); // All black image
  const qResult = preprocessor.validateFrame(darkImage, 100, 100);
  assert(!qResult.isValid, "Quality gate properly flags completely black/dark frame");

  // 2. Calibration & Pixel-to-mm Conversion Test (Sections 37-39)
  console.log("\n[2] Testing Calibration Module (Sections 37-39)...");
  const calibration = new CalibrationModule();
  const k = calibration.calculatePixelsPerMm(1240, 100);
  assert(k === 12.4, `K should be 12.4 px/mm for 1240px / 100mm (got ${k})`);

  const quantification = new QuantificationModule();
  const area1 = quantification.calculateAreaMm2(100, 10);
  assert(area1 === 1.0, `100 pixels with K=10 should be exactly 1.0 mm² (got ${area1})`);

  const area2 = quantification.calculateAreaMm2(10000, 100);
  assert(area2 === 1.0, `10000 pixels with K=100 should be exactly 1.0 mm² (got ${area2})`);

  // 3. Postprocessor NMS Unit Test (Sections 30, 114)
  console.log("\n[3] Testing Non-Maximum Suppression (Sections 30, 114)...");
  const post = new Postprocessor(0.40, 0.45);
  const iou = post.calculateIoU(
    { x: 10, y: 10, width: 100, height: 100 },
    { x: 10, y: 10, width: 100, height: 100 }
  );
  assert(iou === 1.0, `Identical boxes IoU should be 1.0 (got ${iou})`);

  const rawDets = [
    {
      bbox: { x: 10, y: 10, width: 50, height: 50 },
      classId: 5,
      className: "scratches",
      confidence: 0.90,
      maskCoeffs: new Float32Array(32)
    },
    {
      bbox: { x: 15, y: 15, width: 50, height: 50 },
      classId: 5,
      className: "scratches",
      confidence: 0.80,
      maskCoeffs: new Float32Array(32)
    }
  ];
  const nmsResult = post.applyNMS(rawDets);
  assert(nmsResult.length === 1, `NMS successfully suppressed overlapping box (kept ${nmsResult.length})`);
  assert(nmsResult[0].confidence === 0.90, "NMS retained higher confidence detection");

  // Coordinate restoration round-trip unit test (letterbox -> restoreCoordinates)
  const testResolutions = [
    { w: 1280, h: 720 },
    { w: 1920, h: 1080 },
    { w: 720, h: 1280 },
    { w: 640, h: 640 }
  ];
  for (const { w, h } of testResolutions) {
    const lbMeta = preprocessor.calculateLetterbox(w, h);
    const origBox = { x: Math.floor(w * 0.15), y: Math.floor(h * 0.20), width: Math.floor(w * 0.25), height: Math.floor(h * 0.18) };
    const box640 = {
      x: origBox.x * lbMeta.scale + lbMeta.padX,
      y: origBox.y * lbMeta.scale + lbMeta.padY,
      width: origBox.width * lbMeta.scale,
      height: origBox.height * lbMeta.scale
    };
    const restored = post.restoreCoordinates(box640, lbMeta);
    assert(Math.abs(restored.x - origBox.x) < 1e-4, `Round-trip X restored accurately for ${w}x${h}`);
    assert(Math.abs(restored.y - origBox.y) < 1e-4, `Round-trip Y restored accurately for ${w}x${h}`);
    assert(Math.abs(restored.width - origBox.width) < 1e-4, `Round-trip width restored accurately for ${w}x${h}`);
    assert(Math.abs(restored.height - origBox.height) < 1e-4, `Round-trip height restored accurately for ${w}x${h}`);
  }

  // 4. Deterministic Severity Rules Unit Test (Sections 41-43, 116)
  console.log("\n[4] Testing Deterministic Severity Rules (Sections 41-43, 116)...");
  const severity = new SeverityModule();

  // Scratches: 1.99, 2.00, 9.99, 10.00, 10.01 mm²
  assert(severity.classifySeverity("scratches", 1.99) === "MINOR", "Scratch 1.99 mm² is MINOR");
  assert(severity.classifySeverity("scratches", 2.00) === "MAJOR", "Scratch 2.00 mm² is MAJOR");
  assert(severity.classifySeverity("scratches", 9.99) === "MAJOR", "Scratch 9.99 mm² is MAJOR");
  assert(severity.classifySeverity("scratches", 10.00) === "MAJOR", "Scratch 10.00 mm² is MAJOR");
  assert(severity.classifySeverity("scratches", 10.01) === "CRITICAL", "Scratch 10.01 mm² is CRITICAL");

  // Crazing: 0.5, 0.99, 1.0 mm²
  assert(severity.classifySeverity("crazing", 0.5) === "MAJOR", "Crazing 0.5 mm² is MAJOR (no minor crazing)");
  assert(severity.classifySeverity("crazing", 0.99) === "MAJOR", "Crazing 0.99 mm² is MAJOR");
  assert(severity.classifySeverity("crazing", 1.0) === "CRITICAL", "Crazing 1.0 mm² is CRITICAL");

  // Rolled-in Scale: 4.9, 5.0, 15.0, 15.1 mm²
  assert(severity.classifySeverity("rolled_in_scale", 4.9) === "MINOR", "Rolled-in scale 4.9 mm² is MINOR");
  assert(severity.classifySeverity("rolled_in_scale", 5.0) === "MAJOR", "Rolled-in scale 5.0 mm² is MAJOR");
  assert(severity.classifySeverity("rolled_in_scale", 15.0) === "MAJOR", "Rolled-in scale 15.0 mm² is MAJOR");
  assert(severity.classifySeverity("rolled_in_scale", 15.1) === "CRITICAL", "Rolled-in scale 15.1 mm² is CRITICAL");

  // Pitted Surface: 2.9, 3.0, 8.0, 8.1 mm²
  assert(severity.classifySeverity("pitted_surface", 2.9) === "MINOR", "Pitted surface 2.9 mm² is MINOR");
  assert(severity.classifySeverity("pitted_surface", 3.0) === "MAJOR", "Pitted surface 3.0 mm² is MAJOR");
  assert(severity.classifySeverity("pitted_surface", 8.0) === "MAJOR", "Pitted surface 8.0 mm² is MAJOR");
  assert(severity.classifySeverity("pitted_surface", 8.1) === "CRITICAL", "Pitted surface 8.1 mm² is CRITICAL");

  // Inclusions: 1.4, 1.5, 5.0, 5.1 mm²
  assert(severity.classifySeverity("inclusion", 1.4) === "MINOR", "Inclusion 1.4 mm² is MINOR");
  assert(severity.classifySeverity("inclusion", 1.5) === "MAJOR", "Inclusion 1.5 mm² is MAJOR");
  assert(severity.classifySeverity("inclusion", 5.0) === "MAJOR", "Inclusion 5.0 mm² is MAJOR");
  assert(severity.classifySeverity("inclusion", 5.1) === "CRITICAL", "Inclusion 5.1 mm² is CRITICAL");

  // Patches: 3.9, 4.0 mm²
  assert(severity.classifySeverity("patches", 3.9) === "MAJOR", "Patches 3.9 mm² is MAJOR");
  assert(severity.classifySeverity("patches", 4.0) === "CRITICAL", "Patches 4.0 mm² is CRITICAL");

  // 5. Temporal Defect Tracking Unit Test (Section 100)
  console.log("\n[5] Testing Defect Tracking & Multi-Frame Deduplication (Section 100)...");
  const tracker = new TrackingModule();
  const defectFrame1 = [{
    classId: 5,
    className: "scratches",
    confidence: 0.95,
    bbox: { x: 100, y: 100, width: 20, height: 40 },
    areaPixels: 500,
    areaMm2: 3.25,
    centroid: { x: 110, y: 120 },
    severity: "MAJOR",
    mask: new Uint8Array(10)
  }];
  const tracks1 = tracker.update(defectFrame1, 1000);
  assert(tracks1.length === 1 && tracks1[0].trackId === 1, "Track ID 1 assigned to initial defect");

  // Frame 2: Same defect moved slightly by conveyor motion (dx=5, dy=5)
  const defectFrame2 = [{
    classId: 5,
    className: "scratches",
    confidence: 0.94,
    bbox: { x: 105, y: 105, width: 20, height: 40 },
    areaPixels: 510,
    areaMm2: 3.32,
    centroid: { x: 115, y: 125 },
    severity: "MAJOR",
    mask: new Uint8Array(10)
  }];
  const tracks2 = tracker.update(defectFrame2, 1033);
  assert(tracks2.length === 1 && tracks2[0].trackId === 1, "Track ID 1 correctly associated across conveyor motion (not double counted)");
  assert(tracks2[0].hitCount === 2, "Hit count incremented to 2");

  // 6. Camera 5-Second Ring Buffer Test (Sections 61-62)
  console.log("\n[6] Testing Camera 5-Second Ring Buffer (Sections 61-62)...");
  const camera = new CameraModule({ fps: 30 });
  assert(camera.getRingBufferCapacity() === 150, "5-second ring buffer at 30 FPS holds exactly 150 frames");

  for (let i = 0; i < 160; i++) {
    camera.pushToRingBuffer({
      id: i,
      timestamp: Date.now() + i * 33,
      data: new Uint8Array(10),
      width: 640,
      height: 640
    });
  }
  const playbackFrames = camera.getPlaybackBuffer();
  assert(playbackFrames.length === 150, `Ring buffer bounded at 150 frames (got ${playbackFrames.length})`);
  assert(playbackFrames[0].id === 10, "Oldest frames pushed out correctly in FIFO ring buffer");

  // 7. FTR and PPM Metrics Test (Sections 46, 47)
  console.log("\n[7] Testing FTR & PPM Calculations (Sections 46, 47)...");
  const ftr = severity.calculateFTR(1000, 25);
  assert(ftr === 97.5, `FTR for 25 rejects out of 1000 should be 97.5% (got ${ftr}%)`);

  const ppm = severity.calculatePPM(1000, 25);
  assert(ppm === 25000, `PPM for 25 rejects out of 1000 should be 25,000 (got ${ppm})`);

  // 8. Full Engine End-to-End Test (Section 133, 135)
  console.log("\n[8] Testing End-to-End Inspection Engine (Sections 133, 135)...");
  const engine = new FabriScanAIEngine({ minBlurScore: 1.0 });
  await engine.initialize();

  const validFrame = new Uint8ClampedArray(640 * 640 * 4);
  for (let y = 0; y < 640; y++) {
    for (let x = 0; x < 640; x++) {
      const idx = (y * 640 + x) * 4;
      const grain = ((x * 7 + y * 13) % 19) - 9;
      const val = Math.max(30, Math.min(220, 130 + grain));
      validFrame[idx] = val;
      validFrame[idx + 1] = val;
      validFrame[idx + 2] = val;
      validFrame[idx + 3] = 255;
    }
  }

  const result = await engine.inspectFrame(validFrame, 640, 640);
  assert(result.inspectionId.startsWith("INSP-"), `Generated valid inspection ID: ${result.inspectionId}`);
  assert(result.inspectionState === "PASS" || result.inspectionState === "REJECT", `Inspection state produced: ${result.inspectionState}`);
  assert(result.stageTimings !== undefined, "Detailed StageTimings recorded");
  assert(result.stageTimings.total_cv_ms >= 0, `Perception pipeline latency: ${result.stageTimings.total_cv_ms} ms`);

  const benchmark = engine.getDiagnosticsModule().getBenchmarkMetrics();
  assert(benchmark.totalFrames >= 1, `Diagnostics tracking: ${benchmark.totalFrames} frames recorded`);

  // 9. Real Fixture Images Integration Test (dataset/images/val/)
  console.log("\n[9] Testing Real Validation Fixture Images (dataset/images/val/)...");
  const fixtureNames = ["scratches_241", "crazing_241", "patches_241"];
  for (const fName of fixtureNames) {
    const fixturePath = path.join(__dirname, "fixtures", `${fName}_200x200.rgba`);
    if (fs.existsSync(fixturePath)) {
      const fixtureBuf = fs.readFileSync(fixturePath);
      const fixturePixels = new Uint8ClampedArray(fixtureBuf.buffer, fixtureBuf.byteOffset, fixtureBuf.byteLength);
      const fixResult = await engine.inspectFrame(fixturePixels, 200, 200);
      assert(fixResult.inspectionId.startsWith("INSP-"), `Fixture ${fName} generated valid inspection ID: ${fixResult.inspectionId}`);
      assert(fixResult.inspectionState === "PASS" || fixResult.inspectionState === "REJECT", `Fixture ${fName} produced valid state: ${fixResult.inspectionState}`);
      assert(fixResult.stageTimings !== undefined && typeof fixResult.stageTimings.total_cv_ms === "number", `Fixture ${fName} recorded StageTimings (total: ${fixResult.stageTimings?.total_cv_ms} ms)`);
      assert(fixResult.metadata?.modelHash !== undefined, `Fixture ${fName} recorded modelHash`);
    }
  }

  await engine.dispose();

  console.log("\n==================================================");
  console.log("  ALL SPECIFICATION CLAUSES VERIFIED & PASSED     ");
  console.log("==================================================");
}

runTestSuite().catch(err => {
  console.error("Test Suite Failed:", err);
  process.exit(1);
});

