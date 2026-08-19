import { Compass, Library, LogIn, LogOut } from 'lucide-react'
import { lazy, Suspense } from 'react'
import { Link, NavLink, Route, Routes } from 'react-router-dom'
import { useAuth } from './AuthContext'

const PlannerPage = lazy(() => import('./pages/PlannerPage').then((module) => ({ default: module.PlannerPage })))
const SavedRoutesPage = lazy(() => import('./pages/SavedRoutesPage').then((module) => ({ default: module.SavedRoutesPage })))
const SavedRoutePage = lazy(() => import('./pages/SavedRoutePage').then((module) => ({ default: module.SavedRoutePage })))
const SharedRoutePage = lazy(() => import('./pages/SharedRoutePage').then((module) => ({ default: module.SharedRoutePage })))
const SignInPage = lazy(() => import('./pages/SignInPage').then((module) => ({ default: module.SignInPage })))
const ResetPasswordPage = lazy(() => import('./pages/ResetPasswordPage').then((module) => ({ default: module.ResetPasswordPage })))

export default function App() {
  const { user, signOut, devMode } = useAuth()
  return (
    <div className="app-shell">
      <header className="site-header">
        <Link className="brand" to="/" aria-label="LoopScout home">
          <span className="brand-mark"><Compass size={21} /></span>
          <span>LoopScout</span>
        </Link>
        <nav aria-label="Primary navigation">
          <NavLink to="/" end>Plan a loop</NavLink>
          {user && <NavLink to="/saved"><Library size={16} /> Saved</NavLink>}
        </nav>
        <div className="account-actions">
          {devMode && <span className="demo-pill">Local demo</span>}
          {devMode ? (
            <Link className="ghost-button compact" to="/signin"><LogIn size={17} /> Auth setup</Link>
          ) : user ? (
            <button className="ghost-button compact" onClick={() => void signOut()} title="Sign out">
              <LogOut size={17} /> <span className="desktop-only">Sign out</span>
            </button>
          ) : (
            <Link className="ghost-button compact" to="/signin"><LogIn size={17} /> Sign in</Link>
          )}
        </div>
      </header>
      <main>
        <Suspense fallback={<div className="center-state full-page">Loading LoopScout</div>}>
          <Routes>
            <Route path="/" element={<PlannerPage />} />
            <Route path="/saved" element={<SavedRoutesPage />} />
            <Route path="/routes/:id" element={<SavedRoutePage />} />
            <Route path="/shared/:token" element={<SharedRoutePage />} />
            <Route path="/signin" element={<SignInPage />} />
            <Route path="/reset-password" element={<ResetPasswordPage />} />
          </Routes>
        </Suspense>
      </main>
    </div>
  )
}
