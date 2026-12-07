import React from 'react';
import { ActivityIndicator, Share, StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import {
  SHARE_FIELDS,
  formatShareDate,
  shareFieldLabel,
  shareStateLabel,
  type ShareGrant,
} from '../../application/parentShares';
import { CrayonBadge } from '../components/CrayonBadge';
import { Card, ConfirmButton, Notice, PrimaryButton, ScreenFrame, SecondaryButton, SectionTitle, palette, radius, textSize } from '../components/ui';
import type { ProfileSharesState } from '../navigation/useProfileShares';

type Props = { childName: string; shares: ProfileSharesState; onOpenLessons: () => void; onBack: () => void };

function FieldChip({ label, selected, onPress }: { label: string; selected: boolean; onPress: () => void }): React.JSX.Element {
  return (
    <TouchableOpacity
      accessibilityRole="checkbox"
      accessibilityLabel={label}
      accessibilityState={{ checked: selected }}
      onPress={onPress}
      activeOpacity={0.85}
      style={[styles.chip, selected && styles.chipOn]}
    >
      <Ionicons name={selected ? 'checkmark-circle' : 'ellipse-outline'} size={18} color={selected ? palette.actionText : palette.violetDeep} accessible={false} />
      <Text style={[styles.chipText, selected && styles.chipTextOn]}>{label}</Text>
    </TouchableOpacity>
  );
}

function CodeTicket({ value, onDone }: { value: string; onDone: () => void }): React.JSX.Element {
  return (
    <Card style={styles.ticket}>
      <Text style={styles.ticketTitle}>Mã mời cho giáo viên</Text>
      <Text selectable style={styles.ticketCode} accessibilityLabel={`Mã mời ${value}`}>{value}</Text>
      <Text style={styles.ticketHint}>Mã này chỉ hiện một lần. Hãy gửi cho giáo viên ngay; giáo viên nhập mã để nhận thông tin bạn đã chọn.</Text>
      <PrimaryButton label="Gửi mã cho giáo viên" onPress={() => { void Share.share({ message: value }); }} />
      <SecondaryButton label="Tôi đã lưu mã" onPress={onDone} />
    </Card>
  );
}

function GrantRow({ grant, locked, onRevoke }: { grant: ShareGrant; locked: boolean; onRevoke: () => void }): React.JSX.Element {
  const open = grant.state === 'INVITED' || grant.state === 'ACTIVE';
  const when = grant.state === 'INVITED'
    ? `Mã dùng được đến ${formatShareDate(grant.invitation_expires_at)}`
    : grant.state === 'ACTIVE'
      ? `Chia sẻ đến ${formatShareDate(grant.expires_at)}`
      : grant.revoked_at ? `Thu hồi ngày ${formatShareDate(grant.revoked_at)}` : `Tạo ngày ${formatShareDate(grant.created_at)}`;
  return (
    <View style={styles.row}>
      <CrayonBadge seed={grant.share_grant_id} icon={open ? 'share-social-outline' : 'time-outline'} />
      <View style={styles.rowBody}>
        <Text style={styles.rowTitle}>{shareStateLabel(grant.state)}</Text>
        <Text style={styles.rowFields}>{grant.granted_fields.map((field) => shareFieldLabel[field]).join(' · ')}</Text>
        {when.trim() ? <Text style={styles.rowWhen}>{when}</Text> : null}
        {open && !locked ? (
          <ConfirmButton
            label="Thu hồi chia sẻ"
            title="Thu hồi chia sẻ này?"
            message="Giáo viên sẽ không còn xem được thông tin của bé qua chia sẻ này."
            confirmLabel="Thu hồi"
            destructive
            onConfirm={onRevoke}
          />
        ) : null}
      </View>
    </View>
  );
}

export function ShareGrantsScreen({ childName, shares, onOpenLessons, onBack }: Props): React.JSX.Element {
  return (
    <ScreenFrame title="Chia sẻ với giáo viên" onBack={onBack} safeAreaEdges={['top', 'right', 'left']}>
      <ShareGrantsContent childName={childName} shares={shares} onOpenLessons={onOpenLessons} />
    </ScreenFrame>
  );
}

/** FEAT-115: the share codes and their state, without a frame, so the teacher screen can hold them. */
export function ShareGrantsContent({ childName, shares, onOpenLessons }: Omit<Props, 'onBack'>): React.JSX.Element {
  const open = shares.grants.filter((grant) => grant.state === 'INVITED' || grant.state === 'ACTIVE');
  const past = shares.grants.filter((grant) => grant.state !== 'INVITED' && grant.state !== 'ACTIVE');
  const empty = shares.loaded && shares.grants.length === 0 && !shares.error;
  const renderRows = (rows: ShareGrant[]): React.JSX.Element => (
    <Card style={styles.card}>
      {rows.map((grant, index) => (
        <View key={grant.share_grant_id} style={index > 0 && styles.divider}>
          <GrantRow grant={grant} locked={shares.busy} onRevoke={() => shares.revoke(grant.share_grant_id)} />
        </View>
      ))}
    </Card>
  );

  return (
    <>
      {shares.error ? <Notice text={shares.error} tone="error" actionLabel="Tải lại" onAction={shares.reload} /> : null}

      {shares.code ? <CodeTicket value={shares.code.value} onDone={shares.dismissCode} /> : null}

      <Card style={styles.card}>
        <View style={styles.formBody}>
          <Text style={styles.formTitle}>{`Chia sẻ thông tin của ${childName}`}</Text>
          <Text style={styles.formHint}>Chọn những gì giáo viên được xem. Bạn có thể thu hồi bất cứ lúc nào.</Text>
          <View style={styles.chips}>
            {SHARE_FIELDS.map((field) => (
              <FieldChip key={field} label={shareFieldLabel[field]} selected={shares.fields.includes(field)} onPress={() => shares.toggleField(field)} />
            ))}
          </View>
          <PrimaryButton
            label={shares.busy ? 'Đang tạo mã…' : 'Tạo mã mời'}
            busy={shares.busy}
            disabled={shares.busy || shares.fields.length === 0}
            onPress={shares.create}
          />
        </View>
      </Card>

      {!shares.loaded && shares.loading ? (
        <View style={styles.center} accessibilityLabel="Đang tải chia sẻ" accessibilityRole="progressbar"><ActivityIndicator color={palette.violet} /></View>
      ) : null}

      {open.length > 0 ? (<><SectionTitle>Đang mở</SectionTitle>{renderRows(open)}</>) : null}
      {past.length > 0 ? (<><SectionTitle>Đã qua</SectionTitle>{renderRows(past)}</>) : null}
      {empty ? <Text style={styles.emptyNote}>Bạn chưa chia sẻ hồ sơ của bé với giáo viên nào.</Text> : null}

      {shares.grants.some((grant) => grant.state !== 'INVITED') ? (
        <SecondaryButton label="Xem bài giáo viên đã dạy" onPress={onOpenLessons} />
      ) : null}
    </>
  );
}

const styles = StyleSheet.create({
  card: { padding: 0, overflow: 'hidden', borderRadius: radius.m },
  formBody: { padding: 16, gap: 12 },
  formTitle: { color: palette.ink, fontSize: textSize.section, fontWeight: '800' },
  formHint: { color: palette.muted, fontSize: textSize.body, lineHeight: 22 },
  chips: { gap: 8 },
  chip: { minHeight: 48, flexDirection: 'row', alignItems: 'center', gap: 10, paddingHorizontal: 14, borderRadius: radius.s, backgroundColor: palette.lavender },
  chipOn: { backgroundColor: palette.violet },
  chipText: { color: palette.violetDeep, fontSize: textSize.body, fontWeight: '700' },
  chipTextOn: { color: palette.actionText },
  ticket: { gap: 12, padding: 18, borderRadius: radius.m, borderWidth: 2, borderStyle: 'dashed', borderColor: palette.violet, backgroundColor: palette.white },
  ticketTitle: { color: palette.ink, fontSize: textSize.section, fontWeight: '800' },
  ticketCode: { color: palette.violetDeep, fontSize: 20, lineHeight: 30, fontWeight: '800', letterSpacing: 1, textAlign: 'center', paddingVertical: 10, borderRadius: radius.s, backgroundColor: palette.lavender },
  ticketHint: { color: palette.muted, fontSize: textSize.small, lineHeight: 19 },
  row: { flexDirection: 'row', gap: 14, padding: 16, alignItems: 'flex-start' },
  rowBody: { flex: 1, minWidth: 0, gap: 3 },
  rowTitle: { color: palette.ink, fontSize: textSize.body + 1, fontWeight: '800', lineHeight: 22 },
  rowFields: { color: palette.violetDeep, fontSize: textSize.small, lineHeight: 18, fontWeight: '700' },
  rowWhen: { color: palette.muted, fontSize: textSize.small, lineHeight: 18 },
  divider: { borderTopWidth: 1, borderTopColor: palette.line },
  center: { paddingVertical: 28, alignItems: 'center' },
  emptyNote: { color: palette.muted, fontSize: textSize.body, lineHeight: 22, textAlign: 'center', paddingVertical: 12 },
});
