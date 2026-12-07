import React, { useState, type ReactNode } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View, type TextInputProps } from 'react-native';
import { Ionicons } from '@expo/vector-icons';

export const authTokens = {
  ink: '#281451',
  body: '#70667C',
  muted: '#70667C',
  plum: '#7435D5',
  plumDark: '#54239A',
  sunGold: '#FFC84D',
  lavender: '#F1E7FF',
  lavenderLine: '#EDE4F5',
  sky: '#DDF5F5',
  mint: '#DDF7EE',
  butter: '#FFF3D6',
  butterInk: '#664700',
  coral: '#FFB7A5',
  paper: '#FFFAF6',
  white: '#FFFFFF',
  border: '#8F7BB5',
  error: '#7A2416',
  errorFill: '#FFE9E4',
  info: '#54239A',
  infoFill: '#F1E7FF',
  disabled: '#EEE9ED',
  disabledInk: '#6D6570',
} as const;

type IconName = React.ComponentProps<typeof Ionicons>['name'];

export function AuthField({ label, icon, right, error, style, onFocus, onBlur, accessibilityLabel, accessibilityHint, ...props }: TextInputProps & {
  label: string;
  icon: IconName;
  right?: ReactNode;
  error?: string;
}): React.JSX.Element {
  const [focused, setFocused] = useState(false);

  return (
    <View style={styles.fieldGroup}>
      <Text style={styles.fieldLabel}>{label}</Text>
      <View style={[styles.inputShell, focused && styles.inputShellFocused, error && styles.inputShellError]}>
        <Ionicons name={icon} size={20} color={focused ? authTokens.plum : authTokens.muted} accessible={false} />
        <TextInput
          {...props}
          accessibilityLabel={accessibilityLabel ?? label}
          accessibilityHint={error || accessibilityHint}
          onFocus={(event) => {
            setFocused(true);
            onFocus?.(event);
          }}
          onBlur={(event) => {
            setFocused(false);
            onBlur?.(event);
          }}
          placeholderTextColor={authTokens.muted}
          selectionColor={authTokens.plum}
          style={[styles.input, style]}
        />
        {right}
      </View>
      {error ? <Text accessibilityRole="alert" style={styles.fieldError}>{error}</Text> : null}
    </View>
  );
}

export function AuthButton({ label, onPress, disabled = false, busy = false, variant = 'primary', icon }: {
  label: string;
  onPress: () => void;
  disabled?: boolean;
  busy?: boolean;
  variant?: 'primary' | 'secondary';
  icon?: IconName;
}): React.JSX.Element {
  const [focused, setFocused] = useState(false);
  const isDisabled = disabled || busy;

  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled: isDisabled, busy }}
      disabled={isDisabled}
      hitSlop={4}
      onPress={onPress}
      onFocus={() => setFocused(true)}
      onBlur={() => setFocused(false)}
      android_ripple={{ color: variant === 'primary' ? '#FFFFFF30' : '#7435D520' }}
      style={({ pressed }) => [
        styles.button,
        variant === 'primary' ? styles.primaryButton : styles.secondaryButton,
        isDisabled && styles.buttonDisabled,
        pressed && !isDisabled && styles.buttonPressed,
        focused && styles.focused,
      ]}
    >
      <View style={styles.buttonContent}>
        {busy ? <ActivityIndicator color={variant === 'primary' ? authTokens.white : authTokens.plum} /> : null}
        {!busy && icon ? <Ionicons name={icon} size={19} color={isDisabled ? authTokens.disabledInk : variant === 'primary' ? authTokens.white : authTokens.plum} accessible={false} /> : null}
        {!busy ? <Text style={[styles.buttonText, variant === 'secondary' && styles.secondaryButtonText, isDisabled && styles.buttonDisabledText]}>{label}</Text> : null}
      </View>
    </Pressable>
  );
}

export function AuthTextButton({ label, onPress, disabled = false }: { label: string; onPress: () => void; disabled?: boolean }): React.JSX.Element {
  const [focused, setFocused] = useState(false);

  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled }}
      disabled={disabled}
      hitSlop={8}
      onPress={onPress}
      onFocus={() => setFocused(true)}
      onBlur={() => setFocused(false)}
      style={({ pressed }) => [styles.textButton, pressed && styles.textButtonPressed, focused && styles.textButtonFocused]}
    >
      <Text style={[styles.textButtonLabel, disabled && styles.buttonDisabledText]}>{label}</Text>
    </Pressable>
  );
}

export function AuthNotice({ text, tone = 'info' }: { text: string; tone?: 'info' | 'warning' | 'error' }): React.JSX.Element {
  const isError = tone === 'error';
  const isWarning = tone === 'warning';
  const icon: IconName = isError ? 'alert-circle-outline' : isWarning ? 'warning-outline' : 'information-circle-outline';
  const color = isError ? authTokens.error : isWarning ? authTokens.butterInk : authTokens.info;

  return (
    <View accessible accessibilityRole={isError ? 'alert' : 'summary'} style={[styles.notice, isError ? styles.errorNotice : isWarning ? styles.warningNotice : styles.infoNotice]}>
      <Ionicons name={icon} size={18} color={color} accessible={false} />
      <Text style={[styles.noticeText, { color }]}>{text}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  fieldGroup: { gap: 7 },
  fieldLabel: { color: authTokens.ink, fontSize: 13, lineHeight: 18, fontWeight: '800' },
  inputShell: { minHeight: 52, borderWidth: 1, borderColor: authTokens.border, borderRadius: 12, paddingHorizontal: 14, flexDirection: 'row', alignItems: 'center', gap: 10, backgroundColor: authTokens.white },
  inputShellFocused: { borderColor: authTokens.plum, borderWidth: 3 },
  inputShellError: { borderColor: authTokens.error },
  input: { flex: 1, minWidth: 0, minHeight: 50, paddingHorizontal: 0, paddingVertical: 10, color: authTokens.ink, fontSize: 15, lineHeight: 20 },
  fieldError: { color: authTokens.error, fontSize: 13, lineHeight: 18, fontWeight: '700' },
  button: { minHeight: 52, borderRadius: 999, overflow: 'hidden', justifyContent: 'center', alignItems: 'center', paddingHorizontal: 16 },
  primaryButton: { backgroundColor: authTokens.plum },
  secondaryButton: { backgroundColor: authTokens.lavender },
  buttonContent: { minHeight: 52, width: '100%', flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 9 },
  buttonText: { color: authTokens.white, fontSize: 15, lineHeight: 20, fontWeight: '800', textAlign: 'center', flexShrink: 1 },
  secondaryButtonText: { color: authTokens.plumDark },
  buttonDisabled: { backgroundColor: authTokens.disabled },
  buttonDisabledText: { color: authTokens.disabledInk },
  buttonPressed: { transform: [{ scale: 0.985 }], opacity: 0.94 },
  focused: { borderColor: authTokens.plumDark, borderWidth: 3 },
  textButton: { minHeight: 48, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 8, borderRadius: 12 },
  textButtonLabel: { color: authTokens.plum, fontSize: 14, lineHeight: 19, fontWeight: '900', textAlign: 'center' },
  textButtonPressed: { opacity: 0.7 },
  textButtonFocused: { backgroundColor: authTokens.lavender },
  notice: { minHeight: 48, borderRadius: 12, borderWidth: 1, paddingHorizontal: 12, paddingVertical: 10, flexDirection: 'row', alignItems: 'flex-start', gap: 9 },
  infoNotice: { backgroundColor: authTokens.infoFill, borderColor: '#E4D6F5' },
  warningNotice: { backgroundColor: authTokens.butter, borderColor: '#F0D77E' },
  errorNotice: { backgroundColor: authTokens.errorFill, borderColor: '#F2B9B0' },
  noticeText: { flex: 1, minWidth: 0, fontSize: 13, lineHeight: 18, fontWeight: '600' },
});
