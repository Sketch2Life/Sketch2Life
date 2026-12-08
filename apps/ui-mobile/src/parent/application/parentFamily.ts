/**
 * Parent family extras (FEAT-109): joined parent groups, feedback on a lesson, and the notes a parent keeps about a child.
 * Each reader checks the shape of an answer and returns null when it is not what the contract promises, so a screen never
 * renders half a record.
 */

export type ParentGroupMembershipState = 'INVITED' | 'ACTIVE' | 'REVOKED' | 'EXPIRED' | 'DECLINED';

export type ParentGroupMembership = {
  membership_id: string;
  parent_group_id: string;
  organization_id: string;
  state: ParentGroupMembershipState;
  invited_at: string;
  expires_at: string | null;
  accepted_at: string | null;
  revision: number;
  /** FEAT-115: names and counts the server adds; absent from older answers. No other parent is named. */
  group_display_name?: string | null;
  organization_display_name?: string | null;
  member_count?: number | null;
  shared_lesson_count?: number | null;
  /** FEAT-117: the parent's own children this group is for; absent from older answers, [] when not set yet. */
  child_profile_ids?: string[] | null;
};

export type ParentGroupMembershipPage = { items: ParentGroupMembership[]; next_cursor: string | null };

export type LessonFeedback = {
  feedback_id: string;
  lesson_id: string;
  version_id: string;
  revision: number;
  feedback_text: string;
  created_at: string;
  updated_at: string;
  reply_count: number;
};

export type LessonFeedbackReply = { reply_id: string; reply_text: string; created_at: string };

export type LessonFeedbackReplyPage = { feedback_id: string | null; items: LessonFeedbackReply[]; next_cursor: string | null };

export type SupportNeeds = { profile_id: string; revision: number; category: string | null; note: string | null };

export type ContextEntryKind = 'OBSERVATION' | 'ACHIEVEMENT' | 'OUTSIDE_EXPERIENCE';

export type ContextEntry = {
  context_entry_id: string;
  entry_kind: ContextEntryKind;
  short_text: string;
  source_kind: string;
  approximate_date: string | null;
  created_at: string;
};

export type ContextEntryPage = { context_entries: ContextEntry[]; next_cursor: string | null };

export const FEEDBACK_MAX_CHARS = 1200;
export const SUPPORT_CATEGORY_MAX_CHARS = 80;
export const SUPPORT_NOTE_MAX_CHARS = 2000;
export const CONTEXT_TEXT_MAX_CHARS = 500;

/** Entries a parent writes by hand; the contract asks for a code, not free text. */
export const CONTEXT_SOURCE_KIND = 'PARENT_ENTERED';

const MEMBERSHIP_STATES: readonly string[] = ['INVITED', 'ACTIVE', 'REVOKED', 'EXPIRED', 'DECLINED'];
const ENTRY_KINDS: readonly string[] = ['OBSERVATION', 'ACHIEVEMENT', 'OUTSIDE_EXPERIENCE'];

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}
const isText = (value: unknown): value is string => typeof value === 'string' && value.length > 0;
const isNullableText = (value: unknown): value is string | null => value === null || typeof value === 'string';
const isCount = (value: unknown): value is number => typeof value === 'number' && Number.isInteger(value) && value >= 0;

function readList<T>(value: unknown, read: (item: unknown) => T | null): T[] | null {
  if (!Array.isArray(value)) return null;
  const items = value.map(read);
  return items.some((item) => item === null) ? null : (items as T[]);
}

export function readParentGroupMembership(value: unknown): ParentGroupMembership | null {
  if (!isRecord(value)
    || !isText(value.membership_id) || !isText(value.parent_group_id) || !isText(value.organization_id)
    || typeof value.state !== 'string' || !MEMBERSHIP_STATES.includes(value.state)
    || !isText(value.invited_at) || !isCount(value.revision)) return null;
  return {
    membership_id: value.membership_id,
    parent_group_id: value.parent_group_id,
    organization_id: value.organization_id,
    state: value.state as ParentGroupMembershipState,
    invited_at: value.invited_at,
    expires_at: isNullableText(value.expires_at) ? (value.expires_at ?? null) : null,
    accepted_at: isNullableText(value.accepted_at) ? (value.accepted_at ?? null) : null,
    revision: value.revision,
    group_display_name: isText(value.group_display_name) ? value.group_display_name : null,
    organization_display_name: isText(value.organization_display_name) ? value.organization_display_name : null,
    member_count: isCount(value.member_count) ? value.member_count : null,
    shared_lesson_count: isCount(value.shared_lesson_count) ? value.shared_lesson_count : null,
    child_profile_ids: Array.isArray(value.child_profile_ids) && value.child_profile_ids.every(isText)
      ? [...value.child_profile_ids as string[]]
      : null,
  };
}

/**
 * FEAT-117: does this group belong under this child? A group the parent has not linked to any child (or an answer
 * from an older server) shows under every child, so nothing is hidden by mistake.
 */
export function groupIsForChild(item: ParentGroupMembership, profileId: string | null): boolean {
  const children = item.child_profile_ids ?? [];
  if (!profileId || children.length === 0) return true;
  return children.some((id) => id.toLowerCase() === profileId.toLowerCase());
}

export function groupHasNoChild(item: ParentGroupMembership): boolean {
  return (item.child_profile_ids ?? []).length === 0;
}

export function readParentGroupMembershipPage(value: unknown): ParentGroupMembershipPage | null {
  if (!isRecord(value) || !isNullableText(value.next_cursor)) return null;
  const items = readList(value.items, readParentGroupMembership);
  return items ? { items, next_cursor: value.next_cursor } : null;
}

export function readLessonFeedback(value: unknown): LessonFeedback | null {
  if (!isRecord(value)
    || !isText(value.feedback_id) || !isText(value.lesson_id) || !isText(value.version_id)
    || !isCount(value.revision) || typeof value.feedback_text !== 'string'
    || !isText(value.created_at) || !isText(value.updated_at) || !isCount(value.reply_count)) return null;
  return {
    feedback_id: value.feedback_id,
    lesson_id: value.lesson_id,
    version_id: value.version_id,
    revision: value.revision,
    feedback_text: value.feedback_text,
    created_at: value.created_at,
    updated_at: value.updated_at,
    reply_count: value.reply_count,
  };
}

/** The answer to "what did I send for this lesson": a state with no feedback is a valid, empty answer. */
export function readLessonFeedbackState(value: unknown): { feedback: LessonFeedback | null } | null {
  if (!isRecord(value)) return null;
  if (value.feedback === null || value.feedback === undefined) return { feedback: null };
  const feedback = readLessonFeedback(value.feedback);
  return feedback ? { feedback } : null;
}

export function readLessonFeedbackReplyPage(value: unknown): LessonFeedbackReplyPage | null {
  if (!isRecord(value) || !isNullableText(value.feedback_id) || !isNullableText(value.next_cursor)) return null;
  const items = readList(value.items, (item) => (
    isRecord(item) && isText(item.reply_id) && typeof item.reply_text === 'string' && isText(item.created_at)
      ? { reply_id: item.reply_id, reply_text: item.reply_text, created_at: item.created_at }
      : null
  ));
  return items ? { feedback_id: value.feedback_id ?? null, items, next_cursor: value.next_cursor ?? null } : null;
}

export function readSupportNeeds(value: unknown): SupportNeeds | null {
  if (!isRecord(value) || !isText(value.profile_id) || !isCount(value.revision)
    || !isNullableText(value.category) || !isNullableText(value.note)) return null;
  return { profile_id: value.profile_id, revision: value.revision, category: value.category ?? null, note: value.note ?? null };
}

export function readContextEntry(value: unknown): ContextEntry | null {
  if (!isRecord(value) || !isText(value.context_entry_id)
    || typeof value.entry_kind !== 'string' || !ENTRY_KINDS.includes(value.entry_kind)
    || typeof value.short_text !== 'string' || !isText(value.source_kind)
    || !isNullableText(value.approximate_date) || !isText(value.created_at)) return null;
  return {
    context_entry_id: value.context_entry_id,
    entry_kind: value.entry_kind as ContextEntryKind,
    short_text: value.short_text,
    source_kind: value.source_kind,
    approximate_date: value.approximate_date ?? null,
    created_at: value.created_at,
  };
}

export function readContextEntryPage(value: unknown): ContextEntryPage | null {
  if (!isRecord(value) || !isNullableText(value.next_cursor)) return null;
  const entries = readList(value.context_entries, readContextEntry);
  return entries ? { context_entries: entries, next_cursor: value.next_cursor ?? null } : null;
}

export function readContextEntryEnvelope(value: unknown): ContextEntry | null {
  return isRecord(value) ? readContextEntry(value.context_entry) : null;
}

/** Same words the server uses for a group's state, in the voice of the app. */
export function groupMembershipLabel(state: ParentGroupMembershipState): string {
  switch (state) {
    case 'INVITED': return 'Đang chờ bạn trả lời';
    case 'ACTIVE': return 'Đã tham gia';
    case 'DECLINED': return 'Đã từ chối';
    case 'REVOKED': return 'Nhà trường đã rút lời mời';
    case 'EXPIRED': return 'Hết hạn';
  }
}

export const contextKindLabel: Record<ContextEntryKind, string> = {
  OBSERVATION: 'Điều bố mẹ thấy',
  ACHIEVEMENT: 'Điều bé làm được',
  OUTSIDE_EXPERIENCE: 'Trải nghiệm ngoài lớp',
};

/** A short, kind-neutral way to say when something was sent or written. */
export function formatFamilyDate(value: string | null | undefined): string {
  if (!value) return '';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? '' : date.toLocaleDateString('vi-VN', { day: 'numeric', month: 'numeric', year: 'numeric' });
}
