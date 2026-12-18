<script setup lang="ts">
import ConfigurationHint from '../workbench/ConfigurationHint.vue'
import { computed, reactive, ref } from 'vue'
import { nativeDraft, persistNative } from '../../native-config/store'
import { editInventory } from '../../native-config/database'
import {
  scopedInventory,
  kinds,
  ports,
  type Server,
  type Infrastructure,
  type Change,
  type Dependency,
  type Kind,
} from '../../native-config/inventory'
import { deployment } from '../../api/deployment'
import { checkRegistration } from '../../composables/useDeploymentHosts'
import { confirmAction } from '../../composables/useEditGuard'
import { feedback } from '../../composables/feedback'
import { useAuditAttempt } from '../../composables/useAuditAttempt'
import NativeEditorShell from '../../native-config/NativeEditorShell.vue'

const emit = defineEmits<{ updated: [] }>()
const props = defineProps<{ farm: string; services: boolean }>()
const inventory = computed(() => scopedInventory(nativeDraft.value?.inventory, props.farm))
const editing = ref(false),
  busy = ref(false),
  existing = ref(false)
const audit = useAuditAttempt()
const server = reactive<Server>({ id: '', address: '', managed: false, farms: [] })
const instance = reactive<Infrastructure>({
  id: '',
  server: '',
  kind: 'nats',
  managed: false,
  port: 4222,
  alias: '',
})
const host = (id: string) => inventory.value.servers.find((s) => s.id === id)
const caption = computed(
  () => (existing.value ? '编辑' : '添加') + (props.services ? '基础设施实例' : '服务器'),
)
let hash = ''
function open(item?: Server | Infrastructure) {
  hash = nativeDraft.value?.hash ?? ''
  existing.value = !!item
  if (props.services)
    Object.assign(
      instance,
      item ?? {
        id: '',
        server: inventory.value.servers[0]?.id ?? '',
        kind: 'nats',
        managed: false,
        port: 4222,
        alias: '',
      },
    )
  else Object.assign(server, item ?? { id: '', address: '', managed: false, farms: [] })
  editing.value = true
}
function selectKind(kind: Kind) {
  instance.port = ports[kind]
}
function selectHost(id: string) {
  if (!host(id)?.managed) instance.managed = false
}
function destinations(d: Dependency) {
  return inventory.value.instances.filter((i) => i.kind === d.kind)
}
const label = (id: string) =>
  id
    .replace('broker:', '消息代理 · ')
    .replace('commander:', '指令审计 · ')
    .replace('sink:', '分发目标 · ')
    .replace('storage:', '历史存储 · ')
async function apply(change: Change, question?: string) {
  if (busy.value) return
  const file = nativeDraft.value
  const farm = props.farm
  if (!file || (editing.value && hash !== file.hash)) {
    feedback.error('工作库已变化，请重新打开编辑。')
    return
  }
  const id = 'item' in change ? change.item.id : change.id
  busy.value = true
  try {
    if (question) {
      try {
        await confirmAction(question, '确认变更 · ' + id, {
          type: 'warning',
          confirmButtonText: change.op === 'bind' ? '更换依赖' : '确认移除',
        })
      } catch {
        return
      }
    }
    const next = await editInventory(file, farm, change)
    const runtime = await deployment(farm)
    if (change.op === 'server' || change.op === 'removeServer') {
      const current = runtime.compose.nodes.find((n) => n.hostname === id)
      if (current?.services.length) throw Error('请先移除该主机上的模块分配。')
      if (change.op === 'server' && change.item.managed) {
        const steps = await checkRegistration(
          farm,
          { hostname: id, address: change.item.address, services: [] },
          change.edit ? id : undefined,
        )
        const failed = steps.find((s) => s.state === 'fail')
        if (!steps.length || failed)
          throw Error(failed ? failed.label + ' · ' + failed.detail : '未收到服务器检查结果。')
      }
    } else if (change.op !== 'bind') {
      const old = inventory.value.instances.find((i) => i.id === id)
      if (
        old?.managed &&
        runtime.compose.nodes.some((n) => n.hostname === old.server && n.services.includes(old.id))
      )
        throw Error('请先在应用部署中解除分配或删除已部署实例。')
    }
    if (nativeDraft.value?.hash !== file.hash || farm !== props.farm)
      throw Error('工作库已变化，请重新核对。')
    await persistNative(next, file.hash)
    emit('updated')
    audit('配置资源', farm + ' / ' + id, '修改')('成功')
    editing.value = false
    feedback.success('已保存至工作库，未推送或部署。')
  } catch (e) {
    const reason = e instanceof Error ? e.message : '保存失败'
    feedback.error(
      reason.includes('UNIQUE')
        ? '标识、地址或同一服务器端口重复。'
        : reason.includes('server has infrastructure')
          ? '请先迁移服务器上的基础设施。'
          : reason,
    )
  } finally {
    busy.value = false
  }
}
function save() {
  if (props.services)
    void apply({
      op: 'instance',
      edit: existing.value,
      item: {
        ...instance,
        id: instance.id.trim(),
        alias: instance.managed ? instance.alias.trim() : '',
      },
    })
  else
    void apply({
      op: 'server',
      edit: existing.value,
      item: { ...server, id: server.id.trim(), address: server.address.trim().toLowerCase() },
    })
}
</script>
<template>
  <section v-if="!editing" class="inventory">
    <ConfigurationHint
      v-if="services && !inventory.servers.length"
      message="缺少所属服务器，请在应用部署的「服务器管理」中添加服务器。"
      local
      to="deployment"
    />
    <div class="inventory-tools">
      <span class="app-caption">{{
        services
          ? '每个实例必须绑定一台服务器。外部服务仅探测端口。'
          : '外部服务器仅用于展示与探测。受管服务器保存前检查连接。'
      }}</span>
      <el-button
        type="primary"
        :disabled="busy || (services && !inventory.servers.length)"
        @click="open()"
        >{{ services ? '添加基础设施' : '添加服务器' }}</el-button
      >
    </div>
    <el-table
      v-if="!services"
      :data="inventory.servers"
      empty-text="请先登记服务器"
      class="server-list"
    >
      <el-table-column prop="id" label="服务器" min-width="110" show-overflow-tooltip />
      <el-table-column prop="address" label="IP / 主机名" min-width="140" show-overflow-tooltip />
      <el-table-column label="管理方式" width="100"
        ><template #default="{ row }">{{
          row.managed ? '受管' : '外部只读'
        }}</template></el-table-column
      >
      <el-table-column label="关联风场" min-width="110" show-overflow-tooltip
        ><template #default="{ row }">{{ row.farms.join('、') }}</template></el-table-column
      >
      <el-table-column label="操作" fixed="right" width="116"
        ><template #default="{ row }"
          ><el-button link type="primary" @click="open(row)">编辑</el-button
          ><el-button
            link
            type="danger"
            :disabled="busy"
            @click="
              apply(
                { op: 'removeServer', id: row.id },
                '从当前风场移除 ' + row.id + '？其他风场的关联不受影响。',
              )
            "
            >移除</el-button
          ></template
        ></el-table-column
      >
    </el-table>
    <template v-else>
      <el-table :data="inventory.instances" empty-text="尚未登记基础设施" max-height="320">
        <el-table-column prop="id" label="实例" min-width="100" show-overflow-tooltip />
        <el-table-column label="类型" width="108"
          ><template #default="{ row }">{{ kinds[row.kind as Kind] }}</template></el-table-column
        >
        <el-table-column prop="server" label="所属服务器" min-width="115" show-overflow-tooltip />
        <el-table-column label="连接地址" min-width="135" show-overflow-tooltip
          ><template #default="{ row }"
            >{{ row.alias || host(row.server)?.address }}:{{ row.port }}</template
          ></el-table-column
        >
        <el-table-column label="管理方式" width="100"
          ><template #default="{ row }">{{
            row.managed ? '随部署' : '外部服务'
          }}</template></el-table-column
        >
        <el-table-column label="操作" fixed="right" width="116"
          ><template #default="{ row }"
            ><el-button link type="primary" @click="open(row)">编辑</el-button
            ><el-button
              link
              type="danger"
              :disabled="busy"
              @click="
                apply(
                  { op: 'removeInstance', id: row.id },
                  '移除 ' + row.id + ' 的登记？不会卸载服务。',
                )
              "
              >移除</el-button
            ></template
          ></el-table-column
        >
      </el-table>
      <h3 class="app-panel-title">模块依赖</h3>
      <el-table :data="inventory.dependencies" empty-text="当前风场暂无模块依赖">
        <el-table-column label="依赖来源" min-width="185" show-overflow-tooltip
          ><template #default="{ row }">{{ label(row.id) }}</template></el-table-column
        >
        <el-table-column label="类型" width="106"
          ><template #default="{ row }">{{ kinds[row.kind as Kind] }}</template></el-table-column
        >
        <el-table-column label="基础设施实例" min-width="225"
          ><template #default="{ row }"
            ><el-select
              :model-value="row.target"
              :aria-label="label(row.id)"
              :disabled="busy"
              placeholder="选择匹配实例"
              @change="
                (v: string) =>
                  apply(
                    { op: 'bind', id: row.id, target: v },
                    '将 ' +
                      label(row.id) +
                      ' 更换为 ' +
                      v +
                      '？将更新连接地址，影响共用该依赖的所有风场。',
                  )
              "
              ><el-option
                v-for="i in destinations(row)"
                :key="i.id"
                :value="i.id"
                :label="
                  i.id + ' · ' + (i.alias || host(i.server)?.address) + ':' + i.port
                " /></el-select></template
        ></el-table-column>
      </el-table>
    </template>
  </section>
  <NativeEditorShell v-model="editing" inline :title="caption" :busy="busy">
    <el-form label-position="top" :disabled="busy" @submit.prevent="save">
      <template v-if="services">
        <el-form-item label="实例标识" required
          ><el-input
            v-model="instance.id"
            maxlength="63"
            :disabled="existing"
            placeholder="例如 redis-east"
        /></el-form-item>
        <el-form-item label="所属服务器" required
          ><el-select v-model="instance.server" @change="selectHost"
            ><el-option
              v-for="s in inventory.servers"
              :key="s.id"
              :value="s.id"
              :label="s.id + ' · ' + s.address" /></el-select
        ></el-form-item>
        <el-form-item label="类型" required
          ><el-select v-model="instance.kind" @change="selectKind"
            ><el-option v-for="(name, k) in kinds" :key="k" :label="name" :value="k" /></el-select
        ></el-form-item>
        <el-form-item label="端口" required
          ><el-input-number v-model="instance.port" :min="1" :max="65535" :precision="0"
        /></el-form-item>
        <el-form-item label="管理方式"
          ><el-radio-group v-model="instance.managed"
            ><el-radio :value="false">外部服务</el-radio
            ><el-radio :value="true" :disabled="!host(instance.server)?.managed"
              >随 Wind Hub 部署</el-radio
            ></el-radio-group
          ></el-form-item
        >
        <el-form-item v-if="instance.managed" label="容器连接名称"
          ><el-input v-model="instance.alias" placeholder="留空使用服务器地址"
        /></el-form-item>
        <p class="app-caption">
          连接地址 {{ (instance.managed && instance.alias) || host(instance.server)?.address }}:{{
            instance.port
          }}
        </p>
      </template>
      <template v-else>
        <el-form-item label="服务器标识" required
          ><el-input
            v-model="server.id"
            :disabled="existing"
            maxlength="63"
            placeholder="例如 server-east"
        /></el-form-item>
        <el-form-item label="IP 或主机名" required
          ><el-input v-model="server.address" maxlength="253" placeholder="例如 cache.example.com"
        /></el-form-item>
        <el-form-item label="管理方式"
          ><el-radio-group v-model="server.managed"
            ><el-radio :value="false">外部只读</el-radio
            ><el-radio :value="true">受管，可部署模块</el-radio></el-radio-group
          ></el-form-item
        >
        <p class="app-caption" v-if="server.farms.length > 1">
          修改将影响 {{ server.farms.join('、') }}。
        </p>
      </template>
    </el-form>
    <template #footer
      ><el-button type="primary" :loading="busy" @click="save">{{
        !services && server.managed ? '检查并保存' : '保存'
      }}</el-button></template
    >
  </NativeEditorShell>
</template>
<style scoped>
.inventory {
  display: flex;
  flex-direction: column;
  gap: var(--app-space-3);
  height: 100%;
  overflow: auto;
}
.inventory-tools {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--app-space-2);
  flex-wrap: wrap;
}
.inventory .el-table {
  flex: none;
}
.inventory .server-list {
  flex: 1;
  min-height: 11rem;
}
.inventory h3 {
  margin: var(--app-space-2) 0 0;
}
</style>
