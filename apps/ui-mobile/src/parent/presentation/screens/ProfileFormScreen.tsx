import React, { useState } from 'react';
import { StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { Field, Notice, PrimaryButton, ScreenFrame, palette } from '../components/ui';
import type { ParentProfileViewV1 } from '../../domain/types';
import { CHILD_AGE_RANGE_MESSAGE, isSupportedChildAge } from '../../domain/profileRules';
import type { ProfileFieldMessages } from '../navigation/parentFlowV1';
import { toParentProfileMutationInput } from '../navigation/workflowTypes';
import type { ChildGenderDraft } from '../navigation/workflowTypes';

type ProfileFormInput = { displayName: string; ageMonths: number; interests: string };

type Props = {
  mode: 'create' | 'edit';
  profile?: ParentProfileViewV1 | null;
  busy: boolean;
  error: string;
  fieldErrors: ProfileFieldMessages;
  onCreate: (input: ProfileFormInput) => Promise<ParentProfileViewV1>;
  onUpdate: (input: ProfileFormInput) => Promise<ParentProfileViewV1>;
  onBack: () => void;
};

const GENDER_OPTIONS: { value: ChildGenderDraft; label: string }[] = [
  { value: 'boy', label: 'Bé trai' },
  { value: 'girl', label: 'Bé gái' },
  { value: 'prefer_not_to_say', label: 'Không muốn chia sẻ' },
];

export function ProfileFormScreen({ mode, profile = null, busy, error, fieldErrors, onCreate, onUpdate, onBack }: Props): React.JSX.Element {
  const [displayName, setDisplayName] = useState(profile?.display_name ?? '');
  const [ageMonths, setAgeMonths] = useState(profile ? String(profile.age_months) : '');
  const [interests, setInterests] = useState(profile?.interests_summary ?? '');
  const [childGender, setChildGender] = useState<ChildGenderDraft>('');
  const isCreate = mode === 'create';
  const parsedAge = Number(ageMonths);
  const ageValid = isSupportedChildAge(parsedAge);
  const submitDisabled = !displayName.trim() || !ageValid || busy;

  function submit(): void {
    if (submitDisabled) return;
    const input = toParentProfileMutationInput({ displayName, ageMonths: parsedAge, interests, childGender });
    if (isCreate) {
      void onCreate(input).catch(() => undefined);
    } else {
      void onUpdate(input).catch(() => undefined);
    }
  }

  return (
    <ScreenFrame
      title={isCreate ? 'Tạo hồ sơ của bé' : 'Chỉnh sửa hồ sơ'}
      onBack={onBack}
      backDisabled={busy}
      footer={<>
        {error ? <Notice text={error} tone="error" /> : null}
        <PrimaryButton label={isCreate ? 'Tạo hồ sơ' : 'Lưu thay đổi'} busy={busy} disabled={submitDisabled} onPress={submit} />
      </>}
    >
      <View style={styles.fieldsCard}>
        <View style={styles.fieldGroup}>
          <Field
            label="Tên hiển thị"
            value={displayName}
            onChangeText={setDisplayName} maxLength={120} showCount
            placeholder="Nhập tên hiển thị"
            autoCapitalize="words"
            returnKeyType="next"
          />
          {fieldErrors.display_name ? <Notice text={fieldErrors.display_name} tone="error" /> : null}
        </View>

        <View style={styles.fieldGroup}>
          <Field
            label="Tuổi (tháng)"
            value={ageMonths}
            onChangeText={setAgeMonths}
            keyboardType="number-pad"
            placeholder="Ví dụ: 48"
          />
          <Text style={styles.fieldHint}>
            {ageValid ? `Bé ${Math.floor(parsedAge / 12)} tuổi.` : 'Độ tuổi phù hợp: 36–71 tháng (3 đến dưới 6 tuổi).'}
          </Text>
          {ageMonths.trim().length > 0 && !ageValid ? <Notice text={CHILD_AGE_RANGE_MESSAGE} tone="warning" /> : null}
          {fieldErrors.age_months ? <Notice text={fieldErrors.age_months} tone="error" /> : null}
        </View>

        <View style={styles.fieldGroup}>
          <Field
            label="Sở thích"
            value={interests}
            onChangeText={setInterests} maxLength={2000} showCount
            placeholder="Ví dụ: vẽ, khủng long, vũ trụ"
            multiline
          />
          {fieldErrors.interests_summary ? <Notice text={fieldErrors.interests_summary} tone="error" /> : null}
        </View>

        <View style={styles.genderGroup}>
          <Text style={styles.fieldLabel}>Giới tính của trẻ (tùy chọn)</Text>
          <View style={styles.genderGrid}>
            {GENDER_OPTIONS.map((option) => (
              <GenderOption
                key={option.value}
                label={option.label}
                selected={childGender === option.value}
                onPress={() => setChildGender((current) => current === option.value ? '' : option.value)}
              />
            ))}
          </View>
          <Text style={styles.fieldHint}>Giới tính chỉ là bản nháp trên thiết bị, không dùng tạo câu chuyện.</Text>
        </View>
      </View>
    </ScreenFrame>
  );
}

function GenderOption({ label, selected, onPress }: { label: string; selected: boolean; onPress: () => void }): React.JSX.Element {
  return (
    <TouchableOpacity
      accessibilityRole="radio"
      accessibilityLabel={label}
      accessibilityState={{ checked: selected, selected }}
      onPress={onPress}
      activeOpacity={0.86}
      style={[styles.genderOption, selected && styles.genderOptionSelected]}
    >
      <View style={[styles.genderRadio, selected && styles.genderRadioSelected]}>
        {selected ? <View style={styles.genderRadioDot} /> : null}
      </View>
      <Text style={styles.genderOptionLabel}>{label}</Text>
    </TouchableOpacity>
  );
}

const styles = StyleSheet.create({
  fieldsCard: { padding: 16, gap: 16, borderRadius: 20, backgroundColor: palette.white, minWidth: 0 },
  fieldGroup: { gap: 6, minWidth: 0 },
  fieldHint: { color: palette.muted, fontSize: 13, lineHeight: 18, flexShrink: 1 },
  genderGroup: { gap: 6, minWidth: 0 },
  fieldLabel: { color: palette.ink, fontSize: 13, lineHeight: 18, fontWeight: '700', flexShrink: 1 },
  genderGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  genderOption: { flexGrow: 1, flexBasis: '48%', minWidth: 0, minHeight: 48, paddingHorizontal: 10, paddingVertical: 8, borderWidth: 2, borderColor: 'transparent', borderRadius: 12, backgroundColor: palette.background, flexDirection: 'row', alignItems: 'center', gap: 8 },
  genderOptionSelected: { borderColor: palette.violet, backgroundColor: palette.lavender },
  genderRadio: { width: 20, height: 20, borderRadius: 999, borderWidth: 2, borderColor: palette.fieldBorder, backgroundColor: palette.white, alignItems: 'center', justifyContent: 'center' },
  genderRadioSelected: { borderColor: palette.violet },
  genderRadioDot: { width: 10, height: 10, borderRadius: 999, backgroundColor: palette.violet },
  genderOptionLabel: { color: palette.ink, fontSize: 13, lineHeight: 18, fontWeight: '700', flex: 1, minWidth: 0, flexShrink: 1 },
});
