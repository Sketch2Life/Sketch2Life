import React from 'react';
import { StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import type { QuotaCardState } from '../../application/parentQuotaCard';
import type { ParentProfileDeletePendingV1, ParentProfileViewV1, ParentStoryRunV1, ParentVideoQuota } from '../../domain/types';
import { isProfileDeletionPending, selectProfileById } from '../navigation/parentFlowV1';
import { canStartProfileLearning, isSyntheticProfileDataOrigin, parentProfileAgeEligibility } from '../navigation/workflowTypes';
import type { ParentConsentUiState } from '../navigation/workflowTypes';
import { QuotaSummaryCard } from '../components/QuotaSummaryCard';
import { ConfirmButton, ListGroup, ListRow, Notice, PrimaryButton, ScreenFrame, SecondaryButton, SectionTitle, TextButton, palette, radius } from '../components/ui';

type Props = {
  profiles: ParentProfileViewV1[];
  pendingDeletions: ParentProfileDeletePendingV1[];
  selectedProfileId: string;
  activeRun: ParentStoryRunV1 | null;
  error: string;
  busy: string;
  pendingDeletionLoadingId: string;
  consentState: ParentConsentUiState;
  onSelect: (profile: ParentProfileViewV1) => void;
  onCreate: () => void;
  onEdit: (profile: ParentProfileViewV1) => void;
  onRequestDeletion: (profile: ParentProfileViewV1) => void;
  onRefreshPendingDeletion: (profileId: string) => void;
  onContinue: (profile: ParentProfileViewV1) => void;
  onOpenAccount?: () => void;
  onOpenSettings?: () => void;
  onOpenNotifications?: () => void;
  onOpenQuota?: () => void;
  quota?: ParentVideoQuota | null;
  quotaState?: QuotaCardState;
  onRetryQuota?: () => void;
  onOpenHistory?: () => void;
  onOpenSharing?: () => void;
  onOpenDeliveredLessons?: () => void;
  onOpenGroups?: () => void;
  onOpenChildNotes?: () => void;
  onSignOut?: () => void;
  onResumeRun?: () => void;
  onBackHome?: () => void;
};

const ignoreFamilyAction = (): void => undefined;

export function ProfileScreen({
  profiles,
  pendingDeletions,
  selectedProfileId,
  activeRun,
  error,
  busy,
  pendingDeletionLoadingId,
  consentState,
  onSelect,
  onCreate,
  onEdit,
  onRequestDeletion,
  onRefreshPendingDeletion,
  onContinue,
  onOpenAccount = ignoreFamilyAction,
  onOpenSettings = ignoreFamilyAction,
  onOpenNotifications = ignoreFamilyAction,
  onOpenQuota = ignoreFamilyAction,
  quota = null,
  quotaState = 'unavailable',
  onRetryQuota = ignoreFamilyAction,
  onOpenHistory = ignoreFamilyAction,
  onOpenSharing = ignoreFamilyAction,
  onOpenDeliveredLessons = ignoreFamilyAction,
  onOpenGroups = ignoreFamilyAction,
  onOpenChildNotes = ignoreFamilyAction,
  onSignOut = ignoreFamilyAction,
}: Props): React.JSX.Element {
  const selected = selectProfileById(profiles, selectedProfileId);
  const selectedAgeEligibility = selected ? parentProfileAgeEligibility(selected) : 'unavailable';
  const mayStartRun = Boolean(selected)
    && canStartProfileLearning(selectedAgeEligibility, consentState.status, selected!.data_origin)
    && !isProfileDeletionPending(selected!.profile_id, pendingDeletions);

  return (
    <ScreenFrame
      title="Cài đặt"
      safeAreaEdges={['top', 'right', 'left']}
    >
      {error ? <Notice text={error} tone="error" /> : null}

      <QuotaSummaryCard quota={quota} state={quotaState} onOpen={onOpenQuota} onRetry={onRetryQuota} />

      <SectionTitle>Hồ sơ của bé</SectionTitle>
      <View style={styles.profileListCard}>
        {profiles.map((profile) => {
          const ageEligibility = parentProfileAgeEligibility(profile);
          const ageLabel = formatAge(profile.age_months);
          const ageBandRef = profile.age_band_ref?.trim() ?? '';
          const ageBandVersion = profile.age_band_version?.trim() ?? '';
          const hasAgeBandRef = ageBandRef.length > 0;
          const hasAgeBandVersion = ageBandVersion.length > 0;
          const hasIncompleteAgeBand = hasAgeBandRef !== hasAgeBandVersion;
          const versionLabel = hasAgeBandRef && hasAgeBandVersion
            ? `Nhóm ${ageBandRef}, phiên bản ${ageBandVersion}`
            : hasIncompleteAgeBand
              ? incompleteAgeBandMessage
              : ageEligibility === 'supported' ? 'Nhóm tuổi chưa khả dụng' : '';
          const eligibilityLabel = ageEligibility === 'legacy-read-only'
            ? 'Hồ sơ cũ, chỉ xem hoặc xóa'
            : ageEligibility === 'unavailable' && !hasIncompleteAgeBand ? 'Chưa thể xác nhận điều kiện tuổi' : '';
          const detail = [ageLabel, versionLabel, eligibilityLabel].filter(Boolean).join('. ');
          return (
            <ProfileChoice
              key={profile.profile_id}
              name={profile.display_name}
              age={ageLabel}
              spoken={`${profile.display_name}. ${detail}`}
              selected={selectedProfileId === profile.profile_id}
              onPress={() => onSelect(profile)}
            />
          );
        })}
        <TouchableOpacity
          accessibilityRole="button"
          accessibilityLabel="Thêm bé"
          accessibilityState={{ disabled: Boolean(busy) }}
          disabled={Boolean(busy)}
          onPress={onCreate}
          activeOpacity={0.84}
          style={[styles.profileChoice, Boolean(busy) && styles.disabledControl]}
        >
          <View style={[styles.profileAvatar, styles.addAvatar]}>
            <Ionicons name="add" size={28} color={palette.violet} accessible={false} />
          </View>
          <Text style={styles.profileName}>Thêm bé</Text>
        </TouchableOpacity>
      </View>

      {profiles.length === 0 && !error ? <Text style={styles.emptyDetail}>Tạo hồ sơ của bé để bắt đầu.</Text> : null}

      {selected ? <ProfileWarning profile={selected} /> : null}
      {selected ? <ConsentStatus state={consentState} dataOrigin={selected.data_origin} /> : null}

      {pendingDeletions.length > 0 ? (
        <View style={styles.pendingCard}>
          <Text style={styles.pendingTitle}>Yêu cầu xóa đang chờ</Text>
          {pendingDeletions.map((pending) => (
            <SecondaryButton
              key={pending.profile_id}
              label={pendingDeletionLoadingId === pending.profile_id ? 'Đang kiểm tra…' : 'Kiểm tra trạng thái'}
              disabled={Boolean(pendingDeletionLoadingId) || Boolean(busy)}
              onPress={() => onRefreshPendingDeletion(pending.profile_id)}
            />
          ))}
        </View>
      ) : null}

      {!activeRun && selected ? <PrimaryButton label="Dùng hồ sơ này" disabled={!mayStartRun} onPress={() => onContinue(selected)} /> : null}

      {selected ? (
        <View style={styles.profileActionRow}>
          <View style={styles.profileActionCell}>
            <TextButton
              label="Sửa hồ sơ"
              disabled={Boolean(busy) || selectedAgeEligibility !== 'supported'}
              onPress={() => onEdit(selected)}
            />
          </View>
          {!isProfileDeletionPending(selected.profile_id, pendingDeletions) ? (
            <View style={styles.profileActionCell}>
              <ConfirmButton
                label="Yêu cầu xóa hồ sơ"
                title="Gửi yêu cầu xóa hồ sơ này?"
                message="Hồ sơ sẽ chuyển sang mục yêu cầu đang chờ."
                confirmLabel="Gửi yêu cầu"
                destructive
                onConfirm={() => onRequestDeletion(selected)}
              />
            </View>
          ) : null}
        </View>
      ) : null}

      {!selected && profiles.length > 0 ? <Notice text="Chọn hồ sơ trẻ để xem bài đã dạy hoặc quản lý chia sẻ." tone="info" /> : null}

      <ListGroup>
        <ListRow icon="time-outline" label="Hoạt động" spoken="Lịch sử hoạt động" onPress={onOpenHistory} />
        <ListRow icon="book-outline" label="Bài giáo viên dạy" spoken="Bài giáo viên đã dạy" disabled={!selected} onPress={onOpenDeliveredLessons} />
        <ListRow icon="share-social-outline" label="Chia sẻ với giáo viên" spoken="Chia sẻ hồ sơ với giáo viên" disabled={!selected} onPress={onOpenSharing} />
      </ListGroup>
      <ListGroup>
        <ListRow icon="create-outline" label="Ghi chú về bé" spoken="Ghi chú về bé" disabled={!selected} onPress={onOpenChildNotes} />
        <ListRow icon="people-outline" label="Nhóm phụ huynh" onPress={onOpenGroups} />
      </ListGroup>
      <ListGroup>
        <ListRow icon="shield-checkmark-outline" label="Tài khoản" spoken="Tài khoản và bảo mật" onPress={onOpenAccount} />
        <ListRow icon="notifications-outline" label="Thông báo" onPress={onOpenNotifications} />
        <ListRow icon="color-wand-outline" label="Trong buổi vẽ" onPress={onOpenSettings} />
      </ListGroup>

      <TextButton label="Đăng xuất" onPress={onSignOut} />
    </ScreenFrame>
  );
}

const incompleteAgeBandMessage = 'Chưa xác nhận được nhóm tuổi và phiên bản của hồ sơ. Hãy kiểm tra lại trước khi tiếp tục.';

function formatAge(ageMonths: number): string {
  const years = Math.floor(ageMonths / 12);
  const months = ageMonths % 12;
  return months > 0 ? `${years} tuổi ${months} tháng` : `${years} tuổi`;
}

function ProfileChoice({ name, age, spoken, selected, onPress }: {
  name: string;
  age: string;
  spoken: string;
  selected: boolean;
  onPress: () => void;
}): React.JSX.Element {
  return (
    <TouchableOpacity
      accessibilityRole="button"
      accessibilityLabel={spoken}
      accessibilityState={{ selected }}
      onPress={onPress}
      activeOpacity={0.86}
      style={styles.profileChoice}
    >
      <View style={[styles.profileAvatar, selected && styles.profileAvatarSelected]}>
        <Text style={[styles.profileInitial, selected && styles.profileInitialSelected]}>{name.trim().slice(0, 1).toLocaleUpperCase('vi-VN')}</Text>
      </View>
      <Text style={styles.profileName} numberOfLines={1}>{name}</Text>
      <Text style={styles.profileDetail}>{age}</Text>
    </TouchableOpacity>
  );
}

/** Why the chosen child cannot start, said only when there is such a reason. */
function ProfileWarning({ profile }: { profile: ParentProfileViewV1 }): React.JSX.Element | null {
  const eligibility = parentProfileAgeEligibility(profile);
  const incomplete = Boolean(profile.age_band_ref?.trim()) !== Boolean(profile.age_band_version?.trim());
  const message = incomplete
    ? incompleteAgeBandMessage
    : eligibility === 'legacy-read-only'
      ? 'Hồ sơ cũ, chỉ xem hoặc xóa'
      : eligibility === 'unavailable' ? 'Chưa thể xác nhận điều kiện tuổi' : '';
  return message ? <Notice text={message} tone="warning" /> : null;
}

function ConsentStatus({ state, dataOrigin }: { state: ParentConsentUiState; dataOrigin?: string | null }): React.JSX.Element | null {
  const synthetic = isSyntheticProfileDataOrigin(dataOrigin);
  const message = synthetic
    ? 'Hồ sơ dữ liệu mô phỏng nên không cần đồng ý xử lý dữ liệu.'
    : state.status.state === 'unavailable'
    ? 'Chưa xác nhận được trạng thái đồng ý từ máy chủ nên chưa thể bắt đầu buổi học. Ghi nhận và thu hồi hiện chưa khả dụng.'
    : state.status.state === 'pending'
      ? 'Yêu cầu đồng ý đang chờ máy chủ xác nhận.'
      : state.status.state === 'revoked'
        ? 'Quyền xử lý đã bị thu hồi theo trạng thái máy chủ.'
        : state.status.state === 'confirmed'
          ? 'Máy chủ đã xác nhận đồng ý cho phiên bản chính sách được ghi nhận.'
          : 'Chưa có trạng thái đồng ý được máy chủ xác nhận.';
  const confirmed = state.status.state === 'confirmed' || synthetic;
  const unavailable = state.status.state === 'unavailable' && !synthetic;
  const statusLabel = synthetic
    ? 'Không cần'
    : state.status.state === 'confirmed'
    ? 'Đã xác nhận'
    : state.status.state === 'pending'
      ? 'Đang chờ'
      : state.status.state === 'revoked'
        ? 'Đã thu hồi'
        : state.status.state === 'unavailable'
          ? 'Chưa khả dụng'
          : 'Chưa ghi nhận';

  if (synthetic) {
    return <Text accessibilityLabel={message} style={styles.syntheticNote}>Dữ liệu mô phỏng</Text>;
  }
  if (confirmed) {
    return <Text accessibilityLabel={message} style={styles.syntheticNote}>Quyền xử lý dữ liệu: {statusLabel}</Text>;
  }
  const moving = [state.capture, state.revoke].some((operation) => ['pending', 'reconciling', 'failed'].includes(operation.state));
  return (
    <View style={[styles.consentContent, state.status.state === 'revoked' && styles.consentRevoked]}>
      <Text style={[styles.consentTitle, unavailable && styles.consentMessageWarning]}>Quyền xử lý dữ liệu: {statusLabel}</Text>
      <Text style={styles.consentMessage}>{message}</Text>
      {moving ? <Text style={styles.consentMessage}>Ghi nhận: {operationStateLabel(state.capture)}. Thu hồi: {operationStateLabel(state.revoke)}.</Text> : null}
    </View>
  );
}

function operationStateLabel(state: ParentConsentUiState['capture']): string {
  if (state.state === 'confirmed') return 'Đã xác nhận';
  if (state.state === 'pending') return 'Đang chờ';
  if (state.state === 'reconciling') return 'Đang kiểm tra';
  if (state.state === 'unavailable') return 'Chưa khả dụng';
  if (state.state === 'failed') return 'Chưa hoàn tất';
  return 'Chưa bắt đầu';
}

const styles = StyleSheet.create({
  profileListCard: { flexDirection: 'row', flexWrap: 'wrap', columnGap: 16, rowGap: 12 },
  profileChoice: { minWidth: 76, maxWidth: 108, alignItems: 'center', gap: 4 },
  profileAvatar: { width: 72, height: 72, borderRadius: radius.full, backgroundColor: palette.white, alignItems: 'center', justifyContent: 'center' },
  profileAvatarSelected: { backgroundColor: palette.violet },
  addAvatar: { backgroundColor: palette.lavender },
  profileInitial: { color: palette.violet, fontSize: 28, fontWeight: '800' },
  profileInitialSelected: { color: palette.actionText },
  profileName: { color: palette.ink, fontSize: 15, lineHeight: 20, fontWeight: '700', textAlign: 'center' },
  profileDetail: { color: palette.muted, fontSize: 13, lineHeight: 18, textAlign: 'center' },
  disabledControl: { opacity: 0.55 },
  emptyDetail: { color: palette.muted, fontSize: 15, lineHeight: 21 },
  syntheticNote: { color: palette.muted, fontSize: 13, lineHeight: 18 },
  pendingCard: { backgroundColor: palette.warningSoft, borderRadius: radius.m, padding: 16, gap: 10 },
  pendingTitle: { color: palette.warning, fontSize: 15, lineHeight: 20, fontWeight: '800' },
  consentContent: { backgroundColor: palette.warningSoft, borderRadius: radius.s, padding: 14, gap: 6 },
  consentRevoked: { backgroundColor: palette.errorSoft },
  consentTitle: { color: palette.ink, fontSize: 15, lineHeight: 20, fontWeight: '800' },
  consentMessageWarning: { color: palette.warning },
  consentMessage: { color: palette.ink, fontSize: 13, lineHeight: 19 },
  profileActionRow: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  profileActionCell: { flex: 1, minWidth: 0 },
});
