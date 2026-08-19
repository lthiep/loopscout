import '@testing-library/jest-dom/vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { BrowserRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { SignInPage } from './SignInPage'

const auth = {
  user: null,
  loading: false,
  devMode: false,
  authConfigured: true,
  signIn: vi.fn(),
  signUp: vi.fn(),
  requestPasswordReset: vi.fn(),
  updatePassword: vi.fn(),
  signOut: vi.fn(),
}

vi.mock('../AuthContext', () => ({ useAuth: () => auth }))

function renderPage() {
  render(<BrowserRouter><SignInPage /></BrowserRouter>)
}

describe('SignInPage', () => {
  beforeEach(() => vi.clearAllMocks())

  it('validates account passwords before calling Supabase', () => {
    renderPage()
    fireEvent.click(screen.getByRole('tab', { name: 'Create account' }))
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Taylor' } })
    fireEvent.change(screen.getByLabelText('Email address'), { target: { value: 'taylor@example.com' } })
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'too-short' } })
    fireEvent.change(screen.getByLabelText('Confirm password'), { target: { value: 'too-short' } })
    fireEvent.click(screen.getByRole('button', { name: 'Create account' }))

    expect(screen.getByRole('alert')).toHaveTextContent('uppercase, lowercase, and a number')
    expect(auth.signUp).not.toHaveBeenCalled()
  })

  it('submits a valid account and explains email confirmation', async () => {
    auth.signUp.mockResolvedValueOnce(true)
    renderPage()
    fireEvent.click(screen.getByRole('tab', { name: 'Create account' }))
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Taylor' } })
    fireEvent.change(screen.getByLabelText('Email address'), { target: { value: 'taylor@example.com' } })
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'StrongPass1' } })
    fireEvent.change(screen.getByLabelText('Confirm password'), { target: { value: 'StrongPass1' } })
    fireEvent.click(screen.getByRole('button', { name: 'Create account' }))

    await waitFor(() => expect(auth.signUp).toHaveBeenCalledWith('taylor@example.com', 'StrongPass1', 'Taylor'))
    expect(await screen.findByRole('status')).toHaveTextContent('Check taylor@example.com')
  })
})
