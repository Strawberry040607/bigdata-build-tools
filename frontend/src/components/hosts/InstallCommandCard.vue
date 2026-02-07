<template>
  <el-card class="install-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <span>Agent 安装命令</span>
        <el-button type="success" size="small" @click="copyCommand">
          <el-icon><CopyDocument /></el-icon>
          复制命令
        </el-button>
      </div>
    </template>
    <div class="server-ip-input">
      <span class="input-label">服务器 IP:</span>
      <el-input
        :modelValue="serverIp"
        @update:modelValue="$emit('update:serverIp', $event)"
        placeholder="输入后端服务器 IP（虚拟机可访问的地址）"
        style="width: 280px;"
        size="small"
      />
    </div>
    <div class="install-command">
      <code>{{ command }}</code>
    </div>
    <div class="install-hint">
      在虚拟机上执行此命令，Agent 将自动注册并开始上报系统信息
    </div>
  </el-card>
</template>

<script setup>
import { CopyDocument } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

const props = defineProps({
  serverIp: { type: String, default: '' },
  command: { type: String, required: true }
})

defineEmits(['update:serverIp'])

const copyCommand = () => {
  navigator.clipboard.writeText(props.command)
  ElMessage.success('安装命令已复制到剪贴板')
}
</script>

<style scoped>
.install-card {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
}
.install-card :deep(.el-card__header) {
  border-bottom: 1px solid rgba(255, 255, 255, 0.2);
}
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  color: white;
}
.server-ip-input {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 15px;
}
.server-ip-input .input-label {
  color: rgba(255, 255, 255, 0.9);
  font-size: 14px;
  white-space: nowrap;
}
.server-ip-input :deep(.el-input__wrapper) {
  background: rgba(255, 255, 255, 0.9);
}
.install-command {
  background: rgba(0, 0, 0, 0.3);
  padding: 15px;
  border-radius: 8px;
  overflow-x: auto;
}
.install-command code {
  color: #fff;
  font-family: 'Consolas', 'Monaco', monospace;
  font-size: 14px;
  white-space: nowrap;
}
.install-hint {
  margin-top: 10px;
  color: rgba(255, 255, 255, 0.8);
  font-size: 13px;
}
</style>
