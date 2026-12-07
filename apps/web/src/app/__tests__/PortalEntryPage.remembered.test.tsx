import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { PortalEntryPage } from '../PortalEntryPage'
import { PortalSessionProvider } from '../../shared/auth/PortalSessionContext'

function renderLogin() {
  return render(
    <PortalSessionProvider>
      <MemoryRouter initialEntries={['/login']}>
        <Routes>
          <Route path="/login" element={<PortalEntryPage />} />
          <Route path="/teacher/t01-lesson-workspace" element={<main>Teacher home</main>} />
        </Routes>
      </MemoryRouter>
    </PortalSessionProvider>,
  )
}

describe('login page with a remembered sign-in', () => {
  beforeEach(() => {
    window.sessionStorage.clear()
    window.localStorage.clear()
  })
  afterEach(() => cleanup())

  it('sends a remembered teacher straight to the Teacher portal', () => {
    window.localStorage.setItem('s2l-web-remember-v1', JSON.stringify({ role: 'TEACHER', savedAt: Date.now() }))
    window.sessionStorage.setItem('s2l-selected-organization-id', 'org-test')
    renderLogin()
    expect(screen.getByText('Teacher home')).toBeTruthy()
  })

  it('keeps showing the login form when nothing is remembered', () => {
    renderLogin()
    expect(screen.queryByText('Teacher home')).toBeNull()
  })
})
