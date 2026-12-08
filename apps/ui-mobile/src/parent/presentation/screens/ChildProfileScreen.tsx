import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import type { ParentProfileDeletePendingV1, ParentProfileViewV1 } from '../../domain/types';
import { isProfileDeletionPending } from '../navigation/parentFlowV1';
import { PRESCHOOL_AGE_NOTICE } from '../../domain/profileRules';
import { isSyntheticProfileDataOrigin, parentProfileAgeEligibility, type ParentConsentUiState } from '../navigation/workflowTypes';
import { ChildAvatar } from '../components/ChildAvatar';
import { ConfirmButton, Notice, ScreenFrame, SecondaryButton, SettingsSection, ListRow, palette, radius } from '../components/ui';

type Props = {
  profile: ParentProfileViewV1;
  pendingDeletions: ParentProfileDeletePendingV1[];
  consentState: ParentConsentUiState;
  busy: string;
  pendingDeletionLoadingId: string;
  error: string;
  onEdit: (profile: ParentProfileViewV1) => void;
  onRequestDeletion: (profile: ParentProfileViewV1) => void;
  onRefreshPendingDeletion: (profileId: string) => void;
  onOpenNotes: () => void;
  onOpenTeacher: () => void;
  /** FEAT-117: the parent groups this child is in. */
  onOpenGroups: () => void;
  /** How many groups the parent linked to this child, when known. */
  groupCount?: number | null;
  onBack: () => void;
};

/** FEAT-115: everything about one child in one place, so the settings list stays short. */
export function ChildProfileScreen({
  profile,
  pendingDeletions,
  consentState,
  busy,
  pendingDeletionLoadingId,
  error,
  onEdit,
  onRequestDeletion,
  onRefreshPendingDeletion,
  onOpenNotes,
  onOpenTeacher,
  onOpenGroups,
  groupCount = null,
  onBack,
}: Props): React.JSX.Element {
  const eligibility = parentProfileAgeEligibility(profile);
  const deletionPending = isProfileDeletionPending(profile.profile_id, pendingDeletions);

  return (
    <ScreenFrame title="Hồ sơ bé" onBack={onBack} safeAreaEdges={['top', 'right', 'left']}>
      {error ? <Notice text={error} tone="error" /> : null}

      <View style={styles.header} accessible accessibilityLabel={`${profile.display_name}, ${formatAge(profile.age_months)}`}>
        <ChildAvatar seed={profile.profile_id || profile.display_name} size={88} ringColor={palette.white} ringWidth={4} />
        <Text style={styles.name} numberOfLines={1}>{profile.display_name}</Text>
        <Text style={styles.age}>{formatAge(profile.age_months)}</Text>
      </View>

      <ProfileWarning profile={profile} />
      <ConsentLine state={consentState} dataOrigin={profile.data_origin} />

      {deletionPending ? (
        <View style={styles.pendingCard}>
          <Text style={styles.pendingTitle}>Đang chờ xóa hồ sơ</Text>
          <SecondaryButton
            label={pendingDeletionLoadingId === profile.profile_id ? 'Đang kiểm tra…' : 'Kiểm tra trạng thái'}
            disabled={Boolean(pendingDeletionLoadingId) || Boolean(busy)}
            onPress={() => onRefreshPendingDeletion(profile.profile_id)}
          />
        </View>
      ) : null}

      <SettingsSection>
        <ListRow icon="create-outline" label="Sửa hồ sơ" disabled={Boolean(busy) || (eligibility !== 'supported' && eligibility !== 'outside-preschool')} onPress={() => onEdit(profile)} />
        <ListRow icon="document-text-outline" label="Ghi chú về bé" onPress={onOpenNotes} />
        <ListRow icon="school-outline" label="Giáo viên" spoken="Chia sẻ với giáo viên và bài giáo viên đã dạy" onPress={onOpenTeacher} />
        <ListRow
          icon="people-outline"
          label="Nhóm phụ huynh"
          spoken={`Nhóm phụ huynh của ${profile.display_name}`}
          value={typeof groupCount === 'number' ? `${groupCount} nhóm` : null}
          onPress={onOpenGroups}
        />
      </SettingsSection>

      {!deletionPending ? (
        <ConfirmButton
          label="Xóa hồ sơ"
          title="Gửi yêu cầu xóa hồ sơ này?"
          message="Hồ sơ sẽ chuyển sang mục yêu cầu đang chờ."
          confirmLabel="Gửi yêu cầu"
          destructive
          onConfirm={() => onRequestDeletion(profile)}
        />
      ) : null}
    </ScreenFrame>
  );
}

export function formatAge(ageMonths: number): string {
  const years = Math.floor(ageMonths / 12);
  const months = ageMonths % 12;
  return months > 0 ? `${years} tuổi ${months} tháng` : `${years} tuổi`;
}

const incompleteAgeBandMessage = 'Chưa xác nhận được nhóm tuổi của hồ sơ. Hãy sửa hồ sơ rồi thử lại.';

/** Why the child cannot start, said only when there is such a reason. */
export function ProfileWarning({ profile }: { profile: ParentProfileViewV1 }): React.JSX.Element | null {
  const eligibility = parentProfileAgeEligibility(profile);
  const incomplete = Boolean(profile.age_band_ref?.trim()) !== Boolean(profile.age_band_version?.trim());
  const message = incomplete
    ? incompleteAgeBandMessage
    : eligibility === 'outside-preschool' ? PRESCHOOL_AGE_NOTICE
    : eligibility === 'legacy-read-only'
      ? 'Hồ sơ cũ, chỉ xem hoặc xóa'
      : eligibility === 'unavailable' ? 'Chưa thể xác nhận điều kiện tuổi' : '';
  return message ? <Notice text={message} tone="warning" /> : null;
}

/** One line for the data-processing consent; a short notice only when it stops the child from starting. */
function ConsentLine({ state, dataOrigin }: { state: ParentConsentUiState; dataOrigin?: string | null }): React.JSX.Element | null {
  if (isSyntheticProfileDataOrigin(dataOrigin)) return <Text style={styles.consent}>Dữ liệu mô phỏng</Text>;
  const status = state.status.state;
  if (status === 'confirmed') return <Text style={styles.consent}>Đã đồng ý xử lý dữ liệu</Text>;
  const message = status === 'pending'
    ? 'Đang chờ xác nhận đồng ý xử lý dữ liệu.'
    : status === 'revoked'
      ? 'Đã thu hồi đồng ý xử lý dữ liệu, nên chưa thể bắt đầu buổi học.'
      : status === 'unavailable'
        ? 'Chưa kiểm tra được đồng ý xử lý dữ liệu, nên chưa thể bắt đầu buổi học.'
        : 'Chưa có đồng ý xử lý dữ liệu, nên chưa thể bắt đầu buổi học.';
  return <Notice text={message} tone={status === 'revoked' ? 'error' : 'warning'} />;
}

const styles = StyleSheet.create({
  header: { alignItems: 'center', gap: 4, paddingVertical: 8 },
  avatar: { width: 88, height: 88, borderRadius: radius.full, backgroundColor: palette.violet, alignItems: 'center', justifyContent: 'center' },
  avatarText: { color: palette.actionText, fontSize: 34, fontWeight: '800' },
  name: { marginTop: 6, color: palette.ink, fontSize: 20, lineHeight: 26, fontWeight: '800' },
  age: { color: palette.muted, fontSize: 15, lineHeight: 20 },
  consent: { color: palette.muted, fontSize: 13, lineHeight: 18, textAlign: 'center' },
  pendingCard: { backgroundColor: palette.warningSoft, borderRadius: radius.m, padding: 16, gap: 10 },
  pendingTitle: { color: palette.warning, fontSize: 15, lineHeight: 20, fontWeight: '800' },
});
