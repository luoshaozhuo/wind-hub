<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref } from 'vue'
import { feedback } from '../../composables/feedback'
import { confirmAction } from '../../composables/useEditGuard'
import { ElDialog } from 'element-plus'
import NativeEditorShell from '../../native-config/NativeEditorShell.vue'
import WorkbenchPanel from '../workbench/WorkbenchPanel.vue'
import { useDeploymentHosts, checkRegistration } from '../../composables/useDeploymentHosts'
import { type Node } from '../../domain/composeDeployment'
import { type CheckResult } from '../../domain/hostRegistration'
import { useAuditAttempt } from '../../composables/useAuditAttempt'

const props = defineProps<{ siteId: string; inDrawer?: boolean }>()
const emit = defineEmits<{ updated: [] }>()
const key = computed(() => props.siteId)
const {
  rows,
  save: store,
  query,
} = useDeploymentHosts(
  key,
  computed(() => !!props.siteId),
)
const visible = ref(false),
  working = ref(false),
  error = ref(''),
  previous = ref<Node>()
const form = reactive({ hostname: '', address: '' })
const steps = ref<CheckResult[]>([])
const inProgress = ref('')
const audit = useAuditAttempt()
let closed = false
onBeforeUnmount(() => {
  closed = true
})
function open(node?: Node) {
  previous.value = node
  Object.assign(form, node ?? query.data.value?.suggestion ?? { hostname: '', address: '' })
  error.value = ''
  steps.value = []
  visible.value = true
}
async function save() {
  if (working.value) return
  working.value = true
  error.value = ''
  steps.value = []
  const original = previous.value
  const identity = { hostname: form.hostname.trim().toLowerCase(), address: form.address.trim() }
  const node = { ...identity, services: original?.services ?? [] }
  try {
    if (
      original?.services.length &&
      (node.address !== original.address || node.hostname !== original.hostname)
    ) {
      error.value = '该服务器有部署分配，请先移除应用再修改主机名或管理地址。'
      return
    }
    inProgress.value = '服务器连接'
    steps.value = await checkRegistration(key.value, node, original?.hostname)
    if (closed) return
    if (!steps.value.length) throw Error('未返回服务器检查结果。')
    const failure = steps.value.find((s) => s.state === 'fail')
    if (failure) {
      error.value = '未保存：' + failure.label + ' · ' + failure.detail
      return
    }
    await store(
      original
        ? rows.value.map((n) => (n.hostname === original.hostname ? node : n))
        : [...rows.value, node],
    )
    emit('updated')
    audit(
      original ? '编辑部署服务器' : '登记部署服务器',
      props.siteId + ' / ' + node.hostname,
      '修改',
    )('成功')
    feedback.success('服务器已保存，可在系统监控部署应用。')
    visible.value = false
  } catch (e) {
    error.value = e instanceof Error ? e.message : '保存失败。'
  } finally {
    working.value = false
    inProgress.value = ''
  }
}
async function remove(node: Node) {
  if (node.services.length) {
    feedback.warning('仍有部署分配，请先移除 ' + node.services.join('、'))
    return
  }
  try {
    await confirmAction('移除服务器实例 ' + node.hostname + '？', '删除服务器', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消',
    })
  } catch {
    return
  }
  if (closed) return
  try {
    await store(rows.value.filter((n) => n.hostname !== node.hostname))
    emit('updated')
  } catch (e) {
    feedback.error(e instanceof Error ? e.message : '删除失败。')
    return
  }
  audit('删除部署服务器', props.siteId + ' / ' + node.hostname, '修改')('成功')
}
</script>
<template>
  <WorkbenchPanel
    v-show="!inDrawer || !visible"
    compact
    title="部署服务器"
    description="服务器由实例配置登记，应用在系统监控部署。"
  >
    <template #actions
      ><el-button type="primary" :disabled="!siteId" @click="open()"
        >添加服务器</el-button
      ></template
    >
    <el-button v-if="query.isError.value" @click="query.refetch()">重试读取服务器</el-button>
    <el-table
      v-loading="query.isFetching.value"
      :data="siteId ? rows : []"
      size="small"
      empty-text="当前风场没有部署服务器"
    >
      <el-table-column label="主机名" prop="hostname" min-width="125" />
      <el-table-column label="管理 IPv4" prop="address" min-width="140" />
      <el-table-column label="关联应用" min-width="115"
        ><template #default="{ row }">{{ row.services.length }}</template></el-table-column
      >
      <el-table-column fixed="right" label="操作" width="142"
        ><template #default="{ row }"
          ><el-button link type="primary" @click="open(row)">编辑</el-button
          ><el-button link type="danger" @click="remove(row)">删除</el-button></template
        ></el-table-column
      >
    </el-table>
  </WorkbenchPanel>
  <component
    :is="inDrawer ? NativeEditorShell : ElDialog"
    v-model="visible"
    :title="previous ? '编辑服务器' : '添加服务器'"
    v-bind="
      inDrawer
        ? { inline: true, busy: working }
        : {
            width: 'min(30rem,94vw)',
            showClose: !working,
            closeOnClickModal: !working,
            closeOnPressEscape: !working,
          }
    "
  >
    <el-form label-position="top" :disabled="working" @submit.prevent="save">
      <el-form-item label="主机名"
        ><el-input v-model="form.hostname" maxlength="63"
      /></el-form-item>
      <el-form-item label="管理 IPv4"
        ><el-input v-model="form.address" maxlength="15"
      /></el-form-item>
    </el-form>
    <ul v-if="steps.length || inProgress" aria-live="polite" class="app-body">
      <li v-for="step in steps" :key="step.label">
        {{ step.label }} ·
        {{ step.state === 'pass' ? '通过' : step.state === 'fail' ? '失败' : '跳过' }} ·
        {{ step.detail }}
      </li>
      <li v-if="inProgress && !steps.some((step) => step.label === inProgress)">
        {{ inProgress }} · 检查中
      </li>
    </ul>
    <el-alert v-if="error" :title="error" type="error" :closable="false" />
    <template #footer
      ><el-button v-if="!inDrawer" :disabled="working" @click="visible = false">取消</el-button
      ><el-button type="primary" :loading="working" @click="save">检查并保存</el-button></template
    >
  </component>
</template>
