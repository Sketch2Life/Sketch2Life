import { useEffect, useState } from 'react';
import type { ParentApplicationModule } from '../../application/ports/ParentApplicationModule';

export type PendingInvitations = { lessons: number; groups: number };

const none: PendingInvitations = { lessons: 0, groups: 0 };

/**
 * FEAT-115 rev 4: how many invitations wait for an answer, for the red dots on the tab bar. Read again on each
 * screen change; a failed read draws no dot, and the invitation screen itself reports the error.
 */
export function usePendingInvitations(
  application: ParentApplicationModule,
  owner: string | null,
  refreshKey: string,
): PendingInvitations {
  const [state, setState] = useState<{ owner: string | null; counts: PendingInvitations }>({ owner, counts: none });

  useEffect(() => {
    if (!owner) return undefined;
    let current = true;
    void Promise.allSettled([application.lessons.listInvitations(), application.lessons.listGroupInvitations()])
      .then(([lessons, groups]) => {
        if (!current) return;
        setState({
          owner,
          counts: {
            lessons: lessons.status === 'fulfilled'
              ? lessons.value.items.filter((item) => ['PENDING', 'INVITED'].includes(item.state.toUpperCase())).length
              : 0,
            groups: groups.status === 'fulfilled' ? groups.value.items.filter((item) => item.state === 'INVITED').length : 0,
          },
        });
      });
    return () => { current = false; };
  }, [owner, refreshKey]);

  return state.owner === owner ? state.counts : none;
}
