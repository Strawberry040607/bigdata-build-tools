<template>
  <el-dialog :modelValue="visible" @update:modelValue="$emit('update:visible', $event)" title="主机详情" width="550px">
    <el-descriptions :column="2" border v-if="host">
      <el-descriptions-item label="主机名" :span="2">{{ host.name }}</el-descriptions-item>
      <el-descriptions-item label="状态">
        <el-tag :type="getHostStatusType(host.status)">{{ getHostStatusText(host.status) }}</el-tag>
      </el-descriptions-item>
      <el-descriptions-item label="来源">
        <el-tag :type="host.is_agent_managed ? 'success' : 'info'">
          {{ host.is_agent_managed ? 'Agent' : '手动' }}
        </el-tag>
      </el-descriptions-item>
      <el-descriptions-item label="IP 地址" :span="2">
        <div v-if="host.ip_addresses">
          <el-tag v-for="ip in safeParseJSON(host.ip_addresses, [host.hostname])" :key="ip" style="margin: 2px;">
            {{ ip }}
          </el-tag>
        </div>
        <span v-else>{{ host.hostname }}</span>
      </el-descriptions-item>
      <el-descriptions-item label="操作系统" :span="2" v-if="host.os_info">
        {{ formatOsInfo(host.os_info) }}
      </el-descriptions-item>
      <el-descriptions-item label="CPU">
        {{ host.cpu_cores }} 核 ({{ host.cpu_usage || 0 }}%)
      </el-descriptions-item>
      <el-descriptions-item label="负载">
        {{ host.load_avg || '-' }}
      </el-descriptions-item>
      <el-descriptions-item label="内存">
        {{ formatMB(host.memory_used) }} / {{ formatMB(host.memory_total) }}
      </el-descriptions-item>
      <el-descriptions-item label="磁盘">
        {{ host.disk_used }}GB / {{ host.disk_total }}GB
      </el-descriptions-item>
      <el-descriptions-item label="运行时间" :span="2">
        {{ host.uptime || '-' }}
      </el-descriptions-item>
      <el-descriptions-item label="最后心跳" :span="2">
        {{ host.last_heartbeat || '-' }}
      </el-descriptions-item>
      <el-descriptions-item label="Agent 版本" v-if="host.agent_version">
        {{ host.agent_version }}
      </el-descriptions-item>
    </el-descriptions>
  </el-dialog>
</template>

<script setup>
import { formatMB, getHostStatusType, getHostStatusText, safeParseJSON } from '../../composables/useFormatters'

defineProps({
  visible: { type: Boolean, default: false },
  host: { type: Object, default: null }
})

defineEmits(['update:visible'])

const formatOsInfo = (osString) => {
  if (!osString) return '-'
  try {
    const info = JSON.parse(osString)
    return `${info.os} (${info.kernel}, ${info.arch})`
  } catch {
    return osString
  }
}
</script>
