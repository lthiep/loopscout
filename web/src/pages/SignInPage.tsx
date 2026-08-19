import { ArrowLeft, LockKeyhole, Mail, Route, UserPlus } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import { useAuth } from '../AuthContext'

type AuthMode = 'sign-in' | 'sign-up' | 'recover'

const strongPassword = /^(?=.*[a-z])(?=.*[A-Z])(?=.*\d).{8,}$/

export function SignInPage() {
  const navigate = useNavigate()
  const {
    user,
    signIn,
    signUp,
    requestPasswordReset,
    devMode,
    authConfigured,
  } = useAuth()
  const [mode, setMode] = useState<AuthMode>('sign-in')
  const [displayName, setDisplayName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')

  if (user && !devMode) return <Navigate to="/saved" replace />

  function chooseMode(nextMode: AuthMode) {
    setMode(nextMode)
    setError('')
    setNotice('')
    setPassword('')
    setConfirmation('')
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setNotice('')

    if (mode === 'sign-up' && !strongPassword.test(password)) {
      setError('Use at least 8 characters with uppercase, lowercase, and a number.')
      return
    }
    if (mode === 'sign-up' && password !== confirmation) {
      setError('Passwords do not match.')
      return
    }

    setBusy(true)
    try {
      if (mode === 'sign-in') {
        await signIn(email.trim(), password)
        navigate('/saved', { replace: true })
      } else if (mode === 'sign-up') {
        const confirmationRequired = await signUp(email.trim(), password, displayName)
        if (confirmationRequired) {
          setNotice(`Check ${email.trim()} to confirm your account.`)
        } else {
          navigate('/saved', { replace: true })
        }
      } else {
        await requestPasswordReset(email.trim())
        setNotice(`A password-reset link was sent to ${email.trim()}.`)
      }
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Authentication could not be completed')
    } finally {
      setBusy(false)
    }
  }

  const heading = mode === 'sign-up' ? 'Create your account' : mode === 'recover' ? 'Reset your password' : 'Welcome back'
  const description = mode === 'sign-up'
    ? 'Save routes and return to them from any device.'
    : mode === 'recover'
      ? 'We will email you a secure link to choose a new password.'
      : 'Sign in to manage your saved running and cycling routes.'

  return (
    <div className="auth-page">
      <div className="auth-card">
        <span className="auth-icon"><Route size={28} /></span>
        <span className="eyebrow">Your LoopScout account</span>
        <h1>{heading}</h1>
        <p>{description}</p>

        {devMode && !authConfigured && (
          <div className="auth-setup-note">
            <b>Authentication preview</b>
            <span>Supabase credentials are not configured, so the app is using its local demo account.</span>
          </div>
        )}

        {mode !== 'recover' && (
          <div className="auth-tabs" role="tablist" aria-label="Authentication method">
            <button type="button" role="tab" aria-selected={mode === 'sign-in'} className={mode === 'sign-in' ? 'active' : ''} onClick={() => chooseMode('sign-in')}>Sign in</button>
            <button type="button" role="tab" aria-selected={mode === 'sign-up'} className={mode === 'sign-up' ? 'active' : ''} onClick={() => chooseMode('sign-up')}>Create account</button>
          </div>
        )}

        {notice ? (
          <div className="success-block" role="status">
            <Mail size={23} />
            <h2>Check your inbox</h2>
            <p>{notice}</p>
            <button type="button" className="text-button" onClick={() => chooseMode('sign-in')}>Return to sign in</button>
          </div>
        ) : (
          <form onSubmit={submit}>
            {mode === 'sign-up' && (
              <label>
                <span>Name</span>
                <input type="text" required maxLength={80} autoComplete="name" value={displayName} onChange={(event) => setDisplayName(event.target.value)} placeholder="Your name" />
              </label>
            )}
            <label>
              <span>Email address</span>
              <input type="email" required autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="you@example.com" />
            </label>
            {mode !== 'recover' && (
              <label>
                <span>Password</span>
                <input type="password" required minLength={8} autoComplete={mode === 'sign-up' ? 'new-password' : 'current-password'} value={password} onChange={(event) => setPassword(event.target.value)} placeholder="At least 8 characters" />
              </label>
            )}
            {mode === 'sign-up' && (
              <>
                <label>
                  <span>Confirm password</span>
                  <input type="password" required minLength={8} autoComplete="new-password" value={confirmation} onChange={(event) => setConfirmation(event.target.value)} placeholder="Repeat your password" />
                </label>
                <p className="password-hint">Use uppercase, lowercase, and at least one number.</p>
              </>
            )}
            <button className="primary-button" type="submit" disabled={busy || !authConfigured}>
              {mode === 'sign-up' ? <UserPlus size={17} /> : mode === 'recover' ? <Mail size={17} /> : <LockKeyhole size={17} />}
              {busy ? 'Please wait' : mode === 'sign-up' ? 'Create account' : mode === 'recover' ? 'Send reset link' : 'Sign in'}
            </button>
            {mode === 'sign-in' && (
              <button className="auth-link" type="button" onClick={() => chooseMode('recover')}>Forgot your password?</button>
            )}
            {mode === 'recover' && (
              <button className="auth-link with-icon" type="button" onClick={() => chooseMode('sign-in')}><ArrowLeft size={14} /> Back to sign in</button>
            )}
            {error && <p className="form-error" role="alert">{error}</p>}
          </form>
        )}
      </div>
    </div>
  )
}
