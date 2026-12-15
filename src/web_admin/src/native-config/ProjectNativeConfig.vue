<script setup lang="ts">
import { ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import { newConfig, openConfig, validateForExport, type Snapshot, type Version } from './database'
import {
  nativeDraft,
  nativeMode,
  nativeReady,
  nativeError,
  persistNative,
  toggleNativeMode,
} from './store'
const version = ref<Version>('2.1.0')
const busy = ref(false)
const input = ref<HTMLInputElement>()
async function replace(action: () => Promise<Snapshot>) {
  if (busy.value) return
  busy.value = true
  const previous = nativeDraft.value
  try {
    if (previous) {
      await ElMessageBox.confirm(
        '另建或打开文件将替换浏览器中的原生草稿。如需保留，请先导出。不会改动旧 Mock 草稿。',
        '更换原生配置库',
        { type: 'warning', confirmButtonText: '继续', cancelButtonText: '取消' },
      )
    }
    const next = await action()
    await persistNative(next, previous?.hash)
    toggleNativeMode(true)
    ElMessage.success('已打开原生配置库')
  } catch (error) {
    if (error !== 'cancel' && error !== 'close')
      ElMessage.error(error instanceof Error ? error.message : String(error))
  } finally {
    busy.value = false
  }
}
function open(event: Event) {
  const target = event.target as HTMLInputElement
  const file = target.files?.[0]
  target.value = ''
  if (file) void replace(async () => openConfig(new Uint8Array(await file.arrayBuffer())))
}
async function download() {
  const file = nativeDraft.value
  if (!file) return
  busy.value = true
  try {
    await validateForExport(file)
    const url = URL.createObjectURL(new Blob([file.bytes], { type: 'application/vnd.sqlite3' }))
    const a = document.createElement('a')
    a.href = url
    a.download = 'windhub-configuration-' + file.version + '.sqlite3'
    a.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : String(error))
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <WorkbenchPanel compact title="原生配置库">
    <template #actions>
      <el-tag v-if="nativeMode && nativeDraft" effect="plain" type="success"
        >Schema {{ nativeDraft.version }}</el-tag
      >
    </template>
    <el-alert v-if="nativeError" :title="nativeError" type="error" :closable="false" />
    <div class="native-project-actions">
      <el-select v-model="version" aria-label="配置库版本" style="width: 245px">
        <el-option label="2.1.0 · 发布版 Config Service" value="2.1.0" />
        <el-option label="1.0.0 · Web Admin 分支" value="1.0.0" />
      </el-select>
      <el-button
        type="primary"
        :disabled="!nativeReady || busy"
        @click="replace(() => newConfig(version))"
        >从零新建配置库</el-button
      >
      <el-button :disabled="!nativeReady || busy" @click="input?.click()"
        >打开原生 SQLite</el-button
      >
      <input ref="input" type="file" accept=".sqlite,.sqlite3,.db" hidden @change="open" />
      <el-button v-if="nativeDraft" :disabled="busy" @click="download">校验并导出 SQLite</el-button>
      <el-button v-if="nativeDraft && !nativeMode" @click="toggleNativeMode(true)"
        >继续原生草稿</el-button
      >
      <el-button v-if="nativeMode" text @click="toggleNativeMode(false)">返回原有 Mock</el-button>
    </div>
    <p v-if="nativeMode && nativeDraft" class="app-body">
      DB Hash：<code>{{ nativeDraft.hash }}</code>
    </p>
    <p class="app-body">
      {{
        nativeMode
          ? '当前采用原生草稿。导出只下载文件，不下发到现场。'
          : '新建时保留系统字典，不带示例风场、设备和任务。原有 Mock 草稿不受影响。'
      }}
    </p>
  </WorkbenchPanel>
</template>
<style scoped>
.native-project-actions {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  flex-wrap: wrap;
}
.native-project-actions :deep(.el-button) {
  margin-left: 0;
}
code {
  overflow-wrap: anywhere;
}
</style>
