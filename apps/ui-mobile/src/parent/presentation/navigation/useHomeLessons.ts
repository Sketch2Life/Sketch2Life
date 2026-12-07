import { useEffect, useState } from 'react';
import type { ParentApplicationModule } from '../../application/ports/ParentApplicationModule';
import type { LessonSummary } from '../../domain/types';

const HOME_LESSON_LIMIT = 6;

/**
 * FEAT-115: a few lessons for the home screen, read on each arrival. A failed read leaves the row out; the library
 * tab still reports the error.
 */
export function useHomeLessons(application: ParentApplicationModule, visible: boolean, owner: string | null): LessonSummary[] {
  const [state, setState] = useState<{ owner: string | null; items: LessonSummary[] }>({ owner, items: [] });

  useEffect(() => {
    if (!visible || !owner) return undefined;
    let current = true;
    application.lessons.list().then((page) => {
      if (!current) return;
      const items = page.items
        .filter((item) => item.access_source === 'PUBLIC' || item.access_source === 'SHARED')
        .slice(0, HOME_LESSON_LIMIT);
      setState({ owner, items });
    }, () => undefined);
    return () => { current = false; };
  }, [visible, owner]);

  return state.owner === owner ? state.items : [];
}
