import { Preprocessor } from "../src/preprocessing/index.js";
import { Postprocessor } from "../src/postprocessing/index.js";
import { QuantificationModule } from "../src/quantification/index.js";
import { SeverityModule } from "../src/severity/index.js";
import { CalibrationModule } from "../src/calibration/index.js";
import { SegmentationModule } from "../src/segmentation/index.js";
import { FabriScanAIEngine } from "../src/engine.js";

function assert(condition: boolean, msg: string) {
  if (!condition) {
    throw new Error(`FAIL: ${msg}`);
  }
  console.log(`PASS: ${msg}`);
}

async function runTestSuite() {
  console.log("=== MARUTI FABRISCAN AI/CV ENGINE VERIFICATION ===");

  // 1. Preprocessor & Letterbox Unit Test
  const preprocessor = new Preprocessor(640);
  const meta = preprocessor.calculateLetterbox(1280, 720);
  assert(meta.scale === 0.5, `Letterbox scale should be 0.5 for 1280x720 (got ${meta.scale})`);
  assert(meta.padX === 0, `padX should be 0 (got ${meta.padX})`);
  assert(meta.padY === 140, `padY should be 140 (got ${meta.padY})`);

  // Frame Quality Gate Test
  const darkImage = new Uint8ClampedArray(100 * 100 * 4); // All zeros
  const qResult = preprocessor.validateFrame(darkImage, 100, 100);
  assert(!qResult.isValid, "Quality gate properly flags completely black/dark image");

  // 2. Calibration & Pixel-to-mm Conversion Test (Section 38 & 113)
  const calibration = new CalibrationModule();
  const k = calibration.calculatePixelsPerMm(1240, 100);
  assert(k === 12.4, `K should be 12.4 px/mm for 1240px / 100mm (got ${k})`);

  const quantification = new QuantificationModule();
  const area1 = quantification.calculateAreaMm2(100, 10);
  assert(area1 === 1.0, `100 pixels with K=10 should be exactly 1.0 mm² (got ${area1})`);

  const area2 = quantification.calculateAreaMm2(10000, 100);
  assert(area2 === 1.0, `10000 pixels with K=100 should be exactly 1.0 mm² (got ${area2})`);

  // 3. Postprocessor NMS Unit Test (Section 114)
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
      className: "scratches" as const,
      confidence: 0.90,
      maskCoeffs: new Float32Array(32)
    },
    {
      bbox: { x: 15, y: 15, width: 50, height: 50 },
      classId: 5,
      className: "scratches" as const,
      confidence: 0.80,
      maskCoeffs: new Float32Array(32)
    }
  ];
  const nmsResult = post.applyNMS(rawDets);
  assert(nmsResult.length === 1, `NMS successfully suppressed overlapping box (kept ${nmsResult.length})`);
  assert(nmsResult[0].confidence === 0.90, "NMS retained higher confidence detection");

  // 4. Deterministic Severity Rules Unit Test (Section 42 & 116)
  const severity = new SeverityModule();

  // Scratches (< 2.0 MINOR, 2.0-10.0 MAJOR, > 10.0 CRITICAL)
  assert(severity.classifySeverity("scratches", 1.99) === "MINOR", "Scratch 1.99 mm² is MINOR");
  assert(severity.classifySeverity("scratches", 2.00) === "MAJOR", "Scratch 2.00 mm² is MAJOR");
  assert(severity.classifySeverity("scratches", 9.99) === "MAJOR", "Scratch 9.99 mm² is MAJOR");
  assert(severity.classifySeverity("scratches", 10.00) === "MAJOR", "Scratch 10.00 mm² is MAJOR");
  assert(severity.classifySeverity("scratches", 10.01) === "CRITICAL", "Scratch 10.01 mm² is CRITICAL");

  // Crazing (zero tolerance: < 1.0 MAJOR, >= 1.0 CRITICAL)
  assert(severity.classifySeverity("crazing", 0.5) === "MAJOR", "Crazing 0.5 mm² is MAJOR (no minor crazing)");
  assert(severity.classifySeverity("crazing", 1.0) === "CRITICAL", "Crazing 1.0 mm² is CRITICAL");

  // Rolled-in Scale (< 5.0 MINOR, 5.0-15.0 MAJOR, > 15.0 CRITICAL)
  assert(severity.classifySeverity("rolled_in_scale", 4.9) === "MINOR", "Rolled-in scale 4.9 mm² is MINOR");
  assert(severity.classifySeverity("rolled_in_scale", 15.0) === "MAJOR", "Rolled-in scale 15.0 mm² is MAJOR");
  assert(severity.classifySeverity("rolled_in_scale", 15.1) === "CRITICAL", "Rolled-in scale 15.1 mm² is CRITICAL");

  // Pitted Surface (< 3.0 MINOR, 3.0-8.0 MAJOR, > 8.0 CRITICAL)
  assert(severity.classifySeverity("pitted_surface", 2.5) === "MINOR", "Pitted surface 2.5 mm² is MINOR");
  assert(severity.classifySeverity("pitted_surface", 8.0) === "MAJOR", "Pitted surface 8.0 mm² is MAJOR");
  assert(severity.classifySeverity("pitted_surface", 8.2) === "CRITICAL", "Pitted surface 8.2 mm² is CRITICAL");

  // Inclusions (< 1.5 MINOR, 1.5-5.0 MAJOR, > 5.0 CRITICAL)
  assert(severity.classifySeverity("inclusion", 1.2) === "MINOR", "Inclusion 1.2 mm² is MINOR");
  assert(severity.classifySeverity("inclusion", 5.0) === "MAJOR", "Inclusion 5.0 mm² is MAJOR");
  assert(severity.classifySeverity("inclusion", 5.1) === "CRITICAL", "Inclusion 5.1 mm² is CRITICAL");

  // Patches (< 4.0 MAJOR, >= 4.0 CRITICAL)
  assert(severity.classifySeverity("patches", 3.5) === "MAJOR", "Patches 3.5 mm² is MAJOR");
  assert(severity.classifySeverity("patches", 4.0) === "CRITICAL", "Patches 4.0 mm² is CRITICAL");

  // 5. FTR and PPM Metrics Test (Section 46 & 47)
  const ftr = severity.calculateFTR(1000, 25);
  assert(ftr === 97.5, `FTR for 25 rejects out of 1000 should be 97.5% (got ${ftr}%)`);

  const ppm = severity.calculatePPM(1000, 25);
  assert(ppm === 25000, `PPM for 25 rejects out of 1000 should be 25,000 (got ${ppm})`);

  // 6. Full Engine Orchestration Pipeline Test
  const engine = new FabriScanAIEngine();
  await engine.initialize();

  // Create mock valid image frame (640x640 with texture)
  const validFrame = new Uint8ClampedArray(640 * 640 * 4);
  for (let i = 0; i < validFrame.length; i += 4) {
    validFrame[i] = 120 + (i % 30);     // R
    validFrame[i + 1] = 120 + (i % 30); // G
    validFrame[i + 2] = 120 + (i % 30); // B
    validFrame[i + 3] = 255;            // A
  }

  const result = await engine.inspectFrame(validFrame, 640, 640);
  assert(result.inspectionId.startsWith("INSP-"), `Inspection ID generated: ${result.inspectionId}`);
  assert(result.processingTimeMs >= 0, `Processing time recorded: ${result.processingTimeMs} ms`);
  assert(!result.rejected, "Valid clean frame passes inspection");

  const benchmark = engine.getDiagnosticsModule().getBenchmarkMetrics();
  assert(benchmark.totalFrames >= 1, `Benchmark tracking active: ${benchmark.totalFrames} frames recorded`);

  console.log("\nALL TESTS PASSED SUCCESSFULLY! AI Engine fully compliant with Specification MSIL-FS-SRS-2026-V1.0.");
}

runTestSuite().catch(err => {
  console.error("Test Suite Failed:", err);
  process.exit(1);
});
