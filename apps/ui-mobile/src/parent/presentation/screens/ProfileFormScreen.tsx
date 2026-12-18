import React, { useState } from 'react';
import { ScrollView, StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { Field, Notice, PrimaryButton, ScreenFrame, palette, radius } from '../components/ui';
import { ChildAvatar } from '../components/ChildAvatar';
import { GenderSticker } from '../components/GenderSticker';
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

const QUICK_AGES = [3, 4, 5, 6, 7, 8, 9, 10] as const;

const INTEREST_SUGGESTIONS = [
  'Vẽ tranh',
  'Khủng long',
  'Động vật',
  'Vũ trụ',
  'Đại dương',
  'Cổ tích',
] as const;

const GENDER_OPTIONS: { value: ChildGenderDraft; label: string }[] = [
  { value: 'boy', label: 'Bé trai' },
  { value: 'girl', label: 'Bé gái' },
  { value: 'prefer_not_to_say', label: 'Không muốn chia sẻ' },
];

function parseInterestList(raw: string): string[] {
  return raw
    .split(',')
    .map((item) => item.trim())
    .filter((item) => item.length > 0);
}

function hasInterest(raw: string, candidate: string): boolean {
  const lower = candidate.toLowerCase();
  return parseInterestList(raw).some((item) => item.toLowerCase() === lower);
}

function toggleInterest(raw: string, candidate: string): string {
  const list = parseInterestList(raw);
  const lower = candidate.toLowerCase();
  if (list.some((item) => item.toLowerCase() === lower)) {
    return list.filter((item) => item.toLowerCase() !== lower).join(', ');
  }
  return [...list, candidate].join(', ');
}

export function ProfileFormScreen({ mode, profile = null, busy, error, fieldErrors, onCreate, onUpdate, onBack }: Props): React.JSX.Element {
  const [displayName, setDisplayName] = useState(profile?.display_name ?? '');
  const [ageMonths, setAgeMonths] = useState(profile ? String(profile.age_months) : '');
  const [interests, setInterests] = useState(profile?.interests_summary ?? '');
  const [childGender, setChildGender] = useState<ChildGenderDraft>('');
  const isCreate = mode === 'create';
  const parsedAge = Number(ageMonths);
  const ageValid = isSupportedChildAge(parsedAge);
  const submitDisabled = !displayName.trim() || !ageValid || busy;
  const trimmedName = displayName.trim();
  const previewName = trimmedName
    ? (/^bé\b/i.test(trimmedName) ? trimmedName : `Bé ${trimmedName}`)
    : (isCreate ? 'Hồ sơ bé mới' : 'Hồ sơ của bé');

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
      <View style={styles.avatarCard}>
        <ChildAvatar
          seed={trimmedName || profile?.profile_id || ''}
          size={52}
          ringColor={palette.white}
          ringWidth={2.5}
        />
        <View style={styles.avatarMeta}>
          <Text style={styles.avatarTitle} numberOfLines={1}>{previewName}</Text>
          <Text style={styles.avatarSub} numberOfLines={1}>
            {ageValid ? `${Math.floor(parsedAge / 12)} tuổi (${parsedAge} tháng)` : 'Độ tuổi 3–10 tuổi'}
          </Text>
        </View>
      </View>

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
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.chipRow}>
            {QUICK_AGES.map((age) => {
              const months = age * 12;
              const active = ageValid && parsedAge === months;
              return (
                <TouchableOpacity
                  key={age}
                  accessibilityRole="button"
                  accessibilityLabel={`${age} tuổi`}
                  accessibilityState={{ selected: active }}
                  activeOpacity={0.85}
                  onPress={() => setAgeMonths(String(months))}
                  style={[styles.ageChip, active && styles.ageChipActive]}
                >
                  <Text style={[styles.ageChipText, active && styles.ageChipTextActive]}>{age} tuổi</Text>
                </TouchableOpacity>
              );
            })}
          </ScrollView>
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
          />
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.chipRow}>
            {INTEREST_SUGGESTIONS.map((item) => {
              const active = hasInterest(interests, item);
              return (
                <TouchableOpacity
                  key={item}
                  accessibilityRole="button"
                  accessibilityLabel={`Sở thích ${item}`}
                  accessibilityState={{ selected: active }}
                  activeOpacity={0.85}
                  onPress={() => setInterests((current) => toggleInterest(current, item))}
                  style={[styles.interestChip, active && styles.interestChipActive]}
                >
                  <Ionicons
                    name={active ? 'checkmark' : 'add'}
                    size={14}
                    color={active ? palette.white : palette.violet}
                  />
                  <Text style={[styles.interestChipText, active && styles.interestChipTextActive]}>{item}</Text>
                </TouchableOpacity>
              );
            })}
          </ScrollView>
          {fieldErrors.interests_summary ? <Notice text={fieldErrors.interests_summary} tone="error" /> : null}
        </View>

        <View
          style={styles.genderGroup}
          accessibilityHint="Giới tính chỉ là bản nháp trên thiết bị, không dùng tạo câu chuyện."
        >
          <View style={styles.genderHeader}>
            <View style={styles.genderHeaderIcon}>
              <Ionicons name="people-outline" size={16} color={palette.violet} />
            </View>
            <Text style={styles.fieldLabel}>Giới tính của trẻ (tùy chọn)</Text>
          </View>
          <View style={styles.genderGrid}>
            {GENDER_OPTIONS.map((option) => (
              <GenderOption
                key={option.value}
                value={option.value}
                label={option.label}
                selected={childGender === option.value}
                onPress={() => setChildGender((current) => current === option.value ? '' : option.value)}
              />
            ))}
          </View>
        </View>
      </View>
    </ScreenFrame>
  );
}

const GENDER_THEMES: Record<
  Exclude<ChildGenderDraft, ''>,
  { idleBg: string; idleBorder: string; activeBg: string; accent: string }
> = {
  boy: { idleBg: '#EEF7FF', idleBorder: '#CFE7FF', activeBg: '#DCF0FF', accent: '#2E7CF6' },
  girl: { idleBg: '#FFF0F6', idleBorder: '#FFD1E4', activeBg: '#FFE0EE', accent: '#E84393' },
  prefer_not_to_say: { idleBg: '#FFF9E8', idleBorder: '#FFE4A3', activeBg: '#FFEFBD', accent: '#D9820B' },
};

function GenderOption({ value, label, selected, onPress }: { value: ChildGenderDraft; label: string; selected: boolean; onPress: () => void }): React.JSX.Element {
  const theme = value
    ? GENDER_THEMES[value]
    : { idleBg: palette.background, idleBorder: palette.cardBorder, activeBg: palette.lavender, accent: palette.violet };
  return (
    <TouchableOpacity
      accessibilityRole="radio"
      accessibilityLabel={label}
      accessibilityState={{ checked: selected, selected }}
      onPress={onPress}
      activeOpacity={0.86}
      style={[
        styles.genderOption,
        {
          backgroundColor: selected ? theme.activeBg : theme.idleBg,
          borderColor: selected ? theme.accent : theme.idleBorder,
        },
        selected && styles.genderOptionSelected,
      ]}
    >
      <View style={styles.genderRadioWrap}>
        <View
          style={[
            styles.genderRadio,
            { borderColor: selected ? theme.accent : theme.idleBorder },
            selected && { backgroundColor: theme.accent },
          ]}
        >
          {selected ? <View style={styles.genderRadioDot} /> : null}
        </View>
      </View>
      <GenderSticker value={value} size={56} />
      <Text style={[styles.genderOptionLabel, selected && { color: theme.accent }]}>{label}</Text>
    </TouchableOpacity>
  );
}

const styles = StyleSheet.create({
  avatarCard: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderRadius: radius.m,
    backgroundColor: palette.lavender,
    borderWidth: 1.5,
    borderColor: palette.cardBorder,
  },
  avatarMeta: { flex: 1, minWidth: 0, gap: 2 },
  avatarTitle: { color: palette.ink, fontSize: 17, lineHeight: 22, fontWeight: '800' },
  avatarSub: { color: palette.muted, fontSize: 13, lineHeight: 18 },
  fieldsCard: {
    padding: 14,
    gap: 12,
    borderRadius: 20,
    backgroundColor: palette.white,
    borderWidth: 1.5,
    borderColor: palette.cardBorder,
    shadowColor: palette.violetDeep,
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.06,
    shadowRadius: 10,
    elevation: 2,
    minWidth: 0,
  },
  fieldGroup: { gap: 6, minWidth: 0 },
  chipRow: { flexDirection: 'row', gap: 6, paddingVertical: 1 },
  ageChip: {
    minHeight: 34,
    borderRadius: radius.full,
    borderWidth: 1.5,
    borderColor: palette.lavenderDeep,
    backgroundColor: '#F8F4FF',
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 12,
  },
  ageChipActive: {
    backgroundColor: palette.violet,
    borderColor: palette.violetDeep,
  },
  ageChipText: { color: palette.violetDeep, fontSize: 13, lineHeight: 18, fontWeight: '700' },
  ageChipTextActive: { color: palette.white },
  interestChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingHorizontal: 11,
    paddingVertical: 6,
    borderRadius: radius.full,
    backgroundColor: '#F6F0FF',
    borderWidth: 1,
    borderColor: palette.lavenderDeep,
  },
  interestChipActive: {
    backgroundColor: palette.violet,
    borderColor: palette.violetDeep,
  },
  interestChipText: { color: palette.violetDeep, fontSize: 13, lineHeight: 18, fontWeight: '700' },
  interestChipTextActive: { color: palette.white },
  fieldHint: { color: palette.muted, fontSize: 13, lineHeight: 18, flexShrink: 1 },
  genderGroup: { gap: 8, width: '100%' },
  genderHeader: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  genderHeaderIcon: {
    width: 28,
    height: 28,
    borderRadius: radius.s,
    backgroundColor: palette.lavender,
    alignItems: 'center',
    justifyContent: 'center',
  },
  fieldLabel: { color: palette.ink, fontSize: 14, lineHeight: 19, fontWeight: '800', flexShrink: 1 },
  genderGrid: { flexDirection: 'row', gap: 8 },
  genderOption: {
    flexGrow: 1,
    flexBasis: '30%',
    minWidth: 0,
    minHeight: 112,
    paddingHorizontal: 6,
    paddingTop: 8,
    paddingBottom: 10,
    borderWidth: 1.5,
    borderColor: palette.cardBorder,
    borderRadius: radius.m,
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 4,
  },
  genderOptionSelected: { borderWidth: 2 },
  genderRadioWrap: { alignSelf: 'flex-end', paddingRight: 2 },
  genderRadio: { width: 18, height: 18, borderRadius: 999, borderWidth: 1.8, borderColor: palette.fieldBorder, backgroundColor: palette.white, alignItems: 'center', justifyContent: 'center' },
  genderRadioSelected: { borderColor: palette.violet, backgroundColor: palette.violet },
  genderRadioDot: { width: 7, height: 7, borderRadius: 999, backgroundColor: palette.white },
  genderOptionLabel: { color: palette.ink, fontSize: 13, lineHeight: 17, fontWeight: '800', textAlign: 'center' },
  genderOptionLabelSelected: { color: palette.violet },
});
