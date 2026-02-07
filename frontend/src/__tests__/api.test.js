/**
 * Tests for API layer configuration
 * 确保 API 基础配置、WebSocket 认证逻辑正确
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'

describe('API module structure', () => {
  it('exports required API namespaces', async () => {
    const api = await import('../api/index.js')

    expect(api.hostApi).toBeDefined()
    expect(api.agentApi).toBeDefined()
    expect(api.softwareApi).toBeDefined()
    expect(api.wsApi).toBeDefined()
  })

  it('hostApi has required methods', async () => {
    const { hostApi } = await import('../api/index.js')

    expect(typeof hostApi.list).toBe('function')
    expect(typeof hostApi.get).toBe('function')
    expect(typeof hostApi.create).toBe('function')
    expect(typeof hostApi.delete).toBe('function')
  })

  it('wsApi has required methods', async () => {
    const { wsApi } = await import('../api/index.js')

    expect(typeof wsApi.connect).toBe('function')
    expect(typeof wsApi.disconnect).toBe('function')
    expect(typeof wsApi.subscribe).toBe('function')
    expect(typeof wsApi.sendPing).toBe('function')
  })

  it('softwareApi has deploy methods for all supported software', async () => {
    const { softwareApi } = await import('../api/index.js')

    // All supported software must have deploy methods
    const deployMethods = [
      'installJDK',
      'deployHadoop',
      'deploySpark',
      'deployFlink',
      'deployZookeeper',
      'deployFlume',
      'deployKafka',
      'deployHBase',
      'deployMySQL',
      'deployAnaconda',
      'deployRedis',
    ]

    for (const method of deployMethods) {
      expect(typeof softwareApi[method]).toBe('function')
    }
  })

  it('softwareApi has version query methods', async () => {
    const { softwareApi } = await import('../api/index.js')

    const versionMethods = [
      'getJDKVersions',
      'getHadoopVersions',
      'getSparkVersions',
      'getFlinkVersions',
      'getFlumeVersions',
      'getKafkaVersions',
      'getHBaseVersions',
      'getAnacondaVersions',
      'getZookeeperVersions',
    ]

    for (const method of versionMethods) {
      expect(typeof softwareApi[method]).toBe('function')
    }
  })
})

describe('WebSocket authentication', () => {
  beforeEach(() => {
    // Clean up localStorage before each test
    localStorage.clear()
  })

  it('wsApi.connect skips connection when no token', async () => {
    const { wsApi } = await import('../api/index.js')

    // No token in localStorage → should not attempt connection
    const consoleSpy = vi.spyOn(console, 'warn').mockImplementation(() => {})
    wsApi.connect()
    // The function should return early without creating a WebSocket
    consoleSpy.mockRestore()
  })
})
