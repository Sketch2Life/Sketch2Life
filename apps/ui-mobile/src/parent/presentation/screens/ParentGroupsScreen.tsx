import React from 'react';
import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';
import { groupMembershipLabel, formatFamilyDate, type ParentGroupMembership } from '../../application/parentFamily';
import { CrayonBadge } from '../components/CrayonBadge';
import { Card, Notice, PrimaryButton, ScreenFrame, SecondaryButton, SectionTitle, TextButton, palette, radius, textSize } from '../components/ui';
import type { ParentGroupsState } from '../navigation/useParentGroups';

type Props = { groups: ParentGroupsState; onBack: () => void };

function GroupRow({ item, busy, locked, onAccept, onDecline }: {
  item: ParentGroupMembership;
  busy: boolean;
  /** Another answer is on its way: every button waits. */
  locked: boolean;
  onAccept: () => void;
  onDecline: () => void;
}): React.JSX.Element {
  const waiting = item.state === 'INVITED';
  const when = waiting
    ? (item.expires_at ? `Trả lời trước ${formatFamilyDate(item.expires_at)}` : `Mời ngày ${formatFamilyDate(item.invited_at)}`)
    : item.state === 'ACTIVE' ? `Tham gia ngày ${formatFamilyDate(item.accepted_at ?? item.invited_at)}` : `Mời ngày ${formatFamilyDate(item.invited_at)}`;
  return (
    <View style={styles.row}>
      <CrayonBadge seed={item.parent_group_id} icon={waiting ? 'mail-open-outline' : 'people-outline'} />
      <View style={styles.rowBody}>
        <Text style={styles.rowTitle}>Nhóm phụ huynh</Text>
        <Text style={[styles.rowState, waiting && styles.rowStateWaiting]}>{groupMembershipLabel(item.state)}</Text>
        {when.trim() ? <Text style={styles.rowWhen}>{when}</Text> : null}
        {waiting ? (
          <View style={styles.actions}>
            <View style={styles.actionMain}>
              <PrimaryButton label={busy ? 'Đang xử lý…' : 'Tham gia nhóm'} busy={busy} disabled={locked} onPress={onAccept} />
            </View>
            <TextButton label="Từ chối" disabled={locked} onPress={onDecline} />
          </View>
        ) : null}
      </View>
    </View>
  );
}

export function ParentGroupsScreen({ groups, onBack }: Props): React.JSX.Element {
  const waiting = groups.items.filter((item) => item.state === 'INVITED');
  const joined = groups.items.filter((item) => item.state === 'ACTIVE');
  const past = groups.items.filter((item) => !['INVITED', 'ACTIVE'].includes(item.state));
  const locked = Boolean(groups.busyId);
  const empty = groups.loaded && groups.items.length === 0 && !groups.error;
  const renderRows = (rows: ParentGroupMembership[]): React.JSX.Element => (
    <Card style={styles.card}>
      {rows.map((item, index) => (
        <View key={item.membership_id} style={index > 0 && styles.divider}>
          <GroupRow
            item={item}
            busy={groups.busyId === item.membership_id}
            locked={locked}
            onAccept={() => groups.accept(item.membership_id)}
            onDecline={() => groups.decline(item.membership_id)}
          />
        </View>
      ))}
    </Card>
  );

  return (
    <ScreenFrame title="Nhóm phụ huynh" onBack={onBack} safeAreaEdges={['top', 'right', 'left']}>
      {groups.error ? <Notice text={groups.error} tone="error" actionLabel="Thử lại" onAction={groups.reload} /> : null}

      {!groups.loaded && groups.loading ? (
        <View style={styles.center} accessibilityLabel="Đang tải nhóm" accessibilityRole="progressbar">
          <ActivityIndicator color={palette.violet} />
        </View>
      ) : null}

      {waiting.length > 0 ? (<><SectionTitle>Lời mời đang chờ</SectionTitle>{renderRows(waiting)}</>) : null}
      {joined.length > 0 ? (<><SectionTitle>Nhóm của bạn</SectionTitle>{renderRows(joined)}</>) : null}
      {past.length > 0 ? (<><SectionTitle>Đã qua</SectionTitle>{renderRows(past)}</>) : null}

      {empty ? (
        <Card style={styles.emptyCard}>
          <CrayonBadge seed="empty" icon="people-outline" size={64} />
          <Text style={styles.emptyTitle}>Bạn chưa ở nhóm nào</Text>
          <Text style={styles.emptyBody}>Khi nhà trường mời bạn vào một nhóm phụ huynh, lời mời sẽ hiện ở đây để bạn tham gia hoặc từ chối.</Text>
          <SecondaryButton label="Tải lại" disabled={groups.loading} onPress={groups.reload} />
        </Card>
      ) : null}
    </ScreenFrame>
  );
}

const styles = StyleSheet.create({
  card: { padding: 0, overflow: 'hidden', borderRadius: radius.m },
  row: { flexDirection: 'row', gap: 14, padding: 16, alignItems: 'flex-start' },
  rowBody: { flex: 1, minWidth: 0, gap: 3 },
  rowTitle: { color: palette.ink, fontSize: textSize.body + 1, fontWeight: '800', lineHeight: 22 },
  rowState: { color: palette.muted, fontSize: textSize.small, lineHeight: 18, fontWeight: '700' },
  rowStateWaiting: { color: palette.violetDeep },
  rowWhen: { color: palette.muted, fontSize: textSize.small, lineHeight: 18 },
  divider: { borderTopWidth: 1, borderTopColor: palette.line },
  actions: { marginTop: 10, gap: 4 },
  actionMain: { alignSelf: 'stretch' },
  center: { paddingVertical: 36, alignItems: 'center' },
  emptyCard: { alignItems: 'center', gap: 12, paddingVertical: 28, paddingHorizontal: 22 },
  emptyTitle: { color: palette.ink, fontSize: textSize.section, fontWeight: '800', textAlign: 'center' },
  emptyBody: { color: palette.muted, fontSize: textSize.body, lineHeight: 22, textAlign: 'center', maxWidth: 300 },
});
