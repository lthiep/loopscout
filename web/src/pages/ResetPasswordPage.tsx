import { Check, KeyRound } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../AuthContext'

const strongPassword = /^(?=.*[a-z])(?=.*[A-Z])(?=.*\d).{8,}$/

export function ResetPasswordPage() {
  const { updatePassword, authConfigured } = useAuth()
  const [password, setPassword] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [busy, setBusy] = useState(false)
  const [complete, setComplete] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    if (!strongPassword.test(password)) {
      setError('Use at least 8 characters with uppercase, lowercase, and a number.')
      return
    }
    if (password !== confirmation) {
      setError('Passwords do not match.')
      return
    }
    setBusy(true)
    try {
      await updatePassword(password)
      setComplete(true)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The password could not be updated')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="auth-page">
      <div className="auth-card">
        <span className="auth-icon"><KeyRound size={27} /></span>
        <span className="eyebrow">Account recovery</span>
        <h1>Choose a new password</h1>
        <p>Use a unique password you do not use for another account.</p>
        {complete ? (
          <div className="success-block" role="status">
            <Check size={23} />
            <h2>Password updated</h2>
            <p>Your new password is ready to use.</p>
            <Link className="primary-button" to="/saved">Continue to saved routes</Link>
          </div>
        ) : (
          <form onSubmit={submit}>
            <label>
              <span>New password</span>
              <input type="password" required minLength={8} autoComplete="new-password" value={password} onChange={(event) => setPassword(event.target.value)} />
            </label>
            <label>
              <span>Confirm new password</span>
              <input type="password" required minLength={8} autoComplete="new-password" value={confirmation} onChange={(event) => setConfirmation(event.target.value)} />
            </label>
            <p className="password-hint">Use uppercase, lowercase, and at least one number.</p>
            <button className="primary-button" type="submit" disabled={busy || !authConfigured}>
              <KeyRound size={17} /> {busy ? 'Updating password' : 'Update password'}
            </button>
            {error && <p className="form-error" role="alert">{error}</p>}
          </form>
        )}
      </div>
    </div>
  )
}
