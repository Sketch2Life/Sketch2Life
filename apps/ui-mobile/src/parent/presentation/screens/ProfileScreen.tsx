import React from 'react';
import { StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { quotaCardCopy, type QuotaCardState } from '../../application/parentQuotaCard';
import type { ParentProfileDeletePendingV1, ParentProfileViewV1, ParentStoryRunV1, ParentUser, ParentVideoQuota } from '../../domain/types';
import { isProfileDeletionPending } from '../navigation/parentFlowV1';
import type { ParentConsentUiState } from '../navigation/workflowTypes';
import { ChildAvatar } from '../components/ChildAvatar';
import { ConfirmButton, ListRow, Notice, ScreenFrame, SettingsSection, SwitchRow, palette, radius } from '../components/ui';
import { formatAge } from './ChildProfileScreen';
import { maskEmail } from '../maskEmail';

type Props = {
  profiles: ParentProfileViewV1[];
  pendingDeletions: ParentProfileDeletePendingV1[];
  selectedProfileId: string;
  activeRun: ParentStoryRunV1 | null;
  error: string;
  busy: string;
  pendingDeletionLoadingId: string;
  consentState: ParentConsentUiState;
  /** FEAT-115: the signed-in parent, shown on the account card at the top. */
  user?: ParentUser | null;
  /** FEAT-115: tapping a child opens that child's page (edit, notes, teacher, delete). */
  onOpenChild?: (profile: ParentProfileViewV1) => void;
  onCreate: () => void;
  onOpenAccount?: () => void;
  /** FEAT-115: the drawing-hint switch sits on this list; it has no screen of its own any more. */
  sketchGuideEnabled?: boolean;
  onSketchGuideEnabled?: (enabled: boolean) => void;
  onOpenNotifications?: () => void;
  notificationsUnread?: number | null;
  onOpenQuota?: () => void;
  quota?: ParentVideoQuota | null;
  quotaState?: QuotaCardState;
  onOpenGroups?: () => void;
  groupInvitations?: number;
  appVersion?: string | null;
  onSignOut?: () => void;
};

const ignore = (): void => undefined;

/**
 * FEAT-115: platform-style settings. Titled groups of rows, the current value at the end of a row, one page per
 * child, sign-out last. Starting a session is done from the home screen only.
 */
export function ProfileScreen({
  profiles,
  pendingDeletions,
  selectedProfileId,
  error,
  busy,
  user = null,
  onOpenChild = ignore,
  onCreate,
  onOpenAccount = ignore,
  sketchGuideEnabled = false,
  onSketchGuideEnabled = ignore,
  onOpenNotifications = ignore,
  notificationsUnread = null,
  onOpenQuota = ignore,
  quota = null,
  quotaState = 'unavailable',
  onOpenGroups = ignore,
  groupInvitations = 0,
  appVersion = null,
  onSignOut = ignore,
}: Props): React.JSX.Element {
  const quotaCopy = quotaCardCopy(quota, quotaState);
  const quotaValue = quotaCopy.left !== null ? `${quotaCopy.left} còn lại` : quotaCopy.note;
  const email = user?.email?.trim() ?? '';

  return (
    <ScreenFrame title="Cài đặt" safeAreaEdges={['top', 'right', 'left']}>
      {error ? <Notice text={error} tone="error" /> : null}

      <TouchableOpacity
        accessibilityRole="button"
        accessibilityLabel={email ? `Tài khoản ${maskEmail(email)}. Tài khoản và bảo mật` : 'Tài khoản và bảo mật'}
        onPress={onOpenAccount}
        activeOpacity={0.86}
        style={styles.accountCard}
      >
        <View style={styles.accountAvatar}>
          {email
            ? <Text style={styles.accountInitial}>{email.slice(0, 1).toLocaleUpperCase('vi-VN')}</Text>
            : <Ionicons name="person" size={24} color={palette.actionText} accessible={false} />}
        </View>
        <View style={styles.accountCopy}>
          <Text numberOfLines={1} style={styles.accountEmail}>{email ? maskEmail(email) : 'Tài khoản phụ huynh'}</Text>
          <Text style={styles.accountHint}>Tài khoản và bảo mật</Text>
        </View>
        <Ionicons name="chevron-forward" size={20} color={palette.muted} accessible={false} />
      </TouchableOpacity>

      <View style={styles.section}>
        <Text accessibilityRole="header" style={styles.sectionTitle}>Hồ sơ của bé</Text>
        <View style={styles.profileListCard}>
          {profiles.map((profile) => (
            <ProfileChoice
              key={profile.profile_id}
              seed={profile.profile_id || profile.display_name}
              name={profile.display_name}
              age={formatAge(profile.age_months)}
              selected={selectedProfileId === profile.profile_id}
              pendingDeletion={isProfileDeletionPending(profile.profile_id, pendingDeletions)}
              onPress={() => onOpenChild(profile)}
            />
          ))}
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
      </View>

      <SettingsSection title="Gói và lượt video">
        <ListRow icon="videocam-outline" label="Lượt tạo video" value={quotaValue} onPress={onOpenQuota} />
      </SettingsSection>

      <SettingsSection title="Gia đình và trường">
        <ListRow
          icon="people-outline"
          label="Nhóm phụ huynh"
          value={groupInvitations > 0 ? `${groupInvitations} lời mời` : null}
          attention={groupInvitations > 0}
          onPress={onOpenGroups}
        />
      </SettingsSection>

      <SettingsSection title="Ứng dụng">
        <ListRow
          icon="notifications-outline"
          label="Thông báo"
          value={notificationsUnread ? `${notificationsUnread} chưa đọc` : null}
          attention={Boolean(notificationsUnread)}
          onPress={onOpenNotifications}
        />
        <SwitchRow
          icon="color-wand-outline"
          label="Gợi ý nét vẽ"
          spoken="Bật gợi ý nét vẽ trong phiên hiện tại"
          value={sketchGuideEnabled}
          onValueChange={onSketchGuideEnabled}
        />
      </SettingsSection>

      {/* FEAT-115 rev 3: sign-out is its own group at the end; the app version sits under it, last. */}
      <View style={styles.signOutGroup}>
        <ConfirmButton
          label="Đăng xuất"
          title="Đăng xuất khỏi tài khoản?"
          message="Bạn sẽ cần đăng nhập lại để dùng ứng dụng."
          confirmLabel="Đăng xuất"
          onConfirm={onSignOut}
        />
      </View>

      {appVersion ? <Text style={styles.version}>Phiên bản {appVersion}</Text> : null}
    </ScreenFrame>
  );
}

function ProfileChoice({ seed, name, age, selected, pendingDeletion, onPress }: {
  seed: string;
  name: string;
  age: string;
  selected: boolean;
  pendingDeletion: boolean;
  onPress: () => void;
}): React.JSX.Element {
  return (
    <TouchableOpacity
      accessibilityRole="button"
      accessibilityLabel={`Hồ sơ ${name}, ${age}${pendingDeletion ? ', đang chờ xóa' : ''}`}
      accessibilityState={{ selected }}
      onPress={onPress}
      activeOpacity={0.86}
      style={styles.profileChoice}
    >
      <View style={pendingDeletion && styles.disabledControl}>
        <ChildAvatar
          seed={seed}
          size={64}
          ringColor={selected ? palette.violet : palette.cardBorder}
          ringWidth={selected ? 3 : 2}
        />
      </View>
      <Text style={styles.profileName} numberOfLines={1}>{name}</Text>
      <Text style={styles.profileDetail}>{age}</Text>
    </TouchableOpacity>
  );
}

const styles = StyleSheet.create({
  accountCard: { minHeight: 76, paddingHorizontal: 14, borderRadius: radius.m, backgroundColor: palette.white, flexDirection: 'row', alignItems: 'center', gap: 12 },
  accountAvatar: { width: 48, height: 48, borderRadius: radius.full, backgroundColor: palette.violet, alignItems: 'center', justifyContent: 'center' },
  accountInitial: { color: palette.actionText, fontSize: 20, fontWeight: '800' },
  accountCopy: { flex: 1, minWidth: 0, gap: 2 },
  accountEmail: { color: palette.ink, fontSize: 15, lineHeight: 20, fontWeight: '800' },
  accountHint: { color: palette.muted, fontSize: 13, lineHeight: 18 },
  section: { gap: 8 },
  sectionTitle: { paddingHorizontal: 4, color: palette.muted, fontSize: 13, lineHeight: 18, fontWeight: '800' },
  profileListCard: { padding: 14, borderRadius: radius.m, backgroundColor: palette.white, flexDirection: 'row', flexWrap: 'wrap', columnGap: 16, rowGap: 12 },
  profileChoice: { minWidth: 76, maxWidth: 108, alignItems: 'center', gap: 4 },
  profileAvatar: { width: 64, height: 64, borderRadius: radius.full, backgroundColor: palette.lavender, alignItems: 'center', justifyContent: 'center' },
  profileAvatarSelected: { backgroundColor: palette.violet },
  addAvatar: { backgroundColor: palette.background, borderWidth: 2, borderColor: palette.line, borderStyle: 'dashed' },
  profileInitial: { color: palette.violet, fontSize: 26, fontWeight: '800' },
  profileInitialSelected: { color: palette.actionText },
  profileName: { color: palette.ink, fontSize: 15, lineHeight: 20, fontWeight: '700', textAlign: 'center' },
  profileDetail: { color: palette.muted, fontSize: 13, lineHeight: 18, textAlign: 'center' },
  disabledControl: { opacity: 0.55 },
  signOutGroup: { borderRadius: radius.m, backgroundColor: palette.white, overflow: 'hidden' },
  version: { color: palette.muted, fontSize: 13, lineHeight: 18, textAlign: 'center', paddingBottom: 18 },
});
