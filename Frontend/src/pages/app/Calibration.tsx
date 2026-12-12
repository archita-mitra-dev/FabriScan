import React, { FormEvent, useCallback, useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, RefreshCw, Ruler, ShieldCheck } from 'lucide-react';
import { Button } from '../../components/ui/button';
import {
  BackendCalibration,
  getCalibrationHistory,
  getStoredAccessToken,
  updateCalibration,
} from '../../services/apiClient';
import { useRole } from '../../hooks/useRole';
import { ScaleMeasurementTool } from '../../components/features/calibration/ScaleMeasurementTool';

const CAMERA_ID = 'CAM-01';
const DEFAULT_STATION_ID = 'STATION-MANESAR-PS04';

function getErrorMessage(error: unknown): string {
  if (typeof error === 'object' && error !== null && 'status' in error) {
    const status = (error as { status?: number }).status;
    if (status === 401) {
      return 'Your session is not authenticated with the backend. Sign out, then sign in again using a supervisor or administrator account.';
    }
    if (status === 403) {
      return 'The backend did not authorize this change. Use a supervisor or administrator account.';
    }
  }
  return error instanceof Error ? error.message : 'The calibration request failed.';
}

function formatDate(value?: string): string {
  if (!value) return 'Date unavailable';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? 'Date unavailable' : date.toLocaleString();
}

export const Calibration: React.FC = () => {
  const [history, setHistory] = useState<BackendCalibration[]>([]);
  const [stationId, setStationId] = useState(DEFAULT_STATION_ID);
  const [pixelsPerMm, setPixelsPerMm] = useState('');
  const [changeReason, setChangeReason] = useState('Measured camera scale calibration');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const [successMessage, setSuccessMessage] = useState('');
  const { role } = useRole();
  const canEdit = role === 'QA_SUPERVISOR' || role === 'ADMIN';

  const refreshHistory = useCallback(async () => {
    setLoading(true);
    setErrorMessage('');
    try {
      const records = await getCalibrationHistory(CAMERA_ID);
      setHistory(records);
      const active = records.find((record) => record.status === 'ACTIVE');
      if (active) setStationId(active.station_id);
    } catch (error: unknown) {
      setErrorMessage(`Could not load calibration from the backend. ${getErrorMessage(error)}`);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshHistory();
  }, [refreshHistory]);

  const activeCalibration = history.find((record) => record.status === 'ACTIVE');

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setErrorMessage('');
    setSuccessMessage('');

    if (!canEdit) {
      setErrorMessage('Only a QA supervisor or administrator can save a calibration. Ask one to sign in.');
      return;
    }

    if (!getStoredAccessToken()) {
      setErrorMessage('No backend sign-in token was found. Sign out, then sign in again using a supervisor or administrator account.');
      return;
    }

    const ratio = Number(pixelsPerMm);
    if (!Number.isFinite(ratio) || ratio <= 0) {
      setErrorMessage('Enter the measured pixels-per-millimeter value. It must be greater than zero.');
      return;
    }

    setSaving(true);
    try {
      const updated = await updateCalibration(CAMERA_ID, {
        camera_id: CAMERA_ID,
        station_id: stationId.trim(),
        pixels_per_mm: ratio,
        change_reason: changeReason.trim(),
      });
      setHistory((previous) => [
        updated,
        ...previous.filter((record) => record.calibration_id !== updated.calibration_id),
      ]);
      setPixelsPerMm('');
      setSuccessMessage('Calibration saved. Return to Live Inspection and reload it to retry AI initialization.');
    } catch (error: unknown) {
      setErrorMessage(getErrorMessage(error));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-6 pb-12 font-sans">
      <header className="border-b border-[#D9DEE5] pb-4">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#1D4ED8]">
          <Ruler size={14} />
          <span>AI SETUP · SUPERVISOR ACTION</span>
        </div>
        <h1 className="mt-1 text-2xl font-bold text-[#0F172A]">Camera Calibration</h1>
        <p className="mt-1 text-sm text-[#475569]">
          Calibration tells the AI how many camera pixels represent one millimeter on the part.
        </p>
      </header>

      <section className="rounded border border-[#FCD34D] bg-[#FFFBEB] p-4 text-sm text-[#78350F]">
        <div className="flex items-start gap-3">
          <AlertTriangle size={18} className="mt-0.5 shrink-0" />
          <div>
            <h2 className="font-bold">Use a ruler in the camera image—do not guess</h2>
            <p className="mt-1">
              A camera cannot know millimeters by itself. Use the measurement helper below with a ruler
              placed at the same distance as the part. Keep the camera fixed after calibration.
            </p>
          </div>
        </div>
      </section>

      {!canEdit && (
        <section role="status" className="rounded border border-[#BFDBFE] bg-[#EFF6FF] p-4 text-sm text-[#1E40AF]">
          You can view the calibration status, but only a QA supervisor or administrator can save changes. Ask one to sign in to this station.
        </section>
      )}

      <section className="rounded border border-[#D9DEE5] bg-white p-5">
        <div className="mb-4 flex items-center gap-2">
          <ShieldCheck size={17} className="text-[#1D4ED8]" />
          <h2 className="font-bold text-[#0F172A]">Current backend calibration</h2>
        </div>
        {loading ? (
          <p className="text-sm text-[#64748B]">Checking the production database…</p>
        ) : activeCalibration ? (
          <dl className="grid gap-3 text-sm sm:grid-cols-2">
            <div><dt className="text-[#64748B]">Camera</dt><dd className="font-mono font-semibold">{activeCalibration.camera_id}</dd></div>
            <div><dt className="text-[#64748B]">Station</dt><dd className="font-mono font-semibold">{activeCalibration.station_id}</dd></div>
            <div><dt className="text-[#64748B]">Scale</dt><dd className="font-mono font-semibold">{activeCalibration.pixels_per_mm} pixels/mm</dd></div>
            <div><dt className="text-[#64748B]">Version / saved</dt><dd className="font-mono font-semibold">v{activeCalibration.version} · {formatDate(activeCalibration.effective_from)}</dd></div>
          </dl>
        ) : (
          <p className="text-sm font-medium text-[#B91C1C]">
            No active calibration for {CAMERA_ID}. AI inspection will remain disabled until a supervisor saves one.
          </p>
        )}
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="mt-4 gap-2"
          onClick={() => void refreshHistory()}
          disabled={loading}
        >
          <RefreshCw size={13} className={loading ? 'animate-spin' : ''} />
          Refresh status
        </Button>
      </section>

      {canEdit && (
      <form onSubmit={handleSubmit} className="space-y-4 rounded border border-[#D9DEE5] bg-white p-5">
        <h2 className="font-bold text-[#0F172A]">Save measured calibration</h2>
        <p className="text-sm text-[#475569]">
          The current AI setup is configured to look for camera ID <strong>{CAMERA_ID}</strong>.
        </p>

        <ScaleMeasurementTool onUseMeasurement={(value) => setPixelsPerMm(String(value))} />

        <label className="block space-y-1.5 text-sm font-medium text-[#334155]">
          Station ID
          <input
            required
            maxLength={64}
            value={stationId}
            onChange={(event) => setStationId(event.target.value)}
            disabled={!canEdit}
            className="h-10 w-full rounded border border-[#CBD5E1] px-3 font-mono text-sm focus:border-[#1D4ED8] focus:outline-none focus:ring-1 focus:ring-[#1D4ED8]"
          />
          <span className="block text-xs font-normal text-[#64748B]">
            Pre-filled with this app’s Press 04 station ID. Change it only if your production station uses a different ID.
          </span>
        </label>

        <label className="block space-y-1.5 text-sm font-medium text-[#334155]">
          Measured pixels per millimeter
          <input
            required
            type="number"
            min="0.0001"
            max="9999.9999"
            step="0.0001"
            value={pixelsPerMm}
            onChange={(event) => setPixelsPerMm(event.target.value)}
            disabled={!canEdit}
            placeholder="Enter your measured value"
            className="h-10 w-full rounded border border-[#CBD5E1] px-3 font-mono text-sm focus:border-[#1D4ED8] focus:outline-none focus:ring-1 focus:ring-[#1D4ED8]"
          />
          <span className="block text-xs font-normal text-[#64748B]">
            This value must come from the physical camera and reference target measurement.
          </span>
        </label>

        <label className="block space-y-1.5 text-sm font-medium text-[#334155]">
          Reason for this change
          <input
            required
            minLength={5}
            maxLength={500}
            value={changeReason}
            onChange={(event) => setChangeReason(event.target.value)}
            disabled={!canEdit}
            className="h-10 w-full rounded border border-[#CBD5E1] px-3 text-sm focus:border-[#1D4ED8] focus:outline-none focus:ring-1 focus:ring-[#1D4ED8]"
          />
        </label>

        {errorMessage && (
          <div role="alert" className="rounded border border-[#FECACA] bg-[#FEF2F2] p-3 text-sm text-[#B91C1C]">
            {errorMessage}
          </div>
        )}
        {successMessage && (
          <div role="status" className="flex items-start gap-2 rounded border border-[#BBF7D0] bg-[#F0FDF4] p-3 text-sm text-[#15803D]">
            <CheckCircle2 size={16} className="mt-0.5 shrink-0" />
            {successMessage}
          </div>
        )}

        <Button type="submit" disabled={!canEdit || saving || loading || !stationId.trim() || !changeReason.trim()}>
          {saving ? 'Saving calibration…' : 'Save measured calibration'}
        </Button>
      </form>
      )}

      {history.length > 0 && (
        <section className="rounded border border-[#D9DEE5] bg-white p-5">
          <h2 className="mb-3 font-bold text-[#0F172A]">Previous calibration records</h2>
          <ul className="space-y-2">
            {history.map((record) => (
              <li key={record.calibration_id || `${record.camera_id}-${record.version}`} className="flex flex-wrap justify-between gap-2 border-t border-[#E2E8F0] pt-2 text-sm">
                <span className="font-mono">v{record.version} · {record.pixels_per_mm} px/mm · {record.status}</span>
                <span className="text-[#64748B]">{formatDate(record.effective_from)}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
};

export default Calibration;
