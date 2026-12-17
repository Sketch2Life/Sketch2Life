import React, { useEffect, useState } from 'react';
import { ActivityIndicator, Image, StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { groupMembershipLabel, formatFamilyDate, type ParentGroupMembership } from '../../application/parentFamily';
import type { LessonSummary } from '../../domain/types';
import { CrayonBadge } from '../components/CrayonBadge';
import { lessonPicture, pictureForText } from '../components/topicVisuals';
import { Card, ConfirmButton, Notice, PrimaryButton, ScreenFrame, SecondaryButton, SectionTitle, TextButton, palette, radius, textSize } from '../components/ui';
import type { ParentGroupsState } from '../navigation/useParentGroups';

type Props = {
  groups: ParentGroupsState;
  onBack: () => void;
  /** FEAT-115: the lessons the school shared with one joined group. */
  loadLessons: (parentGroupId: string) => Promise<LessonSummary[]>;
  onOpenLesson: (lessonId: string) => void;
  onOpenLibrary: () => void;
};

/** Older server answers carry no names: the screen still reads, with plain fallbacks. */
function groupName(item: ParentGroupMembership): string { return item.group_display_name?.trim() || 'Nhóm phụ huynh'; }
function schoolName(item: ParentGroupMembership): string { return item.organization_display_name?.trim() || ''; }

/** Counts only — no other parent is ever named or shown. */
function groupFacts(item: ParentGroupMembership): string[] {
  const facts: string[] = [];
  if (typeof item.member_count === 'number') facts.push(`${item.member_count} phụ huynh`);
  if (typeof item.shared_lesson_count === 'number') facts.push(`${item.shared_lesson_count} giáo án`);
  return facts;
}

function InvitationRow({ item, busy, locked, onAccept, onDecline }: {
  item: ParentGroupMembership;
  busy: boolean;
  /** Another answer is on its way: every button waits. */
  locked: boolean;
  onAccept: () => void;
  onDecline: () => void;
}): React.JSX.Element {
  const school = schoolName(item);
  const headline = school ? `${school} mời bạn vào nhóm ${groupName(item)}` : `Bạn được mời vào nhóm ${groupName(item)}`;
  const when = item.expires_at ? `Trả lời trước ${formatFamilyDate(item.expires_at)}` : `Mời ngày ${formatFamilyDate(item.invited_at)}`;
  const facts = groupFacts(item);
  return (
    <View style={styles.row}>
      <CrayonBadge seed={item.parent_group_id} icon="mail-open-outline" />
      <View style={styles.rowBody}>
        <Text style={styles.rowTitle}>{headline}</Text>
        {facts.length ? <Text style={styles.rowMeta}>{facts.join(', ')}</Text> : null}
        {when.trim() ? <Text style={styles.rowWhen}>{when}</Text> : null}
        <View style={styles.actions}>
          <View style={styles.actionMain}>
            <PrimaryButton label={busy ? 'Đang xử lý…' : 'Tham gia'} busy={busy} disabled={locked} onPress={onAccept} />
          </View>
          <TextButton label="Từ chối" disabled={locked} onPress={onDecline} />
        </View>
      </View>
    </View>
  );
}

function JoinedRow({ item, onOpen }: { item: ParentGroupMembership; onOpen: () => void }): React.JSX.Element {
  const school = schoolName(item);
  const facts = groupFacts(item);
  return (
    <TouchableOpacity
      accessibilityRole="button"
      accessibilityLabel={[groupName(item), school, ...facts].filter(Boolean).join(', ')}
      activeOpacity={0.86}
      onPress={onOpen}
      style={styles.row}
    >
      <CrayonBadge seed={item.parent_group_id} icon="people-outline" />
      <View style={styles.rowBody}>
        <Text style={styles.rowTitle}>{groupName(item)}</Text>
        {school ? <Text style={styles.rowSchool}>{school}</Text> : null}
        {facts.length ? <Text style={styles.rowMeta}>{facts.join(', ')}</Text> : null}
        <Text style={styles.rowWhen}>Tham gia ngày {formatFamilyDate(item.accepted_at ?? item.invited_at)}</Text>
      </View>
      <Ionicons name="chevron-forward" size={20} color={palette.muted} style={styles.chevron} />
    </TouchableOpacity>
  );
}

function PastRow({ item }: { item: ParentGroupMembership }): React.JSX.Element {
  return (
    <View style={styles.row}>
      <CrayonBadge seed={item.parent_group_id} icon="people-outline" />
      <View style={styles.rowBody}>
        <Text style={styles.rowTitle}>{groupName(item)}</Text>
        <Text style={styles.rowMeta}>{groupMembershipLabel(item.state)}</Text>
      </View>
    </View>
  );
}

function Stat({ icon, value, label }: { icon: React.ComponentProps<typeof Ionicons>['name']; value: string; label: string }): React.JSX.Element {
  return (
    <View style={styles.stat} accessible accessibilityLabel={`${value} ${label}`}>
      <Ionicons name={icon} size={18} color={palette.violetDeep} />
      <Text style={styles.statValue}>{value}</Text>
      <Text style={styles.statLabel}>{label}</Text>
    </View>
  );
}

function GroupDetail({ item, groups, loadLessons, onOpenLesson, onOpenLibrary, onBack }: {
  item: ParentGroupMembership;
  groups: ParentGroupsState;
  loadLessons: Props['loadLessons'];
  onOpenLesson: Props['onOpenLesson'];
  onOpenLibrary: () => void;
  onBack: () => void;
}): React.JSX.Element {
  const [lessons, setLessons] = useState<LessonSummary[] | null>(null);
  const [error, setError] = useState('');
  const [unsupported, setUnsupported] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const school = schoolName(item);
  const busy = groups.busyId === item.membership_id;

  useEffect(() => {
    let current = true;
    setLessons(null);
    setError('');
    setUnsupported(false);
    loadLessons(item.parent_group_id)
      .then((items) => { if (current) setLessons(items); })
      .catch((cause: unknown) => {
        if (!current) return;
        // A 404 will not go away on retry: this server has no list per group.
        if ((cause as { status?: number } | null)?.status === 404) setUnsupported(true);
        else setError('Chưa tải được giáo án của nhóm.');
      });
    return () => { current = false; };
  }, [item.parent_group_id, loadLessons, attempt]);

  return (
    <ScreenFrame title="Chi tiết nhóm" onBack={onBack} safeAreaEdges={['top', 'right', 'left']}>
      {groups.error ? <Notice text={groups.error} tone="error" /> : null}
      <Card style={styles.detailHead}>
        <CrayonBadge seed={item.parent_group_id} icon="people-outline" size={64} />
        <Text style={styles.detailName}>{groupName(item)}</Text>
        {school ? <Text style={styles.rowSchool}>{school}</Text> : null}
        <View style={styles.stats}>
          {typeof item.member_count === 'number' ? <Stat icon="people-outline" value={String(item.member_count)} label="phụ huynh" /> : null}
          {typeof item.shared_lesson_count === 'number' ? <Stat icon="book-outline" value={String(item.shared_lesson_count)} label="giáo án" /> : null}
          <Stat icon="calendar-outline" value={formatFamilyDate(item.accepted_at ?? item.invited_at)} label="ngày tham gia" />
        </View>
      </Card>

      <SectionTitle>Giáo án của nhóm</SectionTitle>
      {error ? <Notice text={error} tone="error" actionLabel="Thử lại" onAction={() => setAttempt((n) => n + 1)} /> : null}
      {unsupported ? (
        <Card style={styles.emptyCard}>
          <Text style={styles.emptyBody}>Chưa xem được giáo án theo từng nhóm. Giáo án được chia sẻ với bạn vẫn nằm trong Kho giáo án.</Text>
          <PrimaryButton label="Mở kho giáo án" onPress={onOpenLibrary} />
        </Card>
      ) : null}
      {lessons === null && !error && !unsupported ? (
        <View style={styles.center} accessibilityLabel="Đang tải giáo án" accessibilityRole="progressbar">
          <ActivityIndicator color={palette.violet} />
        </View>
      ) : null}
      {lessons && lessons.length === 0 ? (
        <Card style={styles.emptyCard}>
          <Text style={styles.emptyBody}>Nhà trường chưa chia sẻ giáo án nào cho nhóm này.</Text>
        </Card>
      ) : null}
      {lessons && lessons.length > 0 ? (
        <Card style={styles.card}>
          {lessons.map((lesson, index) => (
            <TouchableOpacity
              key={lesson.lesson_id}
              accessibilityRole="button"
              accessibilityLabel={lesson.title}
              activeOpacity={0.86}
              onPress={() => onOpenLesson(lesson.lesson_id)}
              style={[styles.lessonRow, index > 0 && styles.divider]}
            >
              <Image source={lessonPicture(lesson.title) ?? pictureForText(lesson.topic, lesson.title)} resizeMode="cover" style={styles.lessonPicture} accessible={false} />
              <Text style={styles.lessonTitle} numberOfLines={2}>{lesson.title}</Text>
              <Ionicons name="chevron-forward" size={20} color={palette.muted} />
            </TouchableOpacity>
          ))}
        </Card>
      ) : null}

      <View style={styles.leave}>
        {busy ? <ActivityIndicator color={palette.violet} /> : (
          <ConfirmButton
            label="Rời nhóm"
            title="Rời nhóm này?"
            message="Bạn sẽ không xem được giáo án của nhóm nữa. Muốn vào lại, nhà trường cần mời bạn lần nữa."
            confirmLabel="Rời nhóm"
            destructive
            onConfirm={() => groups.leave(item)}
          />
        )}
      </View>
    </ScreenFrame>
  );
}

export function ParentGroupsScreen({ groups, onBack, loadLessons, onOpenLesson, onOpenLibrary }: Props): React.JSX.Element {
  const [openId, setOpenId] = useState<string | null>(null);
  const waiting = groups.items.filter((item) => item.state === 'INVITED');
  const joined = groups.items.filter((item) => item.state === 'ACTIVE');
  const past = groups.items.filter((item) => !['INVITED', 'ACTIVE'].includes(item.state));
  const locked = Boolean(groups.busyId);
  const empty = groups.loaded && groups.items.length === 0 && !groups.error;
  // After leaving, the group is no longer ACTIVE and the detail closes on its own.
  const open = joined.find((item) => item.membership_id === openId) ?? null;

  if (open) {
    return <GroupDetail item={open} groups={groups} loadLessons={loadLessons} onOpenLesson={onOpenLesson} onOpenLibrary={onOpenLibrary} onBack={() => setOpenId(null)} />;
  }

  const card = (rows: ParentGroupMembership[], render: (item: ParentGroupMembership) => React.JSX.Element): React.JSX.Element => (
    <Card style={styles.card}>
      {rows.map((item, index) => (
        <View key={item.membership_id} style={index > 0 && styles.divider}>{render(item)}</View>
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

      {waiting.length > 0 ? (<><SectionTitle>Lời mời đang chờ</SectionTitle>{card(waiting, (item) => (
        <InvitationRow
          item={item}
          busy={groups.busyId === item.membership_id}
          locked={locked}
          onAccept={() => groups.accept(item.membership_id)}
          onDecline={() => groups.decline(item.membership_id)}
        />
      ))}</>) : null}
      {joined.length > 0 ? (<><SectionTitle>Nhóm của bạn</SectionTitle>{card(joined, (item) => (
        <JoinedRow item={item} onOpen={() => setOpenId(item.membership_id)} />
      ))}</>) : null}
      {past.length > 0 ? (<><SectionTitle>Đã qua</SectionTitle>{card(past, (item) => <PastRow item={item} />)}</>) : null}

      {empty ? (
        <Card style={styles.emptyCard}>
          <CrayonBadge seed="empty" icon="people-outline" size={64} />
          <Text style={styles.emptyTitle}>Bạn chưa ở nhóm nào</Text>
          <Text style={styles.emptyBody}>Khi nhà trường mời bạn vào một nhóm phụ huynh, lời mời sẽ hiện ở đây.</Text>
          <SecondaryButton label="Tải lại" disabled={groups.loading} onPress={groups.reload} />
        </Card>
      ) : null}
    </ScreenFrame>
  );
}

const styles = StyleSheet.create({
  card: { padding: 0, overflow: 'hidden', borderRadius: radius.m },
  row: { flexDirection: 'row', gap: 14, padding: 16, alignItems: 'flex-start', minHeight: 48 },
  rowBody: { flex: 1, minWidth: 0, gap: 3 },
  rowTitle: { color: palette.ink, fontSize: textSize.body + 1, fontWeight: '800', lineHeight: 22 },
  rowSchool: { color: palette.ink, fontSize: textSize.small, lineHeight: 18, fontWeight: '600' },
  rowMeta: { color: palette.muted, fontSize: textSize.small, lineHeight: 18, fontWeight: '700' },
  rowWhen: { color: palette.muted, fontSize: textSize.small, lineHeight: 18 },
  chevron: { alignSelf: 'center' },
  divider: { borderTopWidth: 1, borderTopColor: palette.line },
  actions: { marginTop: 10, gap: 4 },
  actionMain: { alignSelf: 'stretch' },
  center: { paddingVertical: 36, alignItems: 'center' },
  detailHead: { alignItems: 'center', gap: 6, paddingVertical: 22 },
  detailName: { color: palette.ink, fontSize: textSize.section, fontWeight: '800', textAlign: 'center' },
  stats: { flexDirection: 'row', gap: 10, marginTop: 10, alignSelf: 'stretch', justifyContent: 'center' },
  stat: { flex: 1, alignItems: 'center', gap: 2, paddingVertical: 10, borderRadius: radius.m, backgroundColor: palette.lavender },
  statValue: { color: palette.ink, fontSize: textSize.body + 1, fontWeight: '800' },
  statLabel: { color: palette.muted, fontSize: textSize.small },
  lessonRow: { flexDirection: 'row', alignItems: 'center', gap: 14, padding: 12, minHeight: 48 },
  lessonPicture: { width: 64, height: 64, borderRadius: radius.m },
  lessonTitle: { flex: 1, color: palette.ink, fontSize: textSize.body, fontWeight: '700', lineHeight: 21 },
  leave: { alignItems: 'center', paddingVertical: 20 },
  emptyCard: { alignItems: 'center', gap: 12, paddingVertical: 28, paddingHorizontal: 22 },
  emptyTitle: { color: palette.ink, fontSize: textSize.section, fontWeight: '800', textAlign: 'center' },
  emptyBody: { color: palette.muted, fontSize: textSize.body, lineHeight: 22, textAlign: 'center', maxWidth: 300 },
});
