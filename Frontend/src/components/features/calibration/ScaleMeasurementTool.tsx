import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Camera, CameraOff, CheckCircle2, Ruler } from 'lucide-react';
import { Button } from '../../ui/button';

type Point = { x: number; y: number };
type MeasurementLine = { start: Point; end: Point };

type ScaleMeasurementToolProps = {
  onUseMeasurement: (pixelsPerMm: number) => void;
};

export const ScaleMeasurementTool: React.FC<ScaleMeasurementToolProps> = ({ onUseMeasurement }) => {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [devices, setDevices] = useState<MediaDeviceInfo[]>([]);
  const [selectedDeviceId, setSelectedDeviceId] = useState('');
  const [cameraReady, setCameraReady] = useState(false);
  const [cameraError, setCameraError] = useState('');
  const [frame, setFrame] = useState<{ dataUrl: string; width: number; height: number } | null>(null);
  const [line, setLine] = useState<MeasurementLine | null>(null);
  const [knownLengthMm, setKnownLengthMm] = useState('');
  const [dragStart, setDragStart] = useState<Point | null>(null);

  const pixelLength = useMemo(() => {
    if (!line) return 0;
    return Math.hypot(line.end.x - line.start.x, line.end.y - line.start.y);
  }, [line]);
  const measuredPixelsPerMm = useMemo(() => {
    const millimeters = Number(knownLengthMm);
    if (!Number.isFinite(millimeters) || millimeters <= 0 || pixelLength <= 0) return null;
    const ratio = pixelLength / millimeters;
    return Number.isFinite(ratio) && ratio > 0 ? ratio : null;
  }, [knownLengthMm, pixelLength]);

  useEffect(() => () => {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
  }, []);

  const startCamera = async () => {
    setCameraError('');
    setFrame(null);
    setLine(null);
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    setCameraReady(false);

    if (!navigator.mediaDevices?.getUserMedia) {
      setCameraError('This browser cannot access cameras. Open the site over HTTPS and allow camera access.');
      return;
    }

    try {
      const videoConstraints: MediaTrackConstraints = {
        width: { ideal: 1280 },
        height: { ideal: 720 },
        ...(selectedDeviceId
          ? { deviceId: { exact: selectedDeviceId } }
          : { facingMode: { ideal: 'environment' } }),
      };
      const stream = await navigator.mediaDevices.getUserMedia({ video: videoConstraints, audio: false });
      streamRef.current = stream;
      const video = videoRef.current;
      if (!video) {
        stream.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
        throw new Error('The camera preview could not be opened.');
      }

      video.srcObject = stream;
      await video.play();
      const track = stream.getVideoTracks()[0];
      const actualDeviceId = track?.getSettings().deviceId;
      const videoInputs = (await navigator.mediaDevices.enumerateDevices())
        .filter((device) => device.kind === 'videoinput' && device.deviceId);
      setDevices(videoInputs);
      if (actualDeviceId) setSelectedDeviceId(actualDeviceId);
      setCameraReady(true);
    } catch (error: unknown) {
      streamRef.current?.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
      const name = error instanceof Error ? error.name : '';
      if (name === 'NotAllowedError' || name === 'PermissionDeniedError') {
        setCameraError('Camera permission was denied. Allow camera access for this site in your browser settings, then try again.');
      } else if (name === 'NotFoundError' || name === 'DevicesNotFoundError') {
        setCameraError('No camera was found on the device running this browser.');
      } else if (name === 'NotReadableError' || name === 'TrackStartError') {
        setCameraError('The camera is already in use by another app or browser tab. Close it there and try again.');
      } else {
        setCameraError(error instanceof Error ? error.message : 'Could not start the camera.');
      }
    }
  };

  const stopCamera = () => {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    if (videoRef.current) videoRef.current.srcObject = null;
    setCameraReady(false);
  };

  const captureFrame = () => {
    const video = videoRef.current;
    if (!video || video.videoWidth <= 0 || video.videoHeight <= 0) {
      setCameraError('Wait for a camera picture before capturing.');
      return;
    }
    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const context = canvas.getContext('2d');
    if (!context) {
      setCameraError('The browser could not capture a camera frame.');
      return;
    }
    context.drawImage(video, 0, 0, canvas.width, canvas.height);
    setFrame({ dataUrl: canvas.toDataURL('image/png'), width: canvas.width, height: canvas.height });
    setLine(null);
    setCameraError('');
  };

  const pointFromEvent = (event: React.PointerEvent<HTMLDivElement>): Point | null => {
    if (!frame) return null;
    const bounds = event.currentTarget.getBoundingClientRect();
    if (bounds.width <= 0 || bounds.height <= 0) return null;
    return {
      x: Math.max(0, Math.min(frame.width, (event.clientX - bounds.left) * frame.width / bounds.width)),
      y: Math.max(0, Math.min(frame.height, (event.clientY - bounds.top) * frame.height / bounds.height)),
    };
  };

  const handlePointerDown = (event: React.PointerEvent<HTMLDivElement>) => {
    const point = pointFromEvent(event);
    if (!point) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    setDragStart(point);
    setLine({ start: point, end: point });
  };

  const handlePointerMove = (event: React.PointerEvent<HTMLDivElement>) => {
    if (!dragStart) return;
    const point = pointFromEvent(event);
    if (point) setLine({ start: dragStart, end: point });
  };

  const handlePointerUp = (event: React.PointerEvent<HTMLDivElement>) => {
    if (!dragStart) return;
    const point = pointFromEvent(event);
    if (point) setLine({ start: dragStart, end: point });
    setDragStart(null);
  };

  return (
    <section className="space-y-4 rounded border border-[#D9DEE5] bg-[#F8FAFC] p-4">
      <div className="flex items-center gap-2 text-sm font-bold text-[#0F172A]">
        <Ruler size={16} className="text-[#1D4ED8]" />
        Measure from a ruler photo
      </div>
      <p className="text-sm text-[#475569]">
        Place a ruler flat beside the part, at the same camera distance. Capture it, then drag across two ruler marks.
        Enter the real distance between those marks; this tool calculates pixels per millimeter for you.
      </p>

      <div className="flex flex-col gap-2 sm:flex-row">
        <label className="flex-1 space-y-1 text-xs font-medium text-[#334155]">
          Camera
          <select
            value={selectedDeviceId}
            onChange={(event) => setSelectedDeviceId(event.target.value)}
            disabled={cameraReady}
            className="h-10 w-full rounded border border-[#CBD5E1] bg-white px-3 text-sm disabled:bg-[#F1F5F9]"
          >
            <option value="">Default camera (back camera on most phones)</option>
            {devices.map((device, index) => (
              <option key={device.deviceId} value={device.deviceId}>
                {device.label || `Camera ${index + 1}`}
              </option>
            ))}
          </select>
        </label>
        <div className="flex items-end gap-2">
          {cameraReady ? (
            <Button type="button" variant="outline" onClick={stopCamera} className="gap-2">
              <CameraOff size={14} /> Stop camera
            </Button>
          ) : (
            <Button type="button" onClick={() => void startCamera()} className="gap-2">
              <Camera size={14} /> Start camera
            </Button>
          )}
          <Button type="button" variant="outline" onClick={captureFrame} disabled={!cameraReady}>
            Capture ruler
          </Button>
        </div>
      </div>

      {cameraError && (
        <div role="alert" className="rounded border border-[#FECACA] bg-[#FEF2F2] p-3 text-sm text-[#B91C1C]">
          {cameraError}
        </div>
      )}

      <video
        ref={videoRef}
        autoPlay
        playsInline
        muted
        className={`max-h-[28rem] w-full rounded border border-[#CBD5E1] bg-black ${cameraReady && !frame ? 'block' : 'hidden'}`}
      />

      {frame && (
        <div
          className="relative w-full touch-none cursor-crosshair select-none overflow-hidden rounded border border-[#CBD5E1] bg-black"
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={handlePointerUp}
          onPointerCancel={handlePointerUp}
        >
          <img src={frame.dataUrl} alt="Captured ruler for scale calibration" className="block h-auto w-full" draggable={false} />
          {line && (
            <svg
              aria-hidden="true"
              viewBox={`0 0 ${frame.width} ${frame.height}`}
              preserveAspectRatio="none"
              className="pointer-events-none absolute inset-0 h-full w-full"
            >
              <line
                x1={line.start.x}
                y1={line.start.y}
                x2={line.end.x}
                y2={line.end.y}
                stroke="#DC2626"
                strokeWidth={Math.max(3, frame.width / 400)}
              />
              <circle cx={line.start.x} cy={line.start.y} r={Math.max(6, frame.width / 200)} fill="#DC2626" />
              <circle cx={line.end.x} cy={line.end.y} r={Math.max(6, frame.width / 200)} fill="#DC2626" />
            </svg>
          )}
        </div>
      )}

      {frame && (
        <div className="grid gap-3 sm:grid-cols-[1fr_auto] sm:items-end">
          <label className="space-y-1 text-xs font-medium text-[#334155]">
            Real distance between the marks (millimeters)
            <input
              type="number"
              min="0.1"
              step="any"
              value={knownLengthMm}
              onChange={(event) => setKnownLengthMm(event.target.value)}
              placeholder="For example, enter 10 if the marks are 10 mm apart"
              className="h-10 w-full rounded border border-[#CBD5E1] bg-white px-3 text-sm"
            />
          </label>
          <div className="text-sm text-[#334155]" aria-live="polite">
            {pixelLength > 0 ? `${pixelLength.toFixed(1)} image pixels selected` : 'Drag across two ruler marks in the image'}
          </div>
        </div>
      )}

      {measuredPixelsPerMm !== null && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded border border-[#BBF7D0] bg-[#F0FDF4] p-3">
          <div className="text-sm text-[#166534]">
            Calculated scale: <strong>{measuredPixelsPerMm.toFixed(4)} pixels/mm</strong>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="gap-2"
            onClick={() => onUseMeasurement(Number(measuredPixelsPerMm.toFixed(4)))}
          >
            <CheckCircle2 size={14} /> Use this measurement
          </Button>
        </div>
      )}

      <p className="text-xs text-[#64748B]">
        Keep the camera fixed at the inspection position. Changing camera, zoom, focus, resolution, or distance can invalidate this scale. A phone/webcam is not a substitute for an approved industrial measurement setup.
      </p>
    </section>
  );
};
