<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref } from 'vue'
import { feedback } from '../../composables/feedback'
import { confirmAction } from '../../composables/useEditGuard'
import { ElDialog } from 'element-plus'
import NativeEditorShell from '../../native-config/NativeEditorShell.vue'
import WorkbenchPanel from '../workbench/WorkbenchPanel.vue'
import { nextMockHost, readCompose, saveCompose, type Node } from '../../domain/composeDeployment'
import {
  failureSample,
  mockHostRegistration,
  type CheckResult,
} from '../../domain/hostRegistration'
import { useAuditAttempt } from '../../composables/useAuditAttempt'

const props = defineProps<{ siteId: string; seeded: boolean; inDrawer?: boolean }>()
const emit = defineEmits<{ updated: [] }>()
const key = computed(() => (props.seeded ? '' : props.siteId))
const rows = ref(readCompose(key.value).nodes)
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
function fillFailureSample() {
  form.address = failureSample
  steps.value = []
  error.value = ''
}
function open(node?: Node) {
  previous.value = node
  Object.assign(form, node ?? nextMockHost(rows.value))
  error.value = ''
  steps.value = []
  visible.value = true
}
function store(nodes: Node[]) {
  const scope = key.value
  const ok = saveCompose({ ...readCompose(scope), nodes }, scope)
  rows.value = nodes
  emit('updated')
  if (!ok) feedback.warning('浏览器保存受限，刷新后需重新配置。')
}
async function save() {
  if (working.value) return
  working.value = true
  error.value = ''
  steps.value = []
  const original = previous.value
  const identity = { hostname: form.hostname.trim().toLowerCase(), address: form.address.trim() }
  const node = { ...identity, services: original?.services ?? [] }
  const others = rows.value.filter((n) => n.hostname !== original?.hostname)
  try {
    if (
      original?.services.length &&
      (node.address !== original.address || node.hostname !== original.hostname)
    ) {
      error.value = '该服务器有部署分配，请先移除应用再修改主机名或管理地址。'
      return
    }
    for (const step of mockHostRegistration(node, others)) {
      if (step.state !== 'skip') {
        inProgress.value = step.label
        await new Promise((resolve) => setTimeout(resolve, 260))
      }
      if (closed) return
      steps.value.push(step)
    }
    const failure = steps.value.find((s) => s.state === 'fail')
    if (failure) {
      error.value = '未保存：' + failure.label + ' · ' + failure.detail
      return
    }
    store(
      original
        ? rows.value.map((n) => (n.hostname === original.hostname ? node : n))
        : [...rows.value, node],
    )
    audit(
      original ? '编辑部署服务器' : '登记部署服务器',
      props.siteId + ' / ' + node.hostname,
      '修改',
    )('成功')
    feedback.success('服务器已保存，可在系统监控部署应用。')
    visible.value = false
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
  if (readCompose(key.value).nodes.find((n) => n.hostname === node.hostname)?.services.length)
    return
  store(rows.value.filter((n) => n.hostname !== node.hostname))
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
    <el-table :data="siteId ? rows : []" size="small" empty-text="当前风场没有部署服务器">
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
    <p class="app-caption">
      仅模拟检查。<el-button
        v-if="!previous"
        link
        type="primary"
        :disabled="working"
        @click="fillFailureSample"
        >填入失败样例</el-button
      >
    </p>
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
