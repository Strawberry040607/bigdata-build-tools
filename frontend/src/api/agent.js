/**
 * Agent 管理 API
 */
import api from './client'

export const agentApi = {
  getOnlineHosts: () => api.get('/agent/hosts/online'),
  getInstallCommand: (serverIp) => {
    const host = serverIp || window.location.hostname
    const port = window.location.port || '8000'
    return `curl -sSL http://${host}:${port}/api/agent/install.sh | sudo bash -s -- ${host}`
  },
  getHostTasks: (hostId) => api.get(`/agent/tasks/${hostId}`),
  getTaskDetail: (taskId) => api.get(`/agent/task/${taskId}`),
}
