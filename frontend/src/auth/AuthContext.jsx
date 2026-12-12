import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import api, { refreshAccessToken, setAccessToken, setAuthFailureHandler } from '../api/client'

const AuthContext = createContext(null)

// The role and email claims we embedded in the JWT on the backend
function userFromToken(token) {
  const payload = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')
  const { user_id, email, role } = JSON.parse(atob(payload))
  return { id: user_id, email, role }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  // On every page load the in-memory token is gone, so ask the server to
  // restore the session using the httpOnly cookie
  useEffect(() => {
    setAuthFailureHandler(() => setUser(null))

    refreshAccessToken()
      .then((token) => setUser(userFromToken(token)))
      .catch((err) => {
        console.log('Session restore failed:', err.response?.status, err.response?.data ?? err.message)
        setUser(null)
      })
      .finally(() => setLoading(false))
  }, [])

  const login = useCallback(async (email, password) => {
    const { data } = await api.post('/auth/login/', { email, password })
    setAccessToken(data.access)
    setUser(userFromToken(data.access))
  }, [])

  const logout = useCallback(async () => {
    try {
      await api.post('/auth/logout/')
    } finally {
      setAccessToken(null)
      setUser(null)
    }
  }, [])

  const value = useMemo(
    () => ({ user, loading, login, logout }),
    [user, loading, login, logout]
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  return useContext(AuthContext)
}