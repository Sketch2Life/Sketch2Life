import { getApp, getApps, initializeApp, type FirebaseApp } from 'firebase/app'
import {
  initializeAuth,
  browserLocalPersistence,
  browserSessionPersistence,
  setPersistence,
  inMemoryPersistence,
  connectAuthEmulator,
  EmailAuthProvider,
  onAuthStateChanged,
  reauthenticateWithCredential,
  signInWithEmailAndPassword,
  signOut,
  updatePassword,
  type User,
  type Auth,
} from 'firebase/auth'
import { apiBaseUrl, BackendApiError } from '../../../../shared/api/backendApi'
import { parseApiError } from '../../../../shared/api/errorEnvelope'
import { clearSessionScopedDrafts } from '../../../../shared/hooks/useSessionScopedDraft'
import { clearWebSession, webSessionHeaders } from '../../../../shared/auth/webSessionStore'
import { sameOriginIfLoopback } from '../../../../shared/api/backendRuntimeConfig'
import { clearRememberedLogin } from '../../../../shared/auth/rememberLogin'

const emulatorConnectedAuths = new WeakSet<object>()
const tabAuths = new WeakMap<FirebaseApp, Auth>()

function localAuthEmulatorUrl(): string | undefined {
  if (!import.meta.env.DEV) return undefined

  const value = import.meta.env.VITE_FIREBASE_AUTH_EMULATOR_URL?.trim()
  if (!value) return undefined

  const match = /^http:\/\/(?:localhost|127\.0\.0\.1):(\d{1,5})\/?$/i.exec(value)
  const port = Number(match?.[1])
  if (match && port >= 1 && port <= 65535) return value

  console.warn('Ignoring invalid VITE_FIREBASE_AUTH_EMULATOR_URL; use http://localhost:<port> or http://127.0.0.1:<port>.')
  return undefined
}

function configuredAuth() {
  const emulatorUrl = localAuthEmulatorUrl()
  const config = {
    apiKey: emulatorUrl && !import.meta.env.VITE_FIREBASE_API_KEY?.trim()
      ? 'fake-api-key'
      : import.meta.env.VITE_FIREBASE_API_KEY,
    authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
    projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID,
    appId: import.meta.env.VITE_FIREBASE_APP_ID,
  }
  if (Object.values(config).some((value) => typeof value !== 'string' || !value.trim())) {
    throw new Error('Firebase Authentication is not configured for this app.')
  }
  const app = getApps().length ? getApp() : initializeApp(config)
  let auth = tabAuths.get(app)
  if (!auth) {
    // Portal roles and drafts live in sessionStorage, so the default identity is
    // per tab. Local persistence is listed second: Firebase restores a stored user
    // from it, but a new sign-in uses it only after an explicit "remember" choice.
    auth = initializeAuth(app, {
      persistence: [browserSessionPersistence, browserLocalPersistence, inMemoryPersistence],
    })
    tabAuths.set(app, auth)
  }
  if (emulatorUrl && !emulatorConnectedAuths.has(auth)) {
    emulatorConnectedAuths.add(auth)
    connectAuthEmulator(auth, emulatorUrl, { disableWarnings: true })
  }
  return auth
}

export const authService = {
  login: async (credentials: { email: string; pass: string; remember?: boolean }) => {
    const auth = configuredAuth()
    await setPersistence(auth, credentials.remember ? browserLocalPersistence : browserSessionPersistence)
    const result = await signInWithEmailAndPassword(
      auth,
      credentials.email.trim(),
      credentials.pass,
    )
    return result.user
  },
  logout: async () => {
    clearSessionScopedDrafts()
    clearWebSession()
    clearRememberedLogin()
    const auth = configuredAuth()
    if (auth.currentUser) await signOut(auth)
  },
  getAccountRole: async (): Promise<string> => {
    const auth = configuredAuth()
    const user = auth.currentUser
    const baseUrl = sameOriginIfLoopback(import.meta.env.VITE_BE1_BASE_URL?.trim())
    if (!user) throw new Error('Sign in to continue.')
    if (!baseUrl) throw new Error('Set VITE_BE1_BASE_URL before connecting the account service.')
    const response = await fetch(`${baseUrl.replace(/\/+$/, '')}/api/auth/v1/me`, {
      headers: { Authorization: `Bearer ${await user.getIdToken()}`, Accept: 'application/json', ...webSessionHeaders() },
      signal: AbortSignal.timeout(15_000),
    })
    const body = await response.json().catch(() => null) as { role?: unknown; message?: unknown } | null
    if (!response.ok || typeof body?.role !== 'string') {
      throw new Error(typeof body?.message === 'string' ? body.message : 'Không xác minh được vai trò tài khoản.')
    }
    return body.role
  },
  resetPassword: async (email: string) => {
    const response = await fetch(`${apiBaseUrl()}/api/auth/v1/password-recovery`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ email: email.trim() }),
      signal: AbortSignal.timeout(15_000),
    })
    if (!response.ok) {
      const error = parseApiError(await response.json().catch(() => null), response.status)
      throw new BackendApiError(error.message, error.code, response.status)
    }
  },
  changePassword: async (currentPassword: string, newPassword: string) => {
    const user = configuredAuth().currentUser
    if (!user?.email) throw new Error('Đăng nhập lại để đổi mật khẩu.')
    const credential = EmailAuthProvider.credential(user.email, currentPassword)
    await reauthenticateWithCredential(user, credential)
    await updatePassword(user, newPassword)
  },
  getIdToken: async (): Promise<string> => {
    const auth = configuredAuth()
    await auth.authStateReady()
    const user = auth.currentUser
    if (!user) throw new Error('Sign in with a school administrator account before using BE1.')
    return user.getIdToken()
  },
  getCurrentUser: (): User | null => {
    try {
      return configuredAuth().currentUser
    } catch {
      return null
    }
  },
  observe: (callback: (user: User | null) => void) => {
    try {
      return onAuthStateChanged(configuredAuth(), callback)
    } catch {
      callback(null)
      return () => undefined
    }
  },
}
