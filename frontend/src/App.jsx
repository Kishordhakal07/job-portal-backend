import { useEffect, useState } from 'react'
import api from './api/client'
import { useAuth } from './auth/AuthContext'

export default function App() {
  const { user, loading, login, logout } = useAuth()
  const [jobCount, setJobCount] = useState(null)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    api
      .get('/jobs/public/')
      .then((response) => setJobCount(response.data.count))
      .catch(() => setJobCount('error'))
  }, [])

  async function handleLogin(event) {
    event.preventDefault()
    setError('')
    try {
      await login(email, password)
      setEmail('')
      setPassword('')
    } catch (err) {
      setError(JSON.stringify(err.response?.data ?? err.message))
    }
  }

  if (loading) return <p>Loading…</p>

  return (
    <div style={{ padding: 24, fontFamily: 'sans-serif' }}>
      <h1>Job Portal</h1>
      <p>Open jobs: {jobCount ?? '…'}</p>

      {user ? (
        <>
          <p>Logged in as {user.email} ({user.role})</p>
          <button onClick={logout}>Log out</button>
        </>
      ) : (
        <form onSubmit={handleLogin}>
          <input placeholder="email" value={email} onChange={(e) => setEmail(e.target.value)} />
          <input
            placeholder="password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          <button type="submit">Log in</button>
          {error && <p style={{ color: 'crimson' }}>{error}</p>}
        </form>
      )}
    </div>
  )
}