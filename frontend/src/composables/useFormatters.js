/**
 * Shared formatting utilities across Vue components
 */

/**
 * Format MB value to human-readable string (MB or GB)
 */
export function formatMB(mb) {
  if (!mb) return '-'
  if (mb >= 1024) {
    return `${(mb / 1024).toFixed(1)}GB`
  }
  return `${mb}MB`
}

/**
 * Format ISO date string to locale string
 */
export function formatDate(dateStr) {
  if (!dateStr) return '-'
  return new Date(dateStr).toLocaleString()
}

/**
 * Format time as relative string (e.g. "5秒前", "3分钟前")
 */
export function formatRelativeTime(timeStr) {
  if (!timeStr) return '-'
  const date = new Date(timeStr)
  const now = new Date()
  const diff = Math.floor((now - date) / 1000)

  if (diff < 60) return `${diff}秒前`
  if (diff < 3600) return `${Math.floor(diff / 60)}分钟前`
  if (diff < 86400) return `${Math.floor(diff / 3600)}小时前`
  return date.toLocaleString()
}

/**
 * Get progress bar color based on percentage
 */
export function getProgressColor(percentage) {
  if (percentage < 60) return '#67C23A'
  if (percentage < 80) return '#E6A23C'
  return '#F56C6C'
}

/**
 * Parse JSON string safely, return fallback on error
 */
export function safeParseJSON(str, fallback = null) {
  if (!str) return fallback
  try {
    return JSON.parse(str)
  } catch {
    return fallback
  }
}

/**
 * Status type mapping for el-tag
 */
export function getHostStatusType(status) {
  const types = {
    unknown: 'info',
    online: 'success',
    offline: 'warning',
    error: 'danger'
  }
  return types[status] || 'info'
}

/**
 * Status text mapping for hosts
 */
export function getHostStatusText(status) {
  const texts = {
    unknown: '未知',
    online: '在线',
    offline: '离线',
    error: '错误'
  }
  return texts[status] || status
}

/**
 * Task status type mapping for el-tag
 */
export function getTaskStatusType(status) {
  const types = {
    pending: 'info',
    dispatched: 'warning',
    running: '',
    success: 'success',
    failed: 'danger',
    cancelling: 'warning',
    cancelled: 'info'
  }
  return types[status] || 'info'
}

/**
 * Task status text mapping
 */
export function getTaskStatusText(status) {
  const texts = {
    pending: '等待中',
    dispatched: '已下发',
    running: '执行中',
    success: '成功',
    failed: '失败',
    cancelling: '取消中...',
    cancelled: '已取消'
  }
  return texts[status] || status
}
