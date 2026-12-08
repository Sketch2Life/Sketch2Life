import React, { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Svg, { Circle, Path, Rect } from 'react-native-svg';
import type {
  Activity,
  LessonDetail,
  LessonInvitation,
  LessonSummary,
  ParentRunTranscriptV1,
  ParentDrawingCandidateV1,
  ParentGroupInvitation,
  ParentNotification,
  ParentQuotaInvoice,
  ParentQuotaPaymentSettings,
  ParentQuotaProduct,
  ParentVideoQuota,
  ParentProfileViewV1,
  ParentStoryRunSummary,
  ParentStoryRunV1,
  ParentActivitySuggestionSetV1,
  ParentTopicCardV1,
  ParentUser,
  StoryDraft,
} from '../domain/types';
import type { ParentCapabilityState } from '../application/ports/ParentCapabilityPorts';
import type { RunContent } from '../application/parentRunContent';
import { createUnavailableParentConsentState } from './navigation/workflowTypes';
import { Card, Notice, PrimaryButton, ScreenFrame, ScreenScrollView, SecondaryButton, palette } from './components/ui';
import { useAppBack } from './components/useHardwareBack';
import { AccountScreen } from './screens/AccountScreen';
import { ActivityScreen } from './screens/ActivityScreen';
import { AuthScreen } from './screens/AuthScreen';
import { ContextScreen } from './screens/ContextScreen';
import { DrawingGuideScreen } from './screens/DrawingGuideScreen';
import { ShareGrantsScreen } from './screens/ShareGrantsScreen';
import { ShareDeliveriesScreen } from './screens/ShareDeliveriesScreen';
import type { ProfileSharesState, ShareDeliveriesState } from './navigation/useProfileShares';
import { ChildNotesScreen } from './screens/ChildNotesScreen';
import { ParentGroupsScreen } from './screens/ParentGroupsScreen';
import type { ChildNotesState } from './navigation/useChildNotes';
import type { ParentGroupsState } from './navigation/useParentGroups';
import type { LessonFeedbackState } from './navigation/useLessonFeedback';
import { HandoffScreen } from './screens/HandoffScreen';
import { HomeScreen } from './screens/HomeScreen';
import { IdeaScreen } from './screens/IdeaScreen';
import { LessonGalleryScreen } from './screens/LessonGalleryScreen';
import { LessonHistoryScreen } from './screens/LessonHistoryScreen';
import { LessonPickerScreen } from './screens/LessonPickerScreen';
import { NotificationsScreen } from './screens/NotificationsScreen';
import { ProfileFormScreen } from './screens/ProfileFormScreen';
import { ProfileScreen } from './screens/ProfileScreen';
import { ProfileSharingScreen } from './screens/ProfileSharingScreen';
import { ParentBottomBar } from './screens/ParentBottomBar';
import { QuotaScreen } from './screens/QuotaScreen';
import { VideoScreen } from './screens/VideoScreen';
import type { VideoPanel } from '../application/parentPhaseB';
import { SettingsScreen } from './screens/SettingsScreen';
import { StoryHistoryScreen } from './screens/StoryHistoryScreen';
import { StoryScreen } from './screens/StoryScreen';
import { TopicScreen } from './screens/TopicScreen';
import { TranscriptReviewScreen } from './screens/TranscriptReviewScreen';
import { UnderstandingScreen } from './screens/UnderstandingScreen';
import {
  initialSubjectRoles,
  mainSubjectLabel,
  promoteToMain,
  setRoleLabel,
  toggleSecondaryUse,
} from '../domain/subjectRoles';

const previewTabs = [
  { id: 'auth', label: 'Đăng nhập' },
  { id: 'account', label: 'Tài khoản' },
  { id: 'settings', label: 'Trong buổi vẽ' },
  { id: 'home', label: 'Trang chủ' },
  { id: 'home-new', label: 'Trang chủ · buổi mới' },
  { id: 'profiles', label: 'Cài đặt' },
  { id: 'family-unselected', label: 'Cài đặt · chưa chọn' },
  { id: 'profile-create', label: 'Tạo hồ sơ' },
  { id: 'profile-edit', label: 'Sửa hồ sơ' },
  { id: 'sharing', label: 'Chia sẻ' },
  { id: 'gallery', label: 'Thư viện' },
  { id: 'gallery-feedback', label: 'Thư viện · góp ý' },
  { id: 'share-grants', label: 'Chia sẻ giáo viên' },
  { id: 'share-code', label: 'Chia sẻ · mã mời' },
  { id: 'share-lessons', label: 'Bài đã dạy' },
  { id: 'groups', label: 'Nhóm phụ huynh' },
  { id: 'groups-empty', label: 'Nhóm · trống' },
  { id: 'notes', label: 'Ghi chú về bé' },
  { id: 'picker', label: 'Chọn bài' },
  { id: 'topic', label: 'Chủ đề' },
  { id: 'idea', label: 'Ý tưởng buổi vẽ' },
  { id: 'guide', label: 'Gợi ý vẽ' },
  { id: 'capture', label: 'Chụp tranh' },
  { id: 'capture-denied', label: 'Chụp · từ chối quyền' },
  { id: 'capture-selected', label: 'Chụp · đã chọn ảnh' },
  { id: 'transcript', label: 'Bản ghi' },
  { id: 'understanding', label: 'Chủ thể' },
  { id: 'context-before', label: 'Ngữ cảnh trước' },
  { id: 'context-after', label: 'Ngữ cảnh sau' },
  { id: 'activity', label: 'Hoạt động' },
  { id: 'story', label: 'Kịch bản' },
  { id: 'handoff', label: 'Trạng thái' },
  { id: 'history', label: 'Lịch sử buổi' },
  { id: 'lesson-history', label: 'Bài đã học' },
  { id: 'history-data', label: 'Lịch sử · dữ liệu' },
  { id: 'quota', label: 'Lượt dùng' },
  { id: 'quota-data', label: 'Lượt dùng · dữ liệu' },
  { id: 'video-quota', label: 'Video · hết lượt' },
  { id: 'notifications', label: 'Thông báo · khóa' },
  { id: 'notifications-empty', label: 'Thông báo · trống' },
  { id: 'notifications-list', label: 'Thông báo · danh sách' },
  { id: 'bottom-bar', label: 'Thanh điều hướng' },
] as const;

type PreviewId = (typeof previewTabs)[number]['id'];

const noop = (): void => undefined;
const previewGroups: ParentGroupsState = {
  items: [
    { membership_id: 'm1', parent_group_id: 'g1', organization_id: 'o1', state: 'INVITED', invited_at: '2026-11-20T08:00:00Z', expires_at: '2026-12-20T08:00:00Z', accepted_at: null, revision: 1, group_display_name: 'Lớp Mầm 2', organization_display_name: 'Trường Mầm non Hoa Sen', member_count: 18, shared_lesson_count: 4 },
    { membership_id: 'm2', parent_group_id: 'g2', organization_id: 'o1', state: 'ACTIVE', invited_at: '2026-10-02T08:00:00Z', expires_at: null, accepted_at: '2026-10-03T08:00:00Z', revision: 2, group_display_name: 'Lớp Chồi 1', organization_display_name: 'Trường Mầm non Hoa Sen', member_count: 22, shared_lesson_count: 7 },
    { membership_id: 'm3', parent_group_id: 'g3', organization_id: 'o2', state: 'DECLINED', invited_at: '2026-09-01T08:00:00Z', expires_at: null, accepted_at: null, revision: 2 },
  ],
  loading: false, loaded: true, error: '', busyId: '', reload: noop, accept: noop, decline: noop, leave: noop, acceptFor: noop, setChildren: noop,
};
const previewChildren = [{ profile_id: 'p1', display_name: 'Mai' }, { profile_id: 'p2', display_name: 'Bin' }];
const previewNotes: ChildNotesState = {
  supportLoaded: true, entriesLoaded: true, supportError: '', entriesError: '',
  loading: false, loaded: true, error: '', category: 'Cần thêm thời gian', note: 'Bé vẽ chậm hơn khi có nhiều tiếng ồn; nhắc từng bước sẽ giúp bé.',
  setCategory: noop, setNote: noop, supportDirty: true, supportSaved: false, supportSaving: false, supportInvalid: false, saveSupport: noop,
  entries: [
    { context_entry_id: 'e1', entry_kind: 'ACHIEVEMENT', short_text: 'Tự vẽ được con mèo có đủ bốn chân.', source_kind: 'PARENT_ENTERED', approximate_date: null, created_at: '2026-11-28T08:00:00Z' },
    { context_entry_id: 'e2', entry_kind: 'OBSERVATION', short_text: 'Thích dùng màu xanh lá khi vẽ cây.', source_kind: 'PARENT_ENTERED', approximate_date: null, created_at: '2026-11-20T08:00:00Z' },
  ],
  entryKind: 'OBSERVATION', setEntryKind: noop, entryText: '', setEntryText: noop, entrySaving: false, entryInvalid: false, canAddEntry: false, addEntry: noop, reload: noop,
};
const previewFeedback: LessonFeedbackState = {
  feedback: { feedback_id: 'f1', lesson_id: 'l', version_id: 'v', revision: 1, feedback_text: 'Bé thích phần quan sát chiếc lá, nhưng bước tô màu hơi dài.', created_at: '2026-11-30T08:00:00Z', updated_at: '2026-11-30T08:00:00Z', reply_count: 1 },
  replies: [{ reply_id: 'r1', reply_text: 'Cảm ơn phụ huynh, cô sẽ chia nhỏ bước tô màu.', created_at: '2026-12-01T08:00:00Z' }],
  draft: '', loading: false, saving: false, error: '', sent: false, tooLong: false, canSend: false, setDraft: noop, send: noop, reload: noop,
};

const previewShares: ProfileSharesState = {
  grants: [
    { share_grant_id: 's1', profile_id: 'p', state: 'ACTIVE', granted_fields: ['DISPLAY_NAME', 'AGE_BAND'], created_at: '2026-11-01T08:00:00Z', invitation_expires_at: '2026-11-08T08:00:00Z', accepted_at: '2026-11-02T08:00:00Z', expires_at: '2027-02-01T08:00:00Z', revoked_at: null, revision: 2, invitation_code: null },
    { share_grant_id: 's2', profile_id: 'p', state: 'INVITED', granted_fields: ['INTERESTS_SUMMARY'], created_at: '2026-12-03T08:00:00Z', invitation_expires_at: '2026-12-10T08:00:00Z', accepted_at: null, expires_at: null, revoked_at: null, revision: 1, invitation_code: null },
    { share_grant_id: 's3', profile_id: 'p', state: 'REVOKED', granted_fields: ['DISPLAY_NAME'], created_at: '2026-09-01T08:00:00Z', invitation_expires_at: '2026-09-08T08:00:00Z', accepted_at: '2026-09-02T08:00:00Z', expires_at: null, revoked_at: '2026-10-01T08:00:00Z', revision: 3, invitation_code: null },
  ],
  loading: false, loaded: true, error: '', busy: false, fields: ['DISPLAY_NAME', 'AGE_BAND'], toggleField: noop,
  code: null, dismissCode: noop, create: noop, revoke: noop, reload: noop,
};
const previewShareLessons: ShareDeliveriesState = {
  lessons: [
    { key: 'a', delivered_at: '2026-12-02T08:00:00Z', title: 'Quan sát chiếc lá', ended: false },
    { key: 'b', delivered_at: '2026-11-18T08:00:00Z', title: 'Vẽ con mèo bằng hình tròn', ended: false },
    { key: 'c', delivered_at: '2026-09-20T08:00:00Z', title: null, ended: true },
  ],
  loading: false, loaded: true, error: '', hasOpenShare: true, reload: noop,
};

const previewActivity: Activity = {
  title: 'Mô phỏng · quan sát chiếc lá',
  objective: 'Mô phỏng · nhận biết hình dáng và màu sắc.',
  materials_text: 'Mô phỏng · giấy và bút màu.',
  preparation_text: 'Mô phỏng · chuẩn bị giấy trên bàn.',
  instructions_text: 'Mô phỏng · cùng bé quan sát chiếc lá.',
  observation_notes: 'Mô phỏng · để bé tự mô tả điều nhìn thấy.',
  safety_notes: 'Mô phỏng · người lớn ở cạnh bé.',
  activity_kind: 'indoor',
};

const previewActivityList: ParentActivitySuggestionSetV1 = {
  contract: 'ParentActivitySuggestionSetV1',
  request_id: 'preview-only',
  story_run_id: '00000000-0000-4000-8000-000000000001',
  suggestion_set_id: '00000000-0000-4000-8000-000000000002',
  set_revision: 1,
  understanding_revision: 1,
  selection_mode: 'CATALOG_SELECTION',
  catalog_candidate_count: 1,
  activities_snapshot_sha256: 'a'.repeat(64),
  review_required: true,
  modal_call_id: null,
  activities: [{
    title: previewActivity.title,
    objective: previewActivity.objective,
    materials_text: previewActivity.materials_text,
    preparation_text: previewActivity.preparation_text,
    instructions_text: previewActivity.instructions_text,
    observation_notes: previewActivity.observation_notes,
    safety_notes: previewActivity.safety_notes,
    activity_kind: previewActivity.activity_kind,
    source: 'PINNED_LESSON',
    source_lesson_id: 'preview-lesson-01',
    source_lesson_title: 'Mô phỏng · khu vườn nhỏ',
    source_lesson_version_id: 'preview-v1',
    source_content_sha256: 'a'.repeat(64),
    source_activity_index: 0,
    match_reason: 'Mô phỏng · phù hợp chủ đề',
  }],
};

const previewTopicCards: ParentTopicCardV1[] = [
  { topic_id: 'animals', title_vi: 'Động vật', description_vi: 'Những con vật quanh bé' },
  { topic_id: 'nature', title_vi: 'Thiên nhiên', description_vi: 'Cây cối và khu vườn' },
  { topic_id: 'transport', title_vi: 'Phương tiện', description_vi: 'Xe cộ quanh bé' },
];

const previewLessonSummary: LessonSummary = {
  contract: 'ParentLessonSummaryV1',
  lesson_id: 'preview-lesson-01',
  version_id: 'Mô phỏng · phiên bản 01',
  title: 'Mô phỏng · khu vườn nhỏ',
  topic: 'Mô phỏng · cây cối',
  target_age_band_ref: 'preview-only',
  target_age_band_version: 1,
  activity_count: 1,
  access_source: 'PUBLIC',
};

const previewLessons: LessonSummary[] = [
  previewLessonSummary,
  {
    ...previewLessonSummary,
    lesson_id: 'preview-lesson-02',
    version_id: 'Mô phỏng · phiên bản 02',
    title: 'Mô phỏng · chăm sóc hạt giống',
  },
  {
    ...previewLessonSummary,
    lesson_id: 'preview-lesson-03',
    version_id: 'Mô phỏng · phiên bản 03',
    title: 'Mô phỏng · vòng đời con bướm',
    topic: 'Côn trùng',
    access_source: 'PUBLIC',
  },
];

const previewLesson: LessonDetail = {
  ...previewLessonSummary,
  contract: 'ParentLessonDetailV1',
  version_no: 1,
  content_sha256: 'Mô phỏng · không phải mã băm thật',
  objectives: ['Mô phỏng · quan sát thiên nhiên quanh bé.'],
  drawing_subject: 'Mô phỏng · một chiếc lá',
  drawing_steps_text: [
    'Mô phỏng · vẽ đường gân chính của lá.',
    'Mô phỏng · thêm các đường gân nhỏ.',
    'Mô phỏng · vẽ viền lá quanh các đường gân.',
    'Mô phỏng · tô màu lá theo ý thích.',
  ].join('\n'),
  subject_learning_notes: 'Mô phỏng · cùng bé quan sát hình dáng chiếc lá.',
  script_direction: null,
  script_following_allowed: false,
  access_expires_at: null,
  activities: [previewActivity],
};

const previewLessonInvitations: LessonInvitation[] = [
  {
    contract: 'LessonAccessGrantV1',
    access_grant_id: 'preview-access-01',
    lesson_id: previewLesson.lesson_id,
    version_id: previewLesson.version_id,
    audience_kind: 'PARENT',
    capability: 'VIEW',
    state: 'INVITED',
    expires_at: null,
    revision: 1,
  },
];

const previewGroupInvitations: ParentGroupInvitation[] = [
  {
    contract: 'ParentGroupMembershipV1',
    membership_id: 'preview-membership-01',
    parent_group_id: 'preview-group-01',
    state: 'INVITED',
    invited_at: '2026-11-14T00:00:00.000Z',
    expires_at: null,
    revision: 1,
  },
];

const previewProfile: ParentProfileViewV1 = {
  profile_id: 'preview-profile-01',
  revision_no: 1,
  revision_hash: 'Mô phỏng · không phải mã băm thật',
  state: 'ACTIVE',
  display_name: 'Mô phỏng · hồ sơ khu vườn',
  age_months: 72,
  age_band_ref: null,
  age_band_version: null,
  interests_summary: 'Mô phỏng · cây cối và màu sắc.',
  data_origin: 'PREVIEW',
};

const previewUser: ParentUser = {
  subject: 'preview-parent-01',
  email: 'phu-huynh@example.invalid',
  role: 'parent',
};

const previewCandidate: ParentDrawingCandidateV1 = {
  candidate_subject: 'Mô phỏng · một con bướm',
  visible_features: ['Mô phỏng · đôi cánh đối xứng', 'Mô phỏng · thân bướm ở giữa'],
  confidence: 0.86,
  adult_confirmation_required: true,
  decision: 'REVIEW_REQUIRED',
  entities: [
    { entity_id: 'main', label: 'Mô phỏng · một con bướm', suggested_role: 'main' },
    { entity_id: 'sec-1', label: 'Mô phỏng · bông hoa', suggested_role: 'secondary' },
    { entity_id: 'sec-2', label: 'Mô phỏng · chiếc lá', suggested_role: 'secondary' },
  ],
  subject_roles: null,
};

const previewContextRun: ParentStoryRunV1 = {
  run_id: 'preview-run-01',
  run_revision: 1,
  run_state: 'INPUT_PROCESSING',
  parent_profile_id: previewProfile.profile_id,
  profile_revision_ref: 'preview-profile-revision-01',
  context_revision: 1,
  context_confirmed: false,
  context_snapshot: {
    schema_version: 'sketch2life.parent-context.v1',
    profile_revision_ref: 'preview-profile-revision-01',
    age_months: previewProfile.age_months,
    interests_summary: previewProfile.interests_summary ?? '',
    topic: 'Mô phỏng · khu vườn nhỏ',
    adult_confirmed_idea: 'Mô phỏng · quan sát lá và bướm.',
  },
  context_snapshot_sha256: 'Mô phỏng · không phải mã băm thật',
  lesson_pin_snapshot: {
    schema_version: 'sketch2life.parent-lesson-pin.v1',
    lesson_id: previewLesson.lesson_id,
    version_id: previewLesson.version_id,
    version_no: previewLesson.version_no,
    content_sha256: previewLesson.content_sha256,
    title: previewLesson.title,
    topic: previewLesson.topic,
    drawing_subject: previewLesson.drawing_subject,
    subject_learning_notes: previewLesson.subject_learning_notes,
    script_direction: null,
    script_following_allowed: false,
    activities: previewLesson.activities,
  },
  current_input_revision: 1,
  understanding_revision: 1,
  subject_label: 'Mô phỏng · một con bướm',
  candidate: previewCandidate,
  story_revision_id: null,
  story_revision_no: null,
  story_status: null,
  story_sha256: null,
  story: null,
  job_state: null,
  retryable: false,
  error_code: null,
  created_at: '2026-11-19T00:00:00.000Z',
  updated_at: '2026-11-19T00:00:00.000Z',
};

const previewStory: StoryDraft = {
  schema_version: 'sketch2life.story-revision.v1',
  language: 'vi',
  revisionId: 'preview-story-revision-01',
  revisionNo: 1,
  sha256: 'Mô phỏng · không phải mã băm thật',
  title: 'Mô phỏng · hành trình chiếc lá',
  story: {
    opening: 'Mô phỏng · chiếc lá khẽ rời cành.',
    middle: 'Mô phỏng · chiếc lá gặp một người bạn trong vườn.',
    ending: 'Mô phỏng · chiếc lá tìm được chỗ nghỉ ngơi.',
  },
  duration_ms: 40_000,
  scenes: [
    { scene_index: 1, title: 'Mô phỏng · khởi đầu', action: 'Mô phỏng · lá đung đưa.', narration: 'Mô phỏng · gió thổi nhẹ.', start_ms: 0, duration_ms: 20_000 },
    { scene_index: 2, title: 'Mô phỏng · khám phá', action: 'Mô phỏng · lá gặp bạn mới.', narration: 'Mô phỏng · cùng nhau tìm đường.', start_ms: 20_000, duration_ms: 20_000 },
  ],
};

const previewTranscript: ParentRunTranscriptV1 | null = null;

// Made-up history: one session with an activity, one without, one whose content could not be read.
const previewRuns: ParentStoryRunSummary[] = [
  { run_id: 'preview-run-open', parent_profile_id: 'preview', run_state: 'VIDEO_READY', revision: 1, deleting: false, can_cancel: true, can_delete: false, created_at: '2026-11-27T08:00:00Z', updated_at: '2026-11-27T08:00:00Z' },
  { run_id: 'preview-run-done', parent_profile_id: 'preview', run_state: 'COMPLETED', revision: 1, deleting: false, can_cancel: false, can_delete: true, created_at: '2026-11-26T08:00:00Z', updated_at: '2026-11-26T08:00:00Z' },
  { run_id: 'preview-run-unread', parent_profile_id: 'preview', run_state: 'FAILED', revision: 1, deleting: false, can_cancel: false, can_delete: true, created_at: '2026-11-20T08:00:00Z', updated_at: '2026-11-20T08:00:00Z' },
];
const previewRunContents: Record<string, RunContent | null> = {
  'preview-run-open': { activity: null, story: { ...previewStory, title: 'Mô phỏng · hươu nâu và cánh đồng' }, subject: null },
  'preview-run-done': { activity: { ...previewActivity, activity_ref: null, source: 'AI_GENERATED_DRAFT', lesson_title: null, lesson_topic: null }, story: previewStory, subject: null },
  'preview-run-unread': null,
};

function previewNotificationDate(daysAgo: number, hour: number): string {
  const date = new Date();
  date.setDate(date.getDate() - daysAgo);
  date.setHours(hour, 18, 0, 0);
  return date.toISOString();
}

// Made-up quota data: one pending sandbox invoice and one paid one.
const previewQuota: ParentVideoQuota = {
  owner_kind: 'PARENT_ACCOUNT', available_units: 4, granted_units: 7, used_units: 3, allocation: null,
  grants: [
    { grant_id: 'preview-included', kind: 'INCLUDED', units: 2, used: 2, available: 0, period: '2026-11', expires_at: '2026-11-30T17:00:00Z' },
    { grant_id: 'preview-top-up', kind: 'TOP_UP', units: 5, used: 1, available: 4, period: null, expires_at: null },
  ],
};
const previewQuotaProducts: ParentQuotaProduct[] = [
  { product_id: 'preview-product', offer_id: 'preview-offer', version: 1, display_name: 'Gói 5 lượt', offer_kind: 'TOP_UP', cycle_months: null, units: 5, amount_vnd: 249000, active: true },
];
const previewQuotaInvoices: ParentQuotaInvoice[] = [
  { invoice_id: 'preview-invoice-pending', units: 5, amount_vnd: 249000, state: 'PENDING', provider: 'VNPAY', payment_mode: 'MANUAL', created_at: '2026-11-29T02:00:00Z', attempts: [{ provider: 'VNPAY', state: 'OPEN', checkout_url: 'https://sandbox.invalid/pay', expires_at: '2099-01-01T00:00:00Z' }] },
  { invoice_id: 'preview-invoice-paid', units: 5, amount_vnd: 249000, state: 'PAID', provider: 'VNPAY', payment_mode: 'MANUAL', created_at: '2026-11-12T02:00:00Z', attempts: [] },
];
const previewPaymentSettings: ParentQuotaPaymentSettings = {
  real_payments_enabled: true, vnpay_checkout_enabled: true,
  vnpay_sandbox_enabled: true, monthly_auto_renew_enabled: false,
};
const previewVideoWithoutUnits: VideoPanel = {
  headline: 'Sẵn sàng tạo video', detail: null, tone: 'info', inFlight: false, canRequest: true, requiresReason: false,
  needsScriptReview: false, canPlay: false, canMarkUnsuitable: false, canComplete: false, closed: false,
  requestsRemaining: 3, scenes: [], postVideoActivities: null, storyConfirmationRequired: false, onlyCancel: false,
  progress: null, captions: null,
};
const previewNotifications: ParentNotification[] = [
  {
    contract: 'NotificationV1',
    inbox_item_id: 'preview-notification-01',
    notification_type: 'PROFILE_SHARE_INVITATION',
    template_version: 1,
    safe_parameters: {},
    created_at: previewNotificationDate(0, 10),
    read_at: null,
    expires_at: null,
  },
  {
    contract: 'NotificationV1',
    inbox_item_id: 'preview-notification-02',
    notification_type: 'LESSON_REPLY',
    template_version: 1,
    safe_parameters: {},
    created_at: previewNotificationDate(0, 9),
    read_at: previewNotificationDate(0, 9),
    expires_at: null,
  },
  {
    contract: 'NotificationV1',
    inbox_item_id: 'preview-notification-03',
    notification_type: 'LESSON_FEEDBACK',
    template_version: 1,
    safe_parameters: { count: 1 },
    created_at: previewNotificationDate(1, 15),
    read_at: null,
    expires_at: null,
  },
  {
    contract: 'NotificationV1',
    inbox_item_id: 'preview-notification-04',
    notification_type: 'PROFILE_SHARE_ACCEPTED',
    template_version: 1,
    safe_parameters: {},
    created_at: previewNotificationDate(4, 11),
    read_at: previewNotificationDate(4, 11),
    expires_at: null,
  },
];

function ignoreAction(): void {}

type CapturePreviewState = 'empty' | 'camera-denied' | 'photo-selected';

function CapturePreviewScreen({ state }: { state: CapturePreviewState }): React.JSX.Element {
  const hasPhoto = state === 'photo-selected';
  const cameraDenied = state === 'camera-denied';

  return (
    <ScreenFrame title="Chụp hoặc chọn tranh" onBack={ignoreAction}>
      <Card style={styles.capturePreviewCard}>
        <Text style={styles.capturePreviewRequired}>BẮT BUỘC</Text>
        {cameraDenied ? <Notice text="Camera chưa được cấp quyền. Vẫn có thể chọn tranh từ thư viện." tone="error" /> : null}
        <PrimaryButton label={hasPhoto ? 'Chụp lại' : 'Mở camera'} onPress={ignoreAction} />
        <SecondaryButton label="Chọn từ thư viện ảnh" onPress={ignoreAction} />
        <View style={styles.capturePreviewImageFrame}>
          <CapturePreviewDrawing selected={hasPhoto} />
        </View>
        {hasPhoto ? (
          <Text style={styles.capturePreviewSimulationLabel}>Ảnh minh họa mô phỏng · không phải tranh thật</Text>
        ) : (
          <Text style={styles.capturePreviewEmptyText}>Ảnh tranh giấy sẽ hiện ở đây</Text>
        )}
      </Card>
      <Notice text="Chỉ tiếp tục sau khi có một ảnh tranh hợp lệ. Chưa mở buổi học trước ảnh." />
      <PrimaryButton label="Tiếp tục sau khi chọn ảnh" disabled={!hasPhoto} onPress={ignoreAction} />
    </ScreenFrame>
  );
}

function CapturePreviewDrawing({ selected }: { selected: boolean }): React.JSX.Element {
  return (
    <Svg width="100%" height="100%" viewBox="0 0 280 190" preserveAspectRatio="xMidYMid meet" accessible={false}>
      <Rect x="1" y="1" width="278" height="188" rx="15" fill="#FFFEF8" />
      <Circle cx="220" cy="42" r="18" fill="#FFF0B8" stroke="#493A2F" strokeWidth="3.5" />
      <Path d="M22 153c30-11 57-9 83 0 25-12 55-10 82 0 27-11 48-10 71 0" fill="none" stroke="#234D2A" strokeWidth="5" strokeLinecap="round" />
      {selected ? (
        <>
          <Path d="M111 148V95m1 24c-20-8-27-22-22-37 18 3 28 17 22 37Zm2-13c20-11 24-25 18-39-17 6-25 22-18 39Z" fill="#DDF1D8" stroke="#493A2F" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
          <Path d="M167 93c-13-16-31-10-30 5 1 9 12 17 30 26 18-9 29-17 30-26 1-15-17-21-30-5Z" fill="#F7D7CF" stroke="#493A2F" strokeWidth="3.5" strokeLinejoin="round" />
          <Path d="M167 94v28m-9-22-8-8m26 8 8-8" fill="none" stroke="#493A2F" strokeWidth="3" strokeLinecap="round" />
        </>
      ) : (
        <>
          <Path d="M101 151V91m1 27c-19-9-26-21-22-36 17 3 27 16 22 36Zm2-15c18-10 22-24 17-37-16 6-23 20-17 37Z" fill="#DDF1D8" stroke="#493A2F" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
          <Path d="M38 73c8-12 20-13 28 0m-31 8h35m120 40c8-9 18-9 26 0" fill="none" stroke="#9B5A19" strokeWidth="4.5" strokeLinecap="round" />
        </>
      )}
    </Svg>
  );
}

function pendingPreviewAsync(): Promise<void> {
  // Preview actions are inert; never resolve them as a simulated success.
  return new Promise<void>((resolve) => { void resolve; });
}

function pendingPreviewProfile(): Promise<ParentProfileViewV1> {
  // Profile writes are not performed by the preview harness.
  return new Promise<ParentProfileViewV1>((resolve) => { void resolve; });
}

function unavailable(capability: ParentCapabilityState['capability']): ParentCapabilityState {
  return { capability, state: 'unavailable', reason: 'route-not-in-be-handoff' };
}

function available(capability: ParentCapabilityState['capability']): ParentCapabilityState {
  return { capability, state: 'available' };
}

/** Stateful preview of the subject review so the role controls can be exercised without a backend. */
function UnderstandingPreview(): React.JSX.Element {
  const [subject, setSubject] = useState('Mô phỏng · một con bướm');
  const [roles, setRoles] = useState(() => initialSubjectRoles(previewCandidate));
  return <UnderstandingScreen
    candidate={previewCandidate}
    subject={subject}
    busy={false}
    error=""
    onSubject={setSubject}
    subjectRoles={roles}
    onRenameSecondary={(id, label) => setRoles((current) => setRoleLabel(current, id, label))}
    onToggleSecondary={(id) => setRoles((current) => toggleSecondaryUse(current, id))}
    onMakeMain={(id) => {
      const next = promoteToMain(roles, id, subject.trim() || mainSubjectLabel(roles));
      setRoles(next);
      setSubject(mainSubjectLabel(next));
    }}
    onConfirm={ignoreAction}
    onBack={ignoreAction}
  />;
}

export function ParentVisualPreviewHarness(): React.JSX.Element {
  const [activePreview, setActivePreview] = useState<PreviewId>('auth');
  const [previewRewrite, setPreviewRewrite] = useState('');
  const [previewGuideEnabled, setPreviewGuideEnabled] = useState(false);
  const insets = useSafeAreaInsets();
  // Android Back answers the screen's own arrow here too, as in the app.
  useAppBack('home', ignoreAction);
  const previewScreens: Record<PreviewId, React.JSX.Element> = {
    auth: <AuthScreen
      busy={false}
      error=""
      googleAndroidClientId=""
      googleWebClientId=""
      onSignIn={pendingPreviewAsync}
      onSignUp={pendingPreviewAsync}
      onReset={pendingPreviewAsync}
      onGoogleSignIn={pendingPreviewAsync}
    />,
    account: <AccountScreen user={previewUser} busy={false} error="" onChangePassword={pendingPreviewAsync} onResetPassword={pendingPreviewAsync} onBack={ignoreAction} />,
    settings: <SettingsScreen
      sketchGuideEnabled={previewGuideEnabled}
      onSketchGuideEnabled={setPreviewGuideEnabled}
      onBack={ignoreAction}
    />,
    home: <HomeScreen
      profiles={[]}
      selectedProfile={null}
      activeRun={previewContextRun}
      error=""
      onManageProfiles={ignoreAction}
      onOpenLessons={ignoreAction}
      onResumeRun={ignoreAction}
    />,
    'home-new': <HomeScreen
      profiles={[previewProfile]}
      selectedProfile={previewProfile}
      activeRun={null}
      error=""
      onManageProfiles={ignoreAction}
      onOpenLessons={ignoreAction}
      onResumeRun={ignoreAction}
    />,
    profiles: <ProfileScreen
      quota={previewQuota}
      quotaState="ready"
      profiles={[previewProfile]}
      pendingDeletions={[]}
      selectedProfileId={previewProfile.profile_id}
      activeRun={null}
      error=""
      busy=""
      pendingDeletionLoadingId=""
      consentState={createUnavailableParentConsentState('route-not-in-be-handoff')}
      onOpenChild={ignoreAction}
      onCreate={ignoreAction}
    />,
    'family-unselected': <ProfileScreen
      profiles={[previewProfile]}
      pendingDeletions={[]}
      selectedProfileId=""
      activeRun={null}
      error=""
      busy=""
      pendingDeletionLoadingId=""
      consentState={createUnavailableParentConsentState('route-not-in-be-handoff')}
      onOpenChild={ignoreAction}
      onCreate={ignoreAction}
    />,
    'profile-create': <ProfileFormScreen mode="create" profile={null} busy={false} error="" fieldErrors={{}} onCreate={pendingPreviewProfile} onUpdate={pendingPreviewProfile} onBack={ignoreAction} />,
    'profile-edit': <ProfileFormScreen mode="edit" profile={previewProfile} busy={false} error="" fieldErrors={{}} onCreate={pendingPreviewProfile} onUpdate={pendingPreviewProfile} onBack={ignoreAction} />,
    sharing: <ProfileSharingScreen
      profile={previewProfile}
      grants={[]}
      loading={false}
      error=""
      capability={unavailable('profile-sharing')}
      inviteState={{ state: 'unavailable', reason: 'route-not-in-be-handoff' }}
      revokeState={{ state: 'unavailable', reason: 'route-not-in-be-handoff' }}
      onInvite={async () => ({ state: 'unavailable', reason: 'route-not-in-be-handoff' })}
      onRevoke={() => ({ state: 'unavailable', reason: 'route-not-in-be-handoff' })}
      onBack={ignoreAction}
    />,
    gallery: <LessonGalleryScreen
      lessons={previewLessons}
      selectedLesson={previewLesson}
      selectedPresetVersionId={null}
      lessonInvitations={previewLessonInvitations}
      groupInvitations={previewGroupInvitations}
      loading={false}
      loadingId=""
      error=""
      onOpenLesson={ignoreAction}
      onUseLesson={ignoreAction}
      onAcceptLessonInvitation={ignoreAction}
      onDeclineLessonInvitation={ignoreAction}
      onAcceptGroupInvitation={ignoreAction}
      onBack={ignoreAction}
    />,
    'gallery-feedback': <LessonGalleryScreen
      lessons={previewLessons}
      selectedLesson={previewLesson}
      selectedPresetVersionId={null}
      lessonInvitations={[]}
      groupInvitations={[]}
      loading={false}
      loadingId=""
      error=""
      feedback={previewFeedback}
      onOpenLesson={ignoreAction}
      onUseLesson={ignoreAction}
      onAcceptLessonInvitation={ignoreAction}
      onDeclineLessonInvitation={ignoreAction}
      onAcceptGroupInvitation={ignoreAction}
      onBack={ignoreAction}
    />,
    'share-grants': <ShareGrantsScreen childName="Bé Mai" shares={previewShares} onOpenLessons={ignoreAction} onBack={ignoreAction} />,
    'share-code': <ShareGrantsScreen childName="Bé Mai" shares={{ ...previewShares, code: { grantId: 's2', value: 'k3Jf9xQmV2pLzR8aT5wY' } }} onOpenLessons={ignoreAction} onBack={ignoreAction} />,
    'share-lessons': <ShareDeliveriesScreen childName="Bé Mai" deliveries={previewShareLessons} onBack={ignoreAction} />,
    groups: <ParentGroupsScreen groups={previewGroups} childProfiles={previewChildren} childId="p1" onChildChange={ignoreAction} onBack={ignoreAction} loadLessons={async () => []} onOpenLesson={ignoreAction} onOpenLibrary={ignoreAction} />,
    'groups-empty': <ParentGroupsScreen groups={{ ...previewGroups, items: [] }} childProfiles={previewChildren} childId="p1" onChildChange={ignoreAction} onBack={ignoreAction} loadLessons={async () => []} onOpenLesson={ignoreAction} onOpenLibrary={ignoreAction} />,
    notes: <ChildNotesScreen childName="Bé Mai" notes={previewNotes} onBack={ignoreAction} />,
    picker: <LessonPickerScreen
      lessons={previewLessons}
      selectedId=""
      loading={false}
      loadingId=""
      error=""
      onSelect={ignoreAction}
      onClear={ignoreAction}
      onBack={ignoreAction}
    />,
    topic: <TopicScreen
      topic="Khu vườn và thiên nhiên"
      selectedTopicId="nature"
      cards={previewTopicCards}
      loading={false}
      error=""
      canContinue
      onSelect={ignoreAction}
      onTopic={ignoreAction}
      onRefresh={ignoreAction}
      onContinue={ignoreAction}
      onSkip={ignoreAction}
      onBack={ignoreAction}
    />,
    idea: <IdeaScreen
      topic="Khu vườn và thiên nhiên"
      idea="Mô phỏng · quan sát lá và bướm."
      audio={null}
      guideEnabled={previewGuideEnabled}
      guideBase64=""
      guideBusy={false}
      guideError=""
      lesson={null}
      canContinue={false}
      error=""
      onIdea={ignoreAction}
      onAudio={ignoreAction}
      onGuideToggle={setPreviewGuideEnabled}
      onGenerateGuide={ignoreAction}
      onOpenLessons={ignoreAction}
      onContinue={ignoreAction}
      onBack={ignoreAction}
    />,
    guide: <DrawingGuideScreen lesson={previewLesson} currentIndex={1} onIndexChange={ignoreAction} onContinue={ignoreAction} onBack={ignoreAction} />,
    capture: <CapturePreviewScreen state="empty" />,
    'capture-denied': <CapturePreviewScreen state="camera-denied" />,
    'capture-selected': <CapturePreviewScreen state="photo-selected" />,
    transcript: <TranscriptReviewScreen transcript={previewTranscript} waiting={false} text="" edited={false} busy={false} error="" onText={ignoreAction} onConfirm={ignoreAction} onRefresh={ignoreAction} onBack={ignoreAction} />,
    understanding: <UnderstandingPreview />,
    'context-before': <ContextScreen profile={previewProfile} contextRun={null} busy={false} confirmed={false} error="" onRetryCreate={ignoreAction} onConfirm={ignoreAction} onContinue={ignoreAction} onBack={ignoreAction} />,
    'context-after': <ContextScreen profile={previewProfile} contextRun={previewContextRun} busy={false} confirmed={false} error="" onRetryCreate={ignoreAction} onConfirm={ignoreAction} onContinue={ignoreAction} onBack={ignoreAction} />,
    activity: <ActivityScreen topic="Khu vườn" subject="Một chú bướm" activities={previewActivityList} selectedIndex={0} loading={false} saving={false} attempted={false} error="" onRetry={ignoreAction} onSelect={ignoreAction} onContinue={ignoreAction} onCancel={ignoreAction} onBack={ignoreAction} />,
    story: <StoryScreen
      story={previewStory}
      storyReady
      blockedReason="Mô phỏng · lựa chọn hoạt động chưa được lưu."
      rewriteCount={0}
      rewriteInstruction={previewRewrite}
      busy={false}
      attempted={false}
      canConfirm={false}
      error=""
      confirmed={false}
      rewriting={false}
      rewriteNotice=""
      rewriteAfterVideo={false}
      confirmationRequired={false}
      onlyCancel={false}
      rewritesLeft={3}
      onOpenVideo={ignoreAction}
      onRewriteInstruction={setPreviewRewrite}
      onRewrite={ignoreAction}
      onConfirm={ignoreAction}
      onRefresh={ignoreAction}
      onOpenHistory={ignoreAction}
      onBack={ignoreAction}
    />,
    handoff: <HandoffScreen storyTitle="Mô phỏng · kịch bản đã xác nhận" events={[]} videoCapability={unavailable('video')} jobStage={{ state: 'unavailable', stage: 'unavailable' }} onResumeActiveRun={ignoreAction} />,
    history: <StoryHistoryScreen capability={unavailable('run-history')} runs={[]} loading={false} error="" hasMore={false} contents={{}} onRetryContents={ignoreAction} onLoad={ignoreAction} onLoadMore={ignoreAction} onCancel={ignoreAction} onDelete={ignoreAction} onWatch={ignoreAction} onCapture={ignoreAction} />,
    'lesson-history': <LessonHistoryScreen capability={unavailable('lesson-history')} deliveries={[]} loading={false} error="" hasMore={false} onLoad={ignoreAction} onLoadMore={ignoreAction} onSubmitFeedback={pendingPreviewAsync} onBack={ignoreAction} />,
    'history-data': <StoryHistoryScreen capability={available('run-history')} runs={previewRuns} loading={false} error="" hasMore={false} contents={previewRunContents} onRetryContents={ignoreAction} onLoad={ignoreAction} onLoadMore={ignoreAction} onCancel={ignoreAction} onDelete={ignoreAction} onWatch={ignoreAction} onCapture={ignoreAction} />,
    quota: <QuotaScreen
      capability={unavailable('quota')}
      quota={null}
      products={[]}
      invoices={[]}
      paymentSettings={null}
      loading={false}
      checkoutBusy={false}
      actionInvoiceId=""
      error=""
      paymentStatus={null}
      now={Date.now()}
      reconcileSecondsRemaining={() => 0}
      onLoad={ignoreAction}
      onCheckout={ignoreAction}
      onResumePayment={ignoreAction}
      onReconcile={ignoreAction}
      onCancel={ignoreAction}
      onBack={ignoreAction}
    />,
    'quota-data': <QuotaScreen
      capability={available('quota')}
      quota={previewQuota}
      products={previewQuotaProducts}
      invoices={previewQuotaInvoices}
      paymentSettings={previewPaymentSettings}
      loading={false}
      checkoutBusy={false}
      actionInvoiceId=""
      error=""
      paymentStatus={null}
      now={Date.parse('2026-11-29T03:00:00Z')}
      reconcileSecondsRemaining={() => 0}
      onLoad={ignoreAction}
      onCheckout={ignoreAction}
      onResumePayment={ignoreAction}
      onReconcile={ignoreAction}
      onCancel={ignoreAction}
      onBack={ignoreAction}
    />,
    'video-quota': <VideoScreen
      panel={previewVideoWithoutUnits}
      busy=""
      error="Hiện chưa còn lượt tạo video khả dụng. Hãy xem tóm tắt hạn mức hoặc mua thêm lượt."
      quotaExceeded
      quotaSummary={{ ...previewQuota, available_units: 0, used_units: 7, grants: previewQuota.grants.map((grant) => ({ ...grant, available: 0, used: grant.units })) }}
      onOpenQuota={ignoreAction}
      playback={null}
      runId={null}
      activity={null}
      reason={null}
      markingUnsuitable={false}
      onReason={ignoreAction}
      onRequest={ignoreAction}
      onPlay={ignoreAction}
      onPlaybackError={ignoreAction}
      onStartUnsuitable={ignoreAction}
      onCancelUnsuitable={ignoreAction}
      onConfirmUnsuitable={ignoreAction}
      onComplete={ignoreAction}
      onBackToStory={ignoreAction}
      onOpenHistory={ignoreAction}
      onRefresh={ignoreAction}
      onBack={ignoreAction}
    />,
    notifications: <NotificationsScreen capability={unavailable('notifications')} items={[]} unreadCount={null} loading={false} error="" hasMore={false} onLoad={ignoreAction} onLoadMore={ignoreAction} onMarkRead={ignoreAction} onMarkAllRead={ignoreAction} onBack={ignoreAction} />,
    'notifications-empty': <NotificationsScreen capability={available('notifications')} items={[]} unreadCount={0} loading={false} error="" hasMore={false} onLoad={ignoreAction} onLoadMore={ignoreAction} onMarkRead={ignoreAction} onMarkAllRead={ignoreAction} onBack={ignoreAction} />,
    'notifications-list': <NotificationsScreen capability={available('notifications')} items={previewNotifications} unreadCount={2} loading={false} error="" hasMore onLoad={ignoreAction} onLoadMore={ignoreAction} onMarkRead={ignoreAction} onMarkAllRead={ignoreAction} onBack={ignoreAction} />,
    'bottom-bar': <View style={styles.bottomBarPreview}><ParentBottomBar activeTab="home" onNavigate={ignoreAction} onStart={ignoreAction} startLabel="Bắt đầu" /></View>,
  };

  return (
    <View style={styles.container}>
      <View style={[styles.markerWrap, { paddingTop: Math.max(4, insets.top + 4) }]}>
        <Text accessibilityRole="header" numberOfLines={1} allowFontScaling={false} style={styles.marker}>BẢN XEM TRƯỚC · DỮ LIỆU MÔ PHỎNG</Text>
      </View>
      <ScreenScrollView
        horizontal
        style={styles.tabStrip}
        showsHorizontalScrollIndicator={false}
        contentContainerStyle={styles.tabList}
        accessibilityRole="tablist"
      >
        {previewTabs.map((tab) => {
          const selected = activePreview === tab.id;
          return (
            <Pressable
              key={tab.id}
              accessibilityRole="tab"
              accessibilityLabel={tab.label}
              accessibilityState={{ selected }}
              onPress={() => setActivePreview(tab.id)}
              style={({ pressed }) => [styles.tab, selected && styles.selectedTab, pressed && styles.pressedTab]}
            >
              <Text numberOfLines={1} style={[styles.tabText, selected && styles.selectedTabText]}>{tab.label}</Text>
            </Pressable>
          );
        })}
      </ScreenScrollView>
      <View style={styles.screenContent}>{previewScreens[activePreview]}</View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, minHeight: 0, backgroundColor: palette.background },
  markerWrap: { flexGrow: 0, flexShrink: 0, paddingHorizontal: 14, paddingTop: 4, paddingBottom: 4, backgroundColor: palette.background },
  marker: { color: palette.ink, fontSize: 9, lineHeight: 12, fontWeight: '900', letterSpacing: 0.3, flexShrink: 1 },
  tabStrip: { height: 56, maxHeight: 56, flexGrow: 0, flexShrink: 0 },
  tabList: { minHeight: 56, maxHeight: 56, flexDirection: 'row', alignItems: 'center', gap: 8, paddingHorizontal: 12 },
  tab: { minHeight: 48, justifyContent: 'center', borderWidth: 1.5, borderColor: palette.line, borderRadius: 999, paddingHorizontal: 12, backgroundColor: palette.white },
  selectedTab: { borderWidth: 2, backgroundColor: palette.lavender },
  pressedTab: { opacity: 0.78 },
  tabText: { color: palette.muted, fontSize: 12, lineHeight: 16, fontWeight: '700' },
  selectedTabText: { color: palette.ink },
  screenContent: { flex: 1, minHeight: 0, backgroundColor: palette.background },
  bottomBarPreview: { flex: 1, justifyContent: 'flex-end', backgroundColor: palette.background },
  capturePreviewCard: { backgroundColor: palette.white, gap: 12, minWidth: 0 },
  capturePreviewRequired: { alignSelf: 'flex-start', minHeight: 24, textAlignVertical: 'center', color: palette.ink, fontSize: 9, lineHeight: 13, fontWeight: '800', borderWidth: 1, borderColor: palette.line, borderRadius: 999, paddingHorizontal: 8, paddingVertical: 4 },
  capturePreviewImageFrame: { width: '100%', aspectRatio: 280 / 190, minHeight: 190, borderRadius: 15, backgroundColor: palette.background, borderWidth: 1.5, borderColor: palette.line, alignItems: 'center', justifyContent: 'center', overflow: 'hidden' },
  capturePreviewEmptyText: { color: palette.muted, fontSize: 12, lineHeight: 17, textAlign: 'center', minWidth: 0, flexShrink: 1 },
  capturePreviewSimulationLabel: { color: palette.muted, fontSize: 10, lineHeight: 14, textAlign: 'center', minWidth: 0, flexShrink: 1 },
});
