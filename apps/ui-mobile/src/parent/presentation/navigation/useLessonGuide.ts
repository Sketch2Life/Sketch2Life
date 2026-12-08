import { useCallback, useEffect, useRef, useState } from 'react';
import type { ParentApplicationModule } from '../../application/ports/ParentApplicationModule';
import type {
  ProgressiveStrokeGuideV1,
  SvgDocumentV1,
  SvgReferenceIllustrationDocumentV1,
  SvgTopicStrokeGuideDraftV1,
} from '../../domain/svgGuide';
import type { LessonDetail } from '../../domain/types';
import { sketchGuideFailureMessage } from './sketchGuideFlow';

/** What the stroke drawing needs, read from a guide the server sent. */
export type LessonGuideView = Readonly<{
  document: SvgDocumentV1;
  guide: ProgressiveStrokeGuideV1;
  referenceIllustration?: SvgReferenceIllustrationDocumentV1;
  sourceExactPathSequence: boolean;
  stages: string[];
}>;

export type LessonGuideState = Readonly<{
  status: 'idle' | 'loading' | 'ready' | 'missing' | 'failed';
  view: LessonGuideView | null;
  message: string;
  retry: () => void;
}>;

const EXACT_METHODS = new Set([
  'EXACT_SOURCE_PATH_SEQUENCE_V7',
  'OPENMOJI_SOURCE_SHAPE_TO_PATH_V1',
  'OPENCLIPART_SOURCE_CONTOUR_TO_DRAW_PATH_V1',
  'QWEN_OPENCLIPART_SOURCE_PATH_SEQUENCE_V1',
]);

/** The same checks the topic path's guide screen makes: a document, a known guide schema and 4–8 stages. */
export function readLessonGuideView(draft: SvgTopicStrokeGuideDraftV1 | null): LessonGuideView | null {
  if (!draft) return null;
  const guide = draft.guide as ProgressiveStrokeGuideV1 | undefined;
  const document = draft.document as SvgDocumentV1 | undefined;
  if (!guide || !document || document.schema_version !== 'SvgDocumentV1') return null;
  if (guide.schema_version !== 'SketchStrokeGuideV3' && guide.schema_version !== 'SvgTopicStrokeGuideV1') return null;
  if (guide.stages.length < 4 || guide.stages.length > 8) return null;
  const withReference = draft.contract === 'SvgTopicStrokeGuideSourceDraftV1' || draft.contract === 'SvgTopicStrokeGuideConstructionDraftV1'
    ? draft
    : null;
  return {
    document,
    guide,
    referenceIllustration: withReference?.reference_illustration,
    sourceExactPathSequence: draft.contract === 'SvgTopicStrokeGuideSourceDraftV1' && EXACT_METHODS.has(draft.derivation.method),
    stages: guide.stages.map((stage) => stage.instruction_vi),
  };
}

/**
 * FEAT-117: the stroke guide for a lesson's drawing subject, asked once per lesson version while its slides are open.
 * The route answers from the curated catalog or an authored recipe; a lesson with no guide still shows its slides.
 */
export function useLessonGuide(application: ParentApplicationModule, lesson: LessonDetail | null): LessonGuideState {
  const [status, setStatus] = useState<LessonGuideState['status']>('idle');
  const [view, setView] = useState<LessonGuideView | null>(null);
  const [message, setMessage] = useState('');
  const [attempt, setAttempt] = useState(0);
  const cache = useRef(new Map<string, LessonGuideView | null>());
  const key = lesson ? `${lesson.lesson_id}:${lesson.version_id}` : '';
  const topic = lesson?.topic.trim() || lesson?.drawing_subject.trim() || '';
  const subject = lesson?.drawing_subject.trim() || undefined;

  useEffect(() => {
    let current = true;
    setMessage('');
    if (!key || topic.length < 2) {
      setView(null);
      setStatus(key ? 'missing' : 'idle');
      return () => { current = false; };
    }
    if (cache.current.has(key)) {
      const cached = cache.current.get(key) ?? null;
      setView(cached);
      setStatus(cached ? 'ready' : 'missing');
      return () => { current = false; };
    }
    setView(null);
    setStatus('loading');
    application.learning.generateSketchGuide(topic, subject)
      .then((draft) => {
        if (!current) return;
        const read = readLessonGuideView(draft);
        cache.current.set(key, read);
        setView(read);
        setStatus(read ? 'ready' : 'missing');
      })
      .catch((cause: unknown) => {
        if (!current) return;
        const missing = (cause as { status?: number } | null)?.status === 404;
        if (missing) cache.current.set(key, null);
        setStatus(missing ? 'missing' : 'failed');
        setMessage(sketchGuideFailureMessage(cause));
      });
    return () => { current = false; };
  }, [application, key, topic, subject, attempt]);

  const retry = useCallback(() => { setAttempt((value) => value + 1); }, []);
  return { status, view, message, retry };
}
