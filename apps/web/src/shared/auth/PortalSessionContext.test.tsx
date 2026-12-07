import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { backendApi, BackendApiError, selectedOrganizationId } from '../api/backendApi'
import { PortalSessionProvider, usePortalSession } from './PortalSessionContext'
import { readRememberedLogin, saveRememberedLogin, REMEMBER_MAX_AGE_MS } from './rememberLogin'

function SessionProbe() {
  const { isAuthenticated } = usePortalSession()
  return <span>{isAuthenticated ? 'signed-in' : 'signed-out'}</span>
}

beforeEach(() => {
  sessionStorage.setItem('s2l-web-role', 'ADMIN')
  sessionStorage.setItem('s2l-web-authenticated', 'true')
  sessionStorage.setItem('s2l-web-session-source', 'firebase-role-verified-v1')
  window.sketch2lifeAuth = {
    signIn: vi.fn(async () => undefined),
    signOut: vi.fn(async () => undefined),
    getIdToken: vi.fn(async () => 'test-token'),
  }
})

afterEach(() => {
  cleanup()
  sessionStorage.clear()
  localStorage.clear()
  delete window.sketch2lifeAuth
  vi.restoreAllMocks()
})

it('clears the local session when the server revokes its role', async () => {
  vi.spyOn(backendApi, 'accountRole').mockResolvedValue({ role: 'teacher' })
  render(<PortalSessionProvider><SessionProbe /></PortalSessionProvider>)
  await screen.findByText('signed-out')
  expect(sessionStorage.getItem('s2l-web-authenticated')).toBeNull()
  expect(window.sketch2lifeAuth?.signOut).toHaveBeenCalledOnce()
})

it('clears a session rejected by the server', async () => {
  vi.spyOn(backendApi, 'accountRole').mockRejectedValue(new BackendApiError('Expired', 'UNAUTHORIZED', 401))
  render(<PortalSessionProvider><SessionProbe /></PortalSessionProvider>)
  await screen.findByText('signed-out')
})

it('keeps the session during a network outage', async () => {
  const check = vi.spyOn(backendApi, 'accountRole').mockRejectedValue(new BackendApiError('Offline', 'NETWORK_ERROR', 0))
  render(<PortalSessionProvider><SessionProbe /></PortalSessionProvider>)
  await waitFor(() => expect(check).toHaveBeenCalledOnce())
  expect(screen.getByText('signed-in')).toBeTruthy()
  expect(window.sketch2lifeAuth?.signOut).not.toHaveBeenCalled()
})

const SCOPE = { organizations: [{ organization_id: 'org-1', roles: ['teacher'] }] }

it('restores a remembered login and re-derives the selected organization from the backend', async () => {
  sessionStorage.clear()
  saveRememberedLogin('TEACHER')
  const check = vi.spyOn(backendApi, 'accountRole').mockResolvedValue({ role: 'teacher', scope: SCOPE } as never)
  vi.spyOn(backendApi, 'assignments').mockResolvedValue({ assignments: [{ role: 'teacher' }] } as never)
  function OrgProbe() {
    return <span>{`org:${selectedOrganizationId() || 'none'}`}</span>
  }
  render(<PortalSessionProvider><SessionProbe /><OrgProbe /></PortalSessionProvider>)
  // Children only mount once the organization is known, so no page sees "not configured".
  await screen.findByText('signed-in')
  expect(screen.getByText('org:org-1')).toBeTruthy()
  expect(sessionStorage.getItem('s2l-selected-organization-id')).toBe('org-1')
  expect(check).toHaveBeenCalled()
})

it('ends a restored session whose assignment was revoked', async () => {
  sessionStorage.clear()
  saveRememberedLogin('TEACHER')
  vi.spyOn(backendApi, 'accountRole').mockResolvedValue({ role: 'teacher', scope: { organizations: [] } } as never)
  render(<PortalSessionProvider><SessionProbe /></PortalSessionProvider>)
  await screen.findByText('signed-out')
  expect(readRememberedLogin()).toBeNull()
  expect(sessionStorage.getItem('s2l-selected-organization-id')).toBeNull()
})

it('does not restore an organization for a session that was not remembered', async () => {
  sessionStorage.clear()
  const check = vi.spyOn(backendApi, 'accountRole')
  render(<PortalSessionProvider><SessionProbe /></PortalSessionProvider>)
  await screen.findByText('signed-out')
  expect(check).not.toHaveBeenCalled()
})

it('does not restore without the remember marker or after it expires', () => {
  sessionStorage.clear()
  const now = Date.now()
  saveRememberedLogin('ADMIN', now - REMEMBER_MAX_AGE_MS - 1)
  expect(readRememberedLogin(now)).toBeNull()
  expect(localStorage.getItem('s2l-web-remember-v1')).toBeNull()
  render(<PortalSessionProvider><SessionProbe /></PortalSessionProvider>)
  expect(screen.getByText('signed-out')).toBeTruthy()
})

it('clears the remember marker and signs out on logout and on revoked sessions', async () => {
  saveRememberedLogin('ADMIN')
  vi.spyOn(backendApi, 'accountRole').mockRejectedValue(new BackendApiError('Expired', 'UNAUTHORIZED', 401))
  render(<PortalSessionProvider><SessionProbe /></PortalSessionProvider>)
  await screen.findByText('signed-out')
  expect(localStorage.getItem('s2l-web-remember-v1')).toBeNull()
  expect(window.sketch2lifeAuth?.signOut).toHaveBeenCalled()
})
