import { useCallback, useEffect, useRef, useState } from 'react';
import type { ParentApplicationModule } from '../../application/ports/ParentApplicationModule';
import { FEEDBACK_MAX_CHARS, type LessonFeedback, type LessonFeedbackReply } from '../../application/parentFamily';
import { safeParentFlowErrorMessage } from './parentFlowV1';

export type LessonFeedbackState = {
  feedback: LessonFeedback | null;
  replies: LessonFeedbackReply[];
  draft: string;
  loading: boolean;
  saving: boolean;
  error: string;
  /** Set for a moment after a send, so the screen can say it went through. */
  sent: boolean;
  tooLong: boolean;
  canSend: boolean;
  setDraft: (text: string) => void;
  send: () => void;
  reload: () => void;
};

/** What this parent told the teacher about one lesson, and what the teacher answered. */
export function useLessonFeedback(application: ParentApplicationModule, lessonId: string | null): LessonFeedbackState {
  const [feedback, setFeedback] = useState<LessonFeedback | null>(null);
  const [replies, setReplies] = useState<LessonFeedbackReply[]>([]);
  const [draft, setDraftText] = useState('');
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [sent, setSent] = useState(false);
  const request = useRef(0);
  const sending = useRef(false);

  const read = useCallback(async (id: string, keepDraft: boolean): Promise<void> => {
    const number = ++request.current;
    setLoading(true);
    try {
      const state = await application.family.getLessonFeedback(id);
      const page = state.feedback && state.feedback.reply_count > 0
        ? await application.family.listLessonFeedbackReplies(id)
        : null;
      if (number !== request.current) return;
      setFeedback(state.feedback);
      setReplies(page?.items ?? []);
      if (!keepDraft) setDraftText(state.feedback?.feedback_text ?? '');
      setError('');
    } catch (cause) {
      if (number === request.current) setError(safeParentFlowErrorMessage(cause));
    } finally {
      if (number === request.current) setLoading(false);
    }
  }, [application]);

  useEffect(() => {
    request.current += 1;
    setFeedback(null);
    setReplies([]);
    setDraftText('');
    setError('');
    setSent(false);
    if (lessonId) void read(lessonId, false);
  }, [lessonId, read]);

  const trimmed = draft.trim();
  const tooLong = draft.length > FEEDBACK_MAX_CHARS;
  const unchanged = feedback !== null && trimmed === feedback.feedback_text.trim();

  return {
    feedback,
    replies,
    draft,
    loading,
    saving,
    error,
    sent,
    tooLong,
    canSend: Boolean(lessonId) && trimmed.length > 0 && !tooLong && !unchanged && !saving && !loading,
    setDraft: (text) => { setSent(false); setDraftText(text); },
    reload: () => { if (lessonId) void read(lessonId, true); },
    send: () => {
      if (!lessonId || sending.current || !trimmed || tooLong) return;
      sending.current = true;
      setSaving(true);
      setError('');
      void (async () => {
        try {
          await application.family.sendLessonFeedback(lessonId, trimmed);
          await read(lessonId, false);
          setSent(true);
        } catch (cause) {
          setError(safeParentFlowErrorMessage(cause));
        } finally {
          sending.current = false;
          setSaving(false);
        }
      })();
    },
  };
}
