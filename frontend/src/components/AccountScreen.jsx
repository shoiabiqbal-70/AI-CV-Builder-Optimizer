import { useEffect, useState } from 'react'
import { api } from '../api.js'

const day = (seconds) => new Date(seconds * 1000).toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' })

function SignInForm({ onSignIn, busy, keepsCv }) {
  const [isNew, setIsNew] = useState(false)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')

  async function submit(event) {
    event.preventDefault()
    if (!(await onSignIn(isNew, email, password))) setPassword('')
  }

  return (
    <form className="single panel account" onSubmit={submit}>
      <h1>{isNew ? 'Create an account' : 'Sign in'}</h1>
      <p>With an account you can open your CVs on any device for 30 days. You don’t need one to make a CV.</p>
      {keepsCv && <p className="help">The CV you are working on will be saved to your account.</p>}
      <label className="field">
        Email
        <input type="email" autoComplete="username" required maxLength="254" value={email} onChange={(e) => setEmail(e.target.value)} />
      </label>
      <label className="field">
        {isNew ? 'Password (at least 10 characters)' : 'Password'}
        <input type="password" autoComplete={isNew ? 'new-password' : 'current-password'} required minLength={isNew ? 10 : undefined} maxLength="128" value={password} onChange={(e) => setPassword(e.target.value)} />
      </label>
      {isNew && <p className="help">Keep your password safe. We do not send emails, so a forgotten password cannot be reset.</p>}
      <button className="primary" disabled={!!busy}>{isNew ? 'Create account' : 'Sign in'}</button>
      <button type="button" className="quiet" onClick={() => setIsNew(!isNew)}>{isNew ? 'I already have an account' : 'Create an account instead'}</button>
    </form>
  )
}

function MyCvs({ account, session, run, busy, onOpen, onDeleted, onSignOut, onDeleteAccount }) {
  const [items, setItems] = useState(null)
  const load = () => run('Loading your CVs…', async () => setItems(await api.savedSessions()))
  useEffect(() => { load() }, [])

  async function remove(item) {
    if (!window.confirm(`Delete the CV for “${item.title}” and its answers? This cannot be undone.`)) return
    await run('Deleting…', async () => {
      await api.remove({ id: item.session_id })
      onDeleted(item.session_id)
      setItems(items.filter((x) => x !== item))
    })
  }

  return (
    <section className="single panel account">
      <h1>My CVs</h1>
      <p className="help">Signed in as {account.email}</p>
      {items?.length === 0 && <p>No CVs yet. The next one you start is saved here.</p>}
      {items?.length > 0 && (
        <ul className="saved">
          {items.map((item) => (
            <li key={item.session_id}>
              <div>
                <strong>{item.title}</strong>
                <small>{item.path === 'build' ? 'New CV' : 'Improved CV'}, saved {day(item.created_at)}. Kept until {day(item.expires_at)}.</small>
              </div>
              <button disabled={!!busy} onClick={() => onOpen(item.session_id)} aria-label={`Open the CV for ${item.title}`}>{item.session_id === session?.id ? 'Continue' : 'Open'}</button>
              <button className="quiet" disabled={!!busy} onClick={() => remove(item)} aria-label={`Delete the CV for ${item.title}`}>Delete</button>
            </li>
          ))}
        </ul>
      )}
      <div className="actions">
        <button onClick={onSignOut} disabled={!!busy}>Sign out</button>
        <button className="quiet" onClick={onDeleteAccount} disabled={!!busy}>Delete my account</button>
      </div>
    </section>
  )
}

// Optional: sign in, and find the CVs that are saved to the account.
export default function AccountScreen(props) {
  return props.account ? <MyCvs {...props} /> : <SignInForm onSignIn={props.onSignIn} busy={props.busy} keepsCv={!!props.session} />
}
