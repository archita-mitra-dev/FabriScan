import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { createServer } from 'vite';

const tempDir = await fs.mkdtemp(path.join(os.tmpdir(), 'fabriscan-reports-'));
const downloads = [];
let viteServer;
globalThis.URL.createObjectURL = (blob) => {
  const id = `blob:fabriscan-test-${downloads.length}`;
  downloads.push({ id, blob });
  return id;
};
globalThis.URL.revokeObjectURL = () => {};
globalThis.document = {
  body: { appendChild() {}, removeChild() {} },
  createElement(tag) {
    if (tag !== 'a') throw new Error(`Unexpected browser element in export test: ${tag}`);
    return { href: '', download: '', click() { this.clicked = true; } };
  },
};

try {
  viteServer = await createServer({
    configFile: path.resolve('vite.config.ts'),
    configLoader: 'runner',
    server: { middlewareMode: true },
    appType: 'custom',
  });
  const { exportExcel, exportPdf } = await viteServer.ssrLoadModule('/src/services/reportExport.ts');
  const records = [{
    id: 'offline-report-1', serial: 'LOCAL-0001', batchId: 'BATCH-LOCAL-01',
    partType: 'NEU DET', stationId: 'STATION_TEST', scannerId: 'CAM-01',
    scannedAt: '2026-12-10T10:00:00.000Z', verdict: 'NOT_GOOD',
    defects: [{ class: 'Scratches', confidence: 0.97, areaMm2: 15.1, severity: 'CRITICAL' }],
  }];
  await exportExcel(records, { station: 'STATION_TEST', period: 'Offline acceptance' });
  const xlsxDownload = downloads.at(-1);
  if (!xlsxDownload || xlsxDownload.blob.type !== 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet') {
    throw new Error('Excel export did not create the expected XLSX blob.');
  }
  const xlsx = Buffer.from(await xlsxDownload.blob.arrayBuffer());
  if (xlsx.length < 1000 || xlsx.readUInt32LE(0) !== 0x04034b50) throw new Error('XLSX export is not a valid ZIP-based workbook.');
  const workbook = new (await import('exceljs')).default.Workbook();
  await workbook.xlsx.load(xlsx);
  if (!workbook.getWorksheet('Summary') || !workbook.getWorksheet('Records')) {
    throw new Error('Excel workbook is missing its summary or inspection records sheet.');
  }
  await exportPdf(records, { station: 'STATION_TEST', period: 'Offline acceptance' });
  const pdfFiles = (await fs.readdir(process.cwd())).filter((name) => name.startsWith('FabriScan_Report_') && name.endsWith('.pdf'));
  const pdfFile = pdfFiles.at(-1);
  if (!pdfFile) throw new Error('PDF export did not create a local file.');
  const pdf = await fs.readFile(path.join(process.cwd(), pdfFile));
  if (!pdf.subarray(0, 5).equals(Buffer.from('%PDF-'))) throw new Error('PDF export is not a valid PDF.');
  await fs.unlink(path.join(process.cwd(), pdfFile));
  console.log(`PASS Excel export (${xlsx.length} bytes)`);
  console.log(`PASS PDF export (${pdf.length} bytes)`);
} finally {
  if (viteServer) await viteServer.close();
  await fs.rm(tempDir, { recursive: true, force: true });
}
