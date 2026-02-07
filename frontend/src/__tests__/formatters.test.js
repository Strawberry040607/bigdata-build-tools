/**
 * Tests for shared formatting utilities
 * 这些工具函数在多个组件中复用，确保格式化逻辑正确
 */
import { describe, it, expect } from 'vitest'
import {
  formatMB,
  formatDate,
  getProgressColor,
  safeParseJSON,
  getHostStatusType,
  getHostStatusText,
  getTaskStatusType,
  getTaskStatusText,
} from '../composables/useFormatters.js'

// ==================== formatMB ====================

describe('formatMB', () => {
  it('formats MB values below 1024 as MB', () => {
    expect(formatMB(512)).toBe('512MB')
    expect(formatMB(100)).toBe('100MB')
  })

  it('formats MB values >= 1024 as GB', () => {
    expect(formatMB(1024)).toBe('1.0GB')
    expect(formatMB(2048)).toBe('2.0GB')
    expect(formatMB(1536)).toBe('1.5GB')
  })

  it('returns dash for falsy values', () => {
    expect(formatMB(0)).toBe('-')
    expect(formatMB(null)).toBe('-')
    expect(formatMB(undefined)).toBe('-')
  })
})

// ==================== formatDate ====================

describe('formatDate', () => {
  it('formats ISO date string', () => {
    const result = formatDate('2024-01-15T10:30:00Z')
    expect(result).not.toBe('-')
    expect(typeof result).toBe('string')
  })

  it('returns dash for falsy values', () => {
    expect(formatDate(null)).toBe('-')
    expect(formatDate('')).toBe('-')
    expect(formatDate(undefined)).toBe('-')
  })
})

// ==================== getProgressColor ====================

describe('getProgressColor', () => {
  it('returns green for low usage', () => {
    expect(getProgressColor(0)).toBe('#67C23A')
    expect(getProgressColor(30)).toBe('#67C23A')
    expect(getProgressColor(59)).toBe('#67C23A')
  })

  it('returns orange for medium usage', () => {
    expect(getProgressColor(60)).toBe('#E6A23C')
    expect(getProgressColor(70)).toBe('#E6A23C')
    expect(getProgressColor(79)).toBe('#E6A23C')
  })

  it('returns red for high usage', () => {
    expect(getProgressColor(80)).toBe('#F56C6C')
    expect(getProgressColor(95)).toBe('#F56C6C')
    expect(getProgressColor(100)).toBe('#F56C6C')
  })
})

// ==================== safeParseJSON ====================

describe('safeParseJSON', () => {
  it('parses valid JSON', () => {
    expect(safeParseJSON('{"key":"value"}')).toEqual({ key: 'value' })
    expect(safeParseJSON('[1,2,3]')).toEqual([1, 2, 3])
  })

  it('returns fallback for invalid JSON', () => {
    expect(safeParseJSON('not json')).toBeNull()
    expect(safeParseJSON('not json', {})).toEqual({})
    expect(safeParseJSON('{broken', [])).toEqual([])
  })

  it('returns fallback for falsy input', () => {
    expect(safeParseJSON(null)).toBeNull()
    expect(safeParseJSON('')).toBeNull()
    expect(safeParseJSON(undefined, 'default')).toBe('default')
  })
})

// ==================== Host Status Mapping ====================

describe('getHostStatusType', () => {
  it('maps all known host statuses', () => {
    expect(getHostStatusType('online')).toBe('success')
    expect(getHostStatusType('offline')).toBe('warning')
    expect(getHostStatusType('error')).toBe('danger')
    expect(getHostStatusType('unknown')).toBe('info')
  })

  it('returns info for unknown status', () => {
    expect(getHostStatusType('something_else')).toBe('info')
  })
})

describe('getHostStatusText', () => {
  it('maps all known host statuses to Chinese text', () => {
    expect(getHostStatusText('online')).toBe('在线')
    expect(getHostStatusText('offline')).toBe('离线')
    expect(getHostStatusText('error')).toBe('错误')
    expect(getHostStatusText('unknown')).toBe('未知')
  })

  it('returns raw status for unknown status', () => {
    expect(getHostStatusText('custom')).toBe('custom')
  })
})

// ==================== Task Status Mapping ====================

describe('getTaskStatusType', () => {
  it('maps all known task statuses', () => {
    expect(getTaskStatusType('pending')).toBe('info')
    expect(getTaskStatusType('dispatched')).toBe('warning')
    // 注意: running 在 types 中定义为 '' (空字符串), 但 || 'info' 会将其转为 'info'
    expect(getTaskStatusType('running')).toBe('info')
    expect(getTaskStatusType('success')).toBe('success')
    expect(getTaskStatusType('failed')).toBe('danger')
    expect(getTaskStatusType('cancelling')).toBe('warning')
    expect(getTaskStatusType('cancelled')).toBe('info')
  })
})

describe('getTaskStatusText', () => {
  it('maps all known task statuses to Chinese text', () => {
    expect(getTaskStatusText('pending')).toBe('等待中')
    expect(getTaskStatusText('dispatched')).toBe('已下发')
    expect(getTaskStatusText('running')).toBe('执行中')
    expect(getTaskStatusText('success')).toBe('成功')
    expect(getTaskStatusText('failed')).toBe('失败')
    expect(getTaskStatusText('cancelling')).toBe('取消中...')
    expect(getTaskStatusText('cancelled')).toBe('已取消')
  })

  it('returns raw status for unknown status', () => {
    expect(getTaskStatusText('custom_status')).toBe('custom_status')
  })
})
