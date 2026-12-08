import React, { useState } from 'react';
import { ActivityIndicator, Platform, Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { GoogleSignin, isErrorWithCode, isSuccessResponse, statusCodes } from '@react-native-google-signin/google-signin';
import { authTokens } from './AuthVisuals';
import { Notice, palette } from './ui';

type Props = {
  variant?: 'default' | 'auth';
  busy: boolean;
  /** Kept for configuration compatibility; the native sign-in identifies the Android app by package and SHA-1. */
  googleAndroidClientId: string;
  googleWebClientId: string;
  onIdToken: (idToken: string) => Promise<void>;
  onError: (message: string) => void;
};

/**
 * FEAT-117 rev 2: Google sign-in uses the native Google account chooser. The ID token is issued for the Firebase web
 * client and goes to Firebase `accounts:signInWithIdp` unchanged. The browser flow it replaces needed a custom-scheme
 * redirect that Google no longer allows for Android OAuth clients.
 */
export function GoogleSignInButton({ variant = 'default', busy, googleWebClientId, onIdToken, onError }: Props): React.JSX.Element {
  const configured = Boolean(googleWebClientId) && Platform.OS === 'android';
  if (!configured) {
    return (
      <View style={styles.unavailableGroup}>
        <GoogleActionButton variant={variant} busy={busy} disabled onPress={() => undefined} />
        <Notice text="Google chưa được cấu hình cho ứng dụng này. Bạn có thể dùng email để tiếp tục." tone="warning" />
      </View>
    );
  }

  return (
    <ConfiguredGoogleSignInButton
      busy={busy}
      googleWebClientId={googleWebClientId}
      onIdToken={onIdToken}
      onError={onError}
      variant={variant}
    />
  );
}

function ConfiguredGoogleSignInButton({ variant = 'default', busy, googleWebClientId, onIdToken, onError }: Omit<Props, 'googleAndroidClientId'>): React.JSX.Element {
  const [signingIn, setSigningIn] = useState(false);

  async function signIn(): Promise<void> {
    setSigningIn(true);
    try {
      GoogleSignin.configure({ webClientId: googleWebClientId, offlineAccess: false });
      await GoogleSignin.hasPlayServices({ showPlayServicesUpdateDialog: true });
      // Clear the last Google choice so the parent always picks the account.
      await GoogleSignin.signOut().catch(() => null);
      const response = await GoogleSignin.signIn();
      if (!isSuccessResponse(response)) return;
      const idToken = response.data.idToken ?? '';
      if (!idToken) {
        onError('Chưa thể xác thực bằng Google. Hãy thử lại hoặc dùng email.');
        return;
      }
      await onIdToken(idToken);
    } catch (cause) {
      const code = isErrorWithCode(cause) ? String(cause.code) : 'UNKNOWN';
      console.warn('parent_google_sign_in_failed', { code });
      if (code === statusCodes.SIGN_IN_CANCELLED || code === statusCodes.IN_PROGRESS) return;
      if (code === statusCodes.PLAY_SERVICES_NOT_AVAILABLE) {
        onError('Máy chưa có Google Play services. Hãy cập nhật Google Play hoặc dùng email.');
        return;
      }
      onError('Chưa thể hoàn tất đăng nhập bằng Google. Hãy thử lại hoặc dùng email.');
    } finally {
      setSigningIn(false);
    }
  }

  return <GoogleActionButton
    variant={variant}
    busy={busy || signingIn}
    onPress={() => { void signIn(); }}
  />;
}

function GoogleActionButton({ variant = 'default', busy, disabled = false, onPress }: { variant?: 'default' | 'auth'; busy: boolean; disabled?: boolean; onPress: () => void }): React.JSX.Element {
  const [focused, setFocused] = useState(false);
  const isDisabled = disabled || busy;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel="Tiếp tục với Google"
      accessibilityState={{ disabled: isDisabled, busy }}
      disabled={isDisabled}
      onPress={onPress}
      onFocus={() => setFocused(true)}
      onBlur={() => setFocused(false)}
      android_ripple={{ color: '#7435D520' }}
      style={({ pressed }) => [variant === 'auth' ? styles.authButton : styles.button, isDisabled && styles.disabledButton, pressed && !isDisabled && styles.pressed, focused && styles.focusRing]}
    >
      {busy ? <ActivityIndicator color={palette.disabledText} /> : <>
        <Ionicons name="logo-google" size={18} color={variant === 'auth' ? authTokens.plumDark : palette.ink} accessible={false} />
        <Text style={[variant === 'auth' ? styles.authButtonText : styles.buttonText, isDisabled && styles.disabledLabel]}>Tiếp tục với Google</Text>
      </>}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  unavailableGroup: { gap: 8 },
  button: { width: '100%', minHeight: 52, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 8, paddingHorizontal: 12, paddingVertical: 9, borderWidth: 1.8, borderColor: palette.line, borderTopLeftRadius: 12, borderTopRightRadius: 12, borderBottomRightRadius: 12, borderBottomLeftRadius: 12, backgroundColor: palette.white },
  authButton: { width: '100%', minHeight: 52, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 9, paddingHorizontal: 14, paddingVertical: 9, borderRadius: 999, backgroundColor: authTokens.lavender },
  buttonText: { color: palette.ink, fontSize: 13, lineHeight: 18, fontWeight: '800', textAlign: 'center', flexShrink: 1 },
  authButtonText: { color: authTokens.plumDark, fontSize: 15, lineHeight: 20, fontWeight: '800', textAlign: 'center', flexShrink: 1 },
  disabledButton: { backgroundColor: palette.disabledSurface },
  disabledLabel: { color: palette.disabledText },
  pressed: { opacity: 0.72, transform: [{ scale: 0.985 }] },
  focusRing: { borderColor: authTokens.plum, borderWidth: 2.5 },
});
