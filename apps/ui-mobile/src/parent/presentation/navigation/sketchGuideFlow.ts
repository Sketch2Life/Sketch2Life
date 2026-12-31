import { ParentApplicationError } from '../../application/ParentApplicationError';

/** The current drawing idea can replace the subject picked earlier in the session. */
export function sketchGuideRequestSubject(idea: string, selectedSubject = ''): string | undefined {
  return idea.trim() || selectedSubject.trim() || undefined;
}

export function sketchGuideFailureMessage(cause: unknown): string {
  if (cause instanceof ParentApplicationError && cause.status === 404) {
    return 'Chưa có mẫu nét vẽ cho chủ đề này. Bạn vẫn có thể tiếp tục chụp tranh.';
  }
  return 'Chưa tải được gợi ý nét vẽ. Hãy thử lại hoặc tiếp tục không cần gợi ý.';
}
