import { useCallback, useEffect, useRef, useState } from 'react';
import { ParentApplicationError } from '../../application/ParentApplicationError';
import type { ParentApplicationModule } from '../../application/ports/ParentApplicationModule';
import { SHARE_FIELDS, type ShareDelivery, type ShareField, type ShareGrant } from '../../application/parentShares';
import { safeParentFlowErrorMessage } from './parentFlowV1';

export type ProfileSharesState = {
  grants: ShareGrant[];
  loading: boolean;
  loaded: boolean;
  error: string;
  busy: boolean;
  fields: ShareField[];
  toggleField: (field: ShareField) => void;
  /** The code of the grant just made. It is shown once and kept only until the parent closes it. */
  code: { grantId: string; value: string } | null;
  dismissCode: () => void;
  create: () => void;
  revoke: (grantId: string) => void;
  reload: () => void;
};

function failureText(cause: unknown): string {
  if (cause instanceof ParentApplicationError && (cause.status === 409 || cause.status === 412)) {
    return 'Trạng thái chia sẻ vừa thay đổi. Danh sách đã được tải lại, hãy kiểm tra rồi thử lại.';
  }
  if (cause instanceof ParentApplicationError && cause.status === 422) {
    return 'Hãy chọn ít nhất một thông tin để chia sẻ.';
  }
  return safeParentFlowErrorMessage(cause);
}

/** The shares a parent made for one child: list, make a new one (with its invitation code), and take one back. */
export function useProfileShares(application: ParentApplicationModule, profileId: string | null, active: boolean): ProfileSharesState {
  const [grants, setGrants] = useState<ShareGrant[]>([]);
  const [loading, setLoading] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [fields, setFields] = useState<ShareField[]>(['DISPLAY_NAME']);
  const [code, setCode] = useState<{ grantId: string; value: string } | null>(null);
  const request = useRef(0);
  const inFlight = useRef(false);

  const read = useCallback(async (): Promise<boolean> => {
    if (!profileId) return false;
    const number = ++request.current;
    setLoading(true);
    try {
      const page = await application.family.listShareGrants(profileId);
      if (number !== request.current) return false;
      setGrants(page.items);
      setLoaded(true);
      return true;
    } catch (cause) {
      if (number === request.current) setError(failureText(cause));
      return false;
    } finally {
      if (number === request.current) setLoading(false);
    }
  }, [application, profileId]);

  useEffect(() => {
    request.current += 1;
    setGrants([]);
    setLoaded(false);
    setError('');
    setCode(null);
    setFields(['DISPLAY_NAME']);
    if (active && profileId) void read();
  }, [active, profileId, read]);

  const run = (action: () => Promise<void>): void => {
    if (inFlight.current) return;
    inFlight.current = true;
    setBusy(true);
    setError('');
    void (async () => {
      let failure = '';
      try { await action(); } catch (cause) { failure = failureText(cause); }
      await read();
      if (failure) setError(failure);
      inFlight.current = false;
      setBusy(false);
    })();
  };

  return {
    grants,
    loading,
    loaded,
    error,
    busy,
    fields,
    toggleField: (field) => setFields((current) => (
      current.includes(field) ? current.filter((item) => item !== field) : SHARE_FIELDS.filter((item) => item === field || current.includes(item))
    )),
    code,
    dismissCode: () => setCode(null),
    create: () => {
      if (!profileId || fields.length === 0) return;
      run(async () => {
        const created = await application.family.createShareGrant(profileId, fields);
        if (created.invitation_code) setCode({ grantId: created.share_grant_id, value: created.invitation_code });
      });
    },
    revoke: (grantId) => {
      const grant = grants.find((item) => item.share_grant_id === grantId);
      if (!grant) return;
      run(async () => {
        await application.family.revokeShareGrant(grantId, grant.revision);
        setCode((current) => (current?.grantId === grantId ? null : current));
      });
    },
    reload: () => { setError(''); void read(); },
  };
}

export type SharedLesson = ShareDelivery & { key: string; ended: boolean };

export type ShareDeliveriesState = {
  lessons: SharedLesson[];
  loading: boolean;
  loaded: boolean;
  error: string;
  /** True when at least one share is still open, so new lessons can still arrive. */
  hasOpenShare: boolean;
  reload: () => void;
};

/** What the teacher has taught this child, gathered from every share the parent made for the child. */
export function useShareDeliveries(application: ParentApplicationModule, profileId: string | null, active: boolean): ShareDeliveriesState {
  const [lessons, setLessons] = useState<SharedLesson[]>([]);
  const [loading, setLoading] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState('');
  const [hasOpenShare, setHasOpenShare] = useState(false);
  const request = useRef(0);

  const read = useCallback(async (): Promise<void> => {
    if (!profileId) return;
    const number = ++request.current;
    setLoading(true);
    setError('');
    try {
      const page = await application.family.listShareGrants(profileId);
      const readable = page.items.filter((grant) => grant.state !== 'INVITED');
      const answers = await Promise.all(readable.map((grant) => application.family.listShareDeliveries(grant.share_grant_id)));
      if (number !== request.current) return;
      const merged = answers.flatMap((answer) => answer.items.map((item, index): SharedLesson => ({
        ...item,
        key: `${answer.share_grant_id}:${item.delivered_at}:${index}`,
        ended: answer.content_access === 'ENDED',
      })));
      merged.sort((a, b) => b.delivered_at.localeCompare(a.delivered_at));
      setLessons(merged);
      setHasOpenShare(page.items.some((grant) => grant.state === 'ACTIVE' || grant.state === 'INVITED'));
      setLoaded(true);
    } catch (cause) {
      if (number === request.current) setError(safeParentFlowErrorMessage(cause));
    } finally {
      if (number === request.current) setLoading(false);
    }
  }, [application, profileId]);

  useEffect(() => {
    request.current += 1;
    setLessons([]);
    setLoaded(false);
    setError('');
    setHasOpenShare(false);
    if (active && profileId) void read();
  }, [active, profileId, read]);

  return { lessons, loading, loaded, error, hasOpenShare, reload: () => void read() };
}
