import type { DefectDetection } from '../../../AI/src/types/index.js';

export type CapturedEvidence = { frameJpegBase64: string; maskPngBase64: string };

function toBase64(dataUrl: string, mimeType: string): string {
  const prefix = `data:${mimeType};base64,`;
  if (!dataUrl.startsWith(prefix)) {
    throw new Error(`Cannot encode inspection evidence as ${mimeType}.`);
  }
  return dataUrl.slice(prefix.length);
}

export function captureInspectionEvidence(
  frame: { data: Uint8ClampedArray; width: number; height: number },
  defects: DefectDetection[]
): CapturedEvidence {
  const frameCanvas = document.createElement('canvas');
  frameCanvas.width = frame.width;
  frameCanvas.height = frame.height;
  const frameContext = frameCanvas.getContext('2d');
  if (!frameContext) throw new Error('Cannot capture the inspection frame for audit evidence.');
  const framePixels = frameContext.createImageData(frame.width, frame.height);
  framePixels.data.set(frame.data);
  frameContext.putImageData(framePixels, 0, 0);

  const maskCanvas = document.createElement('canvas');
  maskCanvas.width = frame.width;
  maskCanvas.height = frame.height;
  const maskContext = maskCanvas.getContext('2d');
  if (!maskContext) throw new Error('Cannot capture the defect mask for audit evidence.');
  const pixels = maskContext.createImageData(frame.width, frame.height);
  for (const defect of defects) {
    // AI masks are binary pixels at original camera resolution.
    if (defect.mask.length !== frame.width * frame.height) {
      throw new Error('AI segmentation mask does not match the captured camera frame.');
    }
    for (let i = 0; i < defect.mask.length; i++) {
      if (defect.mask[i]) {
        const offset = i * 4;
        pixels.data[offset] = 255;
        pixels.data[offset + 1] = 255;
        pixels.data[offset + 2] = 255;
        pixels.data[offset + 3] = 255;
      }
    }
  }
  maskContext.putImageData(pixels, 0, 0);
  return {
    frameJpegBase64: toBase64(frameCanvas.toDataURL('image/jpeg', 0.85), 'image/jpeg'),
    maskPngBase64: toBase64(maskCanvas.toDataURL('image/png'), 'image/png'),
  };
}
