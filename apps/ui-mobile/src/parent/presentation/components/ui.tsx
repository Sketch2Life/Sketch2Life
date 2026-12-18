import React, { type PropsWithChildren, useState } from 'react';
import { ActivityIndicator, Modal, ScrollView, StyleSheet, Switch, Text, TextInput, TouchableOpacity, View, type TextInputProps } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { SafeAreaView, type Edge } from 'react-native-safe-area-context';
import { useScreenBack } from './useHardwareBack';

export const palette = {
  ink: '#281451',
  muted: '#70667C',
  violet: '#7435D5',
  violetDeep: '#54239A',
  lavender: '#F1E7FF',
  lavenderWash: '#EFE7FF',
  lavenderDeep: '#D8C2F8',
  cardBorder: '#F0E6FA',
  background: '#FFFAF6',
  white: '#FFFFFF',
  line: '#EDE4F5',
  fieldBorder: '#8F7BB5',
  sun: '#FFC84D',
  sunDeep: '#D99B16',
  sunGlow: '#FFE499',
  skySoft: '#E6F4FD',
  skyInk: '#12647A',
  leafSoft: '#DDF5EB',
  leafBorder: '#6AD4A8',
  idle: '#CDBBEA',
  action: '#7435D5',
  actionText: '#FFFFFF',
  dangerFill: '#A93222',
  disabledSurface: '#E9E3EF',
  disabledText: '#5C5368',
  success: '#1B5E3C',
  successSoft: '#E4F5EB',
  warning: '#664700',
  warningSoft: '#FFF3D6',
  error: '#7A2416',
  errorSoft: '#FFE9E4',
  focus: '#3D1A78',
};

/** Three radii and four text sizes; only the bottom bar labels are smaller. */
export const radius = { s: 12, m: 20, full: 999 } as const;
export const textSize = { title: 24, section: 18, body: 15, small: 13 } as const;

/** Shared scrolling surface: keep content still at the scroll boundaries on iOS and Android. */
export function ScreenScrollView(props: React.ComponentProps<typeof ScrollView>): React.JSX.Element {
  return <ScrollView {...props} bounces={false} overScrollMode="never" />;
}

const touchTargets = {
  minimum: 48,
  primary: 52,
  navigation: 52,
} as const;

const focusWidth = 3;

const contrastPairs = [
  { name: 'Body text on cream', foreground: palette.ink, background: palette.background, minimumRatio: 4.5 },
  { name: 'Body text on card', foreground: palette.ink, background: palette.white, minimumRatio: 4.5 },
  { name: 'Body text on lavender', foreground: palette.ink, background: palette.lavender, minimumRatio: 4.5 },
  { name: 'Secondary copy on cream', foreground: palette.muted, background: palette.background, minimumRatio: 4.5 },
  { name: 'Secondary copy on card', foreground: palette.muted, background: palette.white, minimumRatio: 4.5 },
  { name: 'Primary button label', foreground: palette.actionText, background: palette.action, minimumRatio: 4.5 },
  { name: 'Soft button label', foreground: palette.violetDeep, background: palette.lavender, minimumRatio: 4.5 },
  { name: 'Action text on cream', foreground: palette.violet, background: palette.background, minimumRatio: 4.5 },
  { name: 'Action text on card', foreground: palette.violet, background: palette.white, minimumRatio: 4.5 },
  { name: 'Destructive button label', foreground: palette.actionText, background: palette.dangerFill, minimumRatio: 4.5 },
  { name: 'Disabled control label', foreground: palette.disabledText, background: palette.disabledSurface, minimumRatio: 4.5 },
  { name: 'Success text and icon', foreground: palette.success, background: palette.successSoft, minimumRatio: 4.5 },
  { name: 'Warning text and icon', foreground: palette.warning, background: palette.warningSoft, minimumRatio: 4.5 },
  { name: 'Error text and icon', foreground: palette.error, background: palette.errorSoft, minimumRatio: 4.5 },
  { name: 'Error helper text on card', foreground: palette.error, background: palette.white, minimumRatio: 4.5 },
  { name: 'Error text on cream', foreground: palette.error, background: palette.background, minimumRatio: 4.5 },
  { name: 'Field border on card', foreground: palette.fieldBorder, background: palette.white, minimumRatio: 3 },
  { name: 'Selected mark on lavender', foreground: palette.violet, background: palette.lavender, minimumRatio: 3 },
  { name: 'Focus ring on cream', foreground: palette.focus, background: palette.background, minimumRatio: 3 },
  { name: 'Focus ring on card', foreground: palette.focus, background: palette.white, minimumRatio: 3 },
  { name: 'Focus ring on lavender', foreground: palette.focus, background: palette.lavender, minimumRatio: 3 },
] as const;

const LearningHomeNavigationContext = React.createContext<(() => void) | null>(null);

export function LearningHomeNavigation({ onHome, children }: PropsWithChildren<{ onHome: (() => void) | null }>): React.JSX.Element {
  return <LearningHomeNavigationContext.Provider value={onHome}>{children}</LearningHomeNavigationContext.Provider>;
}

export function ScreenFrame({
  title,
  stage,
  onBack,
  backDisabled = false,
  contentCentered = false,
  scrollEnabled = true,
  scrollKey,
  safeAreaEdges = ['top', 'right', 'bottom', 'left'],
  footer,
  children,
}: PropsWithChildren<{
  title: string;
  stage?: FlowStage;
  onBack?: () => void;
  backDisabled?: boolean;
  contentCentered?: boolean;
  scrollEnabled?: boolean;
  /** Reset scroll when the content switches to a different item. */
  scrollKey?: string;
  safeAreaEdges?: Edge[];
  /** The screen's actions: they stay in reach while the content scrolls. */
  footer?: React.ReactNode;
}>): React.JSX.Element {
  const [backFocused, setBackFocused] = useState(false);
  const [homeFocused, setHomeFocused] = useState(false);
  const onHome = React.useContext(LearningHomeNavigationContext);
  useScreenBack(onBack, backDisabled);

  return (
    <View style={styles.screen}>
      <SafeAreaView edges={safeAreaEdges} style={styles.safeArea}>
        <View style={styles.topBar}>
          {onBack ? (
            <TouchableOpacity
              accessibilityRole="button"
              accessibilityLabel="Quay lại"
              accessibilityState={{ disabled: backDisabled }}
              disabled={backDisabled}
              onPress={onBack}
              onFocus={() => setBackFocused(true)}
              onBlur={() => setBackFocused(false)}
              style={[styles.backButton, backDisabled && styles.disabledSurface, backFocused && styles.focusRing]}
            >
              <Ionicons name="arrow-back" size={22} color={backDisabled ? palette.disabledText : palette.violet} accessible={false} />
            </TouchableOpacity>
          ) : null}
          <Text accessibilityRole="header" style={styles.heading}>{title}</Text>
          {onHome ? (
            <TouchableOpacity
              accessibilityRole="button"
              accessibilityLabel="Về trang chủ"
              onPress={onHome}
              onFocus={() => setHomeFocused(true)}
              onBlur={() => setHomeFocused(false)}
              style={[styles.homeButton, homeFocused && styles.focusRing]}
            >
              <Ionicons name="home-outline" size={22} color={palette.violetDeep} accessible={false} />
            </TouchableOpacity>
          ) : null}
        </View>
        <ScreenScrollView
          key={scrollKey}
          style={styles.contentScroll}
          contentContainerStyle={[styles.scrollContent, contentCentered && styles.centeredScrollContent]}
          keyboardShouldPersistTaps="handled"
          scrollEnabled={scrollEnabled}
        >
          {stage === undefined ? null : <StepPath stage={stage} />}
          {children}
        </ScreenScrollView>
        {footer ? <View style={styles.footer}>{footer}</View> : null}
      </SafeAreaView>
    </View>
  );
}

const flowStages = ['Tranh', 'Nhân vật', 'Truyện', 'Video'] as const;
const flowStageIcons: readonly React.ComponentProps<typeof Ionicons>['name'][] = [
  'brush-outline',
  'sparkles-outline',
  'book-outline',
  'film-outline',
];
export type FlowStage = 0 | 1 | 2 | 3;

/** Playful storybook 4-step progress bar with icon circles and golden completed connectors. */
export function StepPath({ stage, labels = true }: { stage: FlowStage; labels?: boolean }): React.JSX.Element {
  return (
    <View
      accessible
      accessibilityLabel={`Bước ${stage + 1} trên ${flowStages.length}: ${flowStages[stage]}`}
      style={styles.pathWrap}
    >
      <View style={styles.pathRow}>
        {flowStages.map((name, index) => {
          const done = index < stage;
          const active = index === stage;
          return (
            <React.Fragment key={name}>
              {index > 0 ? (
                <View style={[styles.pathConnector, index <= stage && styles.pathConnectorDone]} />
              ) : null}
              <View style={styles.pathNodeWrap}>
                <View style={[styles.pathHalo, active && styles.pathHaloActive]}>
                  <View
                    style={[
                      styles.pathNode,
                      done && styles.pathNodeDone,
                      active && styles.pathNodeActive,
                    ]}
                  >
                    <Ionicons
                      name={done ? 'checkmark' : flowStageIcons[index]}
                      size={done ? 15 : 14}
                      color={active ? palette.white : done ? palette.ink : palette.muted}
                      accessible={false}
                    />
                  </View>
                </View>
              </View>
            </React.Fragment>
          );
        })}
      </View>
      {labels ? (
        <View style={styles.pathLabels}>
          {flowStages.map((name, index) => (
            <Text
              key={name}
              style={[
                styles.pathLabel,
                index < stage && styles.pathLabelDone,
                index === stage && styles.pathLabelOn,
              ]}
            >
              {name}
            </Text>
          ))}
        </View>
      ) : null}
    </View>
  );
}

export function Card({ children, style }: PropsWithChildren<{ style?: object }>): React.JSX.Element {
  return <View style={[styles.card, style]}>{children}</View>;
}

/** Visual-only switch thumb. The enclosing control owns the 48dp tap target and accessibility state. */
export function SwitchIndicator({ checked }: { checked: boolean }): React.JSX.Element {
  return (
    <View accessible={false} style={[styles.switchTrack, checked && styles.switchTrackOn]}>
      <View style={styles.switchThumb} />
    </View>
  );
}

type IconName = React.ComponentProps<typeof Ionicons>['name'];

/** A white block of rows: an icon and a name, nothing explained under it. */
export function ListGroup({ children }: PropsWithChildren): React.JSX.Element {
  const rows = React.Children.toArray(children).filter(Boolean);
  return (
    <View style={styles.listGroup}>
      {rows.map((row, index) => <View key={index} style={index > 0 && styles.listDivider}>{row}</View>)}
    </View>
  );
}

export function ListRow({ icon, label, onPress, disabled = false, spoken, value, attention = false }: {
  icon: IconName;
  label: string;
  onPress: () => void;
  disabled?: boolean;
  /** What a screen reader says, when it should say more than the row shows. */
  spoken?: string;
  /** FEAT-115: the current value, shown at the end of the row (for example "101 còn lại"). */
  value?: string | null;
  /** FEAT-115: something here waits for the parent; a dot is drawn before the value. */
  attention?: boolean;
}): React.JSX.Element {
  const [focused, setFocused] = useState(false);

  return (
    <TouchableOpacity
      accessibilityRole="button"
      accessibilityLabel={[spoken ?? label, value].filter(Boolean).join('. ')}
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      onFocus={() => setFocused(true)}
      onBlur={() => setFocused(false)}
      activeOpacity={0.86}
      style={[styles.listRow, focused && styles.focusRing]}
    >
      <Ionicons name={icon} size={22} color={disabled ? palette.disabledText : palette.violet} accessible={false} />
      <Text style={[styles.listLabel, disabled && styles.disabledLabel]}>{label}</Text>
      {attention ? <View style={styles.attentionDot} accessible={false} /> : null}
      {value ? <Text numberOfLines={1} style={styles.listValue}>{value}</Text> : null}
      <Ionicons name="chevron-forward" size={18} color={palette.muted} accessible={false} />
    </TouchableOpacity>
  );
}

/** FEAT-115: a titled group of rows, as platform settings screens do. */
export function SettingsSection({ title, children }: PropsWithChildren<{ title?: string }>): React.JSX.Element {
  return (
    <View style={styles.settingsSection}>
      {title ? <Text accessibilityRole="header" style={styles.settingsSectionTitle}>{title}</Text> : null}
      <ListGroup>{children}</ListGroup>
    </View>
  );
}

/** FEAT-115: a list row that turns something on or off in place, with no screen behind it. */
export function SwitchRow({ icon, label, value, onValueChange, spoken }: {
  icon: IconName;
  label: string;
  value: boolean;
  onValueChange: (value: boolean) => void;
  spoken?: string;
}): React.JSX.Element {
  return (
    <View style={styles.listRow}>
      <Ionicons name={icon} size={22} color={palette.violet} accessible={false} />
      <Text style={styles.listLabel}>{label}</Text>
      <Switch
        value={value}
        onValueChange={onValueChange}
        accessibilityLabel={spoken ?? label}
        trackColor={{ false: '#D8D1DE', true: '#CBB0F3' }}
        thumbColor={value ? palette.violet : palette.white}
      />
    </View>
  );
}

export function PrimaryButton({
  label,
  onPress,
  disabled = false,
  busy = false,
  icon,
}: { label: string; onPress: () => void; disabled?: boolean; busy?: boolean; icon?: IconName }): React.JSX.Element {
  const [focused, setFocused] = useState(false);

  return (
    <TouchableOpacity
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled: disabled || busy, busy }}
      onPress={onPress}
      onFocus={() => setFocused(true)}
      onBlur={() => setFocused(false)}
      disabled={disabled || busy}
      activeOpacity={0.86}
      style={[
        styles.button,
        styles.primaryButton,
        (disabled || busy) && styles.disabledSurface,
        (disabled || busy) && styles.disabledButtonEdge,
        focused && styles.focusRing,
      ]}
    >
      {busy ? <ActivityIndicator color={palette.disabledText} /> : (
        <>
          {icon ? <Ionicons name={icon} size={20} color={disabled ? palette.disabledText : palette.actionText} accessible={false} /> : null}
          <Text style={[styles.primaryButtonText, !icon && styles.stretched, disabled && styles.disabledLabel]}>{label}</Text>
        </>
      )}
    </TouchableOpacity>
  );
}

/** A square button that shows only an icon; its name is what a screen reader says. */
export function IconButton({ icon, label, onPress, disabled = false, selected }: {
  icon: IconName;
  label: string;
  onPress: () => void;
  disabled?: boolean;
  selected?: boolean;
}): React.JSX.Element {
  const [focused, setFocused] = useState(false);

  return (
    <TouchableOpacity
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled, expanded: selected }}
      onPress={onPress}
      onFocus={() => setFocused(true)}
      onBlur={() => setFocused(false)}
      disabled={disabled}
      activeOpacity={0.86}
      style={[styles.iconButton, disabled && styles.disabledSurface, focused && styles.focusRing]}
    >
      <Ionicons name={icon} size={22} color={disabled ? palette.disabledText : palette.violet} accessible={false} />
    </TouchableOpacity>
  );
}

export function SecondaryButton({ label, onPress, disabled = false, icon, spoken }: {
  label: string;
  onPress: () => void;
  disabled?: boolean;
  icon?: IconName;
  /** What a screen reader says, when it should say more than the button shows. */
  spoken?: string;
}): React.JSX.Element {
  const [focused, setFocused] = useState(false);

  return (
    <TouchableOpacity
      accessibilityRole="button"
      accessibilityLabel={spoken ?? label}
      accessibilityState={{ disabled }}
      onPress={onPress}
      onFocus={() => setFocused(true)}
      onBlur={() => setFocused(false)}
      disabled={disabled}
      activeOpacity={0.86}
      style={[
        styles.button,
        styles.secondaryButton,
        disabled && styles.disabledSurface,
        disabled && styles.disabledButtonEdge,
        focused && styles.focusRing,
      ]}
    >
      {icon ? <Ionicons name={icon} size={20} color={disabled ? palette.disabledText : palette.violetDeep} accessible={false} /> : null}
      <Text style={[styles.secondaryButtonText, !icon && styles.stretched, disabled && styles.disabledLabel]}>{label}</Text>
    </TouchableOpacity>
  );
}

export function ConfirmButton({
  label,
  title,
  message,
  confirmLabel,
  onConfirm,
  destructive = false,
}: {
  label: string;
  title: string;
  message: string;
  confirmLabel: string;
  onConfirm: () => void;
  destructive?: boolean;
}): React.JSX.Element {
  const [confirmationVisible, setConfirmationVisible] = useState(false);
  const [focused, setFocused] = useState(false);
  const [confirmFocused, setConfirmFocused] = useState(false);

  return (
    <>
      <TouchableOpacity
        accessibilityRole="button"
        accessibilityLabel={label}
        onPress={() => setConfirmationVisible(true)}
        onFocus={() => setFocused(true)}
        onBlur={() => setFocused(false)}
        activeOpacity={0.86}
        style={[styles.textButton, focused && styles.focusRing]}
      >
        <Text style={[styles.textButtonLabel, destructive && styles.destructiveText]}>{label}</Text>
      </TouchableOpacity>
      <Modal
        visible={confirmationVisible}
        transparent
        animationType="fade"
        onRequestClose={() => setConfirmationVisible(false)}
      >
        <View style={styles.confirmOverlay}>
          <View accessible accessibilityRole="alert" accessibilityLabel={title} accessibilityViewIsModal style={styles.confirmDialog}>
            <Text style={styles.confirmTitle}>{title}</Text>
            <Text style={styles.confirmMessage}>{message}</Text>
            <View style={styles.confirmActions}>
              <View style={styles.confirmBack}><SecondaryButton label="Quay lại" onPress={() => setConfirmationVisible(false)} /></View>
              <TouchableOpacity
                accessibilityRole="button"
                accessibilityLabel={confirmLabel}
                accessibilityState={{ disabled: false }}
                onPress={() => {
                  setConfirmationVisible(false);
                  onConfirm();
                }}
                onFocus={() => setConfirmFocused(true)}
                onBlur={() => setConfirmFocused(false)}
                activeOpacity={0.86}
                style={[styles.confirmAction, destructive && styles.confirmActionDestructive, confirmFocused && styles.focusRing]}
              >
                <Text style={styles.confirmActionText}>{confirmLabel}</Text>
              </TouchableOpacity>
            </View>
          </View>
        </View>
      </Modal>
    </>
  );
}

export function TextButton({ label, onPress, disabled = false }: { label: string; onPress: () => void; disabled?: boolean }): React.JSX.Element {
  const [focused, setFocused] = useState(false);

  return (
    <TouchableOpacity
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      onFocus={() => setFocused(true)}
      onBlur={() => setFocused(false)}
      activeOpacity={0.86}
      style={[styles.textButton, focused && styles.focusRing]}
    >
      <Text style={[styles.textButtonLabel, disabled && styles.disabledLabel]}>{label}</Text>
    </TouchableOpacity>
  );
}

export function Field({ label, showCount, multiline, style, onFocus, onBlur, accessibilityLabel, ...props }: TextInputProps & { label: string; showCount?: boolean }): React.JSX.Element {
  const [focused, setFocused] = useState(false);

  return (
    <View style={styles.fieldWrap}>
      <Text style={styles.fieldLabel}>{label}</Text>
      <TextInput
        {...props}
        accessibilityLabel={accessibilityLabel ?? label}
        multiline={multiline}
        onFocus={(event) => {
          setFocused(true);
          onFocus?.(event);
        }}
        onBlur={(event) => {
          setFocused(false);
          onBlur?.(event);
        }}
        placeholderTextColor={palette.muted}
        selectionColor={palette.violet}
        style={[styles.field, multiline && styles.multilineField, focused && styles.fieldFocused, style]}
      />
      {showCount && props.maxLength !== undefined ? (
        <Text style={styles.fieldCounter}>{props.value?.length ?? 0}/{props.maxLength} ký tự</Text>
      ) : null}
    </View>
  );
}

export function Notice({ text, tone = 'info', actionLabel, onAction }: {
  text: string;
  tone?: 'info' | 'success' | 'warning' | 'error';
  actionLabel?: string;
  onAction?: () => void;
}): React.JSX.Element {
  const toneStyle = tone === 'success' ? styles.noticeSuccess : tone === 'warning' ? styles.noticeWarning : tone === 'error' ? styles.noticeError : styles.noticeInfo;
  const toneColor = tone === 'success' ? palette.success : tone === 'warning' ? palette.warning : tone === 'error' ? palette.error : palette.ink;
  const iconName = tone === 'success' ? 'checkmark-circle-outline' : tone === 'warning' ? 'warning-outline' : tone === 'error' ? 'alert-circle-outline' : 'information-circle-outline';

  return (
    <View accessible={!onAction} accessibilityRole={tone === 'error' ? 'alert' : 'summary'} style={[styles.notice, toneStyle]}>
      <Ionicons name={iconName} size={18} color={tone === 'info' ? palette.violet : toneColor} accessible={false} />
      <Text style={[styles.noticeText, { color: toneColor }]}>{text}</Text>
      {actionLabel && onAction ? (
        <TouchableOpacity accessibilityRole="button" accessibilityLabel={actionLabel} onPress={onAction} style={styles.noticeAction}>
          <Text style={styles.noticeActionText}>{actionLabel}</Text>
        </TouchableOpacity>
      ) : null}
    </View>
  );
}

/** Buttons side by side, each in an equal half: a label can never collapse to nothing. */
export function ButtonRow({ children }: PropsWithChildren): React.JSX.Element {
  const cells = React.Children.toArray(children).filter(Boolean);
  return (
    <View style={styles.buttonRow}>
      {cells.map((cell, index) => <View key={index} style={styles.buttonCell}>{cell}</View>)}
    </View>
  );
}

export function SectionTitle({ children }: PropsWithChildren): React.JSX.Element {
  return <Text accessibilityRole="header" style={styles.sectionTitle}>{children}</Text>;
}

export function ChoiceRow({ title, detail, selected, onPress }: { title: string; detail?: string; selected?: boolean; onPress: () => void }): React.JSX.Element {
  const [focused, setFocused] = useState(false);

  return (
    <TouchableOpacity
      accessibilityRole="button"
      accessibilityLabel={detail ? `${title}. ${detail}` : title}
      accessibilityState={{ selected }}
      onPress={onPress}
      onFocus={() => setFocused(true)}
      onBlur={() => setFocused(false)}
      activeOpacity={0.88}
      style={[styles.choice, selected && styles.choiceSelected, focused && styles.focusRing]}
    >
      <View style={styles.choiceCopy}>
        <Text style={styles.choiceTitle}>{title}</Text>
        {detail ? <Text style={styles.choiceDetail}>{detail}</Text> : null}
      </View>
      <View style={[styles.choiceMark, selected && styles.choiceMarkSelected]}>{selected ? <Text style={styles.choiceCheck}>✓</Text> : null}</View>
    </TouchableOpacity>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: palette.background },
  safeArea: { flex: 1 },
  topBar: { minHeight: 68, paddingHorizontal: 20, paddingVertical: 12, flexDirection: 'row', alignItems: 'center', gap: 12 },
  backButton: { width: touchTargets.minimum, height: touchTargets.minimum, borderRadius: radius.full, backgroundColor: palette.lavender, alignItems: 'center', justifyContent: 'center', shadowColor: palette.violetDeep, shadowOffset: { width: 0, height: 2 }, shadowOpacity: 0.08, shadowRadius: 6, elevation: 2 },
  homeButton: { width: touchTargets.minimum, height: touchTargets.minimum, borderRadius: radius.full, backgroundColor: palette.white, borderWidth: 1, borderColor: palette.cardBorder, alignItems: 'center', justifyContent: 'center', shadowColor: palette.violetDeep, shadowOffset: { width: 0, height: 2 }, shadowOpacity: 0.08, shadowRadius: 6, elevation: 2 },
  heading: { flex: 1, minWidth: 0, color: palette.ink, fontSize: textSize.title, lineHeight: 30, fontWeight: '800' },
  contentScroll: { flex: 1, minHeight: 0 },
  scrollContent: { flexGrow: 1, width: '100%', maxWidth: 520, alignSelf: 'center', paddingHorizontal: 20, paddingTop: 4, paddingBottom: 24, gap: 16 },
  centeredScrollContent: { justifyContent: 'center' },
  footer: { width: '100%', maxWidth: 520, alignSelf: 'center', paddingHorizontal: 20, paddingTop: 8, paddingBottom: 12, gap: 8 },
  buttonRow: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  buttonCell: { flex: 1, minWidth: 0 },
  pathWrap: { gap: 4, paddingVertical: 2 },
  pathRow: { flexDirection: 'row', alignItems: 'center', paddingHorizontal: 8 },
  pathNodeWrap: { alignItems: 'center', justifyContent: 'center' },
  pathHalo: {
    width: 34,
    height: 34,
    borderRadius: radius.full,
    alignItems: 'center',
    justifyContent: 'center',
  },
  pathHaloActive: { backgroundColor: palette.lavender },
  pathNode: {
    width: 26,
    height: 26,
    borderRadius: radius.full,
    borderWidth: 1.5,
    borderColor: palette.lavenderDeep,
    backgroundColor: palette.white,
    alignItems: 'center',
    justifyContent: 'center',
  },
  pathNodeDone: {
    borderColor: palette.sunDeep,
    backgroundColor: palette.sun,
  },
  pathNodeActive: {
    borderColor: palette.violet,
    backgroundColor: palette.violet,
    shadowColor: palette.violet,
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.25,
    shadowRadius: 5,
    elevation: 3,
  },
  pathConnector: {
    flex: 1,
    height: 4,
    borderRadius: radius.full,
    backgroundColor: palette.line,
    marginHorizontal: 2,
  },
  pathConnectorDone: { backgroundColor: palette.sun },
  pathLabels: { flexDirection: 'row', justifyContent: 'space-between', paddingHorizontal: 2 },
  pathLabel: { color: palette.muted, fontSize: textSize.small, lineHeight: 18, fontWeight: '600', textAlign: 'center', minWidth: 52 },
  pathLabelDone: { color: palette.ink, fontWeight: '700' },
  pathLabelOn: { color: palette.violet, fontWeight: '800' },
  card: { backgroundColor: palette.white, borderRadius: radius.m, padding: 16, gap: 12 },
  switchTrack: { width: 48, height: 28, padding: 4, borderRadius: radius.full, alignItems: 'flex-start', justifyContent: 'center', backgroundColor: '#D8D1DE' },
  switchTrackOn: { alignItems: 'flex-end', backgroundColor: '#CBB0F3' },
  switchThumb: { width: 20, height: 20, borderRadius: radius.full, backgroundColor: palette.white, elevation: 1 },
  listGroup: { backgroundColor: palette.white, borderRadius: radius.m, borderWidth: 1, borderColor: palette.cardBorder, paddingHorizontal: 14, paddingVertical: 4, shadowColor: palette.violetDeep, shadowOffset: { width: 0, height: 3 }, shadowOpacity: 0.05, shadowRadius: 10, elevation: 1 },
  listDivider: { borderTopWidth: 1, borderTopColor: palette.line },
  listRow: { minHeight: 54, flexDirection: 'row', alignItems: 'center', gap: 14, borderRadius: radius.s },
  listLabel: { flex: 1, minWidth: 0, color: palette.ink, fontSize: textSize.body, lineHeight: 20, fontWeight: '700' },
  listValue: { maxWidth: '45%', color: palette.muted, fontSize: textSize.small, lineHeight: 18, fontWeight: '700' },
  attentionDot: { width: 8, height: 8, borderRadius: radius.full, backgroundColor: palette.dangerFill },
  settingsSection: { gap: 8 },
  settingsSectionTitle: { paddingHorizontal: 4, color: palette.muted, fontSize: textSize.small, lineHeight: 18, fontWeight: '800' },
  button: { minHeight: touchTargets.primary, borderRadius: radius.full, flexDirection: 'row', justifyContent: 'center', alignItems: 'center', gap: 8, paddingHorizontal: 18, paddingVertical: 12 },
  primaryButton: { backgroundColor: palette.action, borderBottomWidth: 4, borderBottomColor: palette.violetDeep, shadowColor: palette.violet, shadowOffset: { width: 0, height: 5 }, shadowOpacity: 0.22, shadowRadius: 10, elevation: 4 },
  secondaryButton: { backgroundColor: palette.lavender, borderBottomWidth: 3, borderBottomColor: palette.lavenderDeep },
  disabledButtonEdge: { borderBottomWidth: 0, shadowOpacity: 0, elevation: 0 },
  // Full width: Android measures bold centred text too narrow and cuts the last word of a label.
  stretched: { flex: 1 },
  primaryButtonText: { color: palette.actionText, fontSize: textSize.body, lineHeight: 20, fontWeight: '800', textAlign: 'center', flexShrink: 1 },
  secondaryButtonText: { color: palette.violetDeep, fontSize: textSize.body, lineHeight: 20, fontWeight: '800', textAlign: 'center', flexShrink: 1 },
  disabledSurface: { backgroundColor: palette.disabledSurface },
  iconButton: { width: touchTargets.primary, height: touchTargets.primary, borderRadius: radius.full, backgroundColor: palette.lavender, alignItems: 'center', justifyContent: 'center' },
  disabledLabel: { color: palette.disabledText },
  focusRing: { borderWidth: focusWidth, borderColor: palette.focus },
  textButton: { minHeight: touchTargets.minimum, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 12, borderRadius: radius.s },
  textButtonLabel: { alignSelf: 'stretch', color: palette.violet, fontSize: textSize.body, lineHeight: 20, fontWeight: '700', textAlign: 'center', flexShrink: 1 },
  destructiveText: { color: palette.error },
  confirmOverlay: { flex: 1, backgroundColor: 'rgba(40,20,81,0.45)', alignItems: 'center', justifyContent: 'center', padding: 24 },
  confirmDialog: { width: '100%', maxWidth: 420, borderRadius: radius.m, padding: 20, gap: 12, backgroundColor: palette.white },
  confirmTitle: { color: palette.ink, fontSize: textSize.section, lineHeight: 24, fontWeight: '800', flexShrink: 1 },
  confirmMessage: { color: palette.muted, fontSize: textSize.body, lineHeight: 21, flexShrink: 1 },
  confirmActions: { flexDirection: 'row', alignItems: 'stretch', gap: 8, marginTop: 6 },
  confirmBack: { flex: 1, minWidth: 0 },
  confirmAction: { flex: 1, minWidth: 0, minHeight: touchTargets.primary, borderRadius: radius.full, backgroundColor: palette.action, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 12, paddingVertical: 12 },
  confirmActionDestructive: { backgroundColor: palette.dangerFill },
  confirmActionText: { alignSelf: 'stretch', color: palette.actionText, fontSize: textSize.body, lineHeight: 20, fontWeight: '800', textAlign: 'center', flexShrink: 1 },
  fieldWrap: { gap: 6, minWidth: 0 },
  fieldCounter: { alignSelf: 'flex-end', color: palette.muted, fontSize: textSize.small },
  fieldLabel: { color: palette.ink, fontSize: textSize.small, lineHeight: 18, fontWeight: '700', flexShrink: 1 },
  field: { borderWidth: 1, borderColor: palette.fieldBorder, borderRadius: radius.s, minHeight: 48, paddingHorizontal: 12, paddingVertical: 10, color: palette.ink, backgroundColor: palette.white, fontSize: textSize.body, flexShrink: 1 },
  fieldFocused: { borderWidth: focusWidth, borderColor: palette.violet },
  multilineField: { minHeight: 80, textAlignVertical: 'top' },
  notice: { minHeight: touchTargets.minimum, paddingHorizontal: 14, paddingVertical: 10, borderRadius: radius.s, flexDirection: 'row', alignItems: 'center', gap: 10 },
  noticeInfo: { backgroundColor: palette.lavender },
  noticeSuccess: { backgroundColor: palette.successSoft },
  noticeWarning: { backgroundColor: palette.warningSoft },
  noticeError: { backgroundColor: palette.errorSoft },
  noticeText: { flex: 1, minWidth: 0, flexShrink: 1, fontSize: textSize.small, lineHeight: 19, fontWeight: '600' },
  noticeAction: { minHeight: touchTargets.minimum, paddingHorizontal: 14, borderRadius: radius.full, backgroundColor: palette.white, alignItems: 'center', justifyContent: 'center' },
  noticeActionText: { color: palette.violet, fontSize: textSize.small, lineHeight: 18, fontWeight: '800' },
  sectionTitle: { color: palette.ink, fontSize: textSize.section, lineHeight: 24, fontWeight: '800', minWidth: 0, flexShrink: 1 },
  choice: { minHeight: 60, minWidth: 0, paddingHorizontal: 14, paddingVertical: 10, borderRadius: radius.s, borderWidth: 2, borderColor: palette.cardBorder, backgroundColor: palette.white, flexDirection: 'row', alignItems: 'center', gap: 10, shadowColor: palette.violetDeep, shadowOffset: { width: 0, height: 2 }, shadowOpacity: 0.04, shadowRadius: 8, elevation: 1 },
  choiceSelected: { borderColor: palette.violet, backgroundColor: palette.lavender },
  choiceCopy: { flex: 1, minWidth: 0, flexShrink: 1, gap: 2 },
  choiceTitle: { color: palette.ink, fontSize: textSize.body, lineHeight: 20, fontWeight: '700', flexShrink: 1 },
  choiceDetail: { color: palette.muted, fontSize: textSize.small, lineHeight: 18, flexShrink: 1 },
  choiceMark: { width: 24, height: 24, borderWidth: 2, borderColor: palette.fieldBorder, borderRadius: radius.full, alignItems: 'center', justifyContent: 'center', backgroundColor: palette.white },
  choiceMarkSelected: { borderColor: palette.violet, backgroundColor: palette.violet },
  choiceCheck: { color: palette.actionText, fontSize: textSize.small, fontWeight: '900' },
});
