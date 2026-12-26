const draftFiles = new Map<string, Blob>();

export function rememberCanvasUpload(occurrenceId: string, assetRef: string, file: Blob) {
  draftFiles.set(`asset:${occurrenceId}:${assetRef}`, file);
}
export function canvasUploadFile(occurrenceId: string, assetRef: string): Blob | undefined {
  return draftFiles.get(`asset:${occurrenceId}:${assetRef}`);
}

export function clearCanvasUploads(): void { draftFiles.clear(); }
