import React, { useMemo } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import Svg, { Circle, Defs, Ellipse, LinearGradient as SvgGradient, Path, Rect, Stop } from 'react-native-svg';
import type { ParentCapabilityState } from '../../application/ports/ParentCapabilityPorts';
import { classifyNotificationInbox, notificationUnreadCountLabel } from '../../application/parentNotifications';
import type { ParentNotification } from '../../domain/types';
import { ScreenFrame } from '../components/ui';

type Props = {
  capability: ParentCapabilityState;
  items: ParentNotification[];
  unreadCount: number | null;
  loading: boolean;
  error: string;
  hasMore: boolean;
  onLoad: () => void;
  onLoadMore: () => void;
  onMarkRead: (notificationId: string) => void;
  onMarkAllRead: () => void;
  onBack: () => void;
};

type NotificationGroup = { key: string; label: string; items: ParentNotification[] };

export function NotificationsScreen(props: Props): React.JSX.Element {
  const notifications = useMemo(() => [...props.items].sort((a, b) => dateValue(b.created_at) - dateValue(a.created_at)), [props.items]);
  const groups = useMemo(() => groupByDay(notifications), [notifications]);
  const viewState = classifyNotificationInbox({
    available: props.capability.state === 'available',
    loading: props.loading,
    hasError: Boolean(props.error),
    itemCount: props.items.length,
  });

  return (
    <ScreenFrame
      title="Thông báo"
      onBack={props.onBack}
      safeAreaEdges={['top', 'right', 'left']}
      contentCentered={props.capability.state === 'unavailable'}
    >
          {props.capability.state === 'unavailable' ? (
            <View style={styles.centeredState}>
              <UnavailableInbox reason={props.capability.reason} />
            </View>
          ) : (
            <>
              {props.error ? <ErrorState message={props.error} onRetry={props.onLoad} loading={props.loading} /> : null}
              {viewState === 'loading' ? <LoadingState /> : null}
              {viewState === 'empty' ? <EmptyInbox /> : null}
              {props.unreadCount !== null && props.unreadCount > 0 ? (
                <View style={styles.inboxActions}>
                  <Text style={styles.unreadCount}>Chưa đọc {notificationUnreadCountLabel(props.unreadCount)}</Text>
                  <Pressable
                    accessibilityRole="button"
                    accessibilityLabel="Đánh dấu tất cả đã đọc"
                    accessibilityState={{ busy: props.loading, disabled: props.loading }}
                    disabled={props.loading}
                    onPress={props.onMarkAllRead}
                    style={({ pressed }) => [styles.markAllButton, pressed && styles.markReadPressed]}
                  >
                    <Text style={styles.markReadText}>Đánh dấu tất cả đã đọc</Text>
                  </Pressable>
                </View>
              ) : null}
              {notifications.length ? (
                <View style={styles.groups}>
                  {groups.map((group) => (
                    <View key={group.key} style={styles.group}>
                      <View style={styles.groupHeading}>
                        <Text style={styles.groupTitle}>{group.label}</Text>
                        <Text style={styles.groupCount}>{group.items.length} tin</Text>
                      </View>
                      {group.items.map((item) => (
                        <NotificationCard key={item.inbox_item_id} item={item} loading={props.loading} onMarkRead={props.onMarkRead} />
                      ))}
                    </View>
                  ))}
                </View>
              ) : null}
              {props.loading && props.items.length ? <LoadingFooter /> : null}
              {props.hasMore && notifications.length ? <LoadMoreButton loading={props.loading} onPress={props.onLoadMore} /> : null}
            </>
          )}
    </ScreenFrame>
  );
}

function UnavailableInbox({ reason }: { reason: Extract<ParentCapabilityState, { state: 'unavailable' }>['reason'] }): React.JSX.Element {
  const message = reason === 'route-not-in-be-handoff'
    ? 'Dịch vụ thông báo chưa được kết nối trong phiên bản hiện tại.'
    : 'Dịch vụ thông báo chưa được cấu hình cho tài khoản này.';

  return (
    <View style={styles.unavailableCard}>
      <View style={styles.unavailableIcon}>
        <Ionicons name="lock-closed" size={25} color="#7435D5" accessible={false} />
      </View>
      <Text style={styles.stateTitle}>Hộp thư chưa khả dụng</Text>
      <Text style={styles.stateCopy}>{message}</Text>
      <View style={styles.unavailableHint}>
        <Ionicons name="information-circle-outline" size={18} color="#684193" accessible={false} />
        <Text style={styles.unavailableHintText}>Chưa tải được, nên chưa biết có tin mới hay không.</Text>
      </View>
    </View>
  );
}

function EmptyInbox(): React.JSX.Element {
  return (
    <View style={styles.emptyState}>
      <EmptyInboxIllustration />
      <Text style={styles.stateTitle}>Chưa có thông báo nào</Text>
    </View>
  );
}

function EmptyInboxIllustration(): React.JSX.Element {
  return (
    <View style={styles.illustrationFrame}>
      <Svg width="100%" height="100%" viewBox="0 0 280 190" preserveAspectRatio="xMidYMid meet" accessible={false}>
        <Defs>
          <SvgGradient id="mailboxBody" x1="0" y1="0" x2="1" y2="1">
            <Stop offset="0" stopColor="#A45AF0" />
            <Stop offset="0.55" stopColor="#8138D6" />
            <Stop offset="1" stopColor="#6128B1" />
          </SvgGradient>
          <SvgGradient id="mailboxPost" x1="0" y1="0" x2="1" y2="0">
            <Stop offset="0" stopColor="#C9A4F7" />
            <Stop offset="0.5" stopColor="#A975E6" />
            <Stop offset="1" stopColor="#8750CC" />
          </SvgGradient>
          <SvgGradient id="birdBody" x1="0" y1="0" x2="1" y2="1">
            <Stop offset="0" stopColor="#8BDCF6" />
            <Stop offset="1" stopColor="#40B9E3" />
          </SvgGradient>
          <SvgGradient id="letter" x1="0" y1="0" x2="1" y2="1">
            <Stop offset="0" stopColor="#FFF8D8" />
            <Stop offset="1" stopColor="#FFE69A" />
          </SvgGradient>
        </Defs>
        <Circle cx="139" cy="93" r="85" fill="#F4EBFF" />
        <Path d="M20 132c0-8 7-14 15-14 3-11 19-13 25-3 10-2 17 5 17 13 0 7-6 12-14 12H34c-8 0-14-3-14-8Z" fill="#FFF" opacity="0.9" />
        <Path d="M209 120c0-7 6-12 13-12 3-9 17-10 22-2 8-2 14 4 14 11 0 6-5 10-12 10h-25c-7 0-12-3-12-7Z" fill="#FFF" opacity="0.8" />
        <Ellipse cx="143" cy="169" rx="74" ry="10" fill="#DCCAF2" opacity="0.65" />
        <Rect x="130" y="111" width="24" height="58" rx="10" fill="url(#mailboxPost)" />
        <Rect x="117" y="151" width="50" height="12" rx="6" fill="#9C70D1" />
        <Path d="M78 72c0-17 13-30 30-30h69c17 0 30 13 30 30v55c0 13-10 23-23 23h-83c-13 0-23-10-23-23V72Z" fill="url(#mailboxBody)" />
        <Path d="M180 43h-69c-17 0-30 13-30 30v8c0-13 12-23 27-23h74c12 0 22 9 24 21v-7c0-16-11-29-26-29Z" fill="#B981F4" opacity="0.6" />
        <Path d="M186 73h-70c-9 0-16 7-16 16v31c0 9 7 16 16 16h70c9 0 16-7 16-16V89c0-9-7-16-16-16Z" fill="#FDF9FF" />
        <Rect x="122" y="82" width="47" height="6" rx="3" fill="#D9C7EF" />
        <Path d="m108 99 43 29 43-29" fill="none" stroke="#D8C5EF" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round" />
        <Rect x="99" y="103" width="20" height="7" rx="3.5" fill="#FFCB4D" />
        <Circle cx="216" cy="61" r="20" fill="url(#birdBody)" />
        <Path d="M204 59c-12-11-22-7-25 1 8 7 15 9 24 6Z" fill="#9D70E5" />
        <Path d="M231 58 246 63 231 70Z" fill="#FFB844" />
        <Circle cx="222" cy="55" r="2.8" fill="#34234B" />
        <Path d="M211 74c5 5 11 5 16 0" fill="none" stroke="#2B96C0" strokeWidth="2.5" strokeLinecap="round" />
        <Path d="M198 87c-8 6-11 13-9 20m20-1 5 8m10-8-1 9" fill="none" stroke="#7E51C4" strokeWidth="3" strokeLinecap="round" />
        <Path d="m178 64 15-12 14 14-15 12Z" fill="url(#letter)" stroke="#E8C967" strokeWidth="2" />
        <Path d="m179 65 12 8 14-8" fill="none" stroke="#E8C967" strokeWidth="1.8" strokeLinejoin="round" />
        <Path d="M46 155c2-8 8-11 14-10 4-7 15-5 16 3 6 3 5 11-2 14H54c-6 0-9-3-8-7Z" fill="#A9D9B2" />
        <Path d="M63 155v-13m0 7-6-5m6 8 6-6" fill="none" stroke="#5A9F6B" strokeWidth="2.4" strokeLinecap="round" />
        <Circle cx="64" cy="137" r="4" fill="#FF8D9A" />
        <Circle cx="59" cy="140" r="3.3" fill="#FFB84D" />
        <Circle cx="69" cy="141" r="3.3" fill="#C794F3" />
        <Circle cx="219" cy="143" r="3" fill="#FFC84A" />
        <Path d="m219 137 1-5m4 8 4-3m-11 0-3-4" fill="none" stroke="#EBAE30" strokeWidth="2" strokeLinecap="round" />
        <Path d="m92 31 3-7m12 9 5-5m94 21 5-5" fill="none" stroke="#F7B83F" strokeWidth="3" strokeLinecap="round" />
        <Circle cx="89" cy="43" r="3" fill="#E4C7FF" />
      </Svg>
    </View>
  );
}

function NotificationCard({ item, loading, onMarkRead }: { item: ParentNotification; loading: boolean; onMarkRead: (id: string) => void }): React.JSX.Element {
  const unread = !item.read_at;

  return (
    <View style={[styles.notificationCard, unread ? styles.unreadCard : styles.readCard]}>
      <View style={styles.notificationIcon}>
        <Ionicons name="notifications-outline" size={21} color="#7041B7" accessible={false} />
      </View>
      <View style={styles.notificationCopy}>
        <View style={styles.notificationMeta}>
          <Text style={styles.notificationKind}>{unread ? 'Thông báo mới' : 'Thông báo'}</Text>
          <View style={styles.timeAndUnread}>
            <Text style={styles.notificationTime}>{formatTime(item.created_at)}</Text>
            {unread ? <View accessibilityLabel="Chưa đọc" style={styles.unreadDot} /> : null}
          </View>
        </View>
        <Text style={styles.notificationTitle}>Bạn có một cập nhật mới trong ứng dụng.</Text>
        {unread ? (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Đánh dấu đã đọc"
            accessibilityState={{ disabled: loading }}
            disabled={loading}
            onPress={() => onMarkRead(item.inbox_item_id)}
            style={({ pressed }) => [styles.markReadButton, pressed && styles.markReadPressed]}
          >
            <Ionicons name="checkmark-circle-outline" size={16} color="#7435D5" accessible={false} />
            <Text style={styles.markReadText}>Đánh dấu đã đọc</Text>
          </Pressable>
        ) : null}
      </View>
    </View>
  );
}

function ErrorState({ message, onRetry, loading }: { message: string; onRetry: () => void; loading: boolean }): React.JSX.Element {
  return (
    <View accessibilityRole="alert" style={styles.errorCard}>
      <View style={styles.errorIcon}><Ionicons name="alert-circle" size={19} color="#A83D63" accessible={false} /></View>
      <View style={styles.errorCopy}>
        <Text style={styles.errorTitle}>Chưa tải được thông báo</Text>
        <Text style={styles.errorText}>{message}</Text>
        <Pressable accessibilityRole="button" accessibilityLabel="Thử tải lại thông báo" disabled={loading} onPress={onRetry} style={styles.retryButton}>
          {loading ? <ActivityIndicator size="small" color="#7435D5" /> : <Ionicons name="refresh" size={16} color="#7435D5" accessible={false} />}
          <Text style={styles.retryText}>Thử tải lại</Text>
        </Pressable>
      </View>
    </View>
  );
}

function LoadingState(): React.JSX.Element {
  return (
    <View accessibilityRole="progressbar" style={styles.loadingCard}>
      <ActivityIndicator size="small" color="#7435D5" />
      <Text style={styles.loadingText}>Đang tải hộp thư…</Text>
    </View>
  );
}

function LoadingFooter(): React.JSX.Element {
  return <View style={styles.loadingFooter}><ActivityIndicator size="small" color="#7435D5" /><Text style={styles.loadingText}>Đang cập nhật…</Text></View>;
}

function LoadMoreButton({ loading, onPress }: { loading: boolean; onPress: () => void }): React.JSX.Element {
  return (
    <Pressable accessibilityRole="button" accessibilityLabel="Xem thêm thông báo" accessibilityState={{ busy: loading, disabled: loading }} disabled={loading} onPress={onPress} style={({ pressed }) => [styles.loadMoreButton, pressed && styles.loadMorePressed]}>
      {loading ? <ActivityIndicator size="small" color="#7435D5" /> : null}
      <Text style={styles.loadMoreText}>{loading ? 'Đang tải…' : 'Xem thêm thông báo'}</Text>
      {!loading ? <Ionicons name="chevron-down" size={17} color="#7435D5" accessible={false} /> : null}
    </Pressable>
  );
}

function groupByDay(items: ParentNotification[]): NotificationGroup[] {
  const byDay = new Map<string, NotificationGroup>();
  items.forEach((item) => {
    const date = new Date(item.created_at);
    const key = Number.isNaN(date.getTime()) ? 'unknown' : `${date.getFullYear()}-${date.getMonth()}-${date.getDate()}`;
    const group = byDay.get(key) ?? { key, label: dateLabel(date), items: [] };
    group.items.push(item);
    byDay.set(key, group);
  });
  return [...byDay.values()];
}

function dateLabel(date: Date): string {
  if (Number.isNaN(date.getTime())) return 'Ngày khác';
  const today = new Date();
  const todayStart = new Date(today.getFullYear(), today.getMonth(), today.getDate()).getTime();
  const dateStart = new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
  const daysAgo = Math.round((todayStart - dateStart) / 86_400_000);
  if (daysAgo === 0) return 'Hôm nay';
  if (daysAgo === 1) return 'Hôm qua';
  return date.toLocaleDateString('vi-VN', { day: 'numeric', month: 'long' });
}

function dateValue(value: string): number {
  const timestamp = new Date(value).getTime();
  return Number.isNaN(timestamp) ? 0 : timestamp;
}

function formatTime(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? '' : date.toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' });
}

const styles = StyleSheet.create({
  centeredState: { flexGrow: 1, minHeight: 280, justifyContent: 'center', paddingVertical: 16 },
  inboxActions: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8, minHeight: 48 },
  unreadCount: { color: '#5B2B89', fontSize: 13, lineHeight: 18, fontWeight: '800' },
  markAllButton: { minHeight: 48, justifyContent: 'center', paddingHorizontal: 8, borderRadius: 12 },
  groups: { gap: 17 },
  group: { gap: 9 },
  groupHeading: { minHeight: 25, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: 2 },
  groupTitle: { color: '#382052', fontSize: 16, lineHeight: 21, fontWeight: '800' },
  groupCount: { color: '#8A7D95', fontSize: 13, lineHeight: 18, fontWeight: '600' },
  notificationCard: { flexDirection: 'row', alignItems: 'flex-start', gap: 11, padding: 13, borderRadius: 20, borderWidth: 1 },
  readCard: { backgroundColor: '#FFFEFF', borderColor: '#F0E8F5' },
  unreadCard: { backgroundColor: '#F7F1FF', borderColor: '#E8D9F8' },
  notificationIcon: { width: 42, height: 42, borderRadius: 12, backgroundColor: '#EEE4FF', alignItems: 'center', justifyContent: 'center', marginTop: 1 },
  notificationCopy: { flex: 1, minWidth: 0 },
  notificationMeta: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8, minWidth: 0 },
  notificationKind: { color: '#7041B7', fontSize: 13, lineHeight: 18, fontWeight: '800' },
  timeAndUnread: { flexDirection: 'row', alignItems: 'center', gap: 7, flexShrink: 0 },
  notificationTime: { color: '#8A7D95', fontSize: 13, lineHeight: 18, fontWeight: '600' },
  unreadDot: { width: 8, height: 8, borderRadius: 999, backgroundColor: '#8B3FE8' },
  notificationTitle: { marginTop: 6, color: '#352047', fontSize: 14, lineHeight: 20, fontWeight: '700', flexShrink: 1 },
  markReadButton: { alignSelf: 'flex-start', flexDirection: 'row', alignItems: 'center', gap: 6, minHeight: 48, marginTop: 4, paddingHorizontal: 8, borderRadius: 12 },
  markReadPressed: { backgroundColor: '#EEE3FC' },
  markReadText: { color: '#7435D5', fontSize: 13, lineHeight: 18, fontWeight: '700' },
  unavailableCard: { width: '100%', alignItems: 'center', paddingHorizontal: 20, paddingTop: 26, paddingBottom: 22, borderRadius: 20, backgroundColor: '#FFFEFF', borderWidth: 1, borderColor: '#EEE5F4' },
  unavailableIcon: { width: 58, height: 58, borderRadius: 20, backgroundColor: '#F1E7FF', alignItems: 'center', justifyContent: 'center', marginBottom: 14 },
  stateTitle: { color: '#281451', fontSize: 19, lineHeight: 25, fontWeight: '800', textAlign: 'center' },
  stateCopy: { maxWidth: 330, marginTop: 6, color: '#74677D', fontSize: 13, lineHeight: 19, textAlign: 'center', flexShrink: 1 },
  unavailableHint: { width: '100%', flexDirection: 'row', alignItems: 'flex-start', gap: 8, marginTop: 18, padding: 12, borderRadius: 12, backgroundColor: '#F4EEFC' },
  unavailableHintText: { flex: 1, color: '#5C4374', fontSize: 13, lineHeight: 18, flexShrink: 1 },
  emptyState: { flexGrow: 1, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 14, paddingTop: 6, paddingBottom: 18 },
  illustrationFrame: { width: '100%', maxWidth: 280, height: 190, marginBottom: 7 },
  errorCard: { flexDirection: 'row', alignItems: 'flex-start', gap: 10, padding: 13, borderRadius: 20, backgroundColor: '#FFF1F5', borderWidth: 1, borderColor: '#F1D6E0' },
  errorIcon: { width: 30, height: 30, borderRadius: 12, backgroundColor: '#FFE3EC', alignItems: 'center', justifyContent: 'center' },
  errorCopy: { flex: 1, minWidth: 0, gap: 3 },
  errorTitle: { color: '#672A45', fontSize: 13, lineHeight: 18, fontWeight: '800' },
  errorText: { color: '#704B5B', fontSize: 13, lineHeight: 18, flexShrink: 1 },
  retryButton: { minHeight: 48, flexDirection: 'row', alignItems: 'center', alignSelf: 'flex-start', gap: 6, paddingHorizontal: 8 },
  retryText: { color: '#7435D5', fontSize: 13, lineHeight: 18, fontWeight: '800' },
  loadingCard: { minHeight: 88, flexDirection: 'row', justifyContent: 'center', alignItems: 'center', gap: 10, borderRadius: 20, backgroundColor: '#FFFEFF', borderWidth: 1, borderColor: '#F0E8F5' },
  loadingFooter: { minHeight: 48, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 9 },
  loadingText: { color: '#74677D', fontSize: 13, lineHeight: 18 },
  loadMoreButton: { minHeight: 48, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 7, borderRadius: 12, backgroundColor: '#F1E7FF' },
  loadMorePressed: { opacity: 0.82 },
  loadMoreText: { color: '#5B2B89', fontSize: 13, lineHeight: 18, fontWeight: '800' },
});
