/**
 * 主机管理 API
 */
import api from './client'

export const hostApi = {
  list: () => api.get('/hosts'),
  get: (id) => api.get(`/hosts/${id}`),
  create: (data) => api.post('/hosts', data),
  update: (id, data) => api.put(`/hosts/${id}`, data),
  delete: (id) => api.delete(`/hosts/${id}`),
  test: (id) => api.post(`/hosts/${id}/test`),
  testConnection: (data) => api.post('/hosts/test', data),
}
