/**
 * WebSocket 实时通信 — JWT 认证
 */

let ws = null
let wsCallbacks = []
let reconnectTimer = null

export const wsApi = {
  connect: () => {
    if (ws && ws.readyState === WebSocket.OPEN) {
      return
    }

    // JWT 认证: 必须携带 token 才能连接
    const token = localStorage.getItem('token')
    if (!token) {
      console.warn('[WS] No auth token, skipping WebSocket connection')
      return
    }

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const wsUrl = `${protocol}//${window.location.host}/api/agent/ws?token=${encodeURIComponent(token)}`

    ws = new WebSocket(wsUrl)

    ws.onopen = () => {
      console.log('[WS] Connected')
      if (reconnectTimer) {
        clearTimeout(reconnectTimer)
        reconnectTimer = null
      }
    }

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data)
        wsCallbacks.forEach(cb => cb(data))
      } catch (e) {
        console.error('[WS] Parse error:', e)
      }
    }

    ws.onclose = (event) => {
      // 认证失败 (4001): 不重连，跳转登录页
      if (event.code === 4001) {
        console.warn('[WS] Authentication failed:', event.reason)
        localStorage.removeItem('token')
        localStorage.removeItem('user')
        if (window.location.pathname !== '/login') {
          window.location.href = '/login'
        }
        return
      }
      console.log('[WS] Disconnected, reconnecting in 5s...')
      reconnectTimer = setTimeout(() => {
        wsApi.connect()
      }, 5000)
    }

    ws.onerror = (error) => {
      console.error('[WS] Error:', error)
    }
  },

  disconnect: () => {
    if (reconnectTimer) {
      clearTimeout(reconnectTimer)
      reconnectTimer = null
    }
    if (ws) {
      ws.close()
      ws = null
    }
  },

  subscribe: (callback) => {
    wsCallbacks.push(callback)
    return () => {
      wsCallbacks = wsCallbacks.filter(cb => cb !== callback)
    }
  },

  sendPing: () => {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send('ping')
    }
  },
}
