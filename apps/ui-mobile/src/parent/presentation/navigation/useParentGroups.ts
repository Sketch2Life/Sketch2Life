import { useCallback, useEffect, useRef, useState } from 'react';
import type { ParentApplicationModule } from '../../application/ports/ParentApplicationModule';
import type { ParentGroupMembership } from '../../application/parentFamily';
import { safeParentFlowErrorMessage } from './parentFlowV1';

export type ParentGroupsState = {
  items: ParentGroupMembership[];
  loading: boolean;
  /** True once an answer has been read, so an empty list is shown only when the server said it is empty. */
  loaded: boolean;
  error: string;
  busyId: string;
  reload: () => void;
  accept: (membershipId: string) => void;
  decline: (membershipId: string) => void;
  /** FEAT-115: the parent leaves a group they joined. */
  leave: (membership: ParentGroupMembership) => void;
  /** FEAT-117: join and say which children the group is for, in one step for the parent. */
  acceptFor: (membershipId: string, profileIds: string[]) => void;
  /** FEAT-117: change which children a group is for. */
  setChildren: (membershipId: string, profileIds: string[]) => void;
};

/** The groups a parent was invited to or joined. Reads on arrival and again after every answer the parent gives. */
export function useParentGroups(application: ParentApplicationModule, active: boolean, accountSubject: string | null): ParentGroupsState {
  const [items, setItems] = useState<ParentGroupMembership[]>([]);
  const [loading, setLoading] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState('');
  const [busyId, setBusyId] = useState('');
  const request = useRef(0);
  const inFlight = useRef(false);

  const read = useCallback(async (): Promise<boolean> => {
    const number = ++request.current;
    setLoading(true);
    try {
      const page = await application.family.listGroups();
      if (number !== request.current) return false;
      setItems(page.items);
      setLoaded(true);
      return true;
    } catch (cause) {
      if (number === request.current) setError(safeParentFlowErrorMessage(cause));
      return false;
    } finally {
      if (number === request.current) setLoading(false);
    }
  }, [application]);

  useEffect(() => {
    request.current += 1;
    setItems([]);
    setLoaded(false);
    setError('');
    if (!active) return;
    void read();
  }, [active, accountSubject, read]);

  const answer = (membershipId: string, action: () => Promise<unknown>): void => {
    if (inFlight.current) return;
    inFlight.current = true;
    setBusyId(membershipId);
    setError('');
    void (async () => {
      let failure = '';
      try { await action(); } catch (cause) { failure = safeParentFlowErrorMessage(cause); }
      // The list is the truth: read it again whether or not the answer came back.
      const refreshed = await read();
      if (failure) setError(failure);
      else if (!refreshed) setError('Chưa tải lại được danh sách nhóm. Hãy kiểm tra lại trước khi thử tiếp.');
      inFlight.current = false;
      setBusyId('');
    })();
  };

  return {
    items,
    loading,
    loaded,
    error,
    busyId,
    reload: () => { setError(''); void read(); },
    accept: (id) => answer(id, () => application.family.acceptGroupInvitation(id)),
    acceptFor: (id, profileIds) => answer(id, async () => {
      // Joining comes first, so a server without the children route still lets the parent join.
      await application.family.acceptGroupInvitation(id);
      if (!profileIds.length) return;
      try {
        await application.family.setGroupChildren(id, profileIds);
      } catch {
        throw { code: 'PARENT_GROUP_CHILDREN_NOT_SAVED' };
      }
    }),
    setChildren: (id, profileIds) => answer(id, () => application.family.setGroupChildren(id, profileIds)),
    decline: (id) => answer(id, () => application.family.declineGroupInvitation(id)),
    leave: (membership) => answer(membership.membership_id, () => application.family.leaveGroup(membership)),
  };
}
