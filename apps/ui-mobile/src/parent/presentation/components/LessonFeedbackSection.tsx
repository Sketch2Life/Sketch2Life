import React from 'react';
import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';
import { FEEDBACK_MAX_CHARS, formatFamilyDate } from '../../application/parentFamily';
import type { LessonFeedbackState } from '../navigation/useLessonFeedback';
import { CrayonBadge } from './CrayonBadge';
import { Field, Notice, PrimaryButton, palette, radius, textSize } from './ui';

/**
 * The conversation about one lesson. What the parent wrote sits on the right in lavender; what the teacher answered sits
 * on the left under a crayon badge. Nothing is shown to a teacher until the parent sends it.
 */
export function LessonFeedbackSection({ state }: { state: LessonFeedbackState }): React.JSX.Element {
  const hasSent = state.feedback !== null;
  const remaining = FEEDBACK_MAX_CHARS - state.draft.length;
  return (
    <View style={styles.wrap}>
      <Text accessibilityRole="header" style={styles.title}>Phản hồi cho giáo viên</Text>

      {state.error ? <Notice text={state.error} tone="error" actionLabel="Thử lại" onAction={state.reload} /> : null}

      {state.loading && !hasSent && !state.draft ? (
        <View style={styles.loading} accessibilityRole="progressbar" accessibilityLabel="Đang tải phản hồi">
          <ActivityIndicator color={palette.violet} />
        </View>
      ) : null}

      {hasSent ? (
        <View style={styles.thread}>
          <View style={styles.mine}>
            <Text style={styles.mineText}>{state.feedback!.feedback_text}</Text>
            <Text style={styles.mineMeta}>Bạn gửi ngày {formatFamilyDate(state.feedback!.updated_at)}</Text>
          </View>
          {state.replies.map((reply) => (
            <View key={reply.reply_id} style={styles.theirsRow}>
              <CrayonBadge seed="teacher" icon="school-outline" size={34} />
              <View style={styles.theirs}>
                <Text style={styles.theirsText}>{reply.reply_text}</Text>
                <Text style={styles.theirsMeta}>Giáo viên trả lời ngày {formatFamilyDate(reply.created_at)}</Text>
              </View>
            </View>
          ))}
          {state.feedback!.reply_count === 0 ? <Text style={styles.quiet}>Giáo viên chưa trả lời.</Text> : null}
        </View>
      ) : null}

      <Field
        label={hasSent ? 'Sửa phản hồi' : 'Bạn thấy bài học này thế nào?'}
        value={state.draft}
        onChangeText={state.setDraft}
        multiline
        placeholder="Bé thích phần nào, phần nào còn khó…"
        textAlignVertical="top"
        accessibilityHint={`Tối đa ${FEEDBACK_MAX_CHARS} ký tự`}
      />
      <Text style={[styles.counter, remaining < 0 && styles.counterOver]} accessibilityLiveRegion="polite">
        {remaining < 0 ? `Quá ${-remaining} ký tự` : `Còn ${remaining} ký tự`}
      </Text>
      {state.sent ? <Notice text="Đã gửi phản hồi cho giáo viên." tone="success" /> : null}
      <PrimaryButton
        label={state.saving ? 'Đang gửi…' : hasSent ? 'Cập nhật phản hồi' : 'Gửi phản hồi'}
        busy={state.saving}
        disabled={!state.canSend}
        onPress={state.send}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: 10, paddingTop: 6 },
  title: { color: palette.ink, fontSize: textSize.section, fontWeight: '800' },
  loading: { paddingVertical: 10, alignItems: 'center' },
  thread: { gap: 10 },
  mine: { alignSelf: 'flex-end', maxWidth: '88%', gap: 4, padding: 12, backgroundColor: palette.lavender, borderRadius: radius.m, borderBottomRightRadius: radius.s },
  mineText: { color: palette.ink, fontSize: textSize.body, lineHeight: 22 },
  mineMeta: { color: palette.violetDeep, fontSize: textSize.small },
  theirsRow: { flexDirection: 'row', gap: 8, alignItems: 'flex-end', maxWidth: '92%' },
  theirs: { flexShrink: 1, gap: 4, padding: 12, backgroundColor: palette.white, borderWidth: 1.2, borderColor: palette.line, borderRadius: radius.m, borderBottomLeftRadius: radius.s },
  theirsText: { color: palette.ink, fontSize: textSize.body, lineHeight: 22 },
  theirsMeta: { color: palette.muted, fontSize: textSize.small },
  quiet: { color: palette.muted, fontSize: textSize.small, paddingLeft: 4 },
  counter: { alignSelf: 'flex-end', color: palette.muted, fontSize: textSize.small },
  counterOver: { color: palette.error, fontWeight: '800' },
});
