import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import type { ParentCandidate, ParentSubjectRoleV1 } from '../../domain/types';
import { Card, Field, Notice, PrimaryButton, ScreenFrame, SecondaryButton, SectionTitle, palette } from '../components/ui';
import { SecondarySubjectRow } from './SecondarySubjectRow';

type Props = {
  candidate: ParentCandidate;
  subject: string;
  busy: boolean;
  error: string;
  onSubject: (value: string) => void;
  /** FEAT-087: other objects found in the drawing. Empty for drawings analysed earlier. */
  subjectRoles?: ReadonlyArray<ParentSubjectRoleV1>;
  onRenameSecondary?: (entityId: ParentSubjectRoleV1['entity_id'], label: string) => void;
  onToggleSecondary?: (entityId: ParentSubjectRoleV1['entity_id']) => void;
  onMakeMain?: (entityId: ParentSubjectRoleV1['entity_id']) => void;
  /** FEAT-093: two subjects are too close to call; the main one must be chosen first. */
  needsChoice?: boolean;
  onKeepMain?: () => void;
  onConfirm: () => void;
  onBack: () => void;
};

export function UnderstandingScreen(props: Props): React.JSX.Element {
  const confidence = Math.max(0, Math.min(100, Math.round(props.candidate.confidence * 100)));
  const others = (props.subjectRoles ?? []).filter((role) => role.role !== 'main');
  return (
    <ScreenFrame stage={1}
      title="Nhận diện tranh"
      onBack={props.onBack}
      footer={<>
        {props.error ? <Notice text={props.error} tone="error" /> : null}
        <PrimaryButton label="Xác nhận chủ thể" busy={props.busy} disabled={!props.subject.trim() || props.needsChoice === true} onPress={props.onConfirm} />
      </>}
    >
      <Card style={styles.candidateCard}>
        <View style={styles.resultHeader}>
          <View style={styles.resultIcon}>
            <Ionicons name="scan-outline" size={22} color={palette.violet} />
          </View>
          <View style={styles.resultCopy}>
            <SectionTitle>Chủ thể được nhận diện</SectionTitle>
          </View>
          <View accessible accessibilityLabel={`Độ tin cậy gợi ý ${confidence} phần trăm`} style={styles.confidenceBadge}>
            <Text style={styles.confidenceValue}>Tin cậy {confidence}%</Text>
          </View>
        </View>

        <Field
          label="Chủ thể trong tranh"
          value={props.subject}
          onChangeText={props.onSubject} maxLength={160} showCount
          placeholder="Ví dụ: một chú thỏ"
          returnKeyType="done"
        />

        <View style={styles.featureList}>
          <Text style={styles.featureTitle}>AI nhìn thấy</Text>
          {props.candidate.visible_features.map((feature, index) => (
            <View key={`${index}-${feature}`} style={styles.featureRow}>
              <View style={styles.featureDot} />
              <Text style={styles.featureText}>{feature}</Text>
            </View>
          ))}
          {props.candidate.visible_features.length === 0 ? (
            <Text style={styles.emptyFeatures}>Chưa có đặc điểm được cung cấp.</Text>
          ) : null}
        </View>
        <Notice text="AI gợi ý, bạn sửa được tên trước khi xác nhận." />
      </Card>
      {others.length > 0 ? (
        <Card style={styles.candidateCard}>
          <View style={styles.resultCopy}>
            <SectionTitle>Vật khác trong tranh</SectionTitle>
          </View>
          <Text style={styles.confidenceCaption}>Chỉ vật đang bật mới vào truyện.</Text>
          {others.map((role) => (
            <SecondarySubjectRow
              key={role.entity_id}
              role={role}
              onRename={(label) => props.onRenameSecondary?.(role.entity_id, label)}
              onToggle={() => props.onToggleSecondary?.(role.entity_id)}
              onMakeMain={() => props.onMakeMain?.(role.entity_id)}
            />
          ))}
        </Card>
      ) : null}
      {props.needsChoice ? (
        <Card style={styles.candidateCard}>
          <SectionTitle>Chọn nhân vật chính</SectionTitle>
          <Text style={styles.confidenceCaption}>
            Hai nhân vật nổi bật như nhau. Ai là nhân vật chính?
          </Text>
          <SecondaryButton
            label={`Giữ “${props.subject.trim() || 'chủ thể này'}” làm nhân vật chính`}
            onPress={() => props.onKeepMain?.()}
          />
          <Text style={styles.confidenceCaption}>Hoặc bấm “Đặt làm chủ thể chính” ở vật khác bên dưới.</Text>
        </Card>
      ) : null}
    </ScreenFrame>
  );
}

const styles = StyleSheet.create({
  candidateCard: { gap: 13 },
  resultHeader: { flexDirection: 'row', alignItems: 'center', gap: 10, minWidth: 0 },
  resultIcon: { width: 44, height: 44, borderRadius: 12, backgroundColor: palette.lavender, alignItems: 'center', justifyContent: 'center' },
  resultCopy: { flex: 1, minWidth: 0, gap: 3 },
  confidenceBadge: { minWidth: 48, height: 38, borderRadius: 12, paddingHorizontal: 7, backgroundColor: '#FFF2D0', alignItems: 'center', justifyContent: 'center' },
  confidenceValue: { color: '#7D5210', fontSize: 13, lineHeight: 18, fontWeight: '800' },
  confidenceCaption: { color: palette.muted, fontSize: 13, lineHeight: 18, marginTop: -8 },
  featureList: { gap: 8, padding: 12, borderRadius: 12, backgroundColor: '#F8F3FF' },
  featureTitle: { color: palette.ink, fontSize: 13, lineHeight: 18, fontWeight: '800' },
  featureRow: { flexDirection: 'row', alignItems: 'flex-start', gap: 8 },
  featureDot: { width: 6, height: 6, marginTop: 6, borderRadius: 999, backgroundColor: palette.violet },
  featureText: { flex: 1, color: palette.muted, fontSize: 13, lineHeight: 18 },
  emptyFeatures: { color: palette.muted, fontSize: 13, lineHeight: 18 },
});
