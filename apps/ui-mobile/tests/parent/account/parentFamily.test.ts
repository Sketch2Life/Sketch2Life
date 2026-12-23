import { describe, expect, it, vi } from 'vitest';
import { ParentApi } from '../../../src/parent/infrastructure/http/ParentApi';
import {
  readContextEntryPage,
  readLessonFeedbackReplyPage,
  readLessonFeedbackState,
  readParentGroupMembershipPage,
} from '../../../src/parent/application/parentFamily';

vi.mock('../../../src/parent/infrastructure/config', () => ({
  parentConfig: { firebaseApiKey: 'synthetic-firebase-key', apiBaseUrl: 'https://api.synthetic.test' },
}));

const membership = {
  contract: 'ParentGroupMembershipV1', membership_id: 'm-1', parent_group_id: 'g-1', organization_id: 'org-1',
  state: 'ACTIVE', invited_at: '2026-12-01T08:00:00Z', expires_at: null, accepted_at: '2026-12-02T08:00:00Z', revision: 2,
};
const feedback = {
  feedback_id: 'f-1', lesson_id: 'l-1', version_id: 'v-1', revision: 1, feedback_text: 'Bé rất thích',
  created_at: '2026-12-03T08:00:00Z', updated_at: '2026-12-03T08:00:00Z', reply_count: 1,
};

function apiWith(responses: unknown[]) {
  const requests: { url: string; init?: RequestInit }[] = [];
  const fetcher = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    requests.push({ url: String(input), init });
    return new Response(JSON.stringify(responses.shift()), { status: 200 });
  }) as unknown as typeof fetch;
  return { api: new ParentApi({ getIdToken: async () => 'token' }, fetcher, 'https://api.synthetic.test'), requests };
}

describe('parent family readers', () => {
  it('reads a page of memberships and refuses a malformed one', () => {
    expect(readParentGroupMembershipPage({ items: [membership], next_cursor: null })?.items[0].state).toBe('ACTIVE');
    expect(readParentGroupMembershipPage({ items: [{ ...membership, state: 'WHATEVER' }], next_cursor: null })).toBeNull();
    expect(readParentGroupMembershipPage({ items: 'x', next_cursor: null })).toBeNull();
  });

  it('reads the group names and counts when present and tolerates older answers without them', () => {
    const named = readParentGroupMembershipPage({ items: [{ ...membership, group_display_name: 'Lớp Chồi 1', organization_display_name: 'Trường Hoa Sen', member_count: 22, shared_lesson_count: 7 }], next_cursor: null });
    expect(named?.items[0]).toMatchObject({ group_display_name: 'Lớp Chồi 1', organization_display_name: 'Trường Hoa Sen', member_count: 22, shared_lesson_count: 7 });
    const older = readParentGroupMembershipPage({ items: [membership], next_cursor: null });
    expect(older?.items[0]).toMatchObject({ group_display_name: null, member_count: null });
    const odd = readParentGroupMembershipPage({ items: [{ ...membership, member_count: -1, shared_lesson_count: 'many' }], next_cursor: null });
    expect(odd?.items[0]).toMatchObject({ member_count: null, shared_lesson_count: null });
  });

  it('treats a state with no feedback as an empty answer, not an error', () => {
    expect(readLessonFeedbackState({ lesson_id: 'l-1', feedback: null })).toEqual({ feedback: null });
    expect(readLessonFeedbackState({ lesson_id: 'l-1', feedback })?.feedback?.reply_count).toBe(1);
    expect(readLessonFeedbackState({ lesson_id: 'l-1', feedback: { feedback_id: 'f-1' } })).toBeNull();
  });

  it('reads replies and context entries', () => {
    expect(readLessonFeedbackReplyPage({ feedback_id: 'f-1', items: [{ reply_id: 'r-1', reply_text: 'Cảm ơn bạn', created_at: '2026-12-04T08:00:00Z' }], next_cursor: null })?.items).toHaveLength(1);
    const entry = { context_entry_id: 'c-1', entry_kind: 'ACHIEVEMENT', short_text: 'Tự vẽ mèo', source_kind: 'PARENT_ENTERED', approximate_date: null, created_at: '2026-12-05T08:00:00Z' };
    expect(readContextEntryPage({ context_entries: [entry], next_cursor: null, limit: 50 })?.context_entries).toHaveLength(1);
    expect(readContextEntryPage({ context_entries: [{ ...entry, entry_kind: 'DIAGNOSIS' }], next_cursor: null })).toBeNull();
  });
});

describe('parent family requests', () => {
  it.each(['acceptLessonInvitation', 'declineLessonInvitation', 'acceptParentGroupInvitation', 'declineParentGroupInvitation'] as const)(
    'retains %s keys through timeout and temporary failures until success or refusal', async (method) => {
      const keys: string[] = [];
      const statuses = [408, 503, 429, 200, 403, 200];
      const api = new ParentApi({ getIdToken: async () => 'token' }, async (_, init) => {
        keys.push(new Headers(init?.headers).get('Idempotency-Key')!);
        const status = statuses.shift()!;
        if (status === 408) throw new DOMException('timeout', 'AbortError');
        return new Response(JSON.stringify(status === 200 ? membership : { code: 'REFUSED' }), { status });
      }, 'https://api.synthetic.test');
      for (const status of [408, 503, 429]) await expect(api[method]('id')).rejects.toMatchObject({ status });
      await api[method]('id');
      await expect(api[method]('id')).rejects.toMatchObject({ status: 403 });
      await api[method]('id');
      expect(new Set(keys.slice(0, 4)).size).toBe(1);
      expect(new Set(keys).size).toBe(3);
    },
  );

  it('separates pending invitation keys by decision, invitation and resource', async () => {
    const keys: string[] = [];
    const api = new ParentApi({ getIdToken: async () => 'token' }, async (_, init) => {
      keys.push(new Headers(init?.headers).get('Idempotency-Key')!);
      throw new TypeError('offline');
    }, 'https://api.synthetic.test');
    await Promise.allSettled([api.acceptLessonInvitation('a'), api.declineLessonInvitation('a'),
      api.acceptLessonInvitation('b'), api.acceptParentGroupInvitation('a')]);
    expect(new Set(keys).size).toBe(4);
    await expect(api.acceptLessonInvitation('a')).rejects.toMatchObject({ code: 'NETWORK_ERROR' });
    expect(keys[4]).toBe(keys[0]);
  });

  it('sends the idempotency key and the contract body on each write', async () => {
    const { api, requests } = apiWith([
      membership, feedback,
      { context_entry: { context_entry_id: 'c-1', entry_kind: 'OBSERVATION', short_text: 'Thích màu xanh', source_kind: 'PARENT_ENTERED', approximate_date: null, created_at: '2026-12-05T08:00:00Z' } },
    ]);
    await api.declineParentGroupInvitation('m/1');
    await api.sendLessonFeedback('l-1', 'Bé rất thích');
    await api.createContextEntry('p-1', { kind: 'OBSERVATION', text: 'Thích màu xanh' });

    expect(requests.map((request) => `${request.init?.method} ${new URL(request.url).pathname}`)).toEqual([
      'POST /api/lesson-library/v1/me/parent-group-invitations/m%2F1/decline',
      'POST /api/lesson-library/v1/me/lessons/l-1/feedback',
      'POST /v1/parent/profiles/p-1/context-entries',
    ]);
    for (const request of requests) {
      expect((request.init?.headers as Record<string, string>)['Idempotency-Key']).toMatch(/^[\x21-\x7e]{1,128}$/);
    }
    expect(JSON.parse(String(requests[1].init?.body))).toEqual({ feedback_text: 'Bé rất thích' });
    expect(JSON.parse(String(requests[2].init?.body))).toEqual({ entry_kind: 'OBSERVATION', short_text: 'Thích màu xanh', source_kind: 'PARENT_ENTERED' });
  });

  it('leaves a group through the membership route with the revision it read', async () => {
    const { api, requests } = apiWith([{ ...membership, state: 'REVOKED', revision: 3 }]);
    const left = await api.leaveParentGroup({ ...membership, state: 'ACTIVE', expires_at: null, accepted_at: membership.accepted_at } as never);
    expect(left.state).toBe('REVOKED');
    expect(`${requests[0].init?.method} ${new URL(requests[0].url).pathname}`)
      .toBe('DELETE /api/lesson-library/v1/organizations/org-1/parent-groups/g-1/members/m-1');
    const headers = requests[0].init?.headers as Record<string, string>;
    expect(headers['If-Match']).toBe('"2"');
    expect(headers['Idempotency-Key']).toMatch(/^[!-~]{1,128}$/);
  });

  it('reads the lessons of one group', async () => {
    const { api, requests } = apiWith([{ contract: 'ParentLessonPageV1', items: [], next_cursor: null }]);
    await api.listParentGroupLessons('g/1');
    expect(new URL(requests[0].url).pathname).toBe('/api/lesson-library/v1/me/parent-groups/g%2F1/lessons');
  });

  it('leaves a group through the membership route with the revision it read', async () => {
    const { api, requests } = apiWith([{ ...membership, state: 'REVOKED', revision: 3 }]);
    const left = await api.leaveParentGroup({ ...membership, state: 'ACTIVE', expires_at: null, accepted_at: membership.accepted_at } as never);
    expect(left.state).toBe('REVOKED');
    expect(`${requests[0].init?.method} ${new URL(requests[0].url).pathname}`)
      .toBe('DELETE /api/lesson-library/v1/organizations/org-1/parent-groups/g-1/members/m-1');
    const headers = requests[0].init?.headers as Record<string, string>;
    expect(headers['If-Match']).toBe('"2"');
    expect(headers['Idempotency-Key']).toMatch(/^[!-~]{1,128}$/);
  });

  it('reads the lessons of one group', async () => {
    const { api, requests } = apiWith([{ contract: 'ParentLessonPageV1', items: [], next_cursor: null }]);
    await api.listParentGroupLessons('g/1');
    expect(new URL(requests[0].url).pathname).toBe('/api/lesson-library/v1/me/parent-groups/g%2F1/lessons');
  });

  it('rejects an answer that is not what the contract promises', async () => {
    const { api } = apiWith([{ items: [{ nonsense: true }], next_cursor: null }]);
    await expect(api.listParentGroupMemberships()).rejects.toMatchObject({ code: 'INVALID_API_RESPONSE' });
  });
});
