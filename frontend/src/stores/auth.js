import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import axios from 'axios'

const api = axios.create({ baseURL: '/api', timeout: 30000 })

export const useAuthStore = defineStore('auth', () => {
  // ============ State ============
  const token = ref(localStorage.getItem('token') || '')
  const user = ref(JSON.parse(localStorage.getItem('user') || 'null'))
  const initialized = ref(null) // null = unknown, true/false

  // ============ Getters ============
  const isLoggedIn = computed(() => !!token.value)

  // ============ Actions ============

  /** 查询后端是否已初始化（是否有管理员） */
  async function checkStatus() {
    try {
      const res = await api.get('/auth/status')
      initialized.value = res.data.initialized
    } catch {
      initialized.value = null
    }
  }

  /** 首次初始化 — 创建管理员 */
  async function setup(username, password) {
    const res = await api.post('/auth/setup', { username, password })
    _saveAuth(res.data)
    return res.data
  }

  /** 登录 */
  async function login(username, password) {
    const res = await api.post('/auth/login', { username, password })
    _saveAuth(res.data)
    return res.data
  }

  /** 登出 */
  function logout() {
    token.value = ''
    user.value = null
    localStorage.removeItem('token')
    localStorage.removeItem('user')
  }

  /** 验证当前 token 是否仍有效 */
  async function verify() {
    if (!token.value) return false
    try {
      const res = await api.get('/auth/me', {
        headers: { Authorization: `Bearer ${token.value}` }
      })
      user.value = res.data
      return true
    } catch {
      logout()
      return false
    }
  }

  // ============ Internal ============

  function _saveAuth(data) {
    token.value = data.access_token
    user.value = data.user
    localStorage.setItem('token', data.access_token)
    localStorage.setItem('user', JSON.stringify(data.user))
  }

  return {
    token, user, initialized,
    isLoggedIn,
    checkStatus, setup, login, logout, verify,
  }
})
