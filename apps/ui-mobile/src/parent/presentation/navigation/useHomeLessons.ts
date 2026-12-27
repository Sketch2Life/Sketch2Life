import { useEffect, useState } from 'react';
import type { ParentApplicationModule } from '../../application/ports/ParentApplicationModule';
import type { LessonSummary } from '../../domain/types';

const HOME_LESSON_LIMIT = 6;

type LessonState = {
  owner: string | null;
  items: LessonSummary[];
  status: 'loading' | 'ready' | 'error';
};

export function useHomeLessons(application: ParentApplicationModule, visible: boolean, owner: string | null) {
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<LessonState>({ owner, items: [], status: 'loading' });

  useEffect(() => {
    if (!visible || !owner) return undefined;
    let current = true;
    setState({ owner, items: [], status: 'loading' });
    application.lessons.list().then((page) => {
      if (!current) return;
      const items = page.items
        .filter((item) => item.access_source === 'PUBLIC' || item.access_source === 'SHARED')
        .slice(0, HOME_LESSON_LIMIT);
      setState({ owner, items, status: 'ready' });
    }, () => {
      if (current) setState({ owner, items: [], status: 'error' });
    });
    return () => { current = false; };
  }, [application, visible, owner, attempt]);

  const active = visible && owner && state.owner === owner;
  return {
    items: active ? state.items : [],
    status: active ? state.status : 'idle' as const,
    retry: () => setAttempt((value) => value + 1),
  };
}
