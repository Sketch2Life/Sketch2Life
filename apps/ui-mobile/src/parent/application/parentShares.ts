/**
 * Sharing a child's profile with a teacher (FEAT-110). A share has no teacher name: the parent makes a grant,
 * gets a one-time invitation code, and gives it to the teacher, who accepts it on their side.
 * Each reader returns null for an answer that does not match the contract, so a screen never shows half a record.
 */

/** AGE_MONTHS (FEAT-116) is the exact age: opt-in, never preselected; the class age then follows the Parent's. */
export type ShareField = 'DISPLAY_NAME' | 'AGE_BAND' | 'AGE_MONTHS' | 'INTERESTS_SUMMARY';
export type ShareState = 'INVITED' | 'ACTIVE' | 'REVOKED' | 'EXPIRED';

export const SHARE_FIELDS: readonly ShareField[] = ['DISPLAY_NAME', 'AGE_BAND', 'AGE_MONTHS', 'INTERESTS_SUMMARY'];

export type ShareGrant = {
  share_grant_id: string;
  profile_id: string;
  state: ShareState;
  granted_fields: ShareField[];
  created_at: string;
  invitation_expires_at: string;
  accepted_at: string | null;
  expires_at: string | null;
  revoked_at: string | null;
  revision: number;
  /** Only the answer to the create call carries it, and only once. */
  invitation_code: string | null;
};

export type ShareGrantPage = { items: ShareGrant[]; next_cursor: string | null };

export type ShareDelivery = { delivered_at: string; title: string | null };
export type ShareDeliveryPage = {
  share_grant_id: string;
  content_access: 'AVAILABLE' | 'ENDED';
  items: ShareDelivery[];
  next_cursor: string | null;
};

const STATES: readonly string[] = ['INVITED', 'ACTIVE', 'REVOKED', 'EXPIRED'];

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}
const isText = (value: unknown): value is string => typeof value === 'string' && value.length > 0;
const isNullableText = (value: unknown): value is string | null | undefined =>
  value === null || value === undefined || typeof value === 'string';

export function readShareGrant(value: unknown): ShareGrant | null {
  if (!isRecord(value)
    || !isText(value.share_grant_id) || !isText(value.profile_id)
    || typeof value.state !== 'string' || !STATES.includes(value.state)
    || !Array.isArray(value.granted_fields)
    || !value.granted_fields.every((field) => typeof field === 'string' && (SHARE_FIELDS as readonly string[]).includes(field))
    || !isText(value.created_at) || !isText(value.invitation_expires_at)
    || !isNullableText(value.accepted_at) || !isNullableText(value.expires_at) || !isNullableText(value.revoked_at)
    || typeof value.revision !== 'number' || !Number.isInteger(value.revision) || value.revision < 0
    || !isNullableText(value.invitation_code)) return null;
  return {
    share_grant_id: value.share_grant_id,
    profile_id: value.profile_id,
    state: value.state as ShareState,
    granted_fields: value.granted_fields as ShareField[],
    created_at: value.created_at,
    invitation_expires_at: value.invitation_expires_at,
    accepted_at: value.accepted_at ?? null,
    expires_at: value.expires_at ?? null,
    revoked_at: value.revoked_at ?? null,
    revision: value.revision,
    invitation_code: value.invitation_code ?? null,
  };
}

export function readShareGrantPage(value: unknown): ShareGrantPage | null {
  if (!isRecord(value) || !Array.isArray(value.items) || !isNullableText(value.next_cursor)) return null;
  const items = value.items.map(readShareGrant);
  return items.some((item) => item === null) ? null : { items: items as ShareGrant[], next_cursor: value.next_cursor ?? null };
}

export function readShareDeliveryPage(value: unknown): ShareDeliveryPage | null {
  if (!isRecord(value) || !isText(value.share_grant_id) || !Array.isArray(value.items)
    || (value.content_access !== 'AVAILABLE' && value.content_access !== 'ENDED')
    || !isNullableText(value.next_cursor)) return null;
  const items: ShareDelivery[] = [];
  for (const item of value.items) {
    if (!isRecord(item) || !isText(item.delivered_at) || !isNullableText(item.title)) return null;
    items.push({ delivered_at: item.delivered_at, title: item.title ?? null });
  }
  return { share_grant_id: value.share_grant_id, content_access: value.content_access, items, next_cursor: value.next_cursor ?? null };
}

export const shareFieldLabel: Record<ShareField, string> = {
  DISPLAY_NAME: 'Tên của bé',
  AGE_BAND: 'Độ tuổi',
  AGE_MONTHS: 'Tuổi chính xác (tháng)',
  INTERESTS_SUMMARY: 'Sở thích của bé',
};

export function shareStateLabel(state: ShareState): string {
  switch (state) {
    case 'INVITED': return 'Chờ giáo viên nhận mã';
    case 'ACTIVE': return 'Đang chia sẻ';
    case 'REVOKED': return 'Đã thu hồi';
    case 'EXPIRED': return 'Đã hết hạn';
  }
}

export function formatShareDate(value: string | null | undefined): string {
  if (!value) return '';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? '' : date.toLocaleDateString('vi-VN', { day: 'numeric', month: 'numeric', year: 'numeric' });
}
