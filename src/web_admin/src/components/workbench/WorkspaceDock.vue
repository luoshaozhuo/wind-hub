<script setup lang="ts">
import { computed } from 'vue'
import {
  Box,
  DataAnalysis,
  Lightning,
  Monitor,
  Setting,
  TrendCharts,
} from '@element-plus/icons-vue'
import { workspaces } from '../../domain/workspaces'
import type { WorkspaceId } from '../../domain/workspaces'

const props = defineProps<{ active: WorkspaceId; farmLocked?: boolean; vertical?: boolean }>()
defineEmits<{ select: [value: WorkspaceId] }>()

const icons = {
  admin: Setting,
  monitoring: Monitor,
  energy: Lightning,
  analysis: DataAnalysis,
  benefits: TrendCharts,
  simulation: Box,
} satisfies Record<WorkspaceId, unknown>

const options = computed(() =>
  workspaces.map(({ id, label }) => ({
    value: id,
    label,
    icon: icons[id],
    disabled: props.farmLocked && id !== 'admin',
  })),
)
</script>

<template>
  <nav class="workspace-dock" aria-label="工作区">
    <el-segmented
      :direction="vertical ? 'vertical' : 'horizontal'"
      :model-value="active"
      :options="options"
      aria-label="切换工作区"
      @change="$emit('select', $event)"
    >
      <template #default="{ item }">
        <span
          class="workspace-dock-item"
          :class="{ 'is-current': item.value === active }"
          :title="item.label"
        >
          <el-icon aria-hidden="true"><component :is="item.icon" /></el-icon>
          <span class="workspace-dock-label">{{ item.label }}</span>
        </span>
      </template>
    </el-segmented>
  </nav>
</template>

<style scoped>
.workspace-dock {
  min-width: 0;
  justify-self: center;
}

.workspace-dock :deep(.el-segmented) {
  --el-segmented-bg-color: var(--app-bg-subtle);
  --el-segmented-item-selected-bg-color: var(--el-color-primary-light-9);
  --el-segmented-item-selected-color: var(--el-color-primary-dark-2);
  --el-segmented-item-hover-bg-color: var(--app-bg-page);
  --el-segmented-padding: var(--app-space-1);
  border: var(--app-line-thin) var(--app-border);
  border-radius: var(--app-radius-pill);
}

.workspace-dock :deep(.el-segmented__item),
.workspace-dock :deep(.el-segmented__item-selected) {
  border-radius: var(--app-radius-pill);
}

.workspace-dock :deep(.el-segmented__item) {
  padding-inline: var(--app-space-3);
}

.workspace-dock-item {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: var(--app-space-1);
  font-weight: var(--app-font-weight-semibold);
  line-height: var(--app-line-height-single);
  white-space: nowrap;
}

@media (max-width: 1023px) {
  .workspace-dock :deep(.el-segmented__item) {
    padding-inline: var(--app-space-2);
  }

  /* Keep icon-only options named for assistive technology. */
  .workspace-dock
    :deep(.el-segmented:not(.is-vertical))
    .workspace-dock-item:not(.is-current)
    .workspace-dock-label {
    position: absolute;
    clip-path: inset(50%);
    overflow: hidden;
    inline-size: 1px;
    block-size: 1px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .workspace-dock :deep(.el-segmented__item-selected) {
    transition: none;
  }
}
</style>
