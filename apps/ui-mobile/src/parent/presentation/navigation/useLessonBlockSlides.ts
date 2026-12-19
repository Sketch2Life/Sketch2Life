import { useCallback, useEffect, useRef, useState } from 'react';
import type { ParentApplicationModule } from '../../application/ports/ParentApplicationModule';
import { readLessonBlockSlides, type LessonBlockSlides } from '../../domain/lessonBlocks';
import type { LessonDetail } from '../../domain/types';

export type LessonBlockSlidesState = Readonly<{
  /** `missing`: the server has no block slides (an older server); the screen shows the plain slides instead. */
  status: 'idle' | 'loading' | 'ready' | 'missing';
  slides: LessonBlockSlides | null;
  retry: () => void;
}>;

/** FEAT-118: the block slides for the lesson on screen, asked once per lesson version. Reading only. */
export function useLessonBlockSlides(application: ParentApplicationModule, lesson: LessonDetail | null): LessonBlockSlidesState {
  const [status, setStatus] = useState<LessonBlockSlidesState['status']>('idle');
  const [slides, setSlides] = useState<LessonBlockSlides | null>(null);
  const [attempt, setAttempt] = useState(0);
  const cache = useRef(new Map<string, LessonBlockSlides | null>());
  const key = lesson ? `${lesson.lesson_id}:${lesson.version_id}` : '';
  const lessonId = lesson?.lesson_id ?? '';

  useEffect(() => {
    let current = true;
    if (!key) { setSlides(null); setStatus('idle'); return () => { current = false; }; }
    if (cache.current.has(key)) {
      const cached = cache.current.get(key) ?? null;
      setSlides(cached); setStatus(cached ? 'ready' : 'missing');
      return () => { current = false; };
    }
    setSlides(null); setStatus('loading');
    application.lessons.slides(lessonId)
      .then((raw) => {
        if (!current) return;
        const read = readLessonBlockSlides(raw);
        cache.current.set(key, read);
        setSlides(read); setStatus(read ? 'ready' : 'missing');
      })
      .catch(() => { if (current) { setSlides(null); setStatus('missing'); } });
    return () => { current = false; };
  }, [application, key, lessonId, attempt]);

  const retry = useCallback(() => { cache.current.delete(key); setAttempt((value) => value + 1); }, [key]);
  return { status, slides, retry };
}
