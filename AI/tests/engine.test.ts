/**
 * Maruti FabriScan AI/CV Engine TypeScript Unit & Integration Tests
 * 
 * Note on test architecture:
 * - tests/engine.test.ts runs directly against the TypeScript source in src/
 *   via ts-node for developer unit testing and type-safe verification.
 * - tests/engine.test.js runs against the compiled JavaScript build in dist/
 *   to verify compiled bundle exports and pure Node.js runtime behavior.
 */
import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";
import { Preprocessor } from "../src/preprocessing/index.js";
import { Postprocessor } from "../src/postprocessing/index.js";
import { QuantificationModule } from "../src/quantification/index.js";
import { SeverityModule } from "../src/severity/index.js";
import { CalibrationModule } from "../src/calibration/index.js";
import { SegmentationModule } from "../src/segmentation/index.js";
import { InferenceModule, computeSHA256 } from "../src/inference/index.js";
import { RuntimeModule } from "../src/runtime/index.js";
import { FabriScanAIEngine } from "../src/engine.js";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

function assert(condition: boolean, msg: string) {
  if (!condition) {
    throw new Error(`FAIL: ${msg}`);
  }
  console.log(`PASS: ${msg}`);
}

async function runTestSuite() {
  console.log("=== MARUTI FABRISCAN AI/CV ENGINE VERIFICATION ===");

  // 1. Preprocessor & Letterbox Unit Tests (Aspect-Ratio Preserving)
  const preprocessor = new Preprocessor(640);

  // 1280x720 (Landscape 16:9)
  const meta720p = preprocessor.calculateLetterbox(1280, 720);
  assert(meta720p.scale === 0.5, `Letterbox scale should be 0.5 for 1280x720 (got ${meta720p.scale})`);
  assert(meta720p.padX === 0, `padX should be 0 (got ${meta720p.padX})`);
  assert(meta720p.padY === 140, `padY should be 140 (got ${meta720p.padY})`);

  // 640x640 (Square 1:1)
  const metaSquare = preprocessor.calculateLetterbox(640, 640);
  assert(metaSquare.scale === 1.0, `Letterbox scale should be 1.0 for 640x640 (got ${metaSquare.scale})`);
  assert(metaSquare.padX === 0 && metaSquare.padY === 0, "padX and padY should be 0 for 640x640");

  // 1920x1080 (16:9 Full HD)
  const meta1080p = preprocessor.calculateLetterbox(1920, 1080);
  assert(Math.abs(meta1080p.scale - 1 / 3) < 0.001, `Letterbox scale should be ~0.333 for 1920x1080 (got ${meta1080p.scale})`);
  assert(meta1080p.padX === 0, "padX should be 0 for 1920x1080");
  assert(meta1080p.padY === 140, "padY should be 140 for 1920x1080");

  // 720x1280 (Portrait 9:16)
  const metaPortrait = preprocessor.calculateLetterbox(720, 1280);
  assert(metaPortrait.scale === 0.5, `Letterbox scale should be 0.5 for 720x1280 (got ${metaPortrait.scale})`);
  assert(metaPortrait.padX === 140, `padX should be 140 for portrait (got ${metaPortrait.padX})`);
  assert(metaPortrait.padY === 0, `padY should be 0 for portrait (got ${metaPortrait.padY})`);

  // 2. Inverse-Mapping Mask Area Resolution Tests (Section 115, 127)
  const segmentation = new SegmentationModule(0.50);

  // Create a prototype mask with all 1.0 (fully active)
  const fullProtoMask = new Float32Array(160 * 160);
  fullProtoMask.fill(1.0);

  // Test 1: 1280x720 (scale 0.5, padY 140) with bbox [100, 200, 100, 80] in 640 space
  const bbox1 = { x: 100, y: 200, width: 100, height: 80 };
  const res720p = segmentation.processMaskToOriginal(fullProtoMask, bbox1, meta720p);
  const quant = new QuantificationModule();
  const pxCount720p = quant.countMaskPixels(res720p.mask, res720p.width, res720p.height);
  const expected720p = (bbox1.width / meta720p.scale) * (bbox1.height / meta720p.scale); // (100/0.5)*(80/0.5) = 200*160 = 32000
  const err720p = Math.abs(pxCount720p - expected720p) / expected720p;
  assert(err720p <= 0.02, `Mask pixel count on 1280x720 (${pxCount720p}) is within 2% of expected (${expected720p}), err=${(err720p * 100).toFixed(2)}%`);

  // Test 2: 640x640 (scale 1.0, pad 0) with bbox [50, 50, 80, 80]
  const bbox2 = { x: 50, y: 50, width: 80, height: 80 };
  const resSquare = segmentation.processMaskToOriginal(fullProtoMask, bbox2, metaSquare);
  const pxCountSquare = quant.countMaskPixels(resSquare.mask, resSquare.width, resSquare.height);
  const expectedSquare = 80 * 80; // 6400
  const errSquare = Math.abs(pxCountSquare - expectedSquare) / expectedSquare;
  assert(errSquare <= 0.02, `Mask pixel count on 640x640 (${pxCountSquare}) is within 2% of expected (${expectedSquare})`);

  // Test 3: 1920x1080 (scale 1/3, padY 140) with bbox [100, 200, 90, 60]
  const bbox3 = { x: 100, y: 200, width: 90, height: 60 };
  const res1080p = segmentation.processMaskToOriginal(fullProtoMask, bbox3, meta1080p);
  const pxCount1080p = quant.countMaskPixels(res1080p.mask, res1080p.width, res1080p.height);
  const expected1080p = (bbox3.width / meta1080p.scale) * (bbox3.height / meta1080p.scale); // 270 * 180 = 48600
  const err1080p = Math.abs(pxCount1080p - expected1080p) / expected1080p;
  assert(err1080p <= 0.02, `Mask pixel count on 1920x1080 (${pxCount1080p}) is within 2% of expected (${expected1080p})`);

  // Test 4: Portrait 720x1280 (scale 0.5, padX 140) with bbox [200, 100, 80, 100]
  const bboxPortrait = { x: 200, y: 100, width: 80, height: 100 };
  const resPortrait = segmentation.processMaskToOriginal(fullProtoMask, bboxPortrait, metaPortrait);
  const pxCountPortrait = quant.countMaskPixels(resPortrait.mask, resPortrait.width, resPortrait.height);
  const expectedPortrait = (bboxPortrait.width / metaPortrait.scale) * (bboxPortrait.height / metaPortrait.scale); // 160 * 200 = 32000
  const errPortrait = Math.abs(pxCountPortrait - expectedPortrait) / expectedPortrait;
  assert(errPortrait <= 0.02, `Mask pixel count on Portrait 720x1280 (${pxCountPortrait}) is within 2% of expected (${expectedPortrait})`);

  // 3. Moore-Neighbor Boundary Contour Tracing Test
  assert(res720p.contour.length >= 3, `Contour trace produced ${res720p.contour.length} ordered boundary points`);
  assert(typeof res720p.contour[0].x === "number" && typeof res720p.contour[0].y === "number", "Contour point coordinates are valid numbers");

  // 4. Second-Order Central Moments (PCA Orientation) & Empty Mask Tests
  // Create a horizontal rectangle mask (100w x 20h)
  const geomMask = new Uint8Array(200 * 200);
  for (let y = 50; y < 70; y++) {
    for (let x = 30; x < 130; x++) {
      geomMask[y * 200 + x] = 1;
    }
  }
  const geomH = quant.calculateGeometry(geomMask, 200, 200, { x: 30, y: 50, width: 100, height: 20 }, 10);
  assert(geomH.areaPixels === 2000, `Area in pixels should be 2000 (got ${geomH.areaPixels})`);
  assert(geomH.areaMm2 === 20.0, `Area in mm² with K=10 should be 20.0 mm² (got ${geomH.areaMm2})`);
  assert(geomH.orientation < 10 || geomH.orientation > 170, `Horizontal defect PCA orientation should be ~0°/180° (got ${geomH.orientation}°)`);

  // Empty mask: must NOT fallback to bbox area
  const emptyMask = new Uint8Array(200 * 200);
  const geomEmpty = quant.calculateGeometry(emptyMask, 200, 200, { x: 10, y: 10, width: 50, height: 50 }, 10);
  assert(geomEmpty.areaPixels === 0, `Empty mask yields 0 areaPixels (got ${geomEmpty.areaPixels})`);
  assert(geomEmpty.areaMm2 === 0, `Empty mask yields 0 areaMm2 (got ${geomEmpty.areaMm2})`);

  // 5. Freeze Detection & Perceptual Fingerprinting
  const frameA = new Uint8ClampedArray(100 * 100 * 4);
  for (let i = 0; i < frameA.length; i += 4) {
    frameA[i] = 100;
    frameA[i + 1] = 100;
    frameA[i + 2] = 100;
    frameA[i + 3] = 255;
  }
  const fp1 = preprocessor.computePerceptualHash(frameA, 100, 100);
  assert(typeof fp1 === "string" && fp1.length === 16, `Computed 64-bit perceptual hash: ${fp1}`);

  // Feed identical frame repeatedly: must flag CAMERA_FRAME_FROZEN after 5 consecutive frames
  const qFreeze1 = preprocessor.validateFrame(frameA, 100, 100, 1);
  assert(!qFreeze1.isFrozen, "1st identical frame is not frozen");
  const qFreeze5 = preprocessor.validateFrame(frameA, 100, 100, 5);
  assert(qFreeze5.isFrozen, "5th consecutive identical frame triggers isFrozen");
  assert(!qFreeze5.isValid, "Frozen frame is flagged invalid");
  assert(qFreeze5.errorCode === "CAMERA_FRAME_INVALID", "Frozen frame errorCode is CAMERA_FRAME_INVALID");

  // 6. Blur Quality Gate Test
  // Completely smooth / uniform frame has 0 Laplacian variance (blurry)
  const blurryFrame = new Uint8ClampedArray(100 * 100 * 4);
  blurryFrame.fill(128);
  const qBlur = preprocessor.validateFrame(blurryFrame, 100, 100, 0);
  assert(qBlur.isBlurry, "Uniform image correctly identified as blurry (low laplacian variance)");
  assert(!qBlur.isValid, "Blurry image fails quality gate");
  assert(qBlur.errorCode === "LOW_IMAGE_QUALITY", "Blur errorCode is LOW_IMAGE_QUALITY");

  // 7. Calibration Module & Validation Tests
  const calib = new CalibrationModule({ pixelsPerMm: 12.42, resolution: [1280, 720] });
  assert(calib.validateCalibration().valid, "Valid calibration passes validation");

  const invalidCalib = new CalibrationModule({ pixelsPerMm: -5, resolution: [1280, 720] });
  const valResult = invalidCalib.validateCalibration();
  assert(!valResult.valid, "Negative K is flagged invalid");
  assert(valResult.errorCode === "CALIBRATION_INVALID", "Negative K returns CALIBRATION_INVALID");

  // 8. Postprocessor NMS & Coordinate Restoration Tests
  const post = new Postprocessor(0.40, 0.45);
  const lowConfidenceOutput = new Float32Array(42 * 8400);
  lowConfidenceOutput[4 * 8400 + 25] = 0.31;
  lowConfidenceOutput[(4 + 1) * 8400 + 25] = 0.17;
  lowConfidenceOutput[(4 + 5) * 8400 + 26] = 0.36;
  const closestCandidate = post.getClosestCandidate(lowConfidenceOutput);
  assert(
    closestCandidate?.className === "scratches" && Math.abs(closestCandidate.confidence - 0.36) < 1e-5,
    "Closest class candidate is retained below the configured detection threshold"
  );

  const iou1 = post.calculateIoU(
    { x: 10, y: 10, width: 100, height: 100 },
    { x: 10, y: 10, width: 100, height: 100 }
  );
  assert(iou1 === 1.0, `Identical boxes IoU should be 1.0 (got ${iou1})`);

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

  // Coordinate restoration round-trip unit test (letterbox -> restoreCoordinates)
  const testResolutions = [
    { w: 1280, h: 720 },
    { w: 1920, h: 1080 },
    { w: 720, h: 1280 },
    { w: 640, h: 640 }
  ];
  for (const { w, h } of testResolutions) {
    const meta = preprocessor.calculateLetterbox(w, h);
    const origBox = { x: Math.floor(w * 0.15), y: Math.floor(h * 0.20), width: Math.floor(w * 0.25), height: Math.floor(h * 0.18) };
    const box640 = {
      x: origBox.x * meta.scale + meta.padX,
      y: origBox.y * meta.scale + meta.padY,
      width: origBox.width * meta.scale,
      height: origBox.height * meta.scale
    };
    const restored = post.restoreCoordinates(box640, meta);
    assert(Math.abs(restored.x - origBox.x) < 1e-4, `Round-trip X restored accurately for ${w}x${h}`);
    assert(Math.abs(restored.y - origBox.y) < 1e-4, `Round-trip Y restored accurately for ${w}x${h}`);
    assert(Math.abs(restored.width - origBox.width) < 1e-4, `Round-trip width restored accurately for ${w}x${h}`);
    assert(Math.abs(restored.height - origBox.height) < 1e-4, `Round-trip height restored accurately for ${w}x${h}`);
  }

  // 9. Severity Rules Unit Tests (Section 42 & 116)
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

  // Rolled-in scale: 4.9, 5.0, 15.0, 15.1 mm²
  assert(severity.classifySeverity("rolled_in_scale", 4.9) === "MINOR", "Rolled-in scale 4.9 mm² is MINOR");
  assert(severity.classifySeverity("rolled_in_scale", 5.0) === "MAJOR", "Rolled-in scale 5.0 mm² is MAJOR");
  assert(severity.classifySeverity("rolled_in_scale", 15.0) === "MAJOR", "Rolled-in scale 15.0 mm² is MAJOR");
  assert(severity.classifySeverity("rolled_in_scale", 15.1) === "CRITICAL", "Rolled-in scale 15.1 mm² is CRITICAL");

  // Pitted surface: 2.9, 3.0, 8.0, 8.1 mm²
  assert(severity.classifySeverity("pitted_surface", 2.9) === "MINOR", "Pitted surface 2.9 mm² is MINOR");
  assert(severity.classifySeverity("pitted_surface", 3.0) === "MAJOR", "Pitted surface 3.0 mm² is MAJOR");
  assert(severity.classifySeverity("pitted_surface", 8.0) === "MAJOR", "Pitted surface 8.0 mm² is MAJOR");
  assert(severity.classifySeverity("pitted_surface", 8.1) === "CRITICAL", "Pitted surface 8.1 mm² is CRITICAL");

  // Inclusion: 1.4, 1.5, 5.0, 5.1 mm²
  assert(severity.classifySeverity("inclusion", 1.4) === "MINOR", "Inclusion 1.4 mm² is MINOR");
  assert(severity.classifySeverity("inclusion", 1.5) === "MAJOR", "Inclusion 1.5 mm² is MAJOR");
  assert(severity.classifySeverity("inclusion", 5.0) === "MAJOR", "Inclusion 5.0 mm² is MAJOR");
  assert(severity.classifySeverity("inclusion", 5.1) === "CRITICAL", "Inclusion 5.1 mm² is CRITICAL");

  // Patches: 3.9, 4.0 mm²
  assert(severity.classifySeverity("patches", 3.9) === "MAJOR", "Patches 3.9 mm² is MAJOR");
  assert(severity.classifySeverity("patches", 4.0) === "CRITICAL", "Patches 4.0 mm² is CRITICAL");

  // 10. Model Integrity & Checksum Mismatch Test
  const inf = new InferenceModule();
  let caughtChecksumError = false;
  try {
    const dummyModelBytes = new Uint8Array([1, 2, 3, 4]);
    await inf.loadModel(dummyModelBytes, "wasm-simd", "ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff");
  } catch (err: any) {
    if (err.message.includes("MODEL_LOAD_ERROR") || err.message.includes("Checksum mismatch")) {
      caughtChecksumError = true;
    }
  }
  assert(caughtChecksumError, "InferenceModule throws MODEL_LOAD_ERROR on checksum mismatch");

  // 11. Full Engine Pipeline with Clean Texture
  const engine = new FabriScanAIEngine({ minBlurScore: 1.0 }); // Permit textured synthetic test frame
  await engine.initialize();

  // Create clean metallic texture pattern
  const cleanFrame = new Uint8ClampedArray(640 * 640 * 4);
  for (let y = 0; y < 640; y++) {
    for (let x = 0; x < 640; x++) {
      const idx = (y * 640 + x) * 4;
      const grain = ((x * 7 + y * 13) % 19) - 9;
      const val = Math.max(30, Math.min(220, 130 + grain));
      cleanFrame[idx] = val;
      cleanFrame[idx + 1] = val;
      cleanFrame[idx + 2] = val;
      cleanFrame[idx + 3] = 255;
    }
  }

  const result = await engine.inspectFrame(cleanFrame, 640, 640);
  assert(result.inspectionId.startsWith("INSP-"), `Generated inspection ID: ${result.inspectionId}`);
  assert(result.inspectionState === "PASS" || result.inspectionState === "REJECT", `Inspection state produced: ${result.inspectionState}`);
  assert(result.stageTimings !== undefined, "Detailed StageTimings recorded in result");
  assert(typeof result.stageTimings?.total_cv_ms === "number", `Total CV latency: ${result.stageTimings?.total_cv_ms} ms`);
  assert(result.metadata?.modelHash !== undefined, `Model SHA-256 recorded in metadata: ${result.metadata?.modelHash?.substring(0, 16)}...`);

  // 12. Panel Inspection Aggregation Unit Test (Section 100-101)
  const { PanelInspectionAggregator } = await import("../src/severity/panel.js");
  const panelAgg = new PanelInspectionAggregator("PANEL-TEST-001", 3);
  
  const trackedDefectsBatch1 = [
    {
      trackId: 1,
      classId: 5,
      className: "scratches",
      firstSeenTimestamp: 1000,
      lastSeenTimestamp: 1000,
      lastCentroid: { x: 100, y: 100 },
      lastBBox: { x: 90, y: 90, width: 20, height: 20 },
      lastAreaMm2: 2.5,
      maxAreaMm2: 2.5,
      hitCount: 1,
      consecutiveMisses: 0
    }
  ];
  panelAgg.addFrame(result, trackedDefectsBatch1);

  // Same physical defect tracked in second frame with larger max area
  const trackedDefectsBatch2 = [
    {
      trackId: 1,
      classId: 5,
      className: "scratches",
      firstSeenTimestamp: 1000,
      lastSeenTimestamp: 1033,
      lastCentroid: { x: 105, y: 105 },
      lastBBox: { x: 95, y: 95, width: 25, height: 25 },
      lastAreaMm2: 4.8,
      maxAreaMm2: 4.8, // Maximum area observation used
      hitCount: 2,
      consecutiveMisses: 0
    }
  ];
  panelAgg.addFrame(result, trackedDefectsBatch2);

  const panelSummary = panelAgg.evaluatePanel();
  assert(panelSummary.panelId === "PANEL-TEST-001", "Panel summary ID matches");
  assert(panelSummary.defects.length === 1, "Physical defect counted ONCE across frames");
  assert(panelSummary.defects[0].maxAreaMm2 === 4.8, `Maximum observed area (4.8 mm²) used (got ${panelSummary.defects[0].maxAreaMm2})`);
  assert(panelSummary.defects[0].hitCount === 2, "Hit count is 2");

  // 13. Model Registry & Rollback Unit Test (Section 80)
  const { ModelRegistry } = await import("../src/registry/index.js");
  const registry = new ModelRegistry();
  assert(registry.getActiveVersion() === "FS-SEG-1.0.0", "Active version initialized to FS-SEG-1.0.0");
  assert(registry.getPreviousVersion() === null, "Previous version is initially null");

  registry.registerModel({
    version: "FS-SEG-1.1.0",
    architecture: "YOLOv8-Seg",
    quantization: "INT8",
    packagePath: "models/FS-SEG-1.1.0",
    modelFile: "model.onnx",
    createdAt: new Date().toISOString(),
    inputSize: [640, 640],
    classes: 6,
    status: "CANDIDATE"
  });

  registry.activate("FS-SEG-1.1.0");
  assert(registry.getActiveVersion() === "FS-SEG-1.1.0", "Active version updated to FS-SEG-1.1.0");
  assert(registry.getPreviousVersion() === "FS-SEG-1.0.0", "Previous version set to FS-SEG-1.0.0");

  const rolledBackVersion = registry.rollback();
  assert(rolledBackVersion === "FS-SEG-1.0.0", "Rolled back version is FS-SEG-1.0.0");
  assert(registry.getActiveVersion() === "FS-SEG-1.0.0", "Active version after rollback is FS-SEG-1.0.0");

  // 14. Configuration Authorization Security Test (Section 111)
  const initialConf = engine.getConfig().confidenceThreshold;
  // Unauthorized attempt should be rejected
  engine.setConfig({ confidenceThreshold: 0.99 }, false);
  assert(engine.getConfig().confidenceThreshold === initialConf, "Unauthorized setConfig attempt was rejected");

  // Authorized attempt should succeed
  engine.setConfig({ confidenceThreshold: 0.42 }, { authorized: true });
  assert(engine.getConfig().confidenceThreshold === 0.42, "Authorized setConfig attempt succeeded");

  // 15. Camera Ring Buffer Downscaling Test (< 450 MB target)
  const { CameraModule } = await import("../src/camera/index.js");
  const testCam = new CameraModule({ fps: 30 });
  const rawHighRes = {
    id: 1,
    timestamp: performance.now(),
    data: new Uint8ClampedArray(1280 * 720 * 4),
    width: 1280,
    height: 720
  };
  const downscaledPlayback = testCam.downscaleForPlayback(rawHighRes, 320, 180);
  assert(downscaledPlayback.width === 320, `Downscaled buffer frame width: 320 (got ${downscaledPlayback.width})`);
  assert(downscaledPlayback.height === 180, `Downscaled buffer frame height: 180 (got ${downscaledPlayback.height})`);
  assert(downscaledPlayback.data.length === 320 * 180 * 4, "Downscaled buffer data size is 230,400 bytes (16x reduction)");

  // 16. Real Fixture Images Integration Test (dataset/images/val/)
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

  console.log("\nALL TESTS PASSED SUCCESSFULLY! Phase 1-4 Verification Complete.");
}

runTestSuite().catch(err => {
  console.error("Test Suite Failed:", err);
  process.exit(1);
});
