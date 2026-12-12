import { archiveInspectionWithBackend } from './apiClient';
import { completeInspectionArchive, getPendingInspectionArchives } from './inspectionStore';

let syncInProgress: Promise<void> | null = null;

/** Drain the IndexedDB outbox into the backend's non-actuating archive API. */
export function syncPendingInspectionArchives(): Promise<void> {
  if (syncInProgress) return syncInProgress;
  syncInProgress = (async () => {
    const pending = await getPendingInspectionArchives();
    for (const item of pending) {
      try {
        const response = await archiveInspectionWithBackend(item.payload);
        await completeInspectionArchive(item.recordId, response.audit_uuid);
      } catch {
        // Keep the durable entry for the next online event or application load.
        break;
      }
    }
  })().finally(() => { syncInProgress = null; });
  return syncInProgress.catch(() => {
    // Unsupported/quota-full local stores must not create an unhandled promise.
  });
}

if (typeof window !== 'undefined') {
  window.addEventListener('online', () => { void syncPendingInspectionArchives(); });
  window.setInterval(() => { void syncPendingInspectionArchives(); }, 15_000);
}
