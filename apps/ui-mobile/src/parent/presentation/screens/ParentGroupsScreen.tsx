import React, { useEffect, useState } from 'react';
import { ActivityIndicator, Image, Pressable, ScrollView, StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import {
  groupHasNoChild,
  groupIsForChild,
  groupMembershipLabel,
  formatFamilyDate,
  type ParentGroupMembership,
} from '../../application/parentFamily';
import type { LessonSummary } from '../../domain/types';
import { CrayonBadge } from '../components/CrayonBadge';
import { lessonPicture, pictureForText } from '../components/topicVisuals';
import { Card, ConfirmButton, Notice, PrimaryButton, ScreenFrame, SecondaryButton, SectionTitle, TextButton, palette, radius, textSize } from '../components/ui';
import type { ParentGroupsState } from '../navigation/useParentGroups';

/** FEAT-117: the parent's children, by id and name only. */
export type GroupChild = { profile_id: string; display_name: string };

type Props = {
  groups: ParentGroupsState;
  /** FEAT-117: the parent's children; groups are shown under the child they are for. */
  childProfiles: GroupChild[];
  childId: string | null;
  onChildChange: (profileId: string) => void;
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

/** FEAT-117: the names of the children a group is for, or a plain note when none is set. */
function childLine(item: ParentGroupMembership, childProfiles: GroupChild[]): string {
  const names = (item.child_profile_ids ?? [])
    .map((id) => childProfiles.find((child) => child.profile_id.toLowerCase() === id.toLowerCase())?.display_name)
    .filter((name): name is string => Boolean(name));
  if (names.length) return `Của bé ${names.join(', ')}`;
  return groupHasNoChild(item) ? 'Chưa gắn với bé nào' : '';
}

/** FEAT-117: one chip per child; the parent picks which children a group is for. */
function ChildPicker({ childProfiles, selected, disabled = false, onChange }: {
  childProfiles: GroupChild[];
  selected: string[];
  disabled?: boolean;
  onChange: (next: string[]) => void;
}): React.JSX.Element {
  const has = (id: string): boolean => selected.some((value) => value.toLowerCase() === id.toLowerCase());
  return (
    <View style={styles.chips}>
      {childProfiles.map((child) => {
        const on = has(child.profile_id);
        return (
          <Pressable
            key={child.profile_id}
            accessibilityRole="checkbox"
            accessibilityLabel={`Bé ${child.display_name}`}
            accessibilityState={{ checked: on, disabled }}
            disabled={disabled}
            onPress={() => onChange(on
              ? selected.filter((value) => value.toLowerCase() !== child.profile_id.toLowerCase())
              : [...selected, child.profile_id])}
            style={({ pressed }) => [styles.chip, on && styles.chipOn, pressed && styles.pressed]}
          >
            <Ionicons name={on ? 'checkmark-circle' : 'ellipse-outline'} size={18} color={on ? palette.actionText : palette.violet} accessible={false} />
            <Text style={[styles.chipText, on && styles.chipTextOn]} numberOfLines={1}>{child.display_name}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

/** FEAT-117: which child's groups are on screen. Shown only when the parent has more than one child. */
function ChildSwitch({ childProfiles, childId, onChange }: {
  childProfiles: GroupChild[];
  childId: string | null;
  onChange: (profileId: string) => void;
}): React.JSX.Element | null {
  if (childProfiles.length < 2) return null;
  return (
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.switchRow} accessibilityRole="tablist">
      {childProfiles.map((child) => {
        const on = child.profile_id === childId;
        return (
          <Pressable
            key={child.profile_id}
            accessibilityRole="tab"
            accessibilityLabel={`Nhóm của bé ${child.display_name}`}
            accessibilityState={{ selected: on }}
            onPress={() => onChange(child.profile_id)}
            style={({ pressed }) => [styles.switchTab, on && styles.switchTabOn, pressed && styles.pressed]}
          >
            <Text style={[styles.switchText, on && styles.switchTextOn]} numberOfLines={1}>{child.display_name}</Text>
          </Pressable>
        );
      })}
    </ScrollView>
  );
}

function InvitationRow({ item, busy, locked, childProfiles, childId, onAccept, onDecline }: {
  item: ParentGroupMembership;
  busy: boolean;
  /** Another answer is on its way: every button waits. */
  locked: boolean;
  childProfiles: GroupChild[];
  childId: string | null;
  onAccept: (profileIds: string[]) => void;
  onDecline: () => void;
}): React.JSX.Element {
  const school = schoolName(item);
  const headline = school ? `${school} mời bạn vào nhóm ${groupName(item)}` : `Bạn được mời vào nhóm ${groupName(item)}`;
  const when = item.expires_at ? `Trả lời trước ${formatFamilyDate(item.expires_at)}` : `Mời ngày ${formatFamilyDate(item.invited_at)}`;
  const facts = groupFacts(item);
  const initial = (item.child_profile_ids ?? []).length ? [...(item.child_profile_ids ?? [])] : childId ? [childId] : [];
  const [chosen, setChosen] = useState<string[]>(initial);
  const choose = childProfiles.length > 1;
  const picked = choose ? chosen : childProfiles.map((child) => child.profile_id);
  return (
    <View style={styles.row}>
      <CrayonBadge seed={item.parent_group_id} icon="mail-open-outline" />
      <View style={styles.rowBody}>
        <Text style={styles.rowTitle}>{headline}</Text>
        {facts.length ? <Text style={styles.rowMeta}>{facts.join(', ')}</Text> : null}
        {when.trim() ? <Text style={styles.rowWhen}>{when}</Text> : null}
        {choose ? (
          <View style={styles.pickBlock}>
            <Text style={styles.pickLabel}>Nhóm này dành cho bé nào?</Text>
            <ChildPicker childProfiles={childProfiles} selected={chosen} disabled={locked} onChange={setChosen} />
          </View>
        ) : null}
        <View style={styles.actions}>
          <View style={styles.actionMain}>
            <PrimaryButton
              label={busy ? 'Đang xử lý…' : choose && picked.length === 0 ? 'Chọn bé để tham gia' : 'Tham gia'}
              busy={busy}
              disabled={locked || (choose && picked.length === 0)}
              onPress={() => onAccept(picked)}
            />
          </View>
          <TextButton label="Từ chối" disabled={locked} onPress={onDecline} />
        </View>
      </View>
    </View>
  );
}

function JoinedRow({ item, childProfiles, onOpen }: { item: ParentGroupMembership; childProfiles: GroupChild[]; onOpen: () => void }): React.JSX.Element {
  const school = schoolName(item);
  const facts = groupFacts(item);
  const owner = childProfiles.length > 1 ? childLine(item, childProfiles) : '';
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
        {owner ? <Text style={[styles.rowMeta, groupHasNoChild(item) && styles.rowUnset]}>{owner}</Text> : null}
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

function GroupDetail({ item, groups, childProfiles, loadLessons, onOpenLesson, onOpenLibrary, onBack }: {
  item: ParentGroupMembership;
  groups: ParentGroupsState;
  childProfiles: GroupChild[];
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
  const saved = item.child_profile_ids ?? [];
  const [chosen, setChosen] = useState<string[]>(saved);
  useEffect(() => { setChosen(item.child_profile_ids ?? []); }, [item.membership_id, (item.child_profile_ids ?? []).join(',')]);
  const changed = [...chosen].map((id) => id.toLowerCase()).sort().join(',') !== [...saved].map((id) => id.toLowerCase()).sort().join(',');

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

      {childProfiles.length > 1 ? (
        <>
          <SectionTitle>Dành cho bé</SectionTitle>
          <Card style={styles.pickCard}>
            {saved.length === 0 ? <Text style={styles.rowMeta}>Nhóm này chưa gắn với bé nào, nên hiện ở mọi hồ sơ bé.</Text> : null}
            <ChildPicker childProfiles={childProfiles} selected={chosen} disabled={Boolean(groups.busyId)} onChange={setChosen} />
            {changed ? (
              <PrimaryButton
                label={busy ? 'Đang lưu…' : 'Lưu'}
                busy={busy}
                disabled={Boolean(groups.busyId)}
                onPress={() => groups.setChildren(item.membership_id, chosen)}
              />
            ) : null}
          </Card>
        </>
      ) : null}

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

export function ParentGroupsScreen({ groups, childProfiles, childId, onChildChange, onBack, loadLessons, onOpenLesson, onOpenLibrary }: Props): React.JSX.Element {
  const [openId, setOpenId] = useState<string | null>(null);
  // FEAT-117: with two or more childProfiles, only the groups of the child on screen (and groups not yet linked) show.
  const filterId = childProfiles.length > 1 ? childId : null;
  const visible = groups.items.filter((item) => groupIsForChild(item, filterId));
  const waiting = visible.filter((item) => item.state === 'INVITED');
  const joined = visible.filter((item) => item.state === 'ACTIVE');
  const past = visible.filter((item) => !['INVITED', 'ACTIVE'].includes(item.state));
  const locked = Boolean(groups.busyId);
  const empty = groups.loaded && visible.length === 0 && !groups.error;
  const childName = childProfiles.find((child) => child.profile_id === filterId)?.display_name ?? '';
  // After leaving, the group is no longer ACTIVE and the detail closes on its own.
  const open = groups.items.find((item) => item.membership_id === openId && item.state === 'ACTIVE') ?? null;

  if (open) {
    return <GroupDetail item={open} groups={groups} childProfiles={childProfiles} loadLessons={loadLessons} onOpenLesson={onOpenLesson} onOpenLibrary={onOpenLibrary} onBack={() => setOpenId(null)} />;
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
      <ChildSwitch childProfiles={childProfiles} childId={filterId} onChange={onChildChange} />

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
          childProfiles={childProfiles}
          childId={filterId}
          onAccept={(profileIds) => groups.acceptFor(item.membership_id, profileIds)}
          onDecline={() => groups.decline(item.membership_id)}
        />
      ))}</>) : null}
      {joined.length > 0 ? (<><SectionTitle>Nhóm của bạn</SectionTitle>{card(joined, (item) => (
        <JoinedRow item={item} childProfiles={childProfiles} onOpen={() => setOpenId(item.membership_id)} />
      ))}</>) : null}
      {past.length > 0 ? (<><SectionTitle>Đã qua</SectionTitle>{card(past, (item) => <PastRow item={item} />)}</>) : null}

      {empty ? (
        <Card style={styles.emptyCard}>
          <CrayonBadge seed="empty" icon="people-outline" size={64} />
          <Text style={styles.emptyTitle}>{childName ? `Bé ${childName} chưa ở nhóm nào` : 'Bạn chưa ở nhóm nào'}</Text>
          <Text style={styles.emptyBody}>
            {childName && groups.items.length > 0
              ? 'Các nhóm khác đang gắn với bé khác. Mở nhóm ở hồ sơ bé kia để gắn thêm bé này.'
              : 'Khi nhà trường mời bạn vào một nhóm phụ huynh, lời mời sẽ hiện ở đây.'}
          </Text>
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
  rowUnset: { color: palette.warning },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  chip: { flexDirection: 'row', alignItems: 'center', gap: 6, minHeight: 44, paddingHorizontal: 14, borderRadius: 999, borderWidth: 1.5, borderColor: palette.violet, backgroundColor: palette.white, maxWidth: '100%' },
  chipOn: { backgroundColor: palette.violet },
  chipText: { color: palette.violet, fontSize: textSize.body, fontWeight: '700', flexShrink: 1 },
  chipTextOn: { color: palette.actionText },
  pressed: { opacity: 0.84 },
  pickBlock: { marginTop: 10, gap: 8 },
  pickLabel: { color: palette.ink, fontSize: textSize.small, fontWeight: '700' },
  pickCard: { gap: 12 },
  switchRow: { gap: 8, paddingVertical: 2 },
  switchTab: { minHeight: 44, paddingHorizontal: 18, borderRadius: 999, justifyContent: 'center', backgroundColor: palette.lavender },
  switchTabOn: { backgroundColor: palette.violet },
  switchText: { color: palette.violetDeep, fontSize: textSize.body, fontWeight: '700' },
  switchTextOn: { color: palette.actionText },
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
