<script setup lang="ts">
import type { LinkView } from '../../domain/linkViewCache'
defineProps<{ node: LinkView['nodes'][number] }>()
</script>

<template>
  <div class="link-card-details">
    <strong :title="node.title">{{ node.title }}</strong>
    <template v-if="node.endpoint">
      <span class="link-card-meta">{{ node.detail }}</span>
      <span class="link-card-status" :data-tone="node.tone"> {{ node.status }} 正常 </span>
    </template>
    <template v-else>
      <span class="link-card-meta"
        >主机 <b>{{ node.detail }}</b></span
      >
      <span
        class="link-card-meta"
        :title="(node.status === '未部署' ? '计划名 ' : '容器 hostname ') + node.hostname"
      >
        {{ node.status === '未部署' ? '计划名' : '容器' }} <b>{{ node.hostname || '—' }}</b>
      </span>
      <span class="link-card-meta" :title="node.ips.join('、')">
        IP <b>{{ node.ips[0] || '—' }}</b
        ><template v-if="node.ips.length > 1"> +{{ node.ips.length - 1 }}</template>
      </span>
      <span class="link-card-status" :data-tone="node.tone"
        ><i aria-hidden="true" />{{ node.status }}</span
      >
    </template>
  </div>
</template>

<style scoped>
.link-card-details {
  display: grid;
  align-content: start;
  gap: var(--app-space-tiny);
  min-width: 0;
  line-height: var(--app-line-height-title);
}
.link-card-details strong,
.link-card-meta {
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.link-card-details strong {
  font-size: var(--app-font-body);
  font-weight: var(--app-font-weight-medium);
}
.link-card-meta {
  font-size: var(--app-font-caption);
  color: var(--el-text-color-secondary);
}
.link-card-meta b {
  font-weight: var(--app-font-weight-regular, 400);
  color: var(--el-text-color-primary);
}
.link-card-status {
  display: inline-flex;
  align-items: center;
  gap: var(--app-space-1);
  color: var(--el-text-color-secondary);
  font-size: var(--app-font-caption);
}
.link-card-status i {
  inline-size: 6px;
  block-size: 6px;
  border-radius: var(--app-radius-circle);
  background: var(--el-color-info);
}
.link-card-status[data-tone='success'] i {
  background: var(--el-color-success);
}
.link-card-status[data-tone='warning'] i {
  background: var(--el-color-warning);
}
.link-card-status[data-tone='danger'] i {
  background: var(--el-color-danger);
}
</style>
