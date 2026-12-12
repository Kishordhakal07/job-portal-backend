import axios from 'axios'

const API_URL = import.meta.env.VITE_API_URL

// Kept in a module variable, NOT in localStorage: JavaScript injected by an
// attacker can read localStorage, but the refresh token lives in an httpOnly cookie.
let accessToken = null
let refreshPromise = null
let onAuthFailure = () => {}

export function setAccessToken(token) {
  accessToken = token
}

export function setAuthFailureHandler(handler) {
  onAuthFailure = handler
}

const api = axios.create({
  baseURL: API_URL,
  withCredentials: true, // lets the browser send and store the refresh cookie
})

api.interceptors.request.use((config) => {
  if (accessToken) {
    config.headers.Authorization = `Bearer ${accessToken}`
  }
  return config
})

// Every caller shares ONE in-flight refresh request
export function refreshAccessToken() {
  if (!refreshPromise) {
    // plain axios, not `api`, so a failed refresh can't trigger another refresh
    refreshPromise = axios
      .post(`${API_URL}/auth/refresh/`, null, { withCredentials: true })
      .then((response) => {
        accessToken = response.data.access
        return accessToken
      })
      .finally(() => {
        refreshPromise = null
      })
  }
  return refreshPromise
}

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config

    // Only try to refresh if we were logged in, and only once per request
    if (error.response?.status === 401 && accessToken && !original._retry) {
      original._retry = true
      try {
        const token = await refreshAccessToken()
        original.headers.Authorization = `Bearer ${token}`
        return api(original)
      } catch (refreshError) {
        accessToken = null
        onAuthFailure()
        return Promise.reject(refreshError)
      }
    }

    return Promise.reject(error)
  }
)

export default api