import React from 'react';
import { InspectionRecord } from '@/services/inspectionStore';
import { CornerBrackets } from '@/components/common/CornerBrackets';
import { Flag, CheckCircle2, ShieldAlert, Loader2 } from 'lucide-react';

interface CurrentPartTelemetryProps {
  inspection: InspectionRecord | null;
  scannerName?: string;
  className?: string;
  isInspecting?: boolean;
}

export const CurrentPartTelemetry: React.FC<CurrentPartTelemetryProps> = ({
  inspection,
  scannerName,
  className,
  isInspecting = false,
}) => {
  if (!inspection) {
    return (
      <div className={`relative bg-white border border-[#D9DEE5] rounded-[4px] p-6 flex flex-col items-center justify-center min-h-[360px] text-center shadow-[0_1px_2px_rgba(15,23,42,0.04)] ${className || ''}`}>
        <CornerBrackets size={8} color="border-[#1D4ED8]" />
        <div className="w-12 h-12 rounded-full bg-[#F5F7FA] border border-[#D9DEE5] flex items-center justify-center mb-3">
          {isInspecting
            ? <Loader2 size={22} className="text-[#1D4ED8] animate-spin" />
            : <ShieldAlert size={22} className="text-[#64748B]" />}
        </div>
        <span className="font-mono text-xs font-bold text-[#0F172A] tracking-wider uppercase">
          {isInspecting ? 'INSPECTION IN PROGRESS' : 'AWAITING PART TELEMETRY'}
        </span>
        <p className="font-sans text-xs text-[#64748B] max-w-xs mt-1">
          {isInspecting
            ? 'Analyzing the current camera frame. Part telemetry will appear when the scan is complete.'
            : 'No scan is selected. Complete a live scan or select a recent inspection to view its telemetry.'}
        </p>
      </div>
    );
  }

  const isNotGood = inspection.verdict === 'NOT_GOOD';
  const noTargetDefect = inspection.verdict === 'NO_TARGET_DEFECT';
  const closestDefect = inspection.closestDefect;
  const defectTriggered =
    inspection.defects && inspection.defects.length > 0
      ? inspection.defects.map((d) => d.class).join(', ')
      : closestDefect
        ? `Closest: ${closestDefect.class} (${(closestDefect.confidence * 100).toFixed(1)}%)`
        : noTargetDefect
          ? 'REINSPECT FOR CLOSEST MATCH'
        : 'NONE';

  const scannerDisplay = scannerName || inspection.scannerId || 'GigE Vision Sensor 01';

  return (
    <div
      className={`relative bg-white border border-[#D9DEE5] rounded-[4px] p-5 flex flex-col gap-5 shadow-[0_1px_2px_rgba(15,23,42,0.04)] ${
        className || ''
      }`}
    >
      <CornerBrackets size={8} color="border-[#1D4ED8]" />

      {/* Header */}
      <div className="border-b border-[#D9DEE5] pb-3">
        <span className="text-[#1D4ED8] text-[11px] font-bold uppercase tracking-wider block font-sans">
          CURRENT PART TELEMETRY
        </span>
        <div className="flex items-baseline justify-between mt-1">
          <h3 className="font-mono text-lg font-bold text-[#0F172A] tracking-tight">
            {inspection.serial}
          </h3>
          <span
            className={`font-mono text-xs font-bold px-2 py-0.5 rounded-[3px] border uppercase ${
              isNotGood
                ? 'bg-[#FEF2F2] border-[#FECACA] text-[#DC2626]'
                : noTargetDefect
                  ? 'bg-[#EFF6FF] border-[#BFDBFE] text-[#1E40AF]'
                  : 'bg-[#F0FDF4] border-[#BBF7D0] text-[#15803D]'
            }`}
          >
            {noTargetDefect
              ? closestDefect
                ? `CLOSEST: ${closestDefect.class}`
                : 'REINSPECT FOR MATCH'
              : inspection.verdict.replace('_', ' ')}
          </span>
        </div>
      </div>

      {/* Prominent Verdict / Flag Block */}
      {isNotGood ? (
        <div
          role="alert"
          className="bg-[#FEF2F2] border-2 border-[#DC2626] rounded-[6px] p-4 flex items-center gap-3.5 text-[#DC2626] shadow-sm animate-in fade-in duration-200"
        >
          <div className="w-11 h-11 rounded-[4px] bg-[#FEE2E2] border border-[#FECACA] flex items-center justify-center shrink-0">
            <Flag size={24} className="fill-[#DC2626] text-[#DC2626]" />
          </div>
          <div>
            <div className="font-mono text-base font-black tracking-wide uppercase text-[#B91C1C]">
              NOT ACCEPTED - REJECTED
            </div>
            <p className="text-xs text-[#991B1B] font-sans mt-0.5 font-medium">
              AI flagged potential surface defects. Confirm the finding and follow the station's rejection procedure.
            </p>
          </div>
        </div>
      ) : noTargetDefect ? (
        <div role="status" className="bg-[#EFF6FF] border-2 border-[#60A5FA] rounded-[6px] p-4 flex items-center gap-3.5 text-[#1D4ED8] shadow-sm">
          <div className="w-11 h-11 rounded-[4px] bg-[#DBEAFE] border border-[#BFDBFE] flex items-center justify-center shrink-0">
            <ShieldAlert size={24} />
          </div>
          <div>
            <div className="font-mono text-base font-black tracking-wide uppercase text-[#1E40AF]">
              {closestDefect ? `CLOSEST MODEL MATCH: ${closestDefect.class}` : 'NO CLOSEST MATCH STORED'}
            </div>
            <p className="text-xs text-[#1E3A8A] font-sans mt-0.5 font-medium">
              {closestDefect
                ? closestDefect.confidence < closestDefect.threshold
                  ? `Closest class score ${(closestDefect.confidence * 100).toFixed(1)}%, below the ${(closestDefect.threshold * 100).toFixed(0)}% detection threshold. Suggested class only, not a confirmed defect.`
                  : `Top class score ${(closestDefect.confidence * 100).toFixed(1)}%, but no valid segmented defect passed inspection. Suggested class only, not a confirmed defect.`
                : 'No closest-class score was saved for this older record. Reinspect a live frame to get the nearest NEU-DET class. This model does not identify objects or measure bends.'}
            </p>
          </div>
        </div>
      ) : (
        <div className="bg-[#F0FDF4] border border-[#86EFAC] rounded-[6px] p-4 flex items-center gap-3.5 text-[#15803D] shadow-sm">
          <div className="w-11 h-11 rounded-[4px] bg-[#DCFCE7] border border-[#BBF7D0] flex items-center justify-center shrink-0">
            <CheckCircle2 size={24} className="text-[#15803D]" />
          </div>
          <div>
            <div className="font-mono text-base font-black tracking-wide uppercase text-[#15803D]">
              MODEL PASS — SUPPORTED CHECKS ONLY
            </div>
            <p className="text-xs text-[#166534] font-sans mt-0.5 font-medium">
              No supported surface defect crossed the configured rejection threshold. This model does not verify part identity or assess bends and shape.
            </p>
          </div>
        </div>
      )}

      {/* Telemetry Specification Fields: ONLY Part Serial, Station, Scanner, Batch ID,       Sample / Dataset, Defect Triggered */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 font-mono text-xs">
        {/* 1. Part Serial */}
        <div className="bg-[#F5F7FA] border border-[#D9DEE5] p-2.5 rounded-[3px]">
          <span className="text-[#64748B] text-[10px] uppercase font-sans font-semibold block tracking-wider">
            Part Serial
          </span>
          <span className="text-[#0F172A] font-bold truncate block mt-0.5 font-mono text-sm">
            {inspection.serial}
          </span>
        </div>

        {/* 2. Station */}
        <div className="bg-[#F5F7FA] border border-[#D9DEE5] p-2.5 rounded-[3px]">
          <span className="text-[#64748B] text-[10px] uppercase font-sans font-semibold block tracking-wider">
            Station
          </span>
          <span className="text-[#0F172A] font-bold truncate block mt-0.5 font-mono text-sm">
            {inspection.stationId || 'ST-04'}
          </span>
        </div>

        {/* 3. Scanner */}
        <div className="bg-[#F5F7FA] border border-[#D9DEE5] p-2.5 rounded-[3px]">
          <span className="text-[#64748B] text-[10px] uppercase font-sans font-semibold block tracking-wider">
            Scanner
          </span>
          <span className="text-[#0F172A] font-bold truncate block mt-0.5 font-mono text-sm" title={scannerDisplay}>
            {scannerDisplay}
          </span>
        </div>

        {/* 4. Batch ID */}
        <div className="bg-[#F5F7FA] border border-[#D9DEE5] p-2.5 rounded-[3px]">
          <span className="text-[#64748B] text-[10px] uppercase font-sans font-semibold block tracking-wider">
            Batch ID
          </span>
          <span className="text-[#0F172A] font-bold truncate block mt-0.5 font-mono text-sm">
            {inspection.batchId}
          </span>
        </div>

        {/* 5. Scanning Part Type */}
        <div className="bg-[#F5F7FA] border border-[#D9DEE5] p-2.5 rounded-[3px] sm:col-span-2">
          <span className="text-[#64748B] text-[10px] uppercase font-sans font-semibold block tracking-wider">
            Sample / Dataset
          </span>
          <span className="text-[#0F172A] font-bold truncate block mt-0.5 font-mono text-sm">
            {inspection.partType}
          </span>
        </div>

        {/* 6. Defect Triggered */}
        <div
          className={`border p-2.5 rounded-[3px] sm:col-span-2 ${
            isNotGood
              ? 'bg-[#FEF2F2] border-[#FECACA]'
              : noTargetDefect
                ? 'bg-[#EFF6FF] border-[#BFDBFE]'
                : 'bg-[#F5F7FA] border-[#D9DEE5]'
          }`}
        >
          <span className="text-[#64748B] text-[10px] uppercase font-sans font-semibold block tracking-wider">
            {noTargetDefect ? 'Closest Model Match' : 'Defect Triggered'}
          </span>
          <span
            className={`font-bold truncate block mt-0.5 font-mono text-sm ${
              isNotGood ? 'text-[#DC2626]' : noTargetDefect ? 'text-[#1D4ED8]' : 'text-[#15803D]'
            }`}
          >
            {defectTriggered}
          </span>
        </div>
      </div>
    </div>
  );
};

export default CurrentPartTelemetry;
