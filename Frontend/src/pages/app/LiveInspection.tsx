import React, { useState, useEffect, useMemo, useRef, useCallback } from 'react';
import { CameraViewport } from '@/components/features/inspection/CameraViewport';
import { CurrentPartTelemetry } from '@/components/features/inspection/CurrentPartTelemetry';
import { MetricsBar } from '@/components/features/inspection/MetricsBar';
import { RecentInspections } from '@/components/features/inspection/RecentInspections';
import { AlertsPanel } from '@/components/features/inspection/AlertsPanel';
import { StartBatchDialog } from '@/components/features/inspection/StartBatchDialog';
import { ExportReportDropdown } from '../../components/common/ExportReportDropdown';
import { useInspectionStream } from '../../hooks/useInspectionStream';
import { useRole } from '../../hooks/useRole';
import { cameraStateService, CameraConnectionStatus, AIModelStatus } from '../../services/cameraState';
import { inspectCameraFrame, initializeAIInference } from '../../services/aiInferenceService';
import { batchService, BatchConfig } from '../../services/batchService';
import {
  InspectionRecord,
  enqueueInspectionArchive,
  completeInspectionArchive,
  markInspectionNotSubmitted,
  queryInspections,
  recordInspection,
} from '../../services/inspectionStore';
import { downloadBatchEvidencePdf, getBatchLineId, recordInspectionWithBackend, updateLineState } from '../../services/apiClient';
import type { BackendInspectionRequest } from '../../services/apiClient';
import { captureInspectionEvidence } from '../../services/inspectionEvidence';
import { formatKolkataDateTime, ReportMetadata } from '../../services/reportExport';
import { Button } from '../../components/ui/button';
import { Cpu, Video, ArrowLeft, AlertCircle, CheckCircle2, Loader2, Volume2, X } from 'lucide-react';
import { enableCriticalAlarm, playCriticalAlarm } from '../../services/criticalAlarm';

type InspectionNotice = {
  kind: 'success' | 'warning' | 'error';
  message: string;
};

function displayDefectClass(value: string): string {
  return value
    .split('_')
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(' ');
}

function normalizedBox(
  box: { x: number; y: number; width: number; height: number },
  width: number,
  height: number
): { x: number; y: number; width: number; height: number } {
  const x = Math.max(0, Math.min(1, box.x / width));
  const y = Math.max(0, Math.min(1, box.y / height));
  const right = Math.max(x, Math.min(1, (box.x + box.width) / width));
  const bottom = Math.max(y, Math.min(1, (box.y + box.height) / height));
  return { x, y, width: right - x, height: bottom - y };
}

async function nextPartSerial(batchId: string): Promise<string> {
  const records = await queryInspections({ batchId, limit: 5000 });
  const now = new Date();
  const prefix = `MF-${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-`;
  const maxExisting = records.reduce((max, record) => {
    if (!record.serial.startsWith(prefix)) return max;
    const serialNumber = Number(record.serial.slice(prefix.length));
    return Number.isSafeInteger(serialNumber) ? Math.max(max, serialNumber) : max;
  }, 99);

  return `${prefix}${String(maxExisting + 1).padStart(5, '0')}`;
}

export const LiveInspection: React.FC = () => {
  const {
    recentInspections,
    metrics,
    alerts,
    acknowledgeAlert,
  } = useInspectionStream();

  const { user } = useRole();

  const [activeBatch, setActiveBatch] = useState<BatchConfig>(batchService.getConfig());
  const [selectedRecordOverride, setSelectedRecordOverride] = useState<InspectionRecord | null>(null);
  const [cameraStatus, setCameraStatus] = useState<CameraConnectionStatus>(cameraStateService.getStatus());
  const [cameraLabel, setCameraLabel] = useState<string>(cameraStateService.getCameraLabel());
  const [aiStatus, setAiStatus] = useState<AIModelStatus>(cameraStateService.getAIStatus());
  const [isInspecting, setIsInspecting] = useState(false);
  const [inspectionNotice, setInspectionNotice] = useState<InspectionNotice | null>(null);
  const [aiError, setAiError] = useState<string | null>(null);
  const [criticalAlert, setCriticalAlert] = useState<{ serial: string; defects: string; alarmError?: string } | null>(null);
  const [criticalAlarmEnabled, setCriticalAlarmEnabled] = useState(false);
  const [lineSafetyWarning, setLineSafetyWarning] = useState<string | null>(null);
  const [lineSafetyError, setLineSafetyError] = useState<string | null>(null);
  const [activeLineId, setActiveLineId] = useState<string | null>(null);
  const lineSafetyRequestId = useRef(0);
  const lineSafetyQueue = useRef<Promise<void>>(Promise.resolve());

  // Keep hardware and verified model readiness independent.
  useEffect(() => {
    let isMounted = true;
    const updateFromCamera = () => {
      setCameraStatus(cameraStateService.getStatus());
      setCameraLabel(cameraStateService.getCameraLabel());
      setAiStatus(cameraStateService.getAIStatus());
    };
    const unsubCamera = cameraStateService.subscribe(updateFromCamera);
    const unsubBatch = batchService.subscribe(() => {
      setActiveBatch(batchService.getConfig());
    });

    const tryInitializeAI = async () => {
      try {
        await initializeAIInference();
        if (isMounted) setAiError(null);
      } catch (error: unknown) {
        if (isMounted) {
          setAiError(error instanceof Error ? error.message : 'AI model initialization failed.');
        }
      }
    };

    void tryInitializeAI();
    const retryTimer = window.setInterval(() => {
      if (cameraStateService.getAIStatus() !== 'READY') void tryInitializeAI();
    }, 5000);

    return () => {
      isMounted = false;
      window.clearInterval(retryTimer);
      unsubCamera();
      unsubBatch();
    };
  }, []);

  // Only show a result explicitly selected from history or completed in this session.
  const activeRecord = selectedRecordOverride;

  const handleBatchStarted = (config: BatchConfig) => {
    setActiveBatch(config);
    setSelectedRecordOverride(null);
    setInspectionNotice(null);
  };

  const handleEnableCriticalAlarm = async () => {
    try {
      await enableCriticalAlarm();
      setCriticalAlarmEnabled(true);
      setInspectionNotice({ kind: 'success', message: 'Critical defect alarm enabled; 880 Hz test tone played.' });
    } catch (error: unknown) {
      setCriticalAlarmEnabled(false);
      setInspectionNotice({
        kind: 'error',
        message: error instanceof Error ? error.message : 'Could not enable the critical defect alarm.',
      });
    }
  };

  useEffect(() => {
    let active = true;
    setActiveLineId(null);
    setLineSafetyError('Resolving the selected batch line from the backend.');
    void getBatchLineId(activeBatch.batchId).then((lineId) => {
      if (!active) return;
      setActiveLineId(lineId);
      setLineSafetyError(null);
    }).catch((error: unknown) => {
      if (!active) return;
      setLineSafetyError(error instanceof Error
        ? `Selected batch is not registered to a production line: ${error.message}`
        : 'Selected batch line could not be resolved.');
    });
    return () => { active = false; };
  }, [activeBatch.batchId]);

  const handleLineSafetyChange = useCallback((reason: string | null) => {
    const requestId = ++lineSafetyRequestId.current;
    if (reason) setLineSafetyWarning(reason);

    if (!activeLineId) {
      setLineSafetyError('The selected batch is not linked to a commissioned production line.');
      return;
    }

    lineSafetyQueue.current = lineSafetyQueue.current.then(async () => {
      await updateLineState({
        line_id: activeLineId,
        status: reason ? 'LINE_INTERRUPT_WARNING' : 'RUNNING',
        reason: reason || 'CAMERA_RECOVERED',
      });
      if (requestId !== lineSafetyRequestId.current) return;
      setLineSafetyError(null);
      if (!reason) setLineSafetyWarning(null);
    }).catch((error: unknown) => {
      if (requestId !== lineSafetyRequestId.current) return;
      setLineSafetyError(error instanceof Error ? error.message : 'Unable to record the line safety state.');
    });
  }, [activeLineId]);

  // The backend holds a short safety lease. Keep it fresh while this page is open;
  // if the page or network disappears, production inspection requests fail closed.
  useEffect(() => {
    let active = true;
    let sending = false;
    const reason = lineSafetyWarning || (cameraStatus === 'READY' ? null : 'CAMERA_DISCONNECTED');
    const sendHeartbeat = async () => {
      if (!activeLineId) return;
      if (sending) return;
      sending = true;
      const heartbeat = lineSafetyQueue.current.then(async () => {
        if (!active) return;
        await updateLineState({
          line_id: activeLineId,
          status: reason ? 'LINE_INTERRUPT_WARNING' : 'RUNNING',
          reason: reason || 'CAMERA_HEALTHY',
        });
        if (active) setLineSafetyError(null);
      }).catch((error: unknown) => {
        if (active) {
          setLineSafetyError(error instanceof Error ? error.message : 'Line safety heartbeat failed.');
        }
      });
      lineSafetyQueue.current = heartbeat;
      try {
        await heartbeat;
      } finally {
        sending = false;
      }
    };

    void sendHeartbeat();
    const timer = window.setInterval(() => void sendHeartbeat(), 1000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [activeLineId, cameraStatus, lineSafetyWarning]);

  const handleInspectFrame = async (frame: { data: Uint8ClampedArray; width: number; height: number }) => {
    if (lineSafetyWarning || lineSafetyError || cameraStatus !== 'READY') {
      setInspectionNotice({
        kind: 'warning',
        message: 'Inspection is blocked until the camera is connected and operating at or above 15 FPS.',
      });
      return;
    }
    if (isInspecting) return;
    setIsInspecting(true);
    setSelectedRecordOverride(null);
    setInspectionNotice(null);

    try {
      const result = await inspectCameraFrame(frame);
      if (result.inspectionState !== 'PASS' && result.inspectionState !== 'REJECT') {
        throw new Error(result.metadata?.decisionReason || `Inspection unavailable: ${result.inspectionState}`);
      }

      const criticalDefects = result.defects.filter((defect) => defect.severity === 'CRITICAL');
      const isRejected = result.rejected || criticalDefects.length > 0;
      const noTargetDefect = result.defects.length === 0;
      const inspectionId = crypto.randomUUID();
      const scannedAt = new Date(result.timestamp).toISOString();
      const serial = await nextPartSerial(activeBatch.batchId);
      let alarmError: string | undefined;
      if (criticalDefects.length > 0) {
        try {
          playCriticalAlarm();
        } catch (error: unknown) {
          alarmError = error instanceof Error ? error.message : 'Critical defect alarm could not be played.';
        }
        setCriticalAlert({
          serial,
          defects: criticalDefects.map((defect) => displayDefectClass(defect.className)).join(', '),
          alarmError,
        });
      }
      const defects = result.defects.map((defect) => ({
        class: displayDefectClass(defect.className),
        confidence: defect.confidence,
        areaMm2: defect.areaMm2,
        severity: defect.severity,
        bbox: normalizedBox(defect.bbox, frame.width, frame.height),
      }));

      const localRecord: InspectionRecord = {
        id: inspectionId,
        serial,
        batchId: activeBatch.batchId,
        partType: activeBatch.partType,
        stationId: 'STATION-MANESAR-PS04',
        scannerId: cameraLabel,
        scannedAt,
        verdict: isRejected ? 'NOT_GOOD' : noTargetDefect ? 'NO_TARGET_DEFECT' : 'GOOD',
        defects,
        closestDefect: noTargetDefect && result.closestDefect
          ? {
              class: displayDefectClass(result.closestDefect.className),
              confidence: result.closestDefect.confidence,
              threshold: result.metadata?.thresholds?.confidence ?? 0.4,
            }
          : undefined,
      };

      let backendAuditId: string | null = null;
      let backendError: string | null = null;
      let backendSkipReason: string | null = null;
      const shouldSubmitToBackend = isRejected
        ? window.confirm(
          'The AI flagged potential defects. Submitting this result may trigger the configured rejection actuator. Continue?'
        )
        : !noTargetDefect;

      const recordNotes = `Model ${result.metadata?.modelVersion || 'unknown'}; ${result.processingTimeMs.toFixed(1)} ms`;
      const savedRecord = await recordInspection({
        ...localRecord,
        notes: recordNotes,
        syncStatus: noTargetDefect || !shouldSubmitToBackend ? 'not_submitted' : undefined,
      });
      setSelectedRecordOverride(savedRecord);

      if (noTargetDefect) {
        backendSkipReason = 'the model produced no confirmed defect classes';
      } else if (!shouldSubmitToBackend) {
        backendSkipReason = 'the rejection confirmation was declined';
      } else {
        let archiveQueued = false;
        try {
          const evidence = captureInspectionEvidence(frame, result.defects);
          const payload: BackendInspectionRequest = {
            inspection_id: inspectionId,
            batch_id: activeBatch.batchId,
            station_id: localRecord.stationId,
            panel_serial_id: serial,
            frame_jpeg_base64: evidence.frameJpegBase64,
            mask_png_base64: evidence.maskPngBase64,
            conveyor_speed_mps: 0,
            rejection_actuated: false,
            frame_timestamp: scannedAt,
            defects_detected: result.defects.map((defect) => {
              const bbox = normalizedBox(defect.bbox, frame.width, frame.height);
              return {
                defect_class: defect.className,
                confidence: defect.confidence,
                surface_area_mm2: defect.areaMm2,
                severity: defect.severity,
                bbox_normalized: [bbox.x, bbox.y, bbox.width, bbox.height],
              };
            }),
          };
          await enqueueInspectionArchive(inspectionId, payload);
          archiveQueued = true;
          const backendResult = await recordInspectionWithBackend(payload);
          backendAuditId = backendResult.audit_uuid;
          await completeInspectionArchive(inspectionId, backendAuditId);
          setSelectedRecordOverride({ ...savedRecord, syncStatus: 'synced', backendAuditId });
        } catch (error: unknown) {
          backendError = error instanceof Error ? error.message : 'Backend inspection recording failed.';
          if (!archiveQueued) {
            backendSkipReason = 'the evidence could not be safely queued for synchronization';
            await markInspectionNotSubmitted(inspectionId);
            setSelectedRecordOverride({ ...savedRecord, syncStatus: 'not_submitted' });
          }
        }
      }
      if (backendSkipReason) await markInspectionNotSubmitted(inspectionId);

      if (noTargetDefect) {
        setInspectionNotice({
          kind: 'warning',
          message: localRecord.closestDefect
            ? `Closest model match: ${localRecord.closestDefect.class} (${(localRecord.closestDefect.confidence * 100).toFixed(1)}%), below the ${(localRecord.closestDefect.threshold * 100).toFixed(0)}% detection threshold. This is only a suggested class, not a confirmed defect or clean-part result.`
            : 'The model did not produce a usable defect-class match. This is not a clean-part result and was not submitted as a pass.',
        });
      } else if (backendError) {
        setInspectionNotice({
          kind: 'warning',
          message: backendSkipReason
            ? `Inspection saved locally, but archive sync was not queued: ${backendError}`
            : `Inspection saved locally. Backend archive is pending synchronization: ${backendError}`,
        });
      } else if (backendSkipReason) {
        setInspectionNotice({
          kind: 'warning',
          message: 'Inspection saved locally; backend submission was skipped because the rejection confirmation was declined.',
        });
      } else {
        setInspectionNotice({
          kind: 'success',
          message: `Inspection ${serial} recorded locally and mirrored to backend (audit ${backendAuditId}). Physical rejection is not confirmed by the mock or WebSocket gateway.`,
        });
      }
    } catch (error: unknown) {
      setInspectionNotice({
        kind: 'error',
        message: error instanceof Error ? error.message : 'Camera inspection failed.',
      });
    } finally {
      setIsInspecting(false);
    }
  };

  // Build metadata for export
  const exportMeta: ReportMetadata = useMemo(() => {
    return {
      station: activeBatch.station || 'Stamping Press Line 04 · Bay B',
      period: `Batch: ${activeBatch.batchId} (Live inspection)`,
      filters: `Batch ${activeBatch.batchId}`,
      generatedBy: {
        fullName: user?.fullName || user?.name || 'QC Inspector',
        userId: user?.userId || user?.id || 'usr-001',
        role: user?.role || 'QC_INSPECTOR',
      },
      generatedAt: formatKolkataDateTime(),
    };
  }, [activeBatch, user]);

  return (
    <div className="flex flex-col gap-4 font-sans select-none pb-8">
      {/* 1. Header Bar: Stream Identifier, Batch Info & Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3 bg-white border border-[#D9DEE5] px-4 py-2.5 rounded-[0.25rem] shadow-[0_1px_2px_rgba(15,23,42,0.04)]">
        <div className="flex flex-wrap items-center gap-2.5">
          <span
            className={`w-2.5 h-2.5 rounded-full ${
              cameraStatus === 'READY' ? 'bg-[#15803D] animate-pulse' : 'bg-[#64748B]'
            }`}
          />
          <h2 className="text-[#0F172A] font-bold tracking-wider text-sm font-sans uppercase">
            {selectedRecordOverride ? `INSPECTION REVIEW: ${selectedRecordOverride.serial}` : 'CAMERA STREAM'}
          </h2>

          <div className="flex items-center gap-1.5 ml-2">
            <span className="px-2 py-0.5 rounded-[0.1875rem] bg-[#F5F7FA] border border-[#D9DEE5] text-[0.6875rem] text-[#475569] font-mono">
              BATCH: <strong className="text-[#0F172A]">{activeBatch.batchId}</strong>
            </span>
            <span className="px-2 py-0.5 rounded-[0.1875rem] bg-[#F5F7FA] border border-[#D9DEE5] text-[0.6875rem] text-[#475569] font-mono">
              STATION: <strong className="text-[#0F172A]">{activeBatch.station}</strong>
            </span>
          </div>

          {selectedRecordOverride && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setSelectedRecordOverride(null)}
              className="h-7 px-2.5 text-xs text-[#1D4ED8] hover:text-[#1E40AF] gap-1"
            >
              <ArrowLeft size={12} />
              Return to Live Feed
            </Button>
          )}
        </div>

        {/* Action Controls */}
        <div className="flex items-center gap-2">
          {/* AI Model State Indicator */}
          <div
            className={`flex items-center gap-1 px-2.5 py-1 rounded-[0.1875rem] border text-xs font-mono font-medium ${
              aiStatus === 'READY'
                ? 'bg-[#F0FDF4] border-[#BBF7D0] text-[#15803D]'
                : 'bg-[#FFFBEB] border-[#FDE68A] text-[#B45309]'
            }`}
            title="Real AI segmentation inference model connection"
          >
            <Cpu size={13} />
            <span>
              AI MODEL: {aiStatus === 'READY' ? 'READY' : aiStatus === 'INITIALIZING' ? 'LOADING' : 'NOT CONNECTED'}
            </span>
          </div>

          {/* Camera Status Chip */}
          <div
            className={`hidden sm:flex items-center gap-1 px-2 py-1 rounded-[0.1875rem] border text-xs font-mono ${
              cameraStatus === 'READY'
                ? 'bg-[#F0FDF4] border-[#BBF7D0] text-[#15803D]'
                : 'bg-[#F5F7FA] border-[#D9DEE5] text-[#64748B]'
            }`}
          >
            <Video size={13} />
            <span>CAMERA: {cameraStatus}</span>
          </div>

          <StartBatchDialog onBatchStarted={handleBatchStarted} />

          <Button
            variant={criticalAlarmEnabled ? 'outline' : 'default'}
            size="sm"
            onClick={() => void handleEnableCriticalAlarm()}
            className="h-7 gap-1.5 text-xs"
            aria-label={criticalAlarmEnabled ? 'Test critical defect alarm' : 'Enable critical defect alarm'}
          >
            <Volume2 size={13} />
            {criticalAlarmEnabled ? 'Test Alarm' : 'Enable Alarm'}
          </Button>

          {/* Export Report Dropdown (Excel / PDF) */}
          <ExportReportDropdown data={recentInspections} meta={exportMeta} />
          <Button
            variant="outline"
            size="sm"
            className="h-7 text-xs"
            onClick={() => void downloadBatchEvidencePdf(activeBatch.batchId).catch((error: unknown) => {
              setInspectionNotice({ kind: 'error', message: error instanceof Error ? error.message : 'Evidence PDF download failed.' });
            })}
            title="Download backend-audited rejected panel frames and segmentation masks"
          >
            Evidence PDF
          </Button>
        </div>
      </div>

      {criticalAlert && (
        <div
          role="alert"
          aria-live="assertive"
          className="flex animate-pulse items-start justify-between gap-3 rounded border-2 border-[#991B1B] bg-[#DC2626] px-4 py-3 font-bold text-white shadow-lg"
        >
          <div className="flex min-w-0 items-start gap-2">
            <AlertCircle size={20} className="mt-0.5 shrink-0" />
            <div>
              <div>REJECTED - CRITICAL DEFECT</div>
              <div className="text-xs font-medium">
                {criticalAlert.serial} · {criticalAlert.defects}
              </div>
              {criticalAlert.alarmError && (
                <div className="mt-1 text-xs font-medium">
                  Audible alarm unavailable: {criticalAlert.alarmError}
                </div>
              )}
            </div>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={() => setCriticalAlert(null)}
            className="h-7 shrink-0 gap-1 border-white bg-white text-[#991B1B] hover:bg-red-50 hover:text-[#7F1D1D]"
            aria-label="Acknowledge critical defect alert"
          >
            <X size={13} />
            Acknowledge
          </Button>
        </div>
      )}

      {(lineSafetyWarning || lineSafetyError) && (
        <div role="alert" aria-live="assertive" className="rounded border-2 border-[#991B1B] bg-[#DC2626] px-4 py-3 font-bold text-white">
          <div>LINE INTERRUPT WARNING — inspection cannot be trusted</div>
          <div className="text-xs font-medium">
            {lineSafetyError
              ? 'The backend safety lease is unavailable; production inspection remains blocked.'
              : lineSafetyWarning === 'FPS_BELOW_15'
              ? 'Camera frame rate has fallen below 15 FPS.'
              : lineSafetyWarning === 'CAMERA_DISCONNECTED'
                ? 'Camera disconnected; uninspected parts may pass.'
                : lineSafetyWarning === 'CAMERA_FEED_INVALID'
                  ? 'Virtual camera is sending a solid-green frame; inspection has been disabled.'
                : 'Line recovery has not been confirmed by the backend.'}
          </div>
          {lineSafetyError && <div className="mt-1 text-xs font-medium">Safety state could not be recorded: {lineSafetyError}</div>}
        </div>
      )}

      {(aiError || inspectionNotice) && (
        <div
          role="status"
          className={`flex items-start gap-2 rounded border px-3 py-2 text-xs ${
            inspectionNotice?.kind === 'success'
              ? 'border-[#BBF7D0] bg-[#F0FDF4] text-[#166534]'
              : inspectionNotice?.kind === 'warning'
                ? 'border-[#FDE68A] bg-[#FFFBEB] text-[#92400E]'
                : 'border-[#FECACA] bg-[#FEF2F2] text-[#991B1B]'
          }`}
        >
          {inspectionNotice?.kind === 'success' ? (
            <CheckCircle2 size={15} className="mt-0.5 shrink-0" />
          ) : (
            <AlertCircle size={15} className="mt-0.5 shrink-0" />
          )}
          <span>{inspectionNotice?.message || `AI model is unavailable: ${aiError}`}</span>
          {isInspecting && <Loader2 size={14} className="animate-spin" />}
        </div>
      )}

      {/* 2. Main Live Inspection Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* Left Column: Real Optical Camera Viewport */}
        <div className="lg:col-span-8 flex flex-col gap-3">
          <div className="h-[27.5rem] sm:h-[31.25rem] w-full rounded-[0.25rem] overflow-hidden border border-[#D9DEE5]">
            <CameraViewport
              inspection={activeRecord}
              onInspectFrame={handleInspectFrame}
              onSafetyChange={handleLineSafetyChange}
              safetyInterlocked={lineSafetyWarning !== null || lineSafetyError !== null}
              isInspecting={isInspecting}
            />
          </div>
        </div>

        {/* Right Column: CURRENT PART TELEMETRY Panel */}
        <div className="lg:col-span-4 flex flex-col">
          <CurrentPartTelemetry
            inspection={isInspecting ? null : activeRecord}
            scannerName={cameraLabel}
            isInspecting={isInspecting}
          />
        </div>
      </div>

      {/* 3. Metric Strip Computed from inspectionStore */}
      <MetricsBar metrics={metrics} />

      {/* 4. Bottom Feed & Alerts computed from inspectionStore */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-8">
          <RecentInspections
            inspections={recentInspections}
            activeId={activeRecord?.id}
            onSelectInspection={(record) => setSelectedRecordOverride(record)}
          />
        </div>

        <div className="lg:col-span-4">
          <AlertsPanel alerts={alerts} onAcknowledge={acknowledgeAlert} />
        </div>
      </div>
    </div>
  );
};

export default LiveInspection;
