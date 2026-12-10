import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
  Camera,
  CameraOff,
  VideoOff,
  Play,
  Square,
  Maximize2,
  Minimize2,
  Layers,
  Loader2,
  ShieldAlert,
  AlertTriangle,
  RotateCcw,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { cameraStateService, CameraConnectionStatus } from '@/services/cameraState';
import { InspectionRecord } from '@/services/inspectionStore';

interface CameraViewportProps {
  inspection?: InspectionRecord | null;
  onSnapshot?: (imageDataUrl: string) => void;
  onInspectFrame?: (frame: { data: Uint8ClampedArray; width: number; height: number }) => void;
  onSafetyChange?: (reason: string | null) => void;
  safetyInterlocked?: boolean;
  isInspecting?: boolean;
  className?: string;
}

export const CameraViewport: React.FC<CameraViewportProps> = ({
  inspection,
  onSnapshot,
  onInspectFrame,
  onSafetyChange,
  safetyInterlocked = false,
  isInspecting = false,
  className,
}) => {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const cameraVideoRefs = useRef(new Map<string, HTMLVideoElement>());
  const activeStreamsRef = useRef<Record<string, MediaStream>>({});
  const reportedSafetyReasonRef = useRef<string | null>(null);

  const [cameraState, setCameraState] = useState<CameraConnectionStatus>('STOPPED');
  const [frameRate, setFrameRate] = useState(0);
  const [invalidCameraFeed, setInvalidCameraFeed] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [devices, setDevices] = useState<MediaDeviceInfo[]>([]);
  const [selectedDeviceId, setSelectedDeviceId] = useState<string>('');
  const [selectedDeviceIds, setSelectedDeviceIds] = useState<string[]>([]);
  const [activeStreams, setActiveStreams] = useState<Record<string, MediaStream>>({});
  const [showCameraSettings, setShowCameraSettings] = useState(false);
  const [showOverlay, setShowOverlay] = useState<boolean>(true);
  const [isFullscreen, setIsFullscreen] = useState<boolean>(false);

  // Update central cameraStateService whenever local cameraState changes
  const updateCameraStatus = useCallback((status: CameraConnectionStatus, label?: string) => {
    setCameraState(status);
    cameraStateService.setCameraStatus(status, label);
  }, []);

  const reportSafetyChange = useCallback((reason: string | null) => {
    if (reportedSafetyReasonRef.current === reason) return;
    reportedSafetyReasonRef.current = reason;
    onSafetyChange?.(reason);
  }, [onSafetyChange]);

  // Enumerate video devices
  const refreshDevices = useCallback(async () => {
    if (!navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) {
      return;
    }
    try {
      const allDevices = await navigator.mediaDevices.enumerateDevices();
      const videoInputs = allDevices.filter((d) => d.kind === 'videoinput' && d.deviceId);
      setDevices(videoInputs);
      const availableIds = new Set(videoInputs.map((device) => device.deviceId));
      const fallbackId = videoInputs[0]?.deviceId;
      setSelectedDeviceIds((current) => {
        const availableSelection = current.filter((id) => availableIds.has(id));
        return availableSelection.length > 0 ? availableSelection : fallbackId ? [fallbackId] : [];
      });
      setSelectedDeviceId((current) => availableIds.has(current) ? current : fallbackId || '');
    } catch (error: unknown) {
      setErrorMessage(error instanceof Error ? error.message : 'Could not enumerate camera devices.');
    }
  }, []);

  // Stop every active camera track and release the devices immediately.
  const stopCamera = useCallback(() => {
    Object.values(activeStreamsRef.current).forEach((stream) => {
      stream.getTracks().forEach((track) => track.stop());
    });
    activeStreamsRef.current = {};
    setActiveStreams({});
    cameraVideoRefs.current.forEach((video) => {
      video.srcObject = null;
    });
    reportSafetyChange('CAMERA_DISCONNECTED');
    updateCameraStatus('STOPPED', 'No camera active');
    setFrameRate(0);
  }, [reportSafetyChange, updateCameraStatus]);

  const startCamera = useCallback(async (requestedDeviceIds: string[] = selectedDeviceIds) => {
    stopCamera();
    setErrorMessage(null);
    updateCameraStatus('INITIALIZING');

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      updateCameraStatus('NO_CAMERA');
      setErrorMessage('MediaDevices API is not supported in this browser environment. Ensure HTTPS or localhost.');
      return;
    }

    try {
      const deviceIds = requestedDeviceIds.length > 0
        ? requestedDeviceIds
        : [selectedDeviceId].filter(Boolean);
      const streams: Record<string, MediaStream> = {};
      try {
        if (deviceIds.length === 0) {
          const stream = await navigator.mediaDevices.getUserMedia({
            video: {
              width: { ideal: 1280 },
              height: { ideal: 720 },
            },
            audio: false,
          });
          const deviceId = stream.getVideoTracks()[0]?.getSettings().deviceId;
          if (!deviceId) {
            stream.getTracks().forEach((track) => track.stop());
            throw new Error('Camera access was granted, but the browser did not identify the selected camera.');
          }
          streams[deviceId] = stream;
        } else {
          for (const deviceId of deviceIds) {
            streams[deviceId] = await navigator.mediaDevices.getUserMedia({
              video: {
                deviceId: { exact: deviceId },
                width: { ideal: 1280 },
                height: { ideal: 720 },
              },
              audio: false,
            });
          }
        }
      } catch (error: unknown) {
        Object.values(streams).forEach((stream) => stream.getTracks().forEach((track) => track.stop()));
        throw error;
      }
      activeStreamsRef.current = streams;
      setActiveStreams(streams);
      const openedDeviceIds = Object.keys(streams);
      setSelectedDeviceIds(openedDeviceIds);
      const primaryDeviceId = openedDeviceIds.includes(selectedDeviceId) ? selectedDeviceId : openedDeviceIds[0];
      setSelectedDeviceId(primaryDeviceId);
      const primaryStream = streams[primaryDeviceId];
      const activeTrack = primaryStream.getVideoTracks()[0];
      const activeLabel = activeTrack?.label || devices.find((device) => device.deviceId === primaryDeviceId)?.label || 'Camera';
      updateCameraStatus('READY', activeLabel);
      reportSafetyChange(null);

      await refreshDevices();
    } catch (err: unknown) {
      const error = err instanceof Error ? err : new Error('Failed to initialize camera.');
      if (error.name === 'NotAllowedError' || error.name === 'PermissionDeniedError') {
        updateCameraStatus('PERMISSION_REQUIRED');
        setErrorMessage('Camera access permission was denied. Please allow camera access in browser.');
      } else if (error.name === 'NotFoundError' || error.name === 'DevicesNotFoundError') {
        updateCameraStatus('NO_CAMERA');
        setErrorMessage('No camera device found on this system.');
      } else if (error.name === 'NotReadableError' || error.name === 'TrackStartError') {
        updateCameraStatus('IN_USE');
        setErrorMessage('Camera is currently in use by another application or tab.');
      } else {
        updateCameraStatus('DISCONNECTED');
        setErrorMessage(error.message);
      }
    }
  }, [devices, selectedDeviceId, selectedDeviceIds, stopCamera, updateCameraStatus, refreshDevices, reportSafetyChange]);

  // Initial device check
  useEffect(() => {
    reportSafetyChange('CAMERA_DISCONNECTED');
    refreshDevices();
    navigator.mediaDevices?.addEventListener('devicechange', refreshDevices);
    return () => {
      navigator.mediaDevices?.removeEventListener('devicechange', refreshDevices);
      stopCamera();
    };
  }, [refreshDevices, reportSafetyChange, stopCamera]);

  useEffect(() => {
    for (const [deviceId, stream] of Object.entries(activeStreams)) {
      const video = cameraVideoRefs.current.get(deviceId);
      if (video && video.srcObject !== stream) {
        video.srcObject = stream;
        void video.play().catch((error: unknown) => {
          setErrorMessage(error instanceof Error ? error.message : 'Could not play the camera stream.');
        });
      }
    }
  }, [activeStreams]);

  useEffect(() => {
    const primaryTrack = activeStreams[selectedDeviceId]?.getVideoTracks()[0];
    if (!primaryTrack) return;

    const handleTrackEnded = () => {
      updateCameraStatus('DISCONNECTED', 'Camera disconnected');
      reportSafetyChange('CAMERA_DISCONNECTED');
    };
    primaryTrack.addEventListener('ended', handleTrackEnded, { once: true });
    return () => primaryTrack.removeEventListener('ended', handleTrackEnded);
  }, [activeStreams, reportSafetyChange, selectedDeviceId, updateCameraStatus]);

  useEffect(() => {
    if (cameraState !== 'READY' || !activeStreams[selectedDeviceId]) {
      setFrameRate(0);
      setInvalidCameraFeed(false);
      return;
    }

    const video = videoRef.current;
    if (!video || typeof video.getVideoPlaybackQuality !== 'function') return;

    const probeCanvas = document.createElement('canvas');
    probeCanvas.width = 32;
    probeCanvas.height = 18;
    const probeContext = probeCanvas.getContext('2d', { willReadFrequently: true });
    if (!probeContext) {
      setErrorMessage('Could not verify that the camera is producing usable video frames.');
      reportSafetyChange('CAMERA_FEED_INVALID');
      return;
    }

    let previousFrames = video.getVideoPlaybackQuality().totalVideoFrames;
    let previousSample = performance.now();
    const sampleTimer = window.setInterval(() => {
      const now = performance.now();
      const frames = video.getVideoPlaybackQuality().totalVideoFrames;
      const measuredFps = Math.max(0, (frames - previousFrames) * 1000 / (now - previousSample));
      previousFrames = frames;
      previousSample = now;
      setFrameRate(measuredFps);

      let solidGreenFrame = false;
      if (video.videoWidth > 0 && video.videoHeight > 0) {
        probeContext.drawImage(video, 0, 0, probeCanvas.width, probeCanvas.height);
        const pixels = probeContext.getImageData(0, 0, probeCanvas.width, probeCanvas.height).data;
        let greenPixels = 0;
        const colorBuckets = new Set<string>();
        let minChannel = 255;
        let maxChannel = 0;
        for (let i = 0; i < pixels.length; i += 4) {
          const red = pixels[i];
          const green = pixels[i + 1];
          const blue = pixels[i + 2];
          if (green > 40 && green > red * 1.6 && green > blue * 1.6) greenPixels++;
          minChannel = Math.min(minChannel, red, green, blue);
          maxChannel = Math.max(maxChannel, red, green, blue);
          colorBuckets.add(`${red >> 4},${green >> 4},${blue >> 4}`);
        }
        solidGreenFrame =
          greenPixels / (probeCanvas.width * probeCanvas.height) > 0.95 &&
          (maxChannel - minChannel < 12 || colorBuckets.size <= 2);
      }

      setInvalidCameraFeed(solidGreenFrame);
      reportSafetyChange(
        measuredFps < 15
          ? 'FPS_BELOW_15'
          : solidGreenFrame
            ? 'CAMERA_FEED_INVALID'
            : null
      );
    }, 1000);

    return () => window.clearInterval(sampleTimer);
  }, [activeStreams, cameraState, reportSafetyChange, selectedDeviceId]);

  const handlePrimaryDeviceChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const newId = e.target.value;
    setSelectedDeviceId(newId);
    const activeTrack = activeStreams[newId]?.getVideoTracks()[0];
    if (activeTrack) {
      updateCameraStatus('READY', activeTrack.label || devices.find((device) => device.deviceId === newId)?.label || 'Camera');
      reportSafetyChange(null);
    }
  };

  const handleDeviceSelection = (deviceId: string, checked: boolean) => {
    const nextIds = checked
      ? [...new Set([...selectedDeviceIds, deviceId])]
      : selectedDeviceIds.filter((id) => id !== deviceId);
    setSelectedDeviceIds(nextIds);
    if (!checked && selectedDeviceId === deviceId && nextIds.length > 0) {
      setSelectedDeviceId(nextIds[0]);
    }
  };

  // Snapshot capture
  const handleCaptureSnapshot = () => {
    const video = videoRef.current;
    if (!video || video.videoWidth <= 0 || video.videoHeight <= 0) {
      setErrorMessage('The camera has not produced a usable frame yet.');
      return;
    }

    const snapCanvas = document.createElement('canvas');
    snapCanvas.width = video.videoWidth;
    snapCanvas.height = video.videoHeight;
    const ctx = snapCanvas.getContext('2d', { willReadFrequently: true });
    if (!ctx) {
      setErrorMessage('Could not create a canvas for camera frame capture.');
      return;
    }

    ctx.drawImage(video, 0, 0, snapCanvas.width, snapCanvas.height);
    if (onInspectFrame) {
      const frame = ctx.getImageData(0, 0, snapCanvas.width, snapCanvas.height);
      onInspectFrame({
        data: frame.data,
        width: snapCanvas.width,
        height: snapCanvas.height,
      });
      return;
    }

    const dataUrl = snapCanvas.toDataURL('image/jpeg', 0.92);

    if (onSnapshot) {
      onSnapshot(dataUrl);
    }
  };

  // Fullscreen toggle
  const toggleFullscreen = () => {
    if (!containerRef.current) return;
    if (!document.fullscreenElement) {
      containerRef.current.requestFullscreen().then(() => setIsFullscreen(true)).catch(() => {});
    } else {
      document.exitFullscreen().then(() => setIsFullscreen(false)).catch(() => {});
    }
  };

  // Canvas HUD overlay drawing
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const width = canvas.width;
    const height = canvas.height;
    ctx.clearRect(0, 0, width, height);

    if (!showOverlay || cameraState !== 'READY') return;

    const rootFs = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
    const fsScale = rootFs / 16;

    // 1. Technical Crosshair & Corner Reticles
    ctx.strokeStyle = '#1D4ED8';
    ctx.lineWidth = Math.max(1, Math.round(1 * fsScale));
    ctx.setLineDash([Math.round(6 * fsScale), Math.round(6 * fsScale)]);

    // Center Cross
    const cx = width / 2;
    const cy = height / 2;
    const crossSize = Math.round(30 * fsScale);
    ctx.beginPath();
    ctx.moveTo(cx - crossSize, cy);
    ctx.lineTo(cx + crossSize, cy);
    ctx.moveTo(cx, cy - crossSize);
    ctx.lineTo(cx, cy + crossSize);
    ctx.stroke();

    // 2. Framing Guide Box
    ctx.setLineDash([]);
    ctx.strokeStyle = 'rgba(29, 78, 216, 0.4)';
    ctx.lineWidth = Math.max(1, 1.5 * fsScale);
    const pad = Math.round(40 * fsScale);
    ctx.strokeRect(pad, pad, width - pad * 2, height - pad * 2);

    // 3. Draw Defect Bounding Boxes if active inspection has defects
    if (inspection && inspection.defects && inspection.defects.length > 0) {
      inspection.defects.forEach((defect, idx) => {
        const bbox = defect.bbox || {
          x: 0.3 + idx * 0.1,
          y: 0.35 + idx * 0.08,
          width: 0.25,
          height: 0.18,
        };

        const rx = bbox.x * width;
        const ry = bbox.y * height;
        const rw = bbox.width * width;
        const rh = bbox.height * height;

        // Box border
        ctx.strokeStyle = '#DC2626';
        ctx.lineWidth = Math.max(1, 2 * fsScale);
        ctx.strokeRect(rx, ry, rw, rh);

        // Box fill tint
        ctx.fillStyle = 'rgba(220, 38, 38, 0.15)';
        ctx.fillRect(rx, ry, rw, rh);

        // Label tag
        const tagHeight = Math.round(18 * fsScale);
        const fontPx = Math.round(10 * fsScale);
        ctx.fillStyle = '#DC2626';
        ctx.fillRect(rx, ry - tagHeight, Math.max(80 * fsScale, rw), tagHeight);
        ctx.fillStyle = '#FFFFFF';
        ctx.font = `bold ${fontPx}px monospace`;
        ctx.fillText(
          `${defect.class.toUpperCase()} (${(defect.confidence * 100).toFixed(0)}%)`,
          rx + Math.round(4 * fsScale),
          ry - Math.round(5 * fsScale)
        );
      });
    }
  }, [showOverlay, cameraState, inspection]);

  // Keep canvas resolution synced to container
  useEffect(() => {
    const handleResize = () => {
      const container = containerRef.current;
      const canvas = canvasRef.current;
      if (container && canvas) {
        canvas.width = container.clientWidth;
        canvas.height = container.clientHeight;
      }
    };
    handleResize();
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  return (
    <div
      ref={containerRef}
      className={`relative w-full h-full bg-[#0F172A] rounded-[4px] overflow-hidden flex flex-col justify-between select-none ${
        className || ''
      }`}
    >
      {/* Layer 1: HTML5 Video Stream */}
      <video
        ref={(element) => {
          if (element) {
            videoRef.current = element;
            cameraVideoRefs.current.set(selectedDeviceId, element);
            const stream = activeStreams[selectedDeviceId];
            if (stream && element.srcObject !== stream) element.srcObject = stream;
          } else {
            const previousElement = videoRef.current;
            if (previousElement && cameraVideoRefs.current.get(selectedDeviceId) === previousElement) {
              cameraVideoRefs.current.delete(selectedDeviceId);
            }
            videoRef.current = null;
          }
        }}
        autoPlay
        playsInline
        muted
        className={`w-full h-full object-cover transition-opacity duration-300 ${
          cameraState === 'READY' ? 'opacity-100' : 'opacity-0 absolute'
        }`}
      />

      {Object.entries(activeStreams)
        .filter(([deviceId]) => deviceId !== selectedDeviceId)
        .map(([deviceId, stream]) => (
          <div key={deviceId} className="absolute right-3 top-14 z-20 w-36 overflow-hidden rounded border border-white/40 bg-black/80 shadow-lg sm:w-48">
            <video
              ref={(element) => {
                if (element) {
                  cameraVideoRefs.current.set(deviceId, element);
                  if (element.srcObject !== stream) element.srcObject = stream;
                } else {
                  const current = cameraVideoRefs.current.get(deviceId);
                  if (current) cameraVideoRefs.current.delete(deviceId);
                }
              }}
              autoPlay
              playsInline
              muted
              className="aspect-video w-full object-cover"
              aria-label={`Live preview: ${devices.find((device) => device.deviceId === deviceId)?.label || 'Camera'}`}
            />
            <div className="truncate px-2 py-1 text-[10px] font-mono text-white">
              {devices.find((device) => device.deviceId === deviceId)?.label || 'Camera preview'}
            </div>
          </div>
        ))}

      {/* Layer 2: Canvas HUD Overlay */}
      <canvas
        ref={canvasRef}
        className="absolute inset-0 w-full h-full pointer-events-none z-10"
      />

      {invalidCameraFeed && cameraState === 'READY' && (
        <div role="alert" className="absolute inset-x-4 top-16 z-20 rounded border-2 border-[#991B1B] bg-[#DC2626]/95 px-4 py-3 text-center font-bold text-white shadow-lg">
          CAMERA FEED IS SOLID GREEN
          <div className="mt-1 text-xs font-medium">
            The DroidCam client preview is working, but its virtual-camera output is sending green frames to this browser. Start or enable DroidCam's virtual camera output, then stop and restart the camera here.
          </div>
        </div>
      )}

      {/* Layer 3: Camera State Machine Display (When camera not actively rendering) */}
      {cameraState !== 'READY' && (
        <div className="absolute inset-0 flex flex-col items-center justify-center p-6 text-center z-15 bg-[#F8FAFC] text-[#0F172A]">
          {cameraState === 'INITIALIZING' && (
            <div className="flex flex-col items-center gap-3">
              <Loader2 size={36} className="text-[#1D4ED8] animate-spin" />
              <div className="text-sm font-bold font-mono tracking-wider text-[#0F172A]">
                INITIALIZING CAMERA
              </div>
              <p className="text-xs text-[#64748B]">Querying video capture device and configuring lens parameters...</p>
            </div>
          )}

          {cameraState === 'PERMISSION_REQUIRED' && (
            <div className="flex flex-col items-center gap-3 max-w-sm">
              <ShieldAlert size={40} className="text-[#D97706]" />
              <div className="text-sm font-bold font-mono tracking-wider text-[#0F172A]">
                PERMISSION REQUIRED
              </div>
              <p className="text-xs text-[#64748B] leading-relaxed">
                {errorMessage || 'Allow camera access for this site in your browser settings, then retry. Refresh the device list after permission is granted.'}
              </p>
              <p className="text-[11px] text-[#64748B] leading-relaxed">
                In Edge, open the site controls beside the address bar, set Camera to Allow, then retry. If access was previously blocked, change it in Site permissions and reload.
              </p>
              <Button
                variant="default"
                size="sm"
                onClick={() => void startCamera(selectedDeviceIds)}
                className="mt-2 text-xs font-semibold gap-1.5"
              >
                <Camera size={14} />
                <span>Allow Camera Access</span>
              </Button>
            </div>
          )}

          {cameraState === 'DISCONNECTED' && (
            <div className="flex flex-col items-center gap-3 max-w-sm">
              <VideoOff size={38} className="text-[#DC2626]" />
              <div className="text-sm font-bold font-mono tracking-wider text-[#0F172A]">
                CAMERA DISCONNECTED
              </div>
              <p className="text-xs text-[#64748B] leading-relaxed">
                {errorMessage || 'Optical sensor bridge lost connection. Re-synchronize device.'}
              </p>
              <Button
                variant="default"
                size="sm"
                onClick={() => void startCamera(selectedDeviceIds)}
                className="mt-2 text-xs font-semibold gap-1.5"
              >
                <RotateCcw size={14} />
                <span>RECONNECT CAMERA</span>
              </Button>
            </div>
          )}

          {cameraState === 'NO_CAMERA' && (
            <div className="flex flex-col items-center gap-3 max-w-sm">
              <CameraOff size={38} className="text-[#64748B]" />
              <div className="text-sm font-bold font-mono tracking-wider text-[#0F172A]">
                NO CAMERA FOUND
              </div>
              <p className="text-xs text-[#64748B] leading-relaxed">
                No compatible video input device detected. Connect a USB web camera or industrial vision sensor.
              </p>
              <Button
                variant="outline"
                size="sm"
                onClick={refreshDevices}
                className="mt-2 text-xs font-semibold"
              >
                Refresh Devices
              </Button>
            </div>
          )}

          {cameraState === 'IN_USE' && (
            <div className="flex flex-col items-center gap-3 max-w-sm">
              <AlertTriangle size={38} className="text-[#D97706]" />
              <div className="text-sm font-bold font-mono tracking-wider text-[#0F172A]">
                CAMERA IN USE
              </div>
              <p className="text-xs text-[#64748B] leading-relaxed">
                The optical sensor is currently occupied by another desktop program or browser tab.
              </p>
              <Button
                variant="default"
                size="sm"
                onClick={() => void startCamera(selectedDeviceIds)}
                className="mt-2 text-xs font-semibold"
              >
                Retry Stream
              </Button>
            </div>
          )}

          {cameraState === 'STOPPED' && (
            <div className="flex flex-col items-center gap-3">
              <div className="w-14 h-14 rounded-full bg-white border border-[#D9DEE5] flex items-center justify-center text-[#1D4ED8] shadow-sm">
                <Camera size={26} />
              </div>
              <div className="text-sm font-bold font-mono tracking-wider text-[#0F172A]">
                CAMERA READY (STANDBY)
              </div>
              <p className="text-xs text-[#64748B] max-w-xs">
                Activate real-time camera inspection on this station to stream panel throughput.
              </p>
              <Button
                variant="default"
                size="sm"
                onClick={() => void startCamera(selectedDeviceIds)}
                className="mt-2 text-xs font-semibold gap-1.5"
              >
                <Play size={14} />
                <span>Start Camera</span>
              </Button>
            </div>
          )}

          {/* HTTPS / Localhost Requirement Notice */}
          <div className="absolute bottom-4 text-[10px] text-[#94A3B8] font-mono">
            Note: HTTPS or localhost is required for web browser camera access.
          </div>
        </div>
      )}

      {showCameraSettings && (
        <div className="absolute left-3 top-12 z-30 max-h-[75%] w-[min(22rem,calc(100%-1.5rem))] overflow-y-auto rounded border border-[#D9DEE5] bg-white p-3 text-[#0F172A] shadow-xl">
          <div className="mb-2 flex items-center justify-between">
            <strong className="text-xs">Camera settings</strong>
            <Button variant="ghost" size="sm" onClick={() => setShowCameraSettings(false)} className="h-6 px-2 text-xs">
              Close
            </Button>
          </div>
          <p className="mb-2 text-[11px] text-[#475569]">
            Select one camera or several to preview at once. Inspection runs on the selected primary camera.
          </p>
          <div className="max-h-36 space-y-1 overflow-y-auto">
            {devices.map((device, index) => (
              <label key={device.deviceId || index} className="flex cursor-pointer items-center gap-2 rounded px-2 py-1.5 text-xs hover:bg-[#F5F7FA]">
                <input
                  type="checkbox"
                  checked={selectedDeviceIds.includes(device.deviceId)}
                  onChange={(event) => handleDeviceSelection(device.deviceId, event.target.checked)}
                />
                <span className="truncate">{device.label || `Camera ${index + 1}`}</span>
                {activeStreams[device.deviceId] && <span className="ml-auto shrink-0 text-[10px] font-semibold text-[#15803D]">LIVE</span>}
              </label>
            ))}
            {devices.length === 0 && (
              <p className="px-2 py-2 text-xs text-[#64748B]">No camera devices are visible yet. Start the camera to grant browser access, then refresh this list. Keep the DroidCam Windows client running.</p>
            )}
          </div>
          <div className="mt-2 flex gap-2">
            <Button variant="outline" size="sm" onClick={() => void refreshDevices()} className="h-7 flex-1 text-[11px]">
              Refresh device list
            </Button>
            <Button
              size="sm"
              disabled={selectedDeviceIds.length === 0}
              onClick={() => void startCamera(selectedDeviceIds)}
              className="h-7 flex-1 text-[11px]"
            >
              Apply selection
            </Button>
          </div>
          <div className="mt-3 border-t border-[#D9DEE5] pt-2">
            <strong className="text-[11px]">Use your phone camera</strong>
            <ol className="mt-1 list-decimal space-y-1 pl-4 text-[10px] leading-relaxed text-[#475569]">
              <li>Install a phone-to-webcam app and its Windows companion (for example, Camo or DroidCam).</li>
              <li>Connect the phone over USB or the same Wi-Fi network; choose the rear camera in its companion app.</li>
              <li>Refresh the device list, select the new virtual webcam, then apply the selection.</li>
            </ol>
            <p className="mt-1 text-[10px] text-[#64748B]">
              This uses a Windows virtual webcam; opening this laptop-local site directly on a phone needs a separately configured HTTPS/WebRTC setup.
            </p>
          </div>
        </div>
      )}

      {/* Layer 4: Overlay Controls Bar (Top & Bottom) */}
      <div className="relative z-20 flex items-center justify-between p-3 bg-gradient-to-b from-black/70 to-transparent text-white">
        {/* Device Selector */}
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => setShowCameraSettings((open) => !open)}
            aria-expanded={showCameraSettings}
            className="h-7 gap-1 bg-black/60 px-2 text-[11px] text-white hover:bg-black/80 hover:text-white"
          >
            <Camera size={12} />
            Cameras ({selectedDeviceIds.length})
          </Button>

          {cameraState === 'READY' && Object.keys(activeStreams).length > 1 && (
            <select
              aria-label="Primary AI inspection camera"
              value={selectedDeviceId}
              onChange={handlePrimaryDeviceChange}
              className="max-w-[150px] truncate rounded-[3px] border border-white/20 bg-black/60 px-2 py-1 font-sans text-[11px] text-white"
            >
              {Object.keys(activeStreams).map((deviceId, index) => (
                <option key={deviceId} value={deviceId}>
                  {devices.find((device) => device.deviceId === deviceId)?.label || `Camera ${index + 1}`}
                </option>
              ))}
            </select>
          )}

          {cameraState === 'READY' && (
            <span className="flex items-center gap-1.5 px-2 py-0.5 rounded-[2px] bg-[#15803D]/80 border border-[#86EFAC]/40 text-[9px] font-mono text-white font-bold">
              <span className="w-1.5 h-1.5 rounded-full bg-[#86EFAC] animate-pulse" />
              <span>LIVE</span>
            </span>
          )}
        </div>

        {/* Action Controls */}
        <div className="flex items-center gap-1.5">
          {cameraState === 'READY' ? (
            <Button
              variant="outline"
              size="sm"
              onClick={stopCamera}
              className="h-7 text-xs gap-1 bg-black/60 border-white/20 text-white hover:bg-black/80 hover:text-white"
            >
              <Square size={12} className="text-[#DC2626] fill-[#DC2626]" />
              <span className="hidden sm:inline">Stop</span>
            </Button>
          ) : (
            <Button
              variant="default"
              size="sm"
              onClick={() => void startCamera(selectedDeviceIds)}
              className="h-7 text-xs gap-1"
            >
              <Play size={12} />
              <span className="hidden sm:inline">Start {selectedDeviceIds.length > 1 ? 'Cameras' : 'Camera'}</span>
            </Button>
          )}

          {cameraState === 'READY' && (
            <Button
              variant="outline"
              size="sm"
              onClick={handleCaptureSnapshot}
              disabled={isInspecting || safetyInterlocked || frameRate < 15 || invalidCameraFeed}
              className="h-7 text-xs gap-1 bg-black/60 border-white/20 text-white hover:bg-black/80 hover:text-white"
              title={invalidCameraFeed
                ? 'Inspection disabled: restore a valid camera image'
                : safetyInterlocked || frameRate < 15
                  ? 'Inspection disabled: restore camera operation to at least 15 FPS'
                : onInspectFrame
                  ? 'Run AI inspection and record this part'
                  : 'Capture inspection snapshot'}
            >
              {isInspecting ? <Loader2 size={12} className="animate-spin" /> : <Camera size={12} />}
              <span className="hidden sm:inline">
                {isInspecting ? 'Inspecting…' : onInspectFrame ? 'Inspect Part' : 'Snapshot'}
              </span>
            </Button>
          )}

          <Button
            variant="ghost"
            size="icon"
            onClick={() => setShowCameraSettings((open) => !open)}
            aria-label={showCameraSettings ? 'Close camera settings' : 'Open camera settings'}
            aria-pressed={showCameraSettings}
            className={`h-7 w-7 text-white hover:bg-white/10 ${showCameraSettings ? 'text-[#60A5FA]' : ''}`}
            title="Camera settings"
          >
            <Camera size={14} />
          </Button>

          <Button
            variant="ghost"
            size="icon"
            onClick={() => setShowOverlay(!showOverlay)}
            className={`h-7 w-7 text-white hover:bg-white/10 ${
              showOverlay ? 'text-[#60A5FA]' : 'text-white/60'
            }`}
            title={showOverlay ? 'Hide HUD overlay' : 'Show HUD overlay'}
          >
            <Layers size={14} />
          </Button>

          <Button
            variant="ghost"
            size="icon"
            onClick={toggleFullscreen}
            className="h-7 w-7 text-white hover:bg-white/10"
            title={isFullscreen ? 'Exit fullscreen' : 'Enter fullscreen'}
          >
            {isFullscreen ? <Minimize2 size={14} /> : <Maximize2 size={14} />}
          </Button>
        </div>
      </div>

      {/* Bottom Bar: Telemetry Info overlay */}
      <div className="relative z-20 flex items-center justify-between p-2.5 bg-gradient-to-t from-black/80 to-transparent text-[11px] font-mono text-white/80">
        <div className="flex items-center gap-3">
          <span>RES: 1280×720</span>
          <span>FPS: {cameraState === 'READY' ? frameRate.toFixed(1) : '0.0'}</span>
        </div>
        <div>
          <span>
            FACING: {activeStreams[selectedDeviceId]?.getVideoTracks()[0]?.getSettings().facingMode?.toUpperCase() || 'DEVICE DEFAULT'}
          </span>
        </div>
      </div>
    </div>
  );
};

export default CameraViewport;
